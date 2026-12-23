"""EELP deployment guard: preflight, plan and guarded execution of install, upgrade and rollback (standard library only).

Dry run is the default. Without --apply the guard reads the settings file and the packages, prints the plan and
executes nothing: no command runs, no file is written, no tenant is contacted. With --apply it executes the plan only
after the operator types the environment display name from the settings file exactly.

The guard refuses to plan when the deployment settings file fails tools/deployment_settings.py (unfilled {{...}}
values, reserved example domains, the repository's own reference tenant values, missing variables or connection
references), so a template or a half-filled file can never reach a tenant.

Usage (full reference: docs/packaging-deployment-runbook.md):
  python3 tools/deployment_guard.py install  --settings FILE [--package ZIP --checker-summary FILE] [--apply]
  python3 tools/deployment_guard.py upgrade  --settings FILE --installed-version V --installed-type managed|unmanaged
                                             [--previous-package ZIP] [--package ZIP --checker-summary FILE] [--apply]
  python3 tools/deployment_guard.py rollback --settings FILE --strategy S --rollback-to V --installed-type managed|unmanaged
                                             [--previous-package ZIP] [--pac-settings FILE] [--allow-solution-delete] [--apply]
  python3 tools/deployment_guard.py pac-settings --settings FILE --out FILE

Exit codes: 0 plan printed (dry run) or plan completed (--apply); 1 preflight failed, nothing executed;
2 a file cannot be read; 3 confirmation missing or wrong, nothing executed; 4 a step failed or the operator stopped,
later steps not executed (docs/packaging-deployment-runbook.md section 9)."""
import argparse, json, os, re, shlex, shutil, subprocess, sys, zipfile
import xml.etree.ElementTree as ET
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_package as P  # noqa: E402
import deployment_settings as D  # noqa: E402
import schema as S  # noqa: E402

EXIT_OK, EXIT_PREFLIGHT, EXIT_UNREADABLE, EXIT_CONFIRM, EXIT_STEP = 0, 1, 2, 3, 4
OPERATIONS = ("install", "upgrade", "rollback")
STRATEGIES = ("previous-definitions", "reimport-unmanaged", "delete-and-reimport-managed", "restore-environment-backup")
BASELINE_VERSION = "1.2.0.0"  # oldest release with an upgrade path; a release 1.0 site runs scripts/Update-EELPRelease.ps1 first
BASELINE_REF = "439f554"      # last release 1.2 commit on main (no git tags exist in the repository)
# Solution unique name per data source: the SharePoint flow solution generated into dist/ by tools/build_package.py, and the
# Dataverse solution source dataverse/solution/. An upgrade only replaces a solution with the same unique name and publisher.
SOLUTIONS = {"SharePoint": P.SOLUTION, "Dataverse": S.SOLUTION_UNIQUE_NAME}
DIST_PACKAGE = os.path.join("dist", P.ZIP_NAME)
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+\.\d+$")
GIT_REF_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._/-]{0,99}$")
MAX_SOLUTION_XML = 5 * 1024 * 1024
# Order in docs/flow-deployment-guide.md section 5, step 6
FLOW_ORDER = ["EELP Leave Balance Posting", "EELP Leave Balance Access", "EELP Asset Status Sync", "EELP Get User Context", "EELP Attach File",
              "EELP Request Action", "EELP Submit Document", "EELP Onboarding Approval", "EELP Leave Approval", "EELP Expense Approval",
              "EELP Document Approval", "EELP Visitor Host Approval", "EELP Operations Maintenance"]
# Flows whose definitions changed in release 1.3 (docs/flow-deployment-guide.md section 5, step 7)
CHANGED_IN_13 = ["EELP Onboarding Approval", "EELP Leave Approval", "EELP Expense Approval", "EELP Document Approval",
                 "EELP Visitor Host Approval", "EELP Operations Maintenance"]
KINDS = {"local": "local file, no tenant", "read": "tenant read", "backup": "tenant backup", "change": "TENANT CHANGE",
         "delete": "TENANT DELETE", "manual": "operator step"}
TENANT_KINDS = ("read", "backup", "change", "delete")

# Smoke checklist after install, upgrade and rollback: smoke items only, not feature tests (scenario IDs of flow/test-cases.json).
SMOKE = [
    ("SMOKE-01", "Every EELP flow is On and its connections show Connected (Power Automate, in the EELP solution)."),
    ("SMOKE-02", "Sign in as a member of EELP Administrators and open EELP: no 'EELP could not load your data' message; Administration shows the release and status Loaded."),
    ("SMOKE-03", "Leave approve path (LV-01): an employee with a Leave Balances row for the leave type and year submits one leave request, the manager approves it on Approvals; within about 15 minutes the request is Approved and one Deduction is Posted in Leave Balance Transactions."),
    ("SMOKE-04", "Expense approve path (EX-01): an employee submits one claim below the receipt threshold, the manager approves; the claim is Approved and the Finance mailbox receives the payment request."),
    ("SMOKE-05", "Document approve path (DA-01): a document is submitted to a department folder that has an active Approval Matrix rule, the approver approves; the request and the library file are Approved."),
    ("SMOKE-06", "No item has status Error and the EELP administrator mailbox received no failure notice during SMOKE-03 to SMOKE-05. Cancel or mark the smoke records as agreed with the client."),
]


class Unreadable(Exception):
    """A file named on the command line cannot be read (exit code 2)."""


def version_tuple(v):
    if not isinstance(v, str) or not VERSION_RE.match(v):
        raise ValueError("%r is not a solution version major.minor.patch.build" % (v,))
    return tuple(int(x) for x in v.split("."))


def release_of(v):
    return version_tuple(v)[:3]


def read_package(path):
    """Unique name, version and managed flag from solution.xml inside a solution zip. Nothing is extracted to disk."""
    try:
        zf = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise Unreadable("%s: not a readable solution zip (%s)." % (path, e))
    with zf:
        member = next((m for m in zf.infolist() if m.filename.lower() == "solution.xml"), None)
        if member is None:
            raise Unreadable("%s: no solution.xml at the root of the zip; this is not a solution export." % path)
        if member.file_size > MAX_SOLUTION_XML:
            raise Unreadable("%s: solution.xml is larger than %d bytes." % (path, MAX_SOLUTION_XML))
        data = zf.read(member)
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise Unreadable("%s: solution.xml contains a DOCTYPE or ENTITY declaration; refused." % path)
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise Unreadable("%s: solution.xml is not valid XML (%s)." % (path, e))
    man = root.find("SolutionManifest")
    if man is None:
        raise Unreadable("%s: solution.xml has no SolutionManifest." % path)
    get = lambda tag: (man.findtext(tag) or "").strip()
    return {"path": path, "uniqueName": get("UniqueName"), "version": get("Version"), "managed": get("Managed") == "1"}


def load_settings(path):
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        raise Unreadable("%s: cannot read the deployment settings file (%s)." % (path, e))
    report = D.check_text(text)
    try:
        doc = D.parse(text)
    except ValueError:
        doc = None  # reported by the checker as malformed JSON
    return doc, report


APP_URL_VAR = "eelp_ApplicationUrl"
APP_URL_UNFILLED = "$.EnvironmentVariables[%s].Value: unfilled value " % APP_URL_VAR


def pac_settings(doc, omit=()):
    """The part of an EELP settings file that `pac solution import --settings-file` reads. Variables in omit are left
    out, so the import keeps the default value of the solution instead of receiving an unfilled value."""
    return {"EnvironmentVariables": [dict(x) for x in doc["EnvironmentVariables"] if x["SchemaName"] not in omit],
            "ConnectionReferences": [dict(x) for x in doc["ConnectionReferences"]]}


def check_pac_settings(path):
    """Light check of an archived pac settings file of a previous release (rollback): structure, mapped connections,
    no unfilled value and nothing that looks like a secret. Returns a list of errors."""
    try:
        with open(path, encoding="utf-8") as fh:
            doc = D.parse(fh.read())
    except OSError as e:
        raise Unreadable("%s: cannot read the pac settings file (%s)." % (path, e))
    except ValueError as e:
        return ["%s: malformed JSON (%s)." % (path, e)]
    errs = []
    if not isinstance(doc, dict) or not isinstance(doc.get("EnvironmentVariables"), list) or not isinstance(doc.get("ConnectionReferences"), list):
        return ["%s: needs the lists EnvironmentVariables and ConnectionReferences." % path]
    for x in doc["ConnectionReferences"]:
        if not isinstance(x, dict) or not isinstance(x.get("ConnectionId"), str) or not x["ConnectionId"].strip():
            errs.append("%s: connection reference %s is not mapped (empty ConnectionId)." % (path, x.get("LogicalName") if isinstance(x, dict) else x))
    for x in doc["EnvironmentVariables"]:
        if not isinstance(x, dict) or not isinstance(x.get("SchemaName"), str) or not isinstance(x.get("Value"), str):
            errs.append("%s: every environment variable needs SchemaName and a string Value." % path)
    for where, v in D._walk_strings(doc, "$"):
        if D.TOKEN_RE.search(v.strip()):
            errs.append("%s: %s holds the unfilled value %r." % (path, where, v))
        if any(rx.search(v) for rx in D.SECRET_VALUE_RES):
            errs.append("%s: %s looks like a secret." % (path, where))
    return errs


def inside_repo(path):
    p = os.path.realpath(path)
    return p == ROOT or p.startswith(ROOT + os.sep)


def repo_location_ok(path, allowed_first):
    """Files the guard writes hold client values; inside the repository they must be in a git-ignored location."""
    if not inside_repo(path):
        return True
    rel = os.path.relpath(os.path.realpath(path), ROOT).split(os.sep)
    return any(rel[0].startswith(a) if a.endswith("-") else (rel[0] == a and len(rel) == 2 and rel[1].endswith(".local.json")) for a in allowed_first)


class Step:
    def __init__(self, sid, kind, title, argv=None, detail="", path=None, text=None, source=None):
        assert kind in KINDS, kind
        self.id, self.kind, self.title, self.argv, self.detail = sid, kind, title, argv, detail
        self.path, self.text, self.source = path, text, source  # local steps: file to write (text) or copy (source)

    def as_dict(self):
        d = {"id": self.id, "kind": self.kind, "title": self.title}
        if self.argv:
            d["command"] = self.argv
        if self.detail:
            d["detail"] = self.detail
        if self.path:
            d["path"] = self.path
        return d


class Options:
    """Command-line options of one run; tests build it directly."""

    def __init__(self, operation, settings_path, apply=False, confirm_environment=None, package=None, checker_summary=None, backup_dir=None,
                 installed_version=None, installed_type=None, previous_package=None, strategy=None, rollback_to=None, baseline_ref=None,
                 pac_settings_file=None, allow_major=False, allow_experimental_dataverse=False, allow_solution_delete=False, no_environment_backup=False,
                 application_url_after_publish=False):
        self.operation, self.settings_path, self.apply, self.confirm_environment = operation, settings_path, apply, confirm_environment
        self.package, self.checker_summary, self.installed_version, self.installed_type = package, checker_summary, installed_version, installed_type
        self.previous_package, self.strategy, self.rollback_to, self.baseline_ref = previous_package, strategy, rollback_to, baseline_ref
        self.pac_settings_file, self.allow_major, self.allow_experimental_dataverse = pac_settings_file, allow_major, allow_experimental_dataverse
        self.allow_solution_delete, self.no_environment_backup = allow_solution_delete, no_environment_backup
        self._package = None  # set by preflight from --package
        self._solution = None  # solution unique name of the data source, set by preflight
        self.application_url_after_publish = application_url_after_publish
        self.backup_dir = backup_dir or os.path.join(os.getcwd(), "eelp-backup-%s" % datetime.now().strftime("%Y%m%d-%H%M%S"))


class Preflight:
    def __init__(self):
        self.errors, self.warnings, self.facts = [], [], []


def tools_needed(o, ds):
    need = []
    if ds == "SharePoint" and o.operation in ("install", "upgrade"):
        need.append(("pwsh", "PowerShell 7 runs scripts/Deploy-EELP.ps1 and scripts/Set-EELPSecurity.ps1"))
    if not (o.operation == "rollback" and o.strategy == "restore-environment-backup"):
        need.append(("pac", "Power Platform CLI runs the solution list, export, backup and import steps"))
    return need


def preflight(o, doc, report, which=shutil.which):
    """Every check that can run offline. doc is None when the settings file is not valid JSON."""
    p = Preflight()
    errors = list(report.errors)
    if o.application_url_after_publish:
        if o.operation != "install":
            p.errors.append("--application-url-after-publish is for a first install only; an upgrade or rollback uses the published app link.")
        kept = [e for e in errors if e != APP_URL_UNFILLED + "'{{APPLICATION_URL}}'."]
        if len(kept) == len(errors):
            p.errors.append("--application-url-after-publish given, but %s does not hold the template value {{APPLICATION_URL}}; remove the option." % APP_URL_VAR)
        else:
            p.warnings.append("%s stays unfilled: the import keeps the solution default, and the plan sets the real link after the app is published." % APP_URL_VAR)
        errors = kept
    if errors:
        p.errors += ["settings: " + e for e in errors]
        p.errors.append("settings: the deployment settings file fails tools/deployment_settings.py; the guard refuses a file with unfilled, example or reference values.")
        return p
    if p.errors:
        return p
    p.warnings += ["settings: " + w for w in report.warnings]
    ds = doc["dataSource"]
    target = S.SOLUTION_VERSION
    SOLUTION = o._solution = SOLUTIONS[ds]
    p.facts.append("Environment %r (%s), data source %s, repository release %s." % (doc["environment"]["displayName"], doc["environment"]["url"], ds, target))
    if ds == "Dataverse" and not o.allow_experimental_dataverse:
        p.errors.append("data source Dataverse is experimental and excluded from release claims; the guard plans it only with --allow-experimental-dataverse, in a test environment.")
    if ds == "Dataverse" and o.operation == "install" and not o.package:
        p.errors.append("the Dataverse variant installs from a solution zip: pass --package (pac solution pack of dataverse/solution/).")

    # versions
    inst = None
    if o.installed_version not in (None, "", "none"):
        try:
            inst = version_tuple(o.installed_version)
        except ValueError as e:
            p.errors.append("--installed-version: %s." % e)
    if o.operation == "install":
        if inst is not None:
            p.errors.append("--installed-version %s given: %s is already installed, so this is an upgrade, not an install." % (o.installed_version, SOLUTION))
    else:
        if o.installed_type not in ("managed", "unmanaged"):
            p.errors.append("--installed-type managed or unmanaged is required for %s (pac solution list shows it)." % o.operation)
        if inst is None and o.installed_version in (None, "", "none"):
            p.errors.append("--installed-version is required for %s (read it with: pac solution list --environment %s)." % (o.operation, doc["environment"]["url"]))
    if o.operation == "upgrade" and inst is not None:
        if inst < version_tuple(BASELINE_VERSION):
            p.errors.append("installed %s is older than the release 1.2 baseline %s: run scripts/Update-EELPRelease.ps1 first (README.md, Deployment step 2)." % (o.installed_version, BASELINE_VERSION))
        elif inst >= version_tuple(target):
            p.errors.append("installed %s is not older than the repository release %s: nothing to upgrade (a lower target is a rollback)." % (o.installed_version, target))
        elif inst[0] != version_tuple(target)[0] and not o.allow_major:
            p.errors.append("upgrade %s to %s changes the major version: breaking change, read the release notes and pass --allow-major." % (o.installed_version, target))
        p.facts.append("Upgrade %s %s -> %s." % (SOLUTION, o.installed_version, target))
    if o.operation == "rollback":
        if inst is not None and o.installed_version != target:
            p.errors.append("rollback works from the release this repository describes: --installed-version must be %s (check out the matching release to roll back a different one)." % target)
        if o.strategy not in STRATEGIES:
            p.errors.append("--strategy is required: one of %s (runbook section 7)." % ", ".join(STRATEGIES))
        try:
            rb = version_tuple(o.rollback_to or "")
            if rb >= version_tuple(target):
                p.errors.append("--rollback-to %s is not older than the installed %s." % (o.rollback_to, target))
        except ValueError as e:
            p.errors.append("--rollback-to: %s." % e)
        if o.strategy == "delete-and-reimport-managed":
            if ds != "SharePoint":
                p.errors.append("delete-and-reimport-managed deletes the solution; on Dataverse that deletes the EELP tables and their data. Use restore-environment-backup.")
            if not o.allow_solution_delete:
                p.errors.append("delete-and-reimport-managed runs pac solution delete: pass --allow-solution-delete after the owner approved the rollback.")
            if o.installed_type != "managed":
                p.errors.append("delete-and-reimport-managed applies to a managed installation only.")
            if not o.pac_settings_file:
                p.errors.append("delete-and-reimport-managed needs --pac-settings: the pac settings file archived with the previous release (its variables and connection references).")
        if o.strategy == "previous-definitions":
            if ds != "SharePoint":
                p.errors.append("previous-definitions is the SharePoint path without a managed package; on Dataverse use restore-environment-backup.")
            ref = o.baseline_ref or (BASELINE_REF if o.rollback_to == BASELINE_VERSION else None)
            if not ref:
                p.errors.append("--baseline-ref is required: the git tag or commit of release %s." % o.rollback_to)
            elif not GIT_REF_RE.match(ref):
                p.errors.append("--baseline-ref %r is not a git tag or commit name." % ref)
            o.baseline_ref = ref
        if o.strategy in ("reimport-unmanaged", "delete-and-reimport-managed") and not o.previous_package:
            p.errors.append("--previous-package is required for %s: the solution zip of release %s." % (o.strategy, o.rollback_to))
        if o.strategy == "reimport-unmanaged" and o.installed_type == "managed":
            p.errors.append("reimport-unmanaged on a managed installation would add an unmanaged layer over it; use delete-and-reimport-managed or restore-environment-backup.")
    if o.operation == "upgrade" and o.installed_type == "managed" and not o.package:
        p.errors.append("upgrade of a managed installation needs --package (the managed zip of the new release); flows and the app are never edited by hand in a managed installation.")
    if o.no_environment_backup and ds != "SharePoint":
        p.errors.append("--no-environment-backup is refused for Dataverse: the environment backup is the only copy of the EELP tables.")

    # packages
    if o.package:
        if o.operation == "rollback":
            p.errors.append("--package is not used by rollback; pass the previous release as --previous-package.")
        else:
            pkg = read_package(o.package)
            if pkg["uniqueName"] != SOLUTION:
                p.errors.append("%s: solution %r, expected %s." % (o.package, pkg["uniqueName"], SOLUTION))
            try:
                if release_of(pkg["version"]) != release_of(target):
                    p.errors.append("%s: version %s does not belong to release %s (major.minor.patch must match tools/schema.py SOLUTION_VERSION)." % (o.package, pkg["version"], target))
            except ValueError as e:
                p.errors.append("%s: %s." % (o.package, e))
            if o.installed_type == "managed" and not pkg["managed"]:
                p.errors.append("%s is unmanaged but the installation is managed: an unmanaged import over a managed solution creates an unmanaged layer (runbook section 4)." % o.package)
            if not pkg["managed"]:
                p.warnings.append("%s is unmanaged: only for development or test environments; client environments get the managed export (docs/packaging-solution-strategy.md section 2)." % o.package)
            p.facts.append("Package %s: %s %s, %s." % (os.path.basename(o.package), pkg["uniqueName"], pkg["version"], "managed" if pkg["managed"] else "unmanaged"))
            if os.path.realpath(o.package) == os.path.realpath(os.path.join(ROOT, DIST_PACKAGE)):
                p.warnings.append("%s is generated by tools/build_package.py and has never been imported into a tenant: import it into a test environment first (dist/README.md)." % DIST_PACKAGE)
            o._package = pkg
            if o.checker_summary:
                try:
                    with open(o.checker_summary, encoding="utf-8") as fh:
                        cs = json.load(fh)
                except (OSError, ValueError) as e:
                    raise Unreadable("%s: cannot read the checker gate summary (%s)." % (o.checker_summary, e))
                if not isinstance(cs, dict) or cs.get("format") != "eelp-checker-gate/1":
                    p.errors.append("%s is not a summary written by tools/solution_checker_gate.py --summary-out." % o.checker_summary)
                elif cs.get("verdict") != "PASS":
                    p.errors.append("solution checker gate verdict is %s (%s): fix the findings and run the checker again." % (cs.get("verdict"), o.checker_summary))
                else:
                    p.facts.append("Solution checker gate: PASS (%s)." % os.path.basename(o.checker_summary))
            elif o.apply:
                p.errors.append("--checker-summary is required with --apply and --package: run the solution checker gate first (docs/packaging-solution-strategy.md section 5).")
            else:
                p.warnings.append("no --checker-summary: --apply will refuse the package until the solution checker gate has passed.")
    if o.previous_package:
        prev = read_package(o.previous_package)
        want = o.installed_version if o.operation == "upgrade" else o.rollback_to
        if prev["uniqueName"] != SOLUTION:
            p.errors.append("%s: solution %r, expected %s." % (o.previous_package, prev["uniqueName"], SOLUTION))
        if want and prev["version"] != want:
            p.errors.append("%s: version %s, expected %s." % (o.previous_package, prev["version"], want))
        if o.operation == "rollback" and o.strategy == "delete-and-reimport-managed" and not prev["managed"]:
            p.errors.append("%s is unmanaged; delete-and-reimport-managed needs the managed export of %s." % (o.previous_package, o.rollback_to))
        if o.operation == "rollback" and o.strategy == "reimport-unmanaged" and prev["managed"]:
            p.errors.append("%s is managed; reimport-unmanaged needs the unmanaged export." % o.previous_package)
        p.facts.append("Previous package %s: %s %s, %s." % (os.path.basename(o.previous_package), prev["uniqueName"], prev["version"], "managed" if prev["managed"] else "unmanaged"))
    elif o.operation == "upgrade" and o.installed_type == "managed":
        p.errors.append("--previous-package is required when the installation is managed: a managed solution cannot be exported, so the archived zip of %s is the solution backup." % (o.installed_version or "the installed release"))
    if o.pac_settings_file:
        p.errors += check_pac_settings(o.pac_settings_file)

    # local files the run writes
    if not repo_location_ok(o.backup_dir, ("eelp-backup-",)):
        p.errors.append("--backup-dir %s is inside the repository; use a folder outside it (or one named eelp-backup-..., which git ignores)." % o.backup_dir)
    p.facts.append("Backup folder: %s." % o.backup_dir)

    # prerequisites
    for tool, why in tools_needed(o, ds):
        if which(tool):
            p.facts.append("Found %s (%s)." % (tool, why))
        elif o.apply:
            p.errors.append("%s is not installed or not on PATH: %s." % (tool, why))
        else:
            p.warnings.append("%s is not on PATH (%s); required before --apply." % (tool, why))
    return p


def _pwsh(script, doc, *extra):
    return ["pwsh", "-NoProfile", "-File", os.path.join(ROOT, "scripts", script), "-SiteUrl", doc["sharePoint"]["siteUrl"], "-ClientId", doc["sharePoint"]["pnpClientId"]] + list(extra)


def _snapshot_detail(doc, o):
    return ("In PowerShell 7 with PnP.PowerShell: Connect-PnPOnline -Url '%s' -ClientId '%s' -Interactive; then "
            "Get-PnPSiteTemplate -Out '%s' -Handlers Fields,ContentTypes,Lists,SiteSecurity. Export each EELP list to Excel or CSV from the list "
            "command bar if the client wants an item copy; SharePoint also keeps version history and the 93 day recycle bin (MANUAL.md section 8.5)."
            % (doc["sharePoint"]["siteUrl"], doc["sharePoint"]["pnpClientId"], os.path.join(o.backup_dir, "eelp-site-before.pnp.xml")))


def build_plan(o, doc):
    """Ordered steps for one operation. Pure function of the options and the settings: nothing is executed here."""
    env_url, ds, target = doc["environment"]["url"], doc["dataSource"], S.SOLUTION_VERSION
    pkg, SOLUTION = o._package, SOLUTIONS[ds]
    steps = []
    add = lambda *a, **k: steps.append(Step("%s-%02d" % (o.operation.upper()[:3], len(steps) + 1), *a, **k))
    pac_file = os.path.join(o.backup_dir, "pac-settings.local.json")
    add("local", "Create the backup and record folder", path=o.backup_dir)
    if not (o.operation == "rollback" and o.strategy == "restore-environment-backup"):
        add("read", "List the solutions in the target environment", ["pac", "solution", "list", "--environment", env_url])
        add("manual", ("Confirm that %s is not listed (otherwise run upgrade)" % SOLUTION) if o.operation == "install" else
            "Confirm that the listed %s version is %s and its type is %s" % (SOLUTION, o.installed_version, o.installed_type))

    def backups():
        if o.installed_type == "unmanaged":
            add("read", "Export the installed unmanaged solution as the solution backup",
                ["pac", "solution", "export", "--environment", env_url, "--name", SOLUTION, "--path", os.path.join(o.backup_dir, "%s-%s-unmanaged-backup.zip" % (SOLUTION, o.installed_version))])
        elif o.previous_package:
            add("local", "Copy the archived managed package of the installed release into the backup folder",
                path=os.path.join(o.backup_dir, os.path.basename(o.previous_package)), source=o.previous_package)
        if not o.no_environment_backup:
            add("backup", "Create a manual environment backup (restore point for the Dataverse side: solutions, variables, connection references, tables)",
                ["pac", "admin", "backup", "--environment", env_url, "--label", "EELP before %s %s" % (o.operation, target if o.operation != "rollback" else o.rollback_to)],
                detail="Not every environment type allows a manual backup; if the command is refused, record the time of the latest system backup in the admin center instead.")
        if ds == "SharePoint":
            add("manual", "Snapshot the SharePoint site structure before the change", detail=_snapshot_detail(doc, o))

    if o.operation in ("install", "upgrade"):
        if o.operation == "upgrade":
            backups()
        if ds == "SharePoint":
            add("change", "Apply the provisioning template (lists, library, columns, views); the script runs the Read-PnPSiteTemplate gate first", _pwsh("Deploy-EELP.ps1", doc))
            add("change", "Apply and verify groups, permission levels, list and folder permissions", _pwsh("Set-EELPSecurity.ps1", doc))
            add("manual", "Confirm that Set-EELPSecurity.ps1 ended with a Verification section without differences, and add the members of the five EELP groups (docs/packaging-access-matrix.md section 3)")
        if pkg:
            add("local", "Write the pac settings file (environment variable values and connection references) from the deployment settings", path=pac_file,
                text=json.dumps(pac_settings(doc, (APP_URL_VAR,) if o.application_url_after_publish else ()), indent=2, ensure_ascii=False) + "\n")
            # No --activate-plugins: the flows are turned on by hand in the documented order (docs/flow-deployment-guide.md section 5)
            imp = ["pac", "solution", "import", "--environment", env_url, "--path", pkg["path"], "--settings-file", pac_file]
            if pkg["managed"] and o.operation == "upgrade":
                imp.append("--stage-and-upgrade")
            if not pkg["managed"]:
                imp.append("--publish-changes")
            add("change", "Import %s %s (%s)" % (SOLUTION, pkg["version"], "managed" if pkg["managed"] else "unmanaged"), imp)
            add("manual", "In the solution, open each connection reference and environment variable: every reference shows a connection, every value equals the settings file")
            if ds != "SharePoint":
                add("manual", "Assign the EELP security roles, each together with Basic User, to the people named by the client (docs/packaging-access-matrix.md section 4)")
        else:
            if o.operation == "install":
                add("manual", "No --package given: either stop and run the guard again with --package %s (generated flow solution, never imported; dist/README.md), "
                    "or create solution %s, its 26 environment variables (values from the settings file) and 3 connection references by hand and import the 13 flow definitions "
                    "from flow/ (docs/flow-deployment-guide.md sections 3 to 5)" % (DIST_PACKAGE, SOLUTION))
            else:
                changed = CHANGED_IN_13 if version_tuple(o.installed_version) < (1, 3, 0, 0) <= version_tuple(target) else []
                add("manual", "Turn off and re-import the flow definitions this release changed%s (docs/flow-deployment-guide.md section 5, step 7)" % (": " + ", ".join(changed) if changed else ""))
        if o.operation == "upgrade" and version_tuple(o.installed_version) < (1, 3, 0, 0) <= version_tuple(target):
            add("manual", "Release 1.3: let approval runs started under release 1.2 finish or cancel them, then remove the EELP Approvals connection reference")
        add("manual", "Turn the flows on in this order: " + ", ".join(FLOW_ORDER))
        if o.application_url_after_publish:
            add("manual", "Copy the link of the published app (Power Apps > EELP > Details > Web link) into %s in the settings file, run "
                "python3 tools/deployment_settings.py check on it, then set the same value as the current value of %s in the solution" % (APP_URL_VAR, APP_URL_VAR))
        if pkg:
            add("manual", "Share EELP with the EELP Employees security group as User (co-owner only for EELP Administrators) and confirm eelp_ApplicationUrl opens the app")
        else:
            add("manual", "Build or update EELP in Power Apps Studio (docs/studio-build-checklist.md), publish, share with the EELP Employees security group as User (co-owner only for EELP Administrators), and confirm eelp_ApplicationUrl opens the app")
    else:  # rollback
        if o.strategy == "restore-environment-backup":
            add("manual", "Turn off every EELP flow so no run writes while the environment is restored")
            add("manual", "Power Platform admin center > Environments > %s > Backups > Restore: pick the backup taken before the change. A restore overwrites the environment; everything after the backup time is lost. SharePoint lists are not part of it" % doc["environment"]["displayName"])
            add("manual", "After the restore: confirm the %s version is %s, the connections are Connected, then turn the flows on in the documented order" % (SOLUTION, o.rollback_to))
        elif o.strategy == "previous-definitions":
            backups()
            add("manual", "Turn off the flows of release %s" % target)
            add("manual", "Import the release %s flow definitions from git ref %s into %s (for example: git show %s:flow/leave-approval.json > leave-approval.json), keeping the same display names" % (o.rollback_to, o.baseline_ref, SOLUTION, o.baseline_ref))
            if version_tuple(o.rollback_to) < (1, 3, 0, 0):
                add("manual", "Release 1.2 flows wait on Microsoft Approvals: recreate the EELP Approvals connection reference with a connection of the service account")
            add("manual", "Restore the previous app version: Power Apps > EELP > Details > Versions > Restore, then publish")
            add("manual", "Keep the lists and columns release %s added (the previous release ignores them); reset items in Error as in docs/flow-deployment-guide.md section 9" % target)
            add("manual", "Turn the flows on in this order: " + ", ".join(FLOW_ORDER))
        else:
            backups()
            if o.strategy == "reimport-unmanaged":
                add("change", "Import the previous unmanaged solution %s" % os.path.basename(o.previous_package),
                    ["pac", "solution", "import", "--environment", env_url, "--path", o.previous_package, "--publish-changes"])
                add("manual", "An unmanaged import does not remove components the newer release added: remove them by hand from the solution as listed in the release notes")
            else:
                add("manual", "Turn off every EELP flow")
                add("delete", "Delete the managed solution %s (SharePoint data stays in the lists; the app, flows, variables and connection references are removed)" % SOLUTION,
                    ["pac", "solution", "delete", "--environment", env_url, "--solution-name", SOLUTION])
                add("change", "Import the previous managed solution %s" % os.path.basename(o.previous_package),
                    ["pac", "solution", "import", "--environment", env_url, "--path", o.previous_package, "--settings-file", o.pac_settings_file])
                add("manual", "Share EELP again with the EELP Employees security group and check that eelp_ApplicationUrl still opens the app")
            add("manual", "Turn the flows on in this order: " + ", ".join(FLOW_ORDER))
    for sid, text in SMOKE:
        add("manual", "%s %s" % (sid, text))
    return steps


def mutating(steps):
    return [s for s in steps if s.kind in ("backup", "change", "delete")]


def render(steps):
    out = []
    for s in steps:
        out.append("%s [%s] %s" % (s.id, KINDS[s.kind], s.title))
        if s.argv:
            out.append("    $ " + shlex.join(s.argv))
        if s.path and s.kind == "local":
            out.append("    -> " + s.path)
        if s.detail:
            out.append("    " + s.detail)
    return "\n".join(out)


class SubprocessExecutor:
    """Runs plan commands as argument lists (never through a shell) with the operator's terminal attached."""

    def run(self, argv):
        return subprocess.run(argv, check=False).returncode

    def mkdir(self, path):
        os.makedirs(path, exist_ok=True)

    def write(self, path, text):
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)

    def copy(self, source, path):
        shutil.copyfile(source, path)


def confirm_ok(typed, doc):
    """Typed confirmation: the environment display name from the settings file, exactly (case-sensitive)."""
    return isinstance(typed, str) and typed.rstrip("\r\n") == doc["environment"]["displayName"]


def execute(steps, executor, prompt, out=print):
    """Executes the plan in order. Manual steps continue only when the operator types done. Returns an exit code."""
    for s in steps:
        out("\n%s [%s] %s" % (s.id, KINDS[s.kind], s.title))
        try:
            if s.kind == "local":
                if s.text is not None:
                    executor.write(s.path, s.text)
                elif s.source is not None:
                    executor.copy(s.source, s.path)
                else:
                    executor.mkdir(s.path)
                continue
            if s.kind == "manual":
                if s.detail:
                    out("    " + s.detail)
                answer = prompt("    Type done when this step is complete (anything else stops): ")
                if (answer or "").strip().lower() != "done":
                    out("STOPPED at %s by the operator. Later steps were not executed. Runbook section 9 lists the recovery for each stage." % s.id)
                    return EXIT_STEP
                continue
            out("    $ " + shlex.join(s.argv))
            rc = executor.run(s.argv)
        except OSError as e:
            out("FAILED at %s: %s. Later steps were not executed. Runbook section 9." % (s.id, e))
            return EXIT_STEP
        if rc != 0:
            out("FAILED at %s (exit code %s). Later steps were not executed. Runbook section 9 lists the recovery for each stage." % (s.id, rc))
            return EXIT_STEP
    out("\nCOMPLETED: every step of the plan ran. Archive the backup folder and the console output with the release record.")
    return EXIT_OK


def run(o, executor=None, prompt=input, which=shutil.which, out=print):
    """One guarded run. The executor is used only after preflight passed, --apply is set and the confirmation matched."""
    try:
        doc, report = load_settings(o.settings_path)
        pf = preflight(o, doc, report, which=which)
    except Unreadable as e:
        out("ERROR %s" % e)
        return EXIT_UNREADABLE, []
    for f in pf.facts:
        out("INFO " + f)
    for w in pf.warnings:
        out("WARNING " + w)
    if pf.errors:
        for e in pf.errors:
            out("ERROR " + e)
        out("PREFLIGHT FAILED: %d error(s). Nothing was executed." % len(pf.errors))
        return EXIT_PREFLIGHT, []
    steps = build_plan(o, doc)
    out("\nPlan: %s, %d steps, %d tenant change step(s)%s" % (o.operation, len(steps), len(mutating(steps)), " (DRY RUN)" if not o.apply else ""))
    out(render(steps))
    if not o.apply:
        out("\nDRY RUN: nothing was executed, no file was written and no tenant was contacted. Review the plan, then run again with --apply.")
        return EXIT_OK, steps
    typed = o.confirm_environment
    if typed is None:
        try:
            typed = prompt("\nType the environment display name to execute this plan against %s: " % doc["environment"]["url"])
        except EOFError:
            typed = None
    if not confirm_ok(typed, doc):
        out("ABORTED: the confirmation does not match the environment display name in the settings file. Nothing was executed.")
        return EXIT_CONFIRM, steps
    return execute(steps, executor or SubprocessExecutor(), prompt, out), steps


def write_pac_settings(settings_path, out_path, out=print):
    doc, report = load_settings(settings_path)
    if report.errors:
        for e in report.errors:
            out("ERROR settings: " + e)
        out("FAILED: the settings file fails the checker; no pac settings file was written.")
        return EXIT_PREFLIGHT
    if not repo_location_ok(out_path, ("eelp-backup-", "packaging")):
        out("ERROR %s is inside the repository; write it outside, to packaging/<name>.local.json or into an eelp-backup-... folder (both ignored by git)." % out_path)
        return EXIT_PREFLIGHT
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(pac_settings(doc), fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    out("WROTE %s (%d environment variables, %d connection references)." % (out_path, len(doc["EnvironmentVariables"]), len(doc["ConnectionReferences"])))
    return EXIT_OK


def main(argv=None):
    ap = argparse.ArgumentParser(description="EELP deployment guard. Dry run by default; --apply executes after a typed confirmation.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for op in OPERATIONS:
        s = sub.add_parser(op)
        s.add_argument("--settings", required=True, help="filled deployment settings file (tools/deployment_settings.py contract)")
        s.add_argument("--apply", action="store_true", help="execute the plan (default: dry run, nothing executed)")
        s.add_argument("--confirm-environment", help="environment display name, instead of typing it at the prompt")
        s.add_argument("--backup-dir", help="folder for backups and the pac settings file (default ./eelp-backup-<timestamp>)")
        s.add_argument("--allow-experimental-dataverse", action="store_true")
        s.add_argument("--installed-type", choices=("managed", "unmanaged"))
        s.add_argument("--no-environment-backup", action="store_true", help="SharePoint only: skip pac admin backup")
        if op == "install":
            s.add_argument("--application-url-after-publish", action="store_true",
                           help="first install: eelp_ApplicationUrl may stay {{APPLICATION_URL}} until the app is published")
        if op != "rollback":
            s.add_argument("--package", help="solution zip to import (managed for client environments)")
            s.add_argument("--checker-summary", help="summary JSON from tools/solution_checker_gate.py --summary-out")
        if op != "install":
            s.add_argument("--installed-version", required=op == "upgrade", help="installed EELPCore version (pac solution list)")
            s.add_argument("--previous-package", help="solution zip of the installed (upgrade) or previous (rollback) release")
        if op == "upgrade":
            s.add_argument("--allow-major", action="store_true")
        if op == "rollback":
            s.add_argument("--strategy", required=True, choices=STRATEGIES)
            s.add_argument("--rollback-to", required=True, help="release version to return to, for example 1.2.0.0")
            s.add_argument("--baseline-ref", help="git tag or commit of the previous release (default for 1.2.0.0: %s)" % BASELINE_REF)
            s.add_argument("--pac-settings", dest="pac_settings_file", help="pac settings file archived with the previous release")
            s.add_argument("--allow-solution-delete", action="store_true")
    ps = sub.add_parser("pac-settings", help="write the pac settings file for pac solution import --settings-file")
    ps.add_argument("--settings", required=True)
    ps.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "pac-settings":
        try:
            return write_pac_settings(a.settings, a.out)
        except Unreadable as e:
            print("ERROR %s" % e)
            return EXIT_UNREADABLE
    o = Options(a.cmd, a.settings, apply=a.apply, confirm_environment=a.confirm_environment, backup_dir=a.backup_dir,
                package=getattr(a, "package", None), checker_summary=getattr(a, "checker_summary", None),
                installed_version=getattr(a, "installed_version", None) or (S.SOLUTION_VERSION if a.cmd == "rollback" else None),
                installed_type=a.installed_type, previous_package=getattr(a, "previous_package", None), strategy=getattr(a, "strategy", None),
                rollback_to=getattr(a, "rollback_to", None), baseline_ref=getattr(a, "baseline_ref", None), pac_settings_file=getattr(a, "pac_settings_file", None),
                allow_major=getattr(a, "allow_major", False), allow_experimental_dataverse=a.allow_experimental_dataverse,
                allow_solution_delete=getattr(a, "allow_solution_delete", False), no_environment_backup=a.no_environment_backup,
                application_url_after_publish=getattr(a, "application_url_after_publish", False))
    code, _ = run(o)
    return code


if __name__ == "__main__":
    sys.exit(main())
