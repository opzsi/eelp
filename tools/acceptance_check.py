"""EELP pilot acceptance: blank results form and offline checker for a filled form (Python standard library only).

The checklist is packaging/acceptance-checklist.json (items derived from the runbook, the smoke checklist, the access
matrix, the owner checklist and the Indonesian manual; docs/packaging-acceptance.md is its readable form). A client
copy of the results form is filled outside the repository during acceptance and checked here before sign-off. The
checker never contacts a tenant and never judges the evidence itself: it checks that the record is complete and
consistent, and lists what failed or is blocked.

Usage:
  python3 tools/acceptance_check.py form [--out FILE]
      Prints (or writes) the blank results form. The committed packaging/acceptance-results.template.json is this
      output; tests/test_acceptance.py fails when they differ.
  python3 tools/acceptance_check.py markdown
      Prints the item tables that docs/packaging-acceptance.md embeds (kept equal by tests/test_acceptance.py).
  python3 tools/acceptance_check.py check FILE [--checklist FILE] [--summary-out FILE]
      Checks a filled results form against the checklist.

Rules for a filled form:
  - every required checklist item is present; optional items may be left out, but an item that is present is filled;
  - no item and no header field is left blank, and no {{...}} or <...> fill-in value is left in;
  - result is one of pass, fail, blocked (lower case);
  - pass and fail need evidence (file names in the release record), verifiedBy and verifiedOn (YYYY-MM-DD, inside the
    test window of the header); fail needs a note that states the finding; blocked needs a note that states what
    blocks the item and who unblocks it;
  - a copied criterion text must equal the checklist (an edited criterion would mean something else was accepted);
  - unknown, duplicate or foreign item IDs, unknown keys and a wrong format, checklist or release make the file malformed.

Verdicts and exit codes (the most severe wins):
  0 PASSED      every item in the file is pass, every required item is present, no error
  1 FAILED      at least one item is fail (the pilot is not accepted; errors and blank items are listed as well)
  2 INCOMPLETE  no item failed, but an item is blank, blocked or missing, or a filling rule is broken
  3 MALFORMED   the file (or the checklist) cannot be read or is not an EELP acceptance results form"""
import argparse, datetime, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import deployment_settings as D  # noqa: E402  (same JSON parser and fill-in token rule as the settings checker)

CHECKLIST = os.path.join(ROOT, "packaging", "acceptance-checklist.json")
CHECKLIST_FORMAT = "eelp-acceptance-checklist/1"
RESULTS_FORMAT = "eelp-acceptance-results/1"
SUMMARY_FORMAT = "eelp-acceptance-summary/1"
STATES = ("pass", "fail", "blocked")
RESPONSIBLE = ("owner", "implementer", "client")
ITEM_KEYS = ("id", "group", "required", "responsible", "criterion", "verify", "evidence", "sources", "smoke", "scenarios")
RESULT_KEYS = ("id", "criterion", "result", "evidence", "note", "verifiedBy", "verifiedOn")
HEADER_KEYS = ("client", "environment", "testedFrom", "testedTo")
TOP_KEYS = ("$comment", "resultsFormat", "checklist", "release", "pilot", "results")
DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
EXIT = {"PASSED": 0, "FAILED": 1, "INCOMPLETE": 2, "MALFORMED": 3}
MAX_BYTES = 5 * 1024 * 1024


class Malformed(Exception):
    """The file cannot be read or is not an acceptance form (exit code 3)."""


def read_json(path, what):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            raise Malformed("%s %s is larger than %d bytes." % (what, path, MAX_BYTES))
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        raise Malformed("cannot read %s %s: %s" % (what, path, e))
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Malformed("%s %s is not UTF-8 text: %s" % (what, path, e))
    try:
        return D.parse(text), hashlib.sha256(raw).hexdigest()
    except ValueError as e:
        raise Malformed("%s %s is not valid JSON: %s" % (what, path, e))


def load_checklist(path=CHECKLIST):
    """Reads and checks the structure of the checklist. Raises Malformed."""
    doc, _ = read_json(path, "checklist")
    if not isinstance(doc, dict) or doc.get("checklistFormat") != CHECKLIST_FORMAT:
        raise Malformed("checklist %s is not %s." % (path, CHECKLIST_FORMAT))
    for k in ("checklist", "release"):
        if not isinstance(doc.get(k), str) or not doc[k]:
            raise Malformed("checklist %s needs %s." % (path, k))
    groups = doc.get("groups")
    items = doc.get("items")
    if not isinstance(groups, list) or not isinstance(items, list) or not items:
        raise Malformed("checklist %s needs a groups list and a non-empty items list." % path)
    prefixes = {}
    for g in groups:
        if not isinstance(g, dict) or not all(isinstance(g.get(k), str) and g[k] for k in ("id", "prefix", "title")):
            raise Malformed("checklist group %r needs id, prefix and title." % (g,))
        prefixes[g["id"]] = g["prefix"]
    seen = set()
    for it in items:
        if not isinstance(it, dict):
            raise Malformed("checklist item %r is not an object." % (it,))
        iid = it.get("id")
        for k in it:
            if k not in ITEM_KEYS:
                raise Malformed("checklist item %s has the unknown key %r." % (iid, k))
        for k in ("id", "group", "responsible", "criterion", "verify", "evidence"):
            if not isinstance(it.get(k), str) or not it[k].strip():
                raise Malformed("checklist item %s: %s must be a non-empty string." % (iid, k))
        if iid in seen:
            raise Malformed("checklist item %s is listed twice." % iid)
        seen.add(iid)
        if it["group"] not in prefixes:
            raise Malformed("checklist item %s names the unknown group %r." % (iid, it["group"]))
        if not re.fullmatch(re.escape(prefixes[it["group"]]) + r"-[0-9]{2}", iid):
            raise Malformed("checklist item %s does not follow the group prefix %s-NN." % (iid, prefixes[it["group"]]))
        if it["responsible"] not in RESPONSIBLE:
            raise Malformed("checklist item %s: responsible must be one of %s." % (iid, ", ".join(RESPONSIBLE)))
        if not isinstance(it.get("required"), bool):
            raise Malformed("checklist item %s: required must be true or false." % iid)
        if not isinstance(it.get("sources"), list) or not it["sources"] or not all(isinstance(s, str) and s for s in it["sources"]):
            raise Malformed("checklist item %s needs at least one source." % iid)
    return doc


def form(checklist):
    """The blank results form for one checklist: header fields and one blank result per item, in checklist order."""
    return {"$comment": "EELP pilot acceptance results, release %s. Fill a copy OUTSIDE the repository: pilot header, then per item result (pass, fail or blocked), "
                        "evidence (file names in the release record), note (required for fail and blocked), verifiedBy and verifiedOn (YYYY-MM-DD). "
                        "Optional items (packaging/acceptance-checklist.json, required false) may be deleted when they do not apply. "
                        "Check with: python3 tools/acceptance_check.py check <file>. Rules: docs/packaging-acceptance.md." % checklist["release"],
            "resultsFormat": RESULTS_FORMAT, "checklist": checklist["checklist"], "release": checklist["release"],
            "pilot": {"client": "", "environment": "", "testedFrom": "", "testedTo": ""},
            "results": [{"id": it["id"], "criterion": it["criterion"], "result": "", "evidence": [], "note": "", "verifiedBy": "", "verifiedOn": ""}
                        for it in checklist["items"]]}


def form_text(checklist):
    return json.dumps(form(checklist), indent=2, ensure_ascii=False) + "\n"


def markdown(checklist):
    """The item tables of docs/packaging-acceptance.md section 2, one table per group (the document embeds this output
    between its acceptance-items markers; tests/test_acceptance.py fails when they differ)."""
    out = []
    for n, g in enumerate(checklist["groups"], 1):
        items = [it for it in checklist["items"] if it["group"] == g["id"]]
        out.append("### 2.%d %s (`%s-NN`, %d items)\n" % (n, g["title"], g["prefix"], len(items)))
        out.append("| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |")
        out.append("|---|---|---|---|---|---|")
        for it in items:
            cells = [it["id"], it["criterion"], it["verify"], it["evidence"], it["responsible"], "yes" if it["required"] else "optional"]
            out.append("| " + " | ".join(c.replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;") for c in cells) + " |")  # <client> would render as an HTML tag
        out.append("")
    return "\n".join(out)


def _date(v):
    if not isinstance(v, str) or not DATE_RE.fullmatch(v):
        return None
    try:
        return datetime.date.fromisoformat(v)
    except ValueError:
        return None


def _blank(v):
    return v is None or (isinstance(v, str) and not v.strip()) or (isinstance(v, list) and not v)


def evaluate(doc, checklist):
    """Checks a parsed results form. Returns the summary dict; raises Malformed for a file that is not a results form."""
    if not isinstance(doc, dict):
        raise Malformed("the results file must be a JSON object.")
    for k in doc:
        if k not in TOP_KEYS:
            raise Malformed("unknown top-level key %r (allowed: %s)." % (k, ", ".join(TOP_KEYS)))
    if doc.get("resultsFormat") != RESULTS_FORMAT:
        raise Malformed("resultsFormat %r is not %r; start from packaging/acceptance-results.template.json." % (doc.get("resultsFormat"), RESULTS_FORMAT))
    if doc.get("checklist") != checklist["checklist"]:
        raise Malformed("checklist %r is not %r." % (doc.get("checklist"), checklist["checklist"]))
    if doc.get("release") != checklist["release"]:
        raise Malformed("release %r does not match the checklist release %s." % (doc.get("release"), checklist["release"]))
    results = doc.get("results")
    if not isinstance(results, list):
        raise Malformed("results must be a list.")
    defs = {it["id"]: it for it in checklist["items"]}
    seen = []
    for i, r in enumerate(results):
        if not isinstance(r, dict):
            raise Malformed("results[%d] is not an object." % i)
        rid = r.get("id")
        if not isinstance(rid, str) or not rid:
            raise Malformed("results[%d] has no id." % i)
        if rid not in defs:
            raise Malformed("results[%d] id %r is not an item of %s." % (i, rid, checklist["checklist"]))
        if rid in seen:
            raise Malformed("%s is listed twice." % rid)
        seen.append(rid)

    errors, lines = [], []
    pilot = doc.get("pilot")
    window = (None, None)
    if not isinstance(pilot, dict):
        errors.append("pilot: the header is missing (client, environment, testedFrom, testedTo).")
    else:
        for k in pilot:
            if k not in HEADER_KEYS:
                errors.append("pilot.%s: unknown key (allowed: %s)." % (k, ", ".join(HEADER_KEYS)))
        for k in HEADER_KEYS:
            v = pilot.get(k)
            if not isinstance(v, str) or not v.strip():
                errors.append("pilot.%s: blank." % k)
            elif D.unfilled(v):
                errors.append("pilot.%s: unfilled value %r." % (k, v))
        f, t = _date(pilot.get("testedFrom")), _date(pilot.get("testedTo"))
        for k, d in (("testedFrom", f), ("testedTo", t)):
            if isinstance(pilot.get(k), str) and pilot[k].strip() and not D.unfilled(pilot[k]) and d is None:
                errors.append("pilot.%s: %r is not a date (YYYY-MM-DD)." % (k, pilot[k]))
        if f and t and f > t:
            errors.append("pilot: testedFrom %s is after testedTo %s." % (f, t))
        elif f and t:
            window = (f, t)

    counts = {s: 0 for s in STATES}
    counts["blank"] = 0
    failed, blocked, blank = [], [], []
    by_id = {r["id"]: r for r in results}
    for rid in seen:
        r, it = by_id[rid], defs[rid]
        for k in r:
            if k not in RESULT_KEYS:
                errors.append("%s: unknown key %r (allowed: %s)." % (rid, k, ", ".join(RESULT_KEYS)))
        if "criterion" in r and r["criterion"] != it["criterion"]:
            errors.append("%s: the criterion text differs from packaging/acceptance-checklist.json; acceptance is against the checklist text only." % rid)
        for k in ("result", "note", "verifiedBy", "verifiedOn"):
            if k in r and not isinstance(r[k], str):
                errors.append("%s: %s must be a string." % (rid, k))
        ev = r.get("evidence", [])
        if not isinstance(ev, list) or not all(isinstance(x, str) for x in ev):
            errors.append("%s: evidence must be a list of file names." % rid)
            ev = []
        if any(not x.strip() for x in ev):
            errors.append("%s: evidence has a blank entry." % rid)
        for k, v in [(k, r.get(k)) for k in ("result", "note", "verifiedBy", "verifiedOn")] + [("evidence", x) for x in ev]:
            if isinstance(v, str) and D.unfilled(v):
                errors.append("%s: %s holds the unfilled value %r." % (rid, k, v))
        state = r.get("result") if isinstance(r.get("result"), str) else ""
        note = r.get("note") if isinstance(r.get("note"), str) else ""
        if not state.strip():
            counts["blank"] += 1
            blank.append(rid)
            lines.append("BLANK %s: no result." % rid)
            continue
        if state not in STATES:
            hint = " (write %r)" % state.strip().lower() if state.strip().lower() in STATES else ""
            errors.append("%s: result %r is not one of %s%s." % (rid, state, ", ".join(STATES), hint))
            continue
        counts[state] += 1
        if state in ("pass", "fail"):
            if not [x for x in ev if x.strip()]:
                errors.append("%s: result %s needs evidence (file names in the release record)." % (rid, state))
            if _blank(r.get("verifiedBy")):
                errors.append("%s: result %s needs verifiedBy." % (rid, state))
            d = _date(r.get("verifiedOn"))
            if d is None:
                errors.append("%s: result %s needs verifiedOn as a date (YYYY-MM-DD)." % (rid, state))
            elif window[0] and not (window[0] <= d <= window[1]):
                errors.append("%s: verifiedOn %s is outside the test window %s to %s." % (rid, d, window[0], window[1]))
        if state == "fail":
            failed.append({"id": rid, "criterion": it["criterion"], "note": note})
            if not note.strip():
                errors.append("%s: result fail needs a note that states the finding." % rid)
            lines.append("FAIL %s: %s Note: %s" % (rid, it["criterion"], note.strip() or "(none)"))
        elif state == "blocked":
            blocked.append({"id": rid, "note": note})
            if not note.strip():
                errors.append("%s: result blocked needs a note that states what blocks the item and who unblocks it." % rid)
            lines.append("BLOCKED %s: %s" % (rid, note.strip() or "(no note)"))
    missing = [it["id"] for it in checklist["items"] if it["required"] and it["id"] not in by_id]
    for m in missing:
        lines.append("MISSING %s: required item is not in the file." % m)
    omitted = [it["id"] for it in checklist["items"] if not it["required"] and it["id"] not in by_id]

    if failed:
        verdict = "FAILED"
    elif errors or blank or blocked or missing:
        verdict = "INCOMPLETE"
    else:
        verdict = "PASSED"
    return {"verdict": verdict, "lines": lines, "errors": errors, "failed": failed, "blocked": blocked, "blank": blank,
            "missing": missing, "omittedOptional": omitted,
            "counts": dict(counts, inFile=len(seen), checklistItems=len(checklist["items"]),
                           required=sum(1 for it in checklist["items"] if it["required"]), missing=len(missing), errors=len(errors))}


def summary_doc(r, path, digest, checklist):
    return {"summaryFormat": SUMMARY_FORMAT, "checklist": checklist["checklist"], "release": checklist["release"],
            "input": {"file": os.path.basename(path), "sha256": digest}, "verdict": r["verdict"], "exitCode": EXIT[r["verdict"]],
            "counts": r["counts"], "failed": [f["id"] for f in r["failed"]], "blocked": r["blocked"], "blank": r["blank"],
            "missing": r["missing"], "omittedOptional": r["omittedOptional"], "errors": r["errors"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="EELP pilot acceptance: write the blank results form or check a filled one (offline).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("form", help="print or write the blank results form")
    f.add_argument("--out")
    f.add_argument("--checklist", default=CHECKLIST)
    m = sub.add_parser("markdown", help="print the item tables of docs/packaging-acceptance.md section 2")
    m.add_argument("--checklist", default=CHECKLIST)
    c = sub.add_parser("check", help="check a filled results form")
    c.add_argument("file")
    c.add_argument("--checklist", default=CHECKLIST)
    c.add_argument("--summary-out", help="write the verdict and counts as JSON (keep it with the signed result sheet)")
    a = ap.parse_args(argv)
    try:
        checklist = load_checklist(a.checklist)
    except Malformed as e:
        print("ERROR %s" % e)
        print("MALFORMED: the checklist is not usable (exit 3).")
        return 3
    if a.cmd == "markdown":
        sys.stdout.write(markdown(checklist))
        return 0
    if a.cmd == "form":
        text = form_text(checklist)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            sys.stdout.write(text)
        return 0
    try:
        doc, digest = read_json(a.file, "results file")
        r = evaluate(doc, checklist)
    except Malformed as e:
        print("ERROR %s" % e)
        print("MALFORMED: not an EELP acceptance results form (exit 3). Start from packaging/acceptance-results.template.json.")
        return 3
    for line in r["lines"]:
        print(line)
    for e in r["errors"]:
        print("ERROR " + e)
    n = r["counts"]
    print("Summary: %d checklist items (%d required), %d in the file: pass %d, fail %d, blocked %d, blank %d; missing required %d; optional left out %d; errors %d." % (
        n["checklistItems"], n["required"], n["inFile"], n["pass"], n["fail"], n["blocked"], n["blank"], n["missing"], len(r["omittedOptional"]), n["errors"]))
    msg = {"PASSED": "every item in the file passed; the result sheet can go to sign-off",
           "FAILED": "at least one item failed; the pilot is not accepted until it is fixed and tested again",
           "INCOMPLETE": "no item failed, but the record is not complete; fill, unblock or correct the items listed"}[r["verdict"]]
    print("%s: %s (exit %d)." % (r["verdict"], msg, EXIT[r["verdict"]]))
    if a.summary_out:
        with open(a.summary_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(summary_doc(r, a.file, digest, checklist), fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    return EXIT[r["verdict"]]


if __name__ == "__main__":
    sys.exit(main())
