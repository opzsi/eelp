"""EELP solution checker gate: classifies solution checker output offline (Python standard library only).

The gate never runs solution checker and never contacts a tenant. It reads the output that `pac solution check`
(or the solution checker in Power Apps) produced and decides pass or fail by the criteria in
docs/packaging-solution-strategy.md section 5.

Usage:
  python3 tools/solution_checker_gate.py RESULTS [RESULTS ...] [--strict] [--accept RULE=REASON ...] [--summary-out FILE]

RESULTS is a SARIF file (.sarif or .json), a .zip that contains SARIF files (the form `pac solution check` writes
into its output directory), or a CSV file with a Severity column (the results sheet saved as CSV).

Criteria (severity names are the solution checker names):
  Critical      any finding fails; can never be accepted
  High          any finding fails, unless its rule is accepted with --accept RULE=REASON (owner decision, recorded)
  Medium        allowed and listed; fails with --strict (use --strict for a production import)
  Low, Informational   allowed and counted
  Unclassified  (no severity, or a severity name outside the list) fails: the gate cannot judge it

Exit codes: 0 pass, 1 fail, 2 output missing, unreadable, malformed or from a checker run that did not complete."""
import argparse, csv, hashlib, io, json, os, sys, zipfile
from datetime import datetime, timezone

GATE_FORMAT = "eelp-checker-gate/1"
SEVERITIES = ("Critical", "High", "Medium", "Low", "Informational")
UNCLASSIFIED = "Unclassified"
_ALIASES = {s.lower(): s for s in SEVERITIES}
_ALIASES.update({"information": "Informational", "info": "Informational"})
# SARIF result level -> severity, used only when neither the result nor its rule names a severity.
LEVEL_MAP = {"error": "High", "warning": "Medium", "note": "Low", "none": "Informational"}
MAX_BYTES = 50 * 1024 * 1024  # refuse larger inputs instead of reading them into memory


class Malformed(Exception):
    """The output cannot be read or judged (exit code 2)."""


def norm_severity(value):
    if not isinstance(value, str):
        return None
    return _ALIASES.get(value.strip().lower())


def _severity_from(props):
    if not isinstance(props, dict):
        return None, None
    for k, v in props.items():
        if k.lower() == "severity":
            return norm_severity(v), v
    return None, None


def _finding(rule, severity, message, location, source, how):
    return {"rule": rule or "(no rule id)", "severity": severity, "message": message, "location": location, "source": source, "derivedFrom": how}


def parse_sarif(doc, source):
    """Findings of one SARIF log. Raises Malformed for a document that is not a complete SARIF log."""
    if not isinstance(doc, dict):
        raise Malformed("%s: the SARIF root must be a JSON object." % source)
    runs = doc.get("runs")
    if not isinstance(runs, list) or not runs:
        raise Malformed("%s: no 'runs' list; this is not solution checker SARIF output." % source)
    out = []
    for n, run in enumerate(runs):
        where = "%s run %d" % (source, n)
        if not isinstance(run, dict):
            raise Malformed("%s: a run must be a JSON object." % where)
        for inv in run.get("invocations") or []:
            if isinstance(inv, dict) and inv.get("executionSuccessful") is False:
                raise Malformed("%s: the checker reports executionSuccessful false; the run did not complete, so its results cannot pass a gate." % where)
        if "results" not in run:
            raise Malformed("%s: no 'results' list (a completed run lists its results, an empty list when there are none)." % where)
        results = run["results"]
        if not isinstance(results, list):
            raise Malformed("%s: 'results' must be a list." % where)
        driver = ((run.get("tool") or {}).get("driver") or {}) if isinstance(run.get("tool"), dict) else {}
        rules = driver.get("rules") if isinstance(driver.get("rules"), list) else []
        by_id = {r.get("id"): r for r in rules if isinstance(r, dict) and r.get("id")}
        for i, res in enumerate(results):
            if not isinstance(res, dict):
                raise Malformed("%s result %d: a result must be a JSON object." % (where, i))
            rule_id = res.get("ruleId")
            rule = None
            idx = res.get("ruleIndex")
            if isinstance(idx, int) and 0 <= idx < len(rules) and isinstance(rules[idx], dict):
                rule = rules[idx]
                rule_id = rule_id or rule.get("id")
            elif rule_id in by_id:
                rule = by_id[rule_id]
            msg = res.get("message")
            msg = (msg.get("text") or msg.get("markdown") or "") if isinstance(msg, dict) else str(msg or "")
            loc = ""
            locs = res.get("locations")
            if isinstance(locs, list) and locs and isinstance(locs[0], dict):
                pl = locs[0].get("physicalLocation") or {}
                al = pl.get("artifactLocation") if isinstance(pl, dict) else None
                if isinstance(al, dict):
                    loc = al.get("uri") or ""
                if not loc:
                    ll = locs[0].get("logicalLocations")
                    if isinstance(ll, list) and ll and isinstance(ll[0], dict):
                        loc = ll[0].get("fullyQualifiedName") or ll[0].get("name") or ""
            sev, raw = _severity_from(res.get("properties"))
            how = "result.properties.severity"
            if sev is None and raw is None and rule is not None:
                sev, raw = _severity_from(rule.get("properties"))
                how = "rule.properties.severity"
            if sev is None and raw is None:
                level = res.get("level")
                if level is None and rule is not None and isinstance(rule.get("defaultConfiguration"), dict):
                    level = rule["defaultConfiguration"].get("level")
                if isinstance(level, str) and level.lower() in LEVEL_MAP:
                    sev, how = LEVEL_MAP[level.lower()], "SARIF level %s" % level.lower()
                else:
                    how = "no severity and no SARIF level"
            elif sev is None:
                how = "unknown severity %r" % raw
            out.append(_finding(rule_id, sev or UNCLASSIFIED, msg, loc, source, how))
    return out


def parse_csv(text, source):
    """Findings of a CSV results sheet. Needs a Severity column; reads Rule, Message and Location columns when present."""
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise Malformed("%s: the CSV file is empty." % source)
    try:
        dialect = csv.Sniffer().sniff(text.splitlines()[0], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    header = [h.strip().lower() for h in rows[0]]

    def col(*names):
        for nm in names:
            if nm in header:
                return header.index(nm)
        return None
    s_col = col("severity")
    if s_col is None:
        raise Malformed("%s: no Severity column in the header %r." % (source, rows[0]))
    r_col, m_col, l_col = col("rule", "ruleid", "rule id", "issue"), col("message", "description", "issue description"), col("location", "component", "file")
    out = []
    for n, row in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in row):
            continue
        if len(row) != len(header):
            raise Malformed("%s line %d: %d cells, the header has %d." % (source, n, len(row), len(header)))
        raw = row[s_col]
        sev = norm_severity(raw)
        get = lambda c: row[c].strip() if c is not None else ""
        out.append(_finding(get(r_col), sev or UNCLASSIFIED, get(m_col), get(l_col), "%s line %d" % (source, n),
                            "CSV Severity column" if sev else "unknown severity %r" % raw))
    return out


def _read_bytes(path):
    try:
        size = os.path.getsize(path)
        if size > MAX_BYTES:
            raise Malformed("%s: %d bytes is larger than the %d byte limit of the gate." % (path, size, MAX_BYTES))
        with open(path, "rb") as fh:
            return fh.read()
    except OSError as e:
        raise Malformed("%s: cannot read the file (%s)." % (path, e))


def _json(data, source):
    try:
        return json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as e:
        raise Malformed("%s: not valid JSON (%s)." % (source, e))


def load(path):
    """(findings, sha256) of one results file."""
    data = _read_bytes(path)
    digest = hashlib.sha256(data).hexdigest()
    low = path.lower()
    if low.endswith(".zip"):
        try:
            zf = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as e:
            raise Malformed("%s: not a valid zip file (%s)." % (path, e))
        members = [m for m in zf.infolist() if m.filename.lower().endswith(".sarif")]
        if not members:
            raise Malformed("%s: the zip file contains no .sarif file." % path)
        out = []
        for m in members:
            if m.file_size > MAX_BYTES:
                raise Malformed("%s!%s: larger than the gate limit." % (path, m.filename))
            out += parse_sarif(_json(zf.read(m), "%s!%s" % (path, m.filename)), "%s!%s" % (os.path.basename(path), m.filename))
        return out, digest
    if low.endswith(".csv"):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as e:
            raise Malformed("%s: the CSV file is not UTF-8 (%s); save it as CSV UTF-8." % (path, e))
        return parse_csv(text, os.path.basename(path)), digest
    if low.endswith((".sarif", ".json")):
        return parse_sarif(_json(data, path), os.path.basename(path)), digest
    raise Malformed("%s: unsupported file type; use .sarif, .json, .zip or .csv." % path)


def parse_accept(values):
    """--accept RULE=REASON entries -> {rule: reason}. A reason is mandatory."""
    out = {}
    for v in values or []:
        rule, sep, reason = v.partition("=")
        if not sep or not rule.strip() or not reason.strip():
            raise ValueError("--accept needs RULE=REASON with a non-empty reason, got %r." % v)
        out[rule.strip()] = reason.strip()
    return out


def evaluate(findings, strict=False, accepted=None):
    """Applies the gate criteria. Returns a dict with verdict PASS or FAIL, counts, reasons and the accepted findings."""
    accepted = accepted or {}
    counts = {s: 0 for s in SEVERITIES + (UNCLASSIFIED,)}
    reasons, accepted_hits, notes = [], [], []
    for f in findings:
        counts[f["severity"]] += 1
    open_high = []
    for f in findings:
        if f["severity"] == "High":
            if f["rule"] in accepted:
                accepted_hits.append(dict(f, reason=accepted[f["rule"]]))
            else:
                open_high.append(f)
    crit_accept = sorted({f["rule"] for f in findings if f["severity"] == "Critical" and f["rule"] in accepted})
    if counts["Critical"]:
        reasons.append("%d Critical finding(s); Critical findings always fail the gate%s." % (
            counts["Critical"], " (the --accept entries for %s do not apply to Critical findings)" % ", ".join(crit_accept) if crit_accept else ""))
    if open_high:
        reasons.append("%d High finding(s) without an accepted rule (%s)." % (len(open_high), ", ".join(sorted({f["rule"] for f in open_high}))))
    if counts[UNCLASSIFIED]:
        reasons.append("%d finding(s) without a recognised severity; the gate cannot judge them." % counts[UNCLASSIFIED])
    if strict and counts["Medium"]:
        reasons.append("%d Medium finding(s) with --strict." % counts["Medium"])
    elif counts["Medium"]:
        notes.append("%d Medium finding(s): allowed for a pilot import, review each one; --strict fails on them." % counts["Medium"])
    used = {f["rule"] for f in findings}
    for rule in sorted(set(accepted) - used):
        notes.append("--accept %s matches no finding; remove it from the release record." % rule)
    return {"verdict": "FAIL" if reasons else "PASS", "counts": counts, "reasons": reasons, "notes": notes, "accepted": accepted_hits, "strict": strict}


def summary(result, inputs):
    return {"format": GATE_FORMAT, "checkedAtUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "inputs": inputs,
            "criteria": "Critical 0; High 0 unless accepted; Medium allowed%s; Low and Informational allowed; Unclassified 0" % (" (0 with --strict)" if not result["strict"] else " 0 (--strict)"),
            **result}


def main(argv=None):
    ap = argparse.ArgumentParser(description="EELP solution checker gate: classify checker output (SARIF, zip of SARIF, or CSV) as pass or fail.")
    ap.add_argument("results", nargs="+", help="checker output files")
    ap.add_argument("--strict", action="store_true", help="Medium findings fail as well (production import)")
    ap.add_argument("--accept", action="append", metavar="RULE=REASON", help="accept the High findings of one rule, with the owner's reason (never Critical)")
    ap.add_argument("--summary-out", help="write the gate summary as JSON (archive it next to the checker output)")
    ap.add_argument("--findings", action="store_true", help="list every finding, not only Critical, High and Unclassified")
    a = ap.parse_args(argv)
    try:
        accepted = parse_accept(a.accept)
    except ValueError as e:
        print("ERROR %s" % e)
        return 2
    findings, inputs = [], []
    try:
        for p in a.results:
            f, digest = load(p)
            findings += f
            inputs.append({"file": os.path.basename(p), "sha256": digest, "findings": len(f)})
    except Malformed as e:
        print("ERROR %s" % e)
        print("FAILED: checker output not usable (exit 2). Run the checker again; do not import on the basis of this output.")
        return 2
    r = evaluate(findings, strict=a.strict, accepted=accepted)
    for f in findings:
        if a.findings or f["severity"] in ("Critical", "High", UNCLASSIFIED):
            tag = "ACCEPTED" if f["severity"] == "High" and f["rule"] in accepted else f["severity"].upper()
            print("%s %s: %s [%s; %s]" % (tag, f["rule"], f["message"] or "(no message)", f["location"] or f["source"], f["derivedFrom"]))
    for n in r["notes"]:
        print("NOTE " + n)
    for x in r["reasons"]:
        print("REASON " + x)
    c = r["counts"]
    print("%s: Critical %d, High %d (accepted %d), Medium %d, Low %d, Informational %d, Unclassified %d%s" % (
        "PASSED" if r["verdict"] == "PASS" else "FAILED", c["Critical"], c["High"], len(r["accepted"]), c["Medium"], c["Low"], c["Informational"], c[UNCLASSIFIED],
        " (--strict)" if a.strict else ""))
    if a.summary_out:
        with open(a.summary_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary(r, inputs), fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    return 0 if r["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
