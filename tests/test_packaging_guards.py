#!/usr/bin/env python3
"""Tests for the packaging guards: tools/deployment_guard.py (install, upgrade, rollback) and tools/solution_checker_gate.py.

Run: python3 tests/test_packaging_guards.py        (or: python3 -m unittest discover -s tests -p "test_*.py")
Standard library only; no tenant access, no pac, no PowerShell. Tenant commands are never executed: every apply-mode test
uses a recording executor, and dry-run tests assert that the executor, the prompt and the file system were not touched.
Every value is synthetic (contoso.com is a fictitious domain); solution zips are built in a temporary folder."""
import json, os, re, subprocess, sys, tempfile, unittest, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deployment_guard as G  # noqa: E402
import solution_checker_gate as C  # noqa: E402
import schema as S  # noqa: E402
from test_deployment_settings import filled  # noqa: E402

FIX = os.path.join(ROOT, "tests", "fixtures", "solution-checker")
GUARD = os.path.join(ROOT, "tools", "deployment_guard.py")
GATE = os.path.join(ROOT, "tools", "solution_checker_gate.py")
ENV_NAME = "Contoso EELP Pilot"  # environment.displayName in the filled test settings


class RecordingExecutor:
    """Stands in for SubprocessExecutor: records every call and runs nothing."""

    def __init__(self, fail_on=None, rc=1):
        self.calls, self.fail_on, self.rc = [], fail_on, rc

    def run(self, argv):
        self.calls.append(("run", list(argv)))
        return self.rc if self.fail_on and self.fail_on in " ".join(argv) else 0

    def mkdir(self, path):
        self.calls.append(("mkdir", path))

    def write(self, path, text):
        self.calls.append(("write", path, text))

    def copy(self, source, path):
        self.calls.append(("copy", source, path))


class Prompt:
    """Answers prompts from a list; records every question."""

    def __init__(self, *answers, default="done"):
        self.answers, self.default, self.asked = list(answers), default, []

    def __call__(self, question):
        self.asked.append(question)
        return self.answers.pop(0) if self.answers else self.default


def no_prompt(question):
    raise AssertionError("the guard prompted in a run that must not prompt: %r" % question)


def solution_zip(directory, name="pkg.zip", unique=G.SOLUTIONS["SharePoint"], version=S.SOLUTION_VERSION, managed=True, xml=None):
    path = os.path.join(directory, name)
    body = xml or ('<?xml version="1.0" encoding="utf-8"?><ImportExportXml version="9.2.0.0"><SolutionManifest><UniqueName>%s</UniqueName>'
                   '<Version>%s</Version><Managed>%d</Managed></SolutionManifest></ImportExportXml>' % (unique, version, 1 if managed else 0))
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("solution.xml", body)
        zf.writestr("customizations.xml", "<ImportExportXml />")
    return path


class GuardBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="eelp-guard-test-")
        self.backup = os.path.join(self.tmp, "backup")
        self.out = []

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def settings(self, doc=None, ds="SharePoint", text=None, name="client.local.json"):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text if text is not None else json.dumps(doc if doc is not None else filled(ds)))
        return path

    def checker_summary(self, verdict="PASS", fmt="eelp-checker-gate/1"):
        path = os.path.join(self.tmp, "checker-summary.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"format": fmt, "verdict": verdict}, fh)
        return path

    def opts(self, op="install", settings=None, **kw):
        kw.setdefault("backup_dir", self.backup)
        if op != "install":
            kw.setdefault("installed_type", "unmanaged")
            kw.setdefault("installed_version", "1.2.0.0" if op == "upgrade" else S.SOLUTION_VERSION)
        return G.Options(op, settings or self.settings(), **kw)

    def run_guard(self, o, executor=None, prompt=no_prompt, which=lambda t: "/usr/bin/" + t):
        code, steps = G.run(o, executor=executor, prompt=prompt, which=which, out=self.out.append)
        return code, steps

    def text(self):
        return "\n".join(self.out)

    def _pac_file(self):
        path = os.path.join(self.tmp, "pac-1.2.local.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"EnvironmentVariables": [{"SchemaName": "eelp_FinanceMailbox", "Value": "finance@contoso.com"}],
                       "ConnectionReferences": [{"LogicalName": "eelp_SharePointOnline", "ConnectionId": "shared-sp-1", "ConnectorId": "/providers/Microsoft.PowerApps/apis/shared_sharepointonline"}]}, fh)
        return path

    def assertPreflightError(self, o, needle, which=lambda t: "/usr/bin/" + t):
        self.out = []
        ex = RecordingExecutor()
        code, _ = self.run_guard(o, executor=ex, which=which)
        self.assertEqual(code, G.EXIT_PREFLIGHT, self.text())
        self.assertIn(needle, self.text())
        self.assertNothingTouched(ex)

    def assertNothingTouched(self, ex):
        self.assertEqual(ex.calls, [], "the executor was called: %r" % ex.calls)
        self.assertFalse(os.path.exists(self.backup), "the backup folder was created")


# ------------------------------------------------------------------ dry run performs no mutation
class DryRunTests(GuardBase):
    def test_install_dry_run_executes_nothing(self):
        ex = RecordingExecutor()
        code, steps = self.run_guard(self.opts("install"), executor=ex)
        self.assertEqual(code, G.EXIT_OK, self.text())
        self.assertNothingTouched(ex)
        self.assertTrue(G.mutating(steps), "the plan has tenant change steps, which the dry run must only print")
        self.assertIn("DRY RUN: nothing was executed", self.text())
        self.assertIn("scripts/Deploy-EELP.ps1", self.text())

    def test_every_operation_dry_run_executes_nothing(self):
        prev = solution_zip(self.tmp, "prev.zip", version="1.2.0.0", managed=True)
        pkg = solution_zip(self.tmp, "new.zip")
        summary = self.checker_summary()
        cases = [
            self.opts("install", package=pkg, checker_summary=summary),
            self.opts("upgrade"),
            self.opts("upgrade", installed_type="managed", previous_package=prev, package=pkg, checker_summary=summary),
            self.opts("rollback", strategy="previous-definitions", rollback_to="1.2.0.0"),
            self.opts("rollback", strategy="restore-environment-backup", rollback_to="1.2.0.0", installed_type="managed"),
            self.opts("rollback", strategy="reimport-unmanaged", rollback_to="1.2.0.0", previous_package=solution_zip(self.tmp, "prev-u.zip", version="1.2.0.0", managed=False)),
            self.opts("rollback", strategy="delete-and-reimport-managed", rollback_to="1.2.0.0", installed_type="managed", previous_package=prev,
                      pac_settings_file=self._pac_file(), allow_solution_delete=True),
        ]
        for o in cases:
            with self.subTest(op=o.operation, strategy=o.strategy):
                ex = RecordingExecutor()
                self.out = []
                code, steps = self.run_guard(o, executor=ex)
                self.assertEqual(code, G.EXIT_OK, self.text())
                self.assertNothingTouched(ex)
                self.assertTrue(steps)

    def test_dry_run_ignores_confirmation_and_never_prompts(self):
        ex = RecordingExecutor()
        code, _ = self.run_guard(self.opts("install", confirm_environment=ENV_NAME), executor=ex)
        self.assertEqual(code, G.EXIT_OK)
        self.assertNothingTouched(ex)

    def test_dry_run_with_missing_tools_warns_and_still_plans(self):
        ex = RecordingExecutor()
        code, _ = self.run_guard(self.opts("install"), executor=ex, which=lambda t: None)
        self.assertEqual(code, G.EXIT_OK)
        self.assertIn("WARNING pwsh is not on PATH", self.text())
        self.assertNothingTouched(ex)

    def test_default_options_are_dry_run(self):
        self.assertFalse(G.Options("install", "x.json").apply)


# ------------------------------------------------------------------ typed confirmation
class ConfirmationTests(GuardBase):
    def test_wrong_confirmation_aborts_before_any_step(self):
        for typed in ("Contoso EELP Pilot ", "contoso eelp pilot", "Contoso EELP", "", "https://contoso-eelp.crm5.dynamics.com/", "yes"):
            with self.subTest(typed=typed):
                ex = RecordingExecutor()
                self.out = []
                code, _ = self.run_guard(self.opts("install", apply=True, confirm_environment=typed), executor=ex)
                self.assertEqual(code, G.EXIT_CONFIRM, self.text())
                self.assertNothingTouched(ex)
                self.assertIn("ABORTED", self.text())

    def test_wrong_typed_answer_at_prompt_aborts(self):
        ex = RecordingExecutor()
        p = Prompt("Production")
        code, _ = self.run_guard(self.opts("install", apply=True), executor=ex, prompt=p)
        self.assertEqual(code, G.EXIT_CONFIRM)
        self.assertEqual(len(p.asked), 1)
        self.assertIn("Type the environment display name", p.asked[0])
        self.assertNothingTouched(ex)

    def test_end_of_input_at_prompt_aborts(self):
        def eof(_):
            raise EOFError
        ex = RecordingExecutor()
        code, _ = self.run_guard(self.opts("install", apply=True), executor=ex, prompt=eof)
        self.assertEqual(code, G.EXIT_CONFIRM)
        self.assertNothingTouched(ex)

    def test_correct_confirmation_executes_plan_in_order(self):
        ex = RecordingExecutor()
        code, steps = self.run_guard(self.opts("install", apply=True, confirm_environment=ENV_NAME), executor=ex, prompt=Prompt())
        self.assertEqual(code, G.EXIT_OK, self.text())
        runs = [c[1] for c in ex.calls if c[0] == "run"]
        self.assertEqual(ex.calls[0], ("mkdir", self.backup))
        self.assertEqual(runs[0][:3], ["pac", "solution", "list"])
        self.assertTrue(runs[1][3].endswith("Deploy-EELP.ps1"))
        self.assertTrue(runs[2][3].endswith("Set-EELPSecurity.ps1"))
        self.assertNotIn("-DryRun", runs[1])
        self.assertEqual(len(runs), len([s for s in steps if s.kind in G.TENANT_KINDS]))

    def test_confirmation_trailing_newline_from_terminal_is_accepted(self):
        self.assertTrue(G.confirm_ok(ENV_NAME + "\n", filled("SharePoint")))
        self.assertFalse(G.confirm_ok(None, filled("SharePoint")))


# ------------------------------------------------------------------ settings refused
class SettingsRefusalTests(GuardBase):
    def test_committed_templates_are_refused(self):
        for ds, name in (("SharePoint", "deployment-settings.template.json"), ("Dataverse", "deployment-settings.dataverse.template.json")):
            with self.subTest(ds=ds):
                ex = RecordingExecutor()
                self.out = []
                o = self.opts("install", settings=os.path.join(ROOT, "packaging", name), apply=True, confirm_environment=ENV_NAME, allow_experimental_dataverse=True)
                code, _ = self.run_guard(o, executor=ex)
                self.assertEqual(code, G.EXIT_PREFLIGHT)
                self.assertIn("unfilled value", self.text())
                self.assertIn("Nothing was executed", self.text())
                self.assertNothingTouched(ex)

    def test_one_unfilled_value_is_refused(self):
        d = filled("SharePoint")
        d["ConnectionReferences"][0]["ConnectionId"] = "{{CONNECTION_ID_SHAREPOINTONLINE}}"
        ex = RecordingExecutor()
        code, _ = self.run_guard(self.opts("install", settings=self.settings(d), apply=True, confirm_environment=ENV_NAME), executor=ex)
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.assertNothingTouched(ex)

    def test_example_domain_and_reference_tenant_are_refused(self):
        d = filled("SharePoint")
        d["EnvironmentVariables"][1]["Value"] = "admins@example.com"
        d2 = filled("SharePoint")
        d2["environment"]["id"] = S.LIVE_ENVIRONMENT_ID
        for doc, needle in ((d, "reserved example domain"), (d2, "reference environment ID")):
            with self.subTest(needle=needle):
                self.out = []
                code, _ = self.run_guard(self.opts("install", settings=self.settings(doc)))
                self.assertEqual(code, G.EXIT_PREFLIGHT)
                self.assertIn(needle, self.text())

    def test_missing_settings_file(self):
        code, _ = self.run_guard(self.opts("install", settings=os.path.join(self.tmp, "absent.json")))
        self.assertEqual(code, G.EXIT_UNREADABLE)

    def test_malformed_settings_file(self):
        code, _ = self.run_guard(self.opts("install", settings=self.settings(text='{"dataSource": ')))
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.assertIn("malformed JSON", self.text())

    def test_dataverse_needs_explicit_experimental_flag(self):
        code, _ = self.run_guard(self.opts("install", settings=self.settings(ds="Dataverse"), package=solution_zip(self.tmp)))
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.assertIn("allow-experimental-dataverse", self.text())

    def test_application_url_after_publish(self):
        d = filled("SharePoint")
        next(x for x in d["EnvironmentVariables"] if x["SchemaName"] == "eelp_ApplicationUrl")["Value"] = "{{APPLICATION_URL}}"
        path = self.settings(d)
        code, _ = self.run_guard(self.opts("install", settings=path))
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.out = []
        pkg = solution_zip(self.tmp)
        ex = RecordingExecutor()
        code, steps = self.run_guard(self.opts("install", settings=path, application_url_after_publish=True, package=pkg, checker_summary=self.checker_summary(),
                                               apply=True, confirm_environment=ENV_NAME), executor=ex, prompt=Prompt())
        self.assertEqual(code, G.EXIT_OK, self.text())
        written = json.loads(next(c[2] for c in ex.calls if c[0] == "write"))
        self.assertNotIn("eelp_ApplicationUrl", [x["SchemaName"] for x in written["EnvironmentVariables"]])
        self.assertNotIn("{{", json.dumps(written))
        self.assertTrue(any("Web link" in s.title for s in steps))

    def test_application_url_after_publish_is_narrow(self):
        d = filled("SharePoint")
        next(x for x in d["EnvironmentVariables"] if x["SchemaName"] == "eelp_ApplicationUrl")["Value"] = "{{APPLICATION_URL}}"
        d["EnvironmentVariables"][1]["Value"] = "{{ADMINISTRATOR_EMAIL}}"
        code, _ = self.run_guard(self.opts("install", settings=self.settings(d), application_url_after_publish=True))
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.assertIn("ADMINISTRATOR_EMAIL", self.text())
        self.out = []
        code, _ = self.run_guard(self.opts("install", application_url_after_publish=True))
        self.assertEqual(code, G.EXIT_PREFLIGHT)
        self.assertIn("remove the option", self.text())
        self.out = []
        code, _ = self.run_guard(self.opts("upgrade", application_url_after_publish=True))
        self.assertEqual(code, G.EXIT_PREFLIGHT)


# ------------------------------------------------------------------ prerequisites and versions
class PreflightTests(GuardBase):
    def test_missing_tools_fail_apply(self):
        self.assertPreflightError(self.opts("install", apply=True, confirm_environment=ENV_NAME), "pwsh is not installed", which=lambda t: None)
        self.assertPreflightError(self.opts("upgrade", apply=True, confirm_environment=ENV_NAME), "pac is not installed", which=lambda t: None if t == "pac" else "/x/" + t)

    def test_install_over_existing_installation(self):
        self.assertPreflightError(self.opts("install", installed_version="1.2.0.0"), "this is an upgrade")

    def test_upgrade_version_rules(self):
        self.assertPreflightError(self.opts("upgrade", installed_version="1.0.0.0"), "older than the release 1.2 baseline")
        self.assertPreflightError(self.opts("upgrade", installed_version=S.SOLUTION_VERSION), "nothing to upgrade")
        self.assertPreflightError(self.opts("upgrade", installed_version="2.0.0.0"), "nothing to upgrade")
        self.assertPreflightError(self.opts("upgrade", installed_version="1.2"), "not a solution version")
        self.assertPreflightError(self.opts("upgrade", installed_version=None), "--installed-version is required")
        self.assertPreflightError(self.opts("upgrade", installed_type=None), "--installed-type managed or unmanaged is required")

    def test_major_upgrade_needs_flag(self):
        self.assertPreflightError(self.opts("upgrade", installed_version="0.9.0.0"), "baseline")
        G_old, G.BASELINE_VERSION = G.BASELINE_VERSION, "0.1.0.0"
        try:
            self.assertPreflightError(self.opts("upgrade", installed_version="0.9.0.0"), "--allow-major")
            self.out = []
            code, _ = self.run_guard(self.opts("upgrade", installed_version="0.9.0.0", allow_major=True))
            self.assertEqual(code, G.EXIT_OK, self.text())
        finally:
            G.BASELINE_VERSION = G_old

    def test_managed_upgrade_needs_archived_previous_package(self):
        self.assertPreflightError(self.opts("upgrade", installed_type="managed"), "a managed solution cannot be exported")
        prev = solution_zip(self.tmp, "prev.zip", version="1.2.0.1")
        self.assertPreflightError(self.opts("upgrade", installed_type="managed", previous_package=prev), "version 1.2.0.1, expected 1.2.0.0")

    def test_managed_upgrade_needs_a_package(self):
        prev = solution_zip(self.tmp, "prev.zip", version="1.2.0.0")
        self.assertPreflightError(self.opts("upgrade", installed_type="managed", previous_package=prev), "needs --package")

    def test_package_checks(self):
        summary = self.checker_summary()
        self.assertPreflightError(self.opts("install", package=solution_zip(self.tmp, unique="OtherSolution"), checker_summary=summary), "expected EELPFlowsSharePoint")
        self.assertPreflightError(self.opts("install", package=solution_zip(self.tmp, version="1.4.0.0"), checker_summary=summary), "does not belong to release")
        self.assertPreflightError(self.opts("upgrade", installed_type="managed", previous_package=solution_zip(self.tmp, "p.zip", version="1.2.0.0"),
                                            package=solution_zip(self.tmp, managed=False), checker_summary=summary), "creates an unmanaged layer")

    def test_solution_name_follows_the_data_source(self):
        self.assertEqual(G.SOLUTIONS, {"SharePoint": "EELPFlowsSharePoint", "Dataverse": S.SOLUTION_UNIQUE_NAME})
        self.assertPreflightError(self.opts("install", package=solution_zip(self.tmp, unique=S.SOLUTION_UNIQUE_NAME), checker_summary=self.checker_summary()),
                                  "expected EELPFlowsSharePoint")

    def test_generated_dist_package_is_accepted_with_warnings(self):
        dist = os.path.join(ROOT, G.DIST_PACKAGE)
        self.assertTrue(os.path.exists(dist), dist)
        code, steps = self.run_guard(self.opts("install", package=dist, checker_summary=self.checker_summary()))
        self.assertEqual(code, G.EXIT_OK, self.text())
        self.assertIn("has never been imported into a tenant", self.text())
        self.assertIn("is unmanaged: only for development or test environments", self.text())
        imp = next(s for s in steps if s.argv and s.argv[:3] == ["pac", "solution", "import"])
        self.assertIn("--publish-changes", imp.argv)
        self.assertNotIn("--activate-plugins", imp.argv)  # flows are turned on by hand in the documented order

    def test_package_build_number_may_differ(self):
        code, _ = self.run_guard(self.opts("install", package=solution_zip(self.tmp, version="1.3.0.7"), checker_summary=self.checker_summary()))
        self.assertEqual(code, G.EXIT_OK, self.text())

    def test_checker_gate_is_required_for_apply(self):
        pkg = solution_zip(self.tmp)
        self.assertPreflightError(self.opts("install", package=pkg, apply=True, confirm_environment=ENV_NAME), "--checker-summary is required")
        self.assertPreflightError(self.opts("install", package=pkg, checker_summary=self.checker_summary("FAIL")), "gate verdict is FAIL")
        self.assertPreflightError(self.opts("install", package=pkg, checker_summary=self.checker_summary(fmt="other")), "not a summary written by")

    def test_unreadable_packages(self):
        bad = os.path.join(self.tmp, "bad.zip")
        with open(bad, "w") as fh:
            fh.write("not a zip")
        for path in (bad, solution_zip(self.tmp, "x.zip", xml='<?xml version="1.0"?><!DOCTYPE a [<!ENTITY e "x">]><ImportExportXml/>'),
                     solution_zip(self.tmp, "y.zip", xml="<ImportExportXml><Other/></ImportExportXml>"), solution_zip(self.tmp, "z.zip", xml="<ImportExportXml>")):
            with self.subTest(path=os.path.basename(path)):
                self.out = []
                code, _ = self.run_guard(self.opts("install", package=path))
                self.assertEqual(code, G.EXIT_UNREADABLE, self.text())

    def test_backup_folder_inside_repository(self):
        self.assertPreflightError(self.opts("install", backup_dir=os.path.join(ROOT, "docs", "backup")), "inside the repository")
        code, _ = self.run_guard(self.opts("install", backup_dir=os.path.join(ROOT, "eelp-backup-test")))
        self.assertEqual(code, G.EXIT_OK, self.text())

    def test_environment_backup_skip_refused_for_dataverse(self):
        o = self.opts("upgrade", settings=self.settings(ds="Dataverse"), allow_experimental_dataverse=True, no_environment_backup=True)
        self.assertPreflightError(o, "--no-environment-backup is refused for Dataverse")


# ------------------------------------------------------------------ upgrade and rollback plans
class PlanTests(GuardBase):
    def plan(self, o):
        self.out = []
        code, steps = self.run_guard(o)
        self.assertEqual(code, G.EXIT_OK, self.text())
        return steps

    def test_upgrade_backs_up_before_the_first_change(self):
        steps = self.plan(self.opts("upgrade"))
        kinds = [s.kind for s in steps]
        first_change = kinds.index("change")
        export = next(i for i, s in enumerate(steps) if s.argv and s.argv[:3] == ["pac", "solution", "export"])
        backup = kinds.index("backup")
        self.assertLess(export, first_change)
        self.assertLess(backup, first_change)
        self.assertIn("EELPFlowsSharePoint-1.2.0.0-unmanaged-backup.zip", " ".join(steps[export].argv))
        self.assertTrue(any("EELP Approvals connection reference" in s.title for s in steps))

    def test_managed_upgrade_uses_stage_and_upgrade(self):
        prev = solution_zip(self.tmp, "prev.zip", version="1.2.0.0")
        steps = self.plan(self.opts("upgrade", installed_type="managed", previous_package=prev, package=solution_zip(self.tmp), checker_summary=self.checker_summary()))
        imp = next(s for s in steps if s.argv and s.argv[:3] == ["pac", "solution", "import"])
        self.assertIn("--stage-and-upgrade", imp.argv)
        self.assertIn("--settings-file", imp.argv)
        self.assertTrue(any(s.kind == "local" and s.source == prev for s in steps))

    def test_rollback_delete_needs_flag_and_sharepoint(self):
        prev = solution_zip(self.tmp, "prev.zip", version="1.2.0.0")
        pac = self._pac_file()
        base = dict(strategy="delete-and-reimport-managed", rollback_to="1.2.0.0", installed_type="managed", previous_package=prev, pac_settings_file=pac)
        self.assertPreflightError(self.opts("rollback", **base), "--allow-solution-delete")
        self.assertPreflightError(self.opts("rollback", settings=self.settings(ds="Dataverse"), allow_experimental_dataverse=True, allow_solution_delete=True, **base),
                                            "deletes the EELP tables")
        steps = self.plan(self.opts("rollback", allow_solution_delete=True, **base))
        kinds = [s.kind for s in steps]
        self.assertLess(kinds.index("backup"), kinds.index("delete"))
        self.assertLess(kinds.index("delete"), kinds.index("change"))

    def test_rollback_version_rules(self):
        self.assertPreflightError(self.opts("rollback", strategy="previous-definitions", rollback_to=S.SOLUTION_VERSION), "is not older")
        self.assertPreflightError(self.opts("rollback", strategy="previous-definitions", rollback_to="1.2.0.0", installed_version="1.2.5.0"), "must be %s" % S.SOLUTION_VERSION)
        self.assertPreflightError(self.opts("rollback", strategy="previous-definitions", rollback_to="1.1.0.0"), "--baseline-ref is required")
        self.assertPreflightError(self.opts("rollback", strategy="reimport-unmanaged", rollback_to="1.2.0.0"), "--previous-package is required")
        self.assertPreflightError(self.opts("rollback", strategy="reimport-unmanaged", rollback_to="1.2.0.0", installed_type="managed",
                                                            previous_package=solution_zip(self.tmp, "u.zip", version="1.2.0.0", managed=False)), "unmanaged layer over it")

    def test_rollback_previous_definitions_uses_release_12_baseline(self):
        steps = self.plan(self.opts("rollback", strategy="previous-definitions", rollback_to="1.2.0.0"))
        self.assertTrue(any(G.BASELINE_REF in s.title for s in steps))
        self.assertFalse([s for s in steps if s.kind == "delete"])

    def test_rollback_pac_settings_must_be_filled(self):
        bad = os.path.join(self.tmp, "pac-bad.local.json")
        with open(bad, "w", encoding="utf-8") as fh:
            json.dump({"EnvironmentVariables": [{"SchemaName": "eelp_FinanceMailbox", "Value": "{{FINANCE_MAILBOX}}"}],
                       "ConnectionReferences": [{"LogicalName": "eelp_SharePointOnline", "ConnectionId": ""}]}, fh)
        o = self.opts("rollback", strategy="delete-and-reimport-managed", rollback_to="1.2.0.0", installed_type="managed", allow_solution_delete=True,
                      previous_package=solution_zip(self.tmp, "prev.zip", version="1.2.0.0"), pac_settings_file=bad)
        self.assertPreflightError(o, "unfilled value")
        self.assertIn("not mapped", self.text())

    def test_nested_json_in_pac_settings_is_not_mistaken_for_a_token(self):
        good = self._pac_file()
        self.assertEqual(G.check_pac_settings(good), [])

    def test_flow_order_names_every_flow_once(self):
        names = []
        for f in os.listdir(os.path.join(ROOT, "flow")):
            if f.endswith(".json") and f not in ("environment-variables.json", "test-cases.json"):
                with open(os.path.join(ROOT, "flow", f), encoding="utf-8") as fh:
                    names.append(json.load(fh)["properties"]["displayName"])
        self.assertEqual(sorted(G.FLOW_ORDER), sorted(names))
        with open(os.path.join(ROOT, "docs", "flow-deployment-guide.md"), encoding="utf-8") as fh:
            self.assertIn("Turn the flows on in this order: Leave Balance Posting, Leave Balance Access, Asset Status Sync, Get User Context, Attach File, Request Action, Submit Document, the five approval flows, Operations Maintenance", fh.read())


# ------------------------------------------------------------------ failures during apply
class ApplyFailureTests(GuardBase):
    def test_failed_step_stops_the_run(self):
        ex = RecordingExecutor(fail_on="Deploy-EELP.ps1")
        code, _ = self.run_guard(self.opts("install", apply=True, confirm_environment=ENV_NAME), executor=ex, prompt=Prompt())
        self.assertEqual(code, G.EXIT_STEP)
        runs = [c[1] for c in ex.calls if c[0] == "run"]
        self.assertTrue(runs[-1][3].endswith("Deploy-EELP.ps1"))
        self.assertFalse(any("Set-EELPSecurity.ps1" in " ".join(r) for r in runs))
        self.assertIn("FAILED at INS-", self.text())

    def test_operator_stop_at_manual_step(self):
        ex = RecordingExecutor()
        code, _ = self.run_guard(self.opts("install", apply=True, confirm_environment=ENV_NAME), executor=ex, prompt=Prompt("no"))
        self.assertEqual(code, G.EXIT_STEP)
        self.assertEqual([c[0] for c in ex.calls], ["mkdir", "run"])  # stopped at the confirmation after pac solution list
        self.assertIn("STOPPED", self.text())

    def test_missing_executable_is_a_step_failure(self):
        class Missing(RecordingExecutor):
            def run(self, argv):
                raise FileNotFoundError(argv[0])
        code, _ = self.run_guard(self.opts("install", apply=True, confirm_environment=ENV_NAME), executor=Missing(), prompt=Prompt())
        self.assertEqual(code, G.EXIT_STEP)


# ------------------------------------------------------------------ pac settings file
class PacSettingsTests(GuardBase):
    def test_writes_only_the_two_arrays(self):
        out = os.path.join(self.tmp, "pac.json")
        self.assertEqual(G.write_pac_settings(self.settings(), out, out=self.out.append), G.EXIT_OK)
        with open(out, encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(sorted(doc), ["ConnectionReferences", "EnvironmentVariables"])
        self.assertEqual(len(doc["EnvironmentVariables"]), 26)
        self.assertEqual(len(doc["ConnectionReferences"]), 3)

    def test_refuses_template_and_repository_paths(self):
        out = os.path.join(self.tmp, "pac.json")
        self.assertEqual(G.write_pac_settings(os.path.join(ROOT, "packaging", "deployment-settings.template.json"), out, out=self.out.append), G.EXIT_PREFLIGHT)
        self.assertFalse(os.path.exists(out))
        self.assertEqual(G.write_pac_settings(self.settings(), os.path.join(ROOT, "docs", "pac.json"), out=self.out.append), G.EXIT_PREFLIGHT)
        self.assertEqual(G.write_pac_settings(self.settings(), os.path.join(ROOT, "packaging", "pac.json"), out=self.out.append), G.EXIT_PREFLIGHT)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "docs", "pac.json")))


# ------------------------------------------------------------------ solution checker gate
class CheckerGateTests(unittest.TestCase):
    def load(self, name):
        return C.load(os.path.join(FIX, name))[0]

    def verdict(self, name, **kw):
        return C.evaluate(self.load(name), **kw)

    def test_pass_with_medium_and_strict(self):
        r = self.verdict("synthetic-pass.sarif")
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual((r["counts"]["Medium"], r["counts"]["Low"], r["counts"]["Informational"]), (1, 1, 1))
        self.assertEqual(self.verdict("synthetic-pass.sarif", strict=True)["verdict"], "FAIL")

    def test_empty_results_pass(self):
        self.assertEqual(self.verdict("synthetic-empty-results.sarif")["verdict"], "PASS")

    def test_critical_fails_and_cannot_be_accepted(self):
        r = self.verdict("synthetic-fail-critical.sarif", accepted={"synthetic-rule-critical-01": "owner said so"})
        self.assertEqual(r["verdict"], "FAIL")
        self.assertIn("do not apply to Critical", r["reasons"][0])

    def test_high_from_rule_metadata_fails_unless_accepted(self):
        f = self.load("synthetic-fail-high-rule-severity.sarif")
        self.assertEqual(f[0]["severity"], "High")
        self.assertEqual(f[0]["derivedFrom"], "rule.properties.severity")
        self.assertEqual(C.evaluate(f)["verdict"], "FAIL")
        r = C.evaluate(f, accepted={"synthetic-rule-high-01": "false positive confirmed by the owner, release record 1.3.0.0"})
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(len(r["accepted"]), 1)

    def test_unused_acceptance_is_reported(self):
        r = self.verdict("synthetic-pass.sarif", accepted={"synthetic-rule-absent": "x"})
        self.assertTrue(any("matches no finding" in n for n in r["notes"]))

    def test_sarif_level_mapping(self):
        f = self.load("synthetic-level-only.sarif")
        self.assertEqual([x["severity"] for x in f], ["Medium", "Low"])
        self.assertTrue(all(x["derivedFrom"].startswith("SARIF level") for x in f))

    def test_unknown_severity_fails_as_unclassified(self):
        r = self.verdict("synthetic-unknown-severity.sarif")
        self.assertEqual(r["verdict"], "FAIL")
        self.assertEqual(r["counts"]["Unclassified"], 1)

    def test_result_without_severity_or_level_is_unclassified(self):
        f = C.parse_sarif({"runs": [{"results": [{"ruleId": "synthetic-x"}]}]}, "inline")
        self.assertEqual(f[0]["severity"], "Unclassified")

    def test_malformed_and_incomplete_outputs(self):
        for name in ("synthetic-malformed.sarif", "synthetic-incomplete-run.sarif", "synthetic-no-runs.sarif", "synthetic-no-severity-column.csv"):
            with self.subTest(name=name):
                with self.assertRaises(C.Malformed):
                    self.load(name)
        for doc in ([], {"runs": [{}]}, {"runs": [{"results": {}}]}, {"runs": [{"results": ["x"]}]}, {"runs": ["x"]}):
            with self.subTest(doc=doc):
                with self.assertRaises(C.Malformed):
                    C.parse_sarif(doc, "inline")

    def test_csv_inputs(self):
        self.assertEqual([x["severity"] for x in self.load("synthetic-pass.csv")], ["Medium", "Informational"])
        f = self.load("synthetic-fail-high.csv")
        self.assertEqual(f[0]["severity"], "High")
        self.assertEqual(C.evaluate(f)["verdict"], "FAIL")
        with self.assertRaises(C.Malformed):
            C.parse_csv("Severity,Rule\nHigh\n", "inline")
        with self.assertRaises(C.Malformed):
            C.parse_csv("", "inline")

    def test_zip_of_sarif_as_written_by_pac(self):
        tmp = tempfile.mkdtemp()
        try:
            path = os.path.join(tmp, "checker-results.zip")
            with zipfile.ZipFile(path, "w") as zf:
                with open(os.path.join(FIX, "synthetic-fail-critical.sarif"), encoding="utf-8") as fh:
                    zf.writestr("results/synthetic.sarif", fh.read())
            f, digest = C.load(path)
            self.assertEqual(C.evaluate(f)["verdict"], "FAIL")
            self.assertEqual(len(digest), 64)
            empty = os.path.join(tmp, "empty.zip")
            with zipfile.ZipFile(empty, "w") as zf:
                zf.writestr("readme.txt", "no sarif")
            with self.assertRaises(C.Malformed):
                C.load(empty)
        finally:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)

    def test_unsupported_file_type(self):
        with self.assertRaises(C.Malformed):
            C.load(os.path.join(FIX, "README.md"))

    def test_accept_needs_a_reason(self):
        with self.assertRaises(ValueError):
            C.parse_accept(["synthetic-rule-high-01"])
        with self.assertRaises(ValueError):
            C.parse_accept(["synthetic-rule-high-01= "])
        self.assertEqual(C.parse_accept(["a=b c"]), {"a": "b c"})

    def test_severity_aliases(self):
        self.assertEqual(C.norm_severity(" high "), "High")
        self.assertEqual(C.norm_severity("Information"), "Informational")
        self.assertIsNone(C.norm_severity("Severe"))
        self.assertIsNone(C.norm_severity(3))

    def test_fixtures_are_labelled_synthetic(self):
        for name in os.listdir(FIX):
            if name.endswith(".sarif") and name != "synthetic-malformed.sarif":
                with open(os.path.join(FIX, name), encoding="utf-8") as fh:
                    self.assertIn("SYNTHETIC FIXTURE", json.load(fh)["properties"]["eelpFixture"])
            self.assertTrue(name.startswith("synthetic-") or name == "README.md", name)


# ------------------------------------------------------------------ packaging documents follow the repository
PACKAGING_DOCS = ["docs/packaging-deployment-runbook.md", "docs/packaging-solution-strategy.md", "docs/packaging-access-matrix.md",
                  "docs/packaging-troubleshooting.md", "docs/PACKAGING-MANUAL-ID.md", "docs/packaging-inventory.md"]


def read_doc(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


class DocumentTests(unittest.TestCase):
    def test_access_matrix_equals_schema(self):
        doc = read_doc("docs/packaging-access-matrix.md")
        sec = doc[doc.index("### 3.2"):doc.index("### 3.3")]
        groups = [g for g, _ in S.GROUPS]
        header = [c.strip() for c in sec.split("\n| List or library |")[1].split("\n")[0].strip("|").split("|")]
        self.assertEqual(header, groups)
        rows = {}
        for line in sec.splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if line.startswith("| ") and len(cells) == len(groups) + 1 and cells[0] not in ("List or library",) and not cells[0].startswith("---"):
                rows[cells[0]] = cells[1:]
        want = {l["title"]: [l["security"].get(g, "No access") for g in groups] for l in S.LISTS + [S.LIBRARY]}
        self.assertEqual(rows, want)

    def test_access_matrix_names_groups_roles_levels_and_site_roles(self):
        doc = read_doc("docs/packaging-access-matrix.md")
        for g, site in S.SITE_ROLES.items():
            self.assertRegex(doc, r"\| %s \| %s \|" % (re_escape(g), re_escape(site)))
        for name in list(S.DV_ROLE_NAMES) + list(S.PERMISSION_LEVELS):
            self.assertIn(name, doc)

    def test_smoke_ids_and_strategies_are_documented(self):
        run = read_doc("docs/packaging-deployment-runbook.md")
        man = read_doc("docs/PACKAGING-MANUAL-ID.md")
        for sid, _ in G.SMOKE:
            self.assertIn("| %s |" % sid, run)
            self.assertIn("| %s |" % sid, man)
        for st in G.STRATEGIES:
            self.assertIn("`%s`" % st, run)
            self.assertIn("`%s`" % st, man)
        for code in ("0 plan printed", "1 preflight failed", "2 file unreadable", "3 confirmation missing or wrong", "4 step failed"):
            self.assertIn(code, run)

    def test_strategy_names_baseline_and_gate_criteria(self):
        doc = read_doc("docs/packaging-solution-strategy.md")
        self.assertIn(G.BASELINE_REF, doc)
        self.assertIn(G.BASELINE_VERSION, doc)
        self.assertIn("Solution checker was not run", doc)
        for sev in C.SEVERITIES:
            self.assertIn(sev, doc)
        sha = subprocess.run(["git", "rev-parse", "--verify", "--quiet", G.BASELINE_REF + "^{commit}"], cwd=ROOT, capture_output=True, text=True)
        if sha.returncode == 0:  # shallow clones may lack the commit; CI checks out the full history
            show = subprocess.run(["git", "show", G.BASELINE_REF + ":tools/schema.py"], cwd=ROOT, capture_output=True, text=True).stdout
            self.assertIn('SOLUTION_VERSION = "%s"' % G.BASELINE_VERSION, show)

    def test_referenced_repository_paths_exist(self):
        rx = re.compile(r"`((?:docs|tools|tests|scripts|flow|template|packaging|dataverse|app)/[A-Za-z0-9_./-]+)`")
        for rel in PACKAGING_DOCS:
            for path in set(rx.findall(read_doc(rel))):
                if path.endswith("/"):
                    path = path[:-1]
                with self.subTest(doc=rel, path=path):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, path)), "%s names %s, which does not exist" % (rel, path))

    def test_documents_state_what_was_not_done(self):
        for rel, needle in (("docs/packaging-deployment-runbook.md", "Nothing in this runbook was executed against a tenant"),
                            ("docs/packaging-solution-strategy.md", "No managed solution was exported"),
                            ("docs/PACKAGING-MANUAL-ID.md", "Solution checker belum pernah dijalankan"),
                            ("docs/packaging-troubleshooting.md", "example wording")):
            self.assertIn(needle, read_doc(rel))


def re_escape(s):
    return re.escape(s)


# ------------------------------------------------------------------ command lines
class CommandLineTests(GuardBase):
    def cli(self, script, *args):
        return subprocess.run([sys.executable, script] + list(args), capture_output=True, text=True, timeout=60, cwd=self.tmp)

    def test_guard_cli_dry_run_and_refusal(self):
        r = self.cli(GUARD, "install", "--settings", self.settings(), "--backup-dir", self.backup)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DRY RUN: nothing was executed", r.stdout)
        self.assertFalse(os.path.exists(self.backup))
        r = self.cli(GUARD, "install", "--settings", os.path.join(ROOT, "packaging", "deployment-settings.template.json"), "--apply", "--confirm-environment", ENV_NAME)
        self.assertEqual(r.returncode, 1)
        self.assertIn("PREFLIGHT FAILED", r.stdout)
        r = self.cli(GUARD, "upgrade", "--settings", self.settings(), "--installed-version", "1.2.0.0", "--installed-type", "unmanaged",
                     "--apply", "--confirm-environment", "wrong name", "--backup-dir", self.backup)
        # pac and pwsh are absent on the test machine: preflight fails (1) before the confirmation is read; where they exist the wrong name gives 3
        self.assertIn(r.returncode, (1, 3), r.stdout)
        self.assertFalse(os.path.exists(self.backup))

    def test_gate_cli_exit_codes_and_summary(self):
        summary = os.path.join(self.tmp, "gate.json")
        r = self.cli(GATE, os.path.join(FIX, "synthetic-pass.sarif"), "--summary-out", summary)
        self.assertEqual(r.returncode, 0, r.stdout)
        with open(summary, encoding="utf-8") as fh:
            s = json.load(fh)
        self.assertEqual((s["format"], s["verdict"]), ("eelp-checker-gate/1", "PASS"))
        self.assertEqual(len(s["inputs"][0]["sha256"]), 64)
        self.assertEqual(self.cli(GATE, os.path.join(FIX, "synthetic-pass.sarif"), "--strict").returncode, 1)
        self.assertEqual(self.cli(GATE, os.path.join(FIX, "synthetic-fail-critical.sarif")).returncode, 1)
        self.assertEqual(self.cli(GATE, os.path.join(FIX, "synthetic-malformed.sarif")).returncode, 2)
        self.assertEqual(self.cli(GATE, os.path.join(FIX, "absent.sarif")).returncode, 2)
        self.assertEqual(self.cli(GATE, os.path.join(FIX, "synthetic-fail-high-rule-severity.sarif"), "--accept", "synthetic-rule-high-01").returncode, 2)
        ok = self.cli(GATE, os.path.join(FIX, "synthetic-fail-high-rule-severity.sarif"), "--accept", "synthetic-rule-high-01=accepted by the owner for the pilot")
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("ACCEPTED synthetic-rule-high-01", ok.stdout)

    def test_gate_summary_feeds_the_guard(self):
        summary = os.path.join(self.tmp, "gate.json")
        self.cli(GATE, os.path.join(FIX, "synthetic-pass.sarif"), "--summary-out", summary)
        code, _ = self.run_guard(self.opts("install", package=solution_zip(self.tmp), checker_summary=summary))
        self.assertEqual(code, G.EXIT_OK, self.text())
        self.cli(GATE, os.path.join(FIX, "synthetic-fail-critical.sarif"), "--summary-out", summary)
        self.out = []
        code, _ = self.run_guard(self.opts("install", package=solution_zip(self.tmp), checker_summary=summary))
        self.assertEqual(code, G.EXIT_PREFLIGHT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
