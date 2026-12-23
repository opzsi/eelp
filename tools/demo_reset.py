"""EELP demo data reset: guarded plan to clear and reseed the synthetic demo data on a DEMO site (standard library only).

Dry run is the default. Without --apply the tool checks the deployment settings and the target names, prints the plan
and executes nothing: no command runs, no folder is created, no tenant is contacted. With --apply it executes the plan
only after the operator types RESET followed by the environment display name, exactly.

The tool refuses any target that is not recognisably a demo, development or test target (docs/packaging-demo.md
section 6):
  - environment.displayName and the SharePoint site name must each contain a demo word (DEMO_TOKENS) as a separate word;
  - no checked name may contain a production fragment (PRODUCTION_FRAGMENTS), anywhere, in any case: the environment
    display name, the site name, the environment URL host label and the SharePoint tenant host label;
  - a name with neither a demo word nor a production fragment is ambiguous and refused; a name with both is refused;
  - the default environment (environment.id Default-...) is refused, whatever its name;
  - the Dataverse data source is refused (there is no Dataverse sample data);
  - the settings file must pass tools/deployment_settings.py (no unfilled, example or reference tenant value).
scripts/Reset-EELPDemoData.ps1 repeats the site name rule and requires -ConfirmSiteName and -Apply itself.

Usage:
  python3 tools/demo_reset.py --settings FILE [--demo-user-email A --demo-manager-email B --demo-director-email C]
                              [--backup-dir DIR] [--apply [--confirm "RESET <environment display name>"]]
  python3 tools/demo_reset.py classify NAME...

Exit codes: 0 plan printed (dry run) or plan completed (--apply); 1 preflight failed, nothing executed; 2 a file cannot be
read; 3 confirmation missing or wrong, nothing executed; 4 a step failed or the operator stopped, later steps not executed."""
import argparse, os, re, shlex, shutil, sys
from datetime import datetime
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import deployment_guard as G  # noqa: E402
import schema as S  # noqa: E402

EXIT_OK, EXIT_PREFLIGHT, EXIT_UNREADABLE, EXIT_CONFIRM, EXIT_STEP = 0, 1, 2, 3, 4
# Same lists in scripts/Reset-EELPDemoData.ps1 ($DemoTokens, $ProductionFragments); tests/test_demo_reset.py keeps them equal.
DEMO_TOKENS = ("demo", "dev", "development", "test", "testing", "sandbox")
PRODUCTION_FRAGMENTS = ("prod", "live", "prd")
CONFIRM_PREFIX = "RESET "
RESET_SCRIPT = "Reset-EELPDemoData.ps1"
EMAIL_RE = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9-]+(\.[a-z0-9-]+)+$")
RESET_LISTS = [l["title"] for l in S.LISTS]  # every EELP list; the library S.LIBRARY keeps its folders
SEED_LISTS = 11  # lists that scripts/Import-SampleData.ps1 fills (docs/packaging-demo.md section 4)


def tokens(name):
    """Words of a name: separators split, camel case split (EELPDemo -> eelp, demo), lower case."""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    return [t for t in re.split(r"[^a-z0-9]+", spaced.lower()) if t]


def classify(name):
    """'production', 'demo' or 'ambiguous'. A production fragment anywhere wins over a demo word."""
    if not isinstance(name, str) or not name.strip():
        return "ambiguous"
    flat = re.sub(r"[^a-z0-9]", "", name.lower())
    if any(f in flat for f in PRODUCTION_FRAGMENTS):
        return "production"
    return "demo" if any(t in DEMO_TOKENS for t in tokens(name)) else "ambiguous"


def site_name(url):
    return urlparse(url).path.rstrip("/").split("/")[-1]


def host_label(url):
    return (urlparse(url).hostname or "").split(".")[0]


class Options:
    def __init__(self, settings_path, apply=False, confirm=None, backup_dir=None, demo_user=None, demo_manager=None, demo_director=None):
        self.settings_path, self.apply, self.confirm = settings_path, apply, confirm
        self.demo_user, self.demo_manager, self.demo_director = demo_user, demo_manager, demo_director
        self.backup_dir = backup_dir or os.path.join(os.getcwd(), "eelp-backup-demo-reset-%s" % datetime.now().strftime("%Y%m%d-%H%M%S"))


def target_checks(doc):
    """Errors for the demo target names in a settings document that already passed the settings checker."""
    errs = []
    env, sp = doc["environment"], doc.get("sharePoint") or {}
    names = [("environment.displayName", env["displayName"], True), ("site name of sharePoint.siteUrl", site_name(sp.get("siteUrl", "")), True),
             ("environment.url host", host_label(env["url"]), False), ("SharePoint tenant host", host_label(sp.get("siteUrl", "")), False)]
    for where, value, must_be_demo in names:
        c = classify(value)
        if c == "production":
            errs.append("%s %r contains a production word (%s): a demo reset never runs against it." % (where, value, ", ".join(PRODUCTION_FRAGMENTS)))
        elif must_be_demo and c != "demo":
            errs.append("%s %r is ambiguous: it must contain one of the words %s, as a separate word (for example 'EELP Demo', 'EELP-Test')."
                        % (where, value, ", ".join(DEMO_TOKENS)))
    if str(env.get("id", "")).lower().startswith("default-"):
        errs.append("environment.id %s is the default environment of the tenant: a demo reset never runs there, whatever its name." % env["id"])
    return errs


def preflight(o, which=shutil.which):
    """(doc, errors, warnings, facts). Every check is offline."""
    doc, report = G.load_settings(o.settings_path)  # raises G.Unreadable
    errors, warnings, facts = [], [], []
    if report.errors:
        errors += ["settings: " + e for e in report.errors]
        errors.append("settings: the deployment settings file fails tools/deployment_settings.py; the demo reset refuses unfilled, example or reference values.")
        return doc, errors, warnings, facts
    warnings += ["settings: " + w for w in report.warnings]
    if doc["dataSource"] != "SharePoint":
        errors.append("data source %s: the demo reset covers the SharePoint data source only; there is no Dataverse sample data." % doc["dataSource"])
        return doc, errors, warnings, facts
    errors += target_checks(doc)
    facts.append("Target: environment %r (%s), site %s." % (doc["environment"]["displayName"], doc["environment"]["url"], doc["sharePoint"]["siteUrl"]))
    for opt, v in (("--demo-user-email", o.demo_user), ("--demo-manager-email", o.demo_manager), ("--demo-director-email", o.demo_director)):
        if v is not None and not EMAIL_RE.match(v):
            errors.append("%s %r is not a lower-case email address (Import-SampleData.ps1 compares addresses in lower case)." % (opt, v))
        elif v is not None and v.split("@")[1] in ("example.com", "example.org", "example.net"):
            errors.append("%s %r uses a reserved example domain; leave the option out to keep the script default." % (opt, v))
    if not (o.demo_user and o.demo_manager and o.demo_director):
        warnings.append("demo accounts not all given: Import-SampleData.ps1 keeps example.com for the missing ones, so those sample records are not visible to a demo user and their approvals stop with a manager mismatch.")
    if not G.repo_location_ok(o.backup_dir, ("eelp-backup-",)):
        errors.append("--backup-dir %s is inside the repository; use a folder outside it (or one named eelp-backup-..., which git ignores)." % o.backup_dir)
    facts.append("Backup folder: %s." % o.backup_dir)
    if which("pwsh"):
        facts.append("Found pwsh (PowerShell 7 runs the reset, sample data and security scripts).")
    elif o.apply:
        errors.append("pwsh is not installed or not on PATH: PowerShell 7 runs scripts/%s, Import-SampleData.ps1 and Set-EELPSecurity.ps1." % RESET_SCRIPT)
    else:
        warnings.append("pwsh is not on PATH; required before --apply.")
    return doc, errors, warnings, facts


def _pwsh(script, doc, *extra):
    return ["pwsh", "-NoProfile", "-File", os.path.join(ROOT, "scripts", script), "-SiteUrl", doc["sharePoint"]["siteUrl"],
            "-ClientId", doc["sharePoint"]["pnpClientId"]] + list(extra)


def build_plan(o, doc):
    """Ordered reset steps. Pure function: nothing is executed here."""
    steps = []
    add = lambda *a, **k: steps.append(G.Step("DRS-%02d" % (len(steps) + 1), *a, **k))
    env = doc["environment"]
    add("local", "Create the backup folder for the CSV export and the reset summary", path=o.backup_dir)
    add("manual", "Confirm in the Power Platform admin center (Environments, column Type) that %r is a Sandbox, Developer or Trial environment, not Production, "
        "and that %s is the demo site agreed with the owner" % (env["displayName"], doc["sharePoint"]["siteUrl"]))
    add("manual", "Turn off every EELP flow in the demo environment (Power Automate, Solutions, EELPFlowsSharePoint): " + ", ".join(G.FLOW_ORDER),
        detail="With the flows off, deleting and re-creating items starts no approval, posting or maintenance run.")
    add("delete", "Back up every EELP list to CSV, then move all items of the %d lists and the files of %s to the recycle bin (folders, lists, columns and permissions stay)"
        % (len(RESET_LISTS), S.LIBRARY["title"]),
        _pwsh(RESET_SCRIPT, doc, "-BackupFolder", o.backup_dir, "-ConfirmSiteName", site_name(doc["sharePoint"]["siteUrl"]), "-Apply"))
    add("manual", "Check the backup folder: one CSV per list and reset-summary.json; the site recycle bin holds the removed items")
    seed = []
    for flag, v in (("-DemoUserEmail", o.demo_user), ("-DemoManagerEmail", o.demo_manager), ("-DemoDirectorEmail", o.demo_director)):
        if v:
            seed += [flag, v]
    add("change", "Reseed the synthetic sample data (24 rows in %d lists)" % SEED_LISTS, _pwsh("Import-SampleData.ps1", doc, *seed))
    add("change", "Re-apply and verify the EELP permissions and give each employee Read on own Leave Balances rows", _pwsh("Set-EELPSecurity.ps1", doc, "-GrantBalanceReaders"))
    add("manual", "Turn the flows on in this order: " + ", ".join(G.FLOW_ORDER))
    add("manual", "Demo check: SMOKE-01 and SMOKE-02 of docs/packaging-deployment-runbook.md section 8 pass, and Import-SampleData.ps1 printed Created for the 24 sample rows (docs/packaging-demo.md section 4)")
    return steps


def confirm_ok(typed, doc):
    return isinstance(typed, str) and typed.rstrip("\r\n") == CONFIRM_PREFIX + doc["environment"]["displayName"]


def execute(steps, executor, prompt, out):
    for s in steps:
        out("\n%s [%s] %s" % (s.id, G.KINDS[s.kind], s.title))
        try:
            if s.kind == "local":
                executor.mkdir(s.path)
                continue
            if s.kind == "manual":
                if s.detail:
                    out("    " + s.detail)
                answer = prompt("    Type done when this step is complete (anything else stops): ")
                if (answer or "").strip().lower() != "done":
                    out("STOPPED at %s by the operator. Later steps were not executed (docs/packaging-demo.md section 7)." % s.id)
                    return EXIT_STEP
                continue
            out("    $ " + shlex.join(s.argv))
            rc = executor.run(s.argv)
        except OSError as e:
            out("FAILED at %s: %s. Later steps were not executed (docs/packaging-demo.md section 7)." % (s.id, e))
            return EXIT_STEP
        if rc != 0:
            out("FAILED at %s (exit code %s). Later steps were not executed (docs/packaging-demo.md section 7)." % (s.id, rc))
            return EXIT_STEP
    out("\nCOMPLETED: the demo data was reset. Keep the backup folder until the next reset.")
    return EXIT_OK


def run(o, executor=None, prompt=input, which=shutil.which, out=print):
    try:
        doc, errors, warnings, facts = preflight(o, which=which)
    except G.Unreadable as e:
        out("ERROR %s" % e)
        return EXIT_UNREADABLE, []
    for f in facts:
        out("INFO " + f)
    for w in warnings:
        out("WARNING " + w)
    if errors:
        for e in errors:
            out("ERROR " + e)
        out("PREFLIGHT FAILED: %d error(s). Nothing was executed." % len(errors))
        return EXIT_PREFLIGHT, []
    steps = build_plan(o, doc)
    out("\nDemo reset plan: %d steps, %d tenant change step(s)%s" % (len(steps), len(G.mutating(steps)), " (DRY RUN)" if not o.apply else ""))
    out(G.render(steps))
    if not o.apply:
        out("\nDRY RUN: nothing was executed, no folder was created and no tenant was contacted. Review the plan, then run again with --apply.")
        return EXIT_OK, steps
    typed = o.confirm
    if typed is None:
        try:
            typed = prompt("\nType %s<environment display name> to reset the demo data of %s: " % (CONFIRM_PREFIX, doc["sharePoint"]["siteUrl"]))
        except EOFError:
            typed = None
    if not confirm_ok(typed, doc):
        out("ABORTED: the confirmation is not %s followed by the environment display name in the settings file. Nothing was executed." % CONFIRM_PREFIX.strip())
        return EXIT_CONFIRM, steps
    return execute(steps, executor or G.SubprocessExecutor(), prompt, out), steps


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["classify"]:
        for n in argv[1:]:
            print("%-11s %s" % (classify(n), n))
        return EXIT_OK if argv[1:] and all(classify(n) == "demo" for n in argv[1:]) else EXIT_PREFLIGHT
    ap = argparse.ArgumentParser(description="EELP demo data reset. Dry run by default; --apply executes after the typed confirmation RESET <environment display name>.")
    ap.add_argument("--settings", required=True, help="filled deployment settings file of the DEMO environment")
    ap.add_argument("--apply", action="store_true", help="execute the plan (default: dry run, nothing executed)")
    ap.add_argument("--confirm", help='"RESET <environment display name>", instead of typing it at the prompt')
    ap.add_argument("--backup-dir", help="folder for the CSV backup (default ./eelp-backup-demo-reset-<timestamp>)")
    ap.add_argument("--demo-user-email")
    ap.add_argument("--demo-manager-email")
    ap.add_argument("--demo-director-email")
    a = ap.parse_args(argv)
    o = Options(a.settings, apply=a.apply, confirm=a.confirm, backup_dir=a.backup_dir, demo_user=a.demo_user_email,
                demo_manager=a.demo_manager_email, demo_director=a.demo_director_email)
    code, _ = run(o)
    return code


if __name__ == "__main__":
    sys.exit(main())
