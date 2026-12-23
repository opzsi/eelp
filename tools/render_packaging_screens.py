"""Renders the packaging screenshot pages: static HTML built from real command output and from docs/packaging-inventory.md.

Every page shows the output of a command that this script actually runs, on synthetic inputs (contoso.com is a fictitious
domain; the solution checker inputs are the synthetic fixtures in tests/fixtures/solution-checker/). No tenant is contacted:
the commands are the offline checkers, gates and dry runs of the packaging pack. The pages are turned into PNG files with a
headless browser (docs/screenshots/README.md says how the committed PNG files were made).

Usage: python3 tools/render_packaging_screens.py [--out DIR] [--skip-tests]
Writes DIR/<name>.html for every page (default DIR: a new temporary folder, printed at the end). Writes nothing into the
repository."""
import argparse, collections, html, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tests"))
import deployment_settings as D  # noqa: E402
from test_deployment_settings import filled  # noqa: E402  (synthetic Contoso values, one source with the tests)

PY = sys.executable
FIX = os.path.join("tests", "fixtures", "solution-checker")
SUITES = [("Validator", ["tests/validate.py"]), ("Flow scenarios", ["tests/run_flow_scenarios.py"]), ("App personas", ["tests/app_scenarios.py"]),
          ("Deployment settings tests", ["tests/test_deployment_settings.py"]), ("Packaging guard tests", ["tests/test_packaging_guards.py"]),
          ("Demo reset tests", ["tests/test_demo_reset.py"]), ("Packaging document tests", ["tests/test_packaging_docs.py"])]

CSS = """
body{margin:0;background:#f3f2f1;font-family:'Segoe UI','Noto Sans',Arial,sans-serif;color:#201f1e}
.page{width:1200px;margin:0 auto;padding:24px 32px 32px;box-sizing:border-box}
h1{font-size:22px;margin:0 0 4px;font-weight:600}
.sub{font-size:13px;color:#605e5c;margin:0 0 16px}
.badge{display:inline-block;font-size:12px;font-weight:600;padding:2px 10px;border-radius:12px;margin-right:6px}
.syn{background:#fff4ce;color:#8a5a00}.off{background:#dff6dd;color:#0b5a08}.fail{background:#fde7e9;color:#a4262c}
.term{background:#1e1e1e;border-radius:8px;overflow:hidden;box-shadow:0 2px 6px rgba(0,0,0,.2)}
.bar{background:#323130;color:#d2d0ce;font:13px 'DejaVu Sans Mono','Noto Sans Mono',Consolas,monospace;padding:10px 14px;white-space:pre-wrap;word-break:break-all}
pre{margin:0;padding:14px 16px;color:#e1dfdd;font:12.5px/1.5 'DejaVu Sans Mono','Noto Sans Mono',Consolas,monospace;white-space:pre-wrap;word-break:break-word}
.e{color:#ff8c8c}.w{color:#f2c94c}.i{color:#9cdcfe}.ok{color:#7ee787;font-weight:bold}.bad{color:#ff6b6b;font-weight:bold}.h{color:#c586c0}
.exit{color:#d2d0ce;font:13px monospace;padding:8px 16px;border-top:1px solid #3b3a39}
table{border-collapse:collapse;width:100%;background:#fff;font-size:13px;margin-bottom:16px}
th,td{border:1px solid #e1dfdd;padding:6px 10px;text-align:left;vertical-align:top}th{background:#faf9f8;font-weight:600}
.cards{display:flex;gap:12px;margin-bottom:16px}.card{flex:1;background:#fff;border-radius:6px;padding:12px 14px;border-left:4px solid #0f6cbd}
.card b{display:block;font-size:24px}.card span{font-size:12px;color:#605e5c}
h2{font-size:16px;margin:18px 0 8px}
.note{font-size:12px;color:#605e5c;margin-top:10px}
"""


def run(argv, cwd=ROOT):
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=900)
    return r.returncode, (r.stdout + r.stderr).rstrip("\n")


def colour(line):
    t = html.escape(line)
    s = line.lstrip()
    if s.startswith(("ERROR", "FAILED", "PREFLIGHT FAILED", "ABORTED", "FAIL ")) or " FAILED" in s[:20]:
        return '<span class="e">%s</span>' % t
    if s.startswith("WARNING"):
        return '<span class="w">%s</span>' % t
    if s.startswith(("PASSED", "PASS ", "DRY RUN", "COMPLETED")):
        return '<span class="ok">%s</span>' % t
    if s.startswith("INFO"):
        return '<span class="i">%s</span>' % t
    if re.match(r"^(INS|UPG|ROL|DRS)-\d\d ", s) or s.startswith(("Plan:", "Demo reset plan:")):
        return '<span class="h">%s</span>' % t
    return t


def page(title, sub, badges, body):
    b = "".join('<span class="badge %s">%s</span>' % (c, html.escape(t)) for c, t in badges)
    return ("<!doctype html><html><head><meta charset='utf-8'><title>%s</title><style>%s</style></head><body><div class='page'>"
            "<h1>%s</h1><p class='sub'>%s</p><p>%s</p>%s</div></body></html>") % (html.escape(title), CSS, html.escape(title), html.escape(sub), b, body)


def terminal(cmd, out, code, expect):
    shown = "\n".join(colour(l) for l in out.splitlines())
    verdict = "ok" if code == expect else "bad"
    return ("<div class='term'><div class='bar'>$ %s</div><pre>%s</pre><div class='exit'>exit code <span class='%s'>%d</span> (expected %d)</div></div>"
            % (html.escape(cmd), shown, verdict, code, expect))


def write_json(path, doc):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
    return path


def demo_settings(work, display, site, env_url):
    d = filled("SharePoint")
    d["environment"]["displayName"], d["environment"]["url"], d["sharePoint"]["siteUrl"] = display, env_url, site
    for x in d["EnvironmentVariables"]:
        if x["SchemaName"] == "eelp_SiteUrl":
            x["Value"] = site
    return d


def inventory_summary():
    text = open(os.path.join(ROOT, "docs", "packaging-inventory.md"), encoding="utf-8").read()
    sec = text[text.index("## 3."):text.index("## 4.")]
    counts, rows, current = collections.Counter(), collections.defaultdict(collections.Counter), None
    for line in sec.splitlines():
        m = re.match(r"^### (3\.\d+) (.+)$", line)
        if m:
            current = "%s %s" % (m.group(1), m.group(2))
            continue
        if not line.startswith("|") or line.startswith("|---") or current is None:
            continue
        for cell in [c.strip() for c in line.strip().strip("|").split("|")]:
            for key, rx in (("ships", r"^ships\b"), ("spec-only", r"^spec-only\b"), ("owner-export-needed", r"^owner-export-needed\b"),
                            ("experimental", r"^experimental\b|experimental$"), ("generated, never imported", r"^generated, never imported")):
                if re.search(rx, cell):
                    counts[key] += 1
                    rows[current][key] += 1
                    break
    state = text[text.index("## 1."):text.index("## 2.")]
    bullets = [re.sub(r"\*\*|`", "", l[2:]).split(". ")[0] + "." for l in state.splitlines() if l.startswith("- ")]
    return counts, rows, bullets


def suite_counts():
    res = []
    for name, args in SUITES:
        code, out = run([PY] + args)
        last = [l for l in out.splitlines() if l.strip()]
        m = re.search(r"Ran (\d+) tests?", out)
        if m:
            summary = "%s tests, %s" % (m.group(1), "OK" if code == 0 else "FAILED")
            sk = re.search(r"skipped=(\d+)", out)
            if sk:
                summary += " (%s skipped)" % sk.group(1)
        elif "flow scenarios:" in out:
            summary = next(l for l in last if l.startswith("flow scenarios:")).replace("flow scenarios: ", "")
        elif "app scenarios:" in out:
            summary = next(l for l in last if l.startswith("app scenarios:")).replace("app scenarios: ", "")
        else:
            summary = last[-1] if last else ""
        res.append((name, "python3 " + " ".join(args), summary, code))
    return res


def overview(suites):
    counts, rows, bullets = inventory_summary()
    cards = "".join("<div class='card'><b>%d</b><span>%s</span></div>" % (counts[k], k) for k in
                    ("ships", "spec-only", "owner-export-needed", "generated, never imported", "experimental"))
    t = ["<table><tr><th>Inventory section</th><th>ships</th><th>spec-only</th><th>owner-export-needed</th><th>generated, never imported</th><th>experimental</th></tr>"]
    for sec, c in rows.items():
        t.append("<tr><td>%s</td>%s</tr>" % (html.escape(sec), "".join("<td>%s</td>" % (c[k] or "") for k in
                 ("ships", "spec-only", "owner-export-needed", "generated, never imported", "experimental"))))
    t.append("</table>")
    s = ["<table><tr><th>Offline check</th><th>Command</th><th>Result of this run</th><th>Exit</th></tr>"]
    for name, cmd, summary, code in suites:
        s.append("<tr><td>%s</td><td><code>%s</code></td><td>%s</td><td>%d</td></tr>" % (html.escape(name), html.escape(cmd), html.escape(summary), code))
    s.append("</table>")
    st = "<ul>%s</ul>" % "".join("<li>%s</li>" % html.escape(b) for b in bullets)
    body = ("<h2>Status markers in docs/packaging-inventory.md section 3 (counted from the table cells)</h2><div class='cards'>%s</div>%s"
            "<h2>State of the pack (docs/packaging-inventory.md section 1, first sentence of each point)</h2>%s"
            "<h2>Offline checks, run while rendering this page</h2>%s"
            "<p class='note'>Generated by tools/render_packaging_screens.py from the repository files and the commands above, %s. No tenant was contacted.</p>"
            % (cards, "".join(t), st, "".join(s), datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")))
    return page("EELP packaging overview, release 1.3.0.0", "Rendered from docs/packaging-inventory.md and real offline test output.",
                [("off", "offline only"), ("fail", "nothing installed in a tenant")], body)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="output folder for the HTML pages (default: new temporary folder)")
    ap.add_argument("--skip-tests", action="store_true", help="do not run the test suites for the overview page")
    a = ap.parse_args(argv)
    out = a.out or tempfile.mkdtemp(prefix="eelp-screens-")
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)
    pages = {}

    # deployment settings checker: pass and fail
    ok_file = write_json(os.path.join(work, "contoso-pilot.local.json"), filled("SharePoint"))
    bad = filled("SharePoint")
    for x in bad["EnvironmentVariables"]:
        if x["SchemaName"] == "eelp_FinanceMailbox":
            x["Value"] = "finance@example.com"
        if x["SchemaName"] == "eelp_VisitorRetentionDays":
            x["Value"] = "thirty"
    bad["securityGroups"] = [g if g != "EELP HR" else "EELP Hr" for g in bad["securityGroups"]]
    bad["environment"]["displayname"] = bad["environment"].pop("displayName")
    bad_file = write_json(os.path.join(work, "contoso-pilot-with-defects.local.json"), bad)
    for name, f, title, expect, badges in (
            ("02-deployment-settings-pass", ok_file, "Deployment settings check: synthetic filled file passes", 0, [("syn", "synthetic Contoso values")]),
            ("03-deployment-settings-fail", bad_file, "Deployment settings check: synthetic file with four defects fails (six errors)", 1,
             [("syn", "synthetic Contoso values"), ("fail", "expected failure")])):
        rel = os.path.relpath(f, out)
        code, o = run([PY, "tools/deployment_settings.py", "check", f, "--strict"])
        pages[name] = page(title, "Real output of tools/deployment_settings.py on %s. No tenant contacted." % rel, badges + [("off", "offline")],
                           terminal("python3 tools/deployment_settings.py check %s --strict" % rel, o.replace(work + os.sep, "work/"), code, expect))

    # solution checker gate on synthetic fixtures
    for name, fx, title, expect in (("04-checker-gate-pass-synthetic", "synthetic-pass.sarif", "Solution checker gate: synthetic passing SARIF", 0),
                                    ("05-checker-gate-fail-synthetic", "synthetic-fail-critical.sarif", "Solution checker gate: synthetic SARIF with a Critical finding", 1)):
        path = os.path.join(FIX, fx)
        summary = os.path.join(work, name + "-summary.json")
        code, o = run([PY, "tools/solution_checker_gate.py", path, "--summary-out", summary])
        badges = [("syn", "SYNTHETIC fixture, not real checker output"), ("off", "offline")] + ([("fail", "expected failure")] if expect else [])
        pages[name] = page(title, "Real output of tools/solution_checker_gate.py on the synthetic fixture %s. Solution checker itself was not run." % path, badges,
                           terminal("python3 tools/solution_checker_gate.py %s --summary-out work/%s" % (path, os.path.basename(summary)),
                                    o.replace(work + os.sep, "work/"), code, expect))

    # deployment guard dry run
    code, o = run([PY, "tools/deployment_guard.py", "install", "--settings", ok_file, "--backup-dir", os.path.join(work, "eelp-backup-install")])
    pages["06-deployment-guard-install-dry-run"] = page(
        "Deployment guard: install plan, dry run", "Real output of tools/deployment_guard.py install without --apply. Nothing was executed.",
        [("syn", "synthetic Contoso values"), ("off", "dry run, no tenant contacted")],
        terminal("python3 tools/deployment_guard.py install --settings work/contoso-pilot.local.json --backup-dir work/eelp-backup-install",
                 o.replace(work + os.sep, "work/").replace(ROOT + os.sep, "<repo>/"), code, 0))

    # demo reset: dry run and production refusal
    demo = write_json(os.path.join(work, "contoso-demo.local.json"),
                      demo_settings(work, "Contoso EELP Demo", "https://contoso.sharepoint.com/sites/EELP-Demo", "https://contoso-eelp-demo.crm5.dynamics.com/"))
    prod = write_json(os.path.join(work, "contoso-production.local.json"),
                      demo_settings(work, "Contoso EELP Production", "https://contoso.sharepoint.com/sites/EELP", "https://contoso-eelp.crm5.dynamics.com/"))
    args = ["--demo-user-email", "employee.demo@contoso.com", "--demo-manager-email", "manager.demo@contoso.com", "--demo-director-email", "director.demo@contoso.com"]
    code, o = run([PY, "tools/demo_reset.py", "--settings", demo, "--backup-dir", os.path.join(work, "eelp-backup-demo-reset")] + args)
    pages["07-demo-reset-dry-run"] = page(
        "Demo data reset: plan, dry run", "Real output of tools/demo_reset.py without --apply. Nothing was executed.",
        [("syn", "synthetic Contoso values"), ("off", "dry run, no tenant contacted")],
        terminal("python3 tools/demo_reset.py --settings work/contoso-demo.local.json --backup-dir work/eelp-backup-demo-reset " + " ".join(args),
                 o.replace(work + os.sep, "work/").replace(ROOT + os.sep, "<repo>/"), code, 0))
    code, o = run([PY, "tools/demo_reset.py", "--settings", prod, "--apply", "--confirm", "RESET Contoso EELP Production"])
    pages["08-demo-reset-refuses-production"] = page(
        "Demo data reset: production target refused, even with --apply and a matching confirmation",
        "Real output of tools/demo_reset.py --apply against a settings file whose environment and site are production names.",
        [("syn", "synthetic Contoso values"), ("fail", "expected refusal"), ("off", "nothing executed")],
        terminal('python3 tools/demo_reset.py --settings work/contoso-production.local.json --apply --confirm "RESET Contoso EELP Production"',
                 o.replace(work + os.sep, "work/").replace(ROOT + os.sep, "<repo>/"), code, 1))

    suites = [] if a.skip_tests else suite_counts()
    pages["01-packaging-overview"] = overview(suites)
    for name, text in sorted(pages.items()):
        with open(os.path.join(out, name + ".html"), "w", encoding="utf-8") as fh:
            fh.write(text)
        print("wrote", os.path.join(out, name + ".html"))
    for name, cmd, summary, code in suites:
        print("suite %-28s exit %d  %s" % (name, code, summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
