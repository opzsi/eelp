#!/usr/bin/env python3
"""Tests for the demo data reset: tools/demo_reset.py and scripts/Reset-EELPDemoData.ps1.

Run: python3 tests/test_demo_reset.py        (or: python3 -m unittest discover -s tests -p "test_*.py")
Standard library only; no tenant access, no PowerShell. Tenant commands are never executed: apply-mode tests use a
recording executor, and dry-run and refusal tests assert that the executor, the prompt and the file system were not
touched. Every value is synthetic (contoso.com is a fictitious domain)."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_reset as R  # noqa: E402
import deployment_settings as D  # noqa: E402
import schema as S  # noqa: E402
from test_deployment_settings import filled  # noqa: E402
from test_packaging_guards import RecordingExecutor, Prompt, no_prompt  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "demo_reset.py")
PS = os.path.join(ROOT, "scripts", "Reset-EELPDemoData.ps1")
SEED = os.path.join(ROOT, "scripts", "Import-SampleData.ps1")
DOC = os.path.join(ROOT, "docs", "packaging-demo.md")
DEMO_ENV = "Contoso EELP Demo"
DEMO_SITE = "https://contoso.sharepoint.com/sites/EELP-Demo"
WHICH = lambda t: "/usr/bin/" + t  # noqa: E731


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def demo_doc(display=DEMO_ENV, site=DEMO_SITE, env_url="https://contoso-eelp-demo.crm5.dynamics.com/", env_id=None, ds="SharePoint"):
    d = filled(ds)
    d["environment"]["displayName"] = display
    d["environment"]["url"] = env_url
    if env_id:
        d["environment"]["id"] = env_id
    if ds == "SharePoint":
        d["sharePoint"]["siteUrl"] = site
        for x in d["EnvironmentVariables"]:
            if x["SchemaName"] == "eelp_SiteUrl":
                x["Value"] = site
    return d


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="eelp-demo-reset-test-")
        self.backup = os.path.join(self.tmp, "backup")
        self.out = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def settings(self, doc=None, text=None):
        path = os.path.join(self.tmp, "demo.local.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text if text is not None else json.dumps(doc if doc is not None else demo_doc()))
        return path

    def opts(self, settings=None, **kw):
        kw.setdefault("backup_dir", self.backup)
        kw.setdefault("demo_user", "employee.demo@contoso.com")
        kw.setdefault("demo_manager", "manager.demo@contoso.com")
        kw.setdefault("demo_director", "director.demo@contoso.com")
        return R.Options(settings or self.settings(), **kw)

    def run_reset(self, o, executor=None, prompt=no_prompt, which=WHICH):
        self.out = []
        return R.run(o, executor=executor, prompt=prompt, which=which, out=self.out.append)

    def text(self):
        return "\n".join(self.out)

    def assertNothingTouched(self, ex):
        self.assertEqual(ex.calls, [], "the executor was called: %r" % ex.calls)
        self.assertFalse(os.path.exists(self.backup), "the backup folder was created")

    def assertRefused(self, doc, needle, **kw):
        ex = RecordingExecutor()
        # --apply with the correct confirmation: the refusal must come from preflight, before any prompt
        o = self.opts(self.settings(doc), apply=True, confirm=R.CONFIRM_PREFIX + doc["environment"]["displayName"], **kw)
        code, steps = self.run_reset(o, executor=ex)
        self.assertEqual(code, R.EXIT_PREFLIGHT, self.text())
        self.assertIn(needle, self.text())
        self.assertIn("Nothing was executed", self.text())
        self.assertEqual(steps, [])
        self.assertNothingTouched(ex)


# ------------------------------------------------------------------ name rule
class ClassifyTests(unittest.TestCase):
    DEMO = ["EELP Demo", "EELP-Demo", "EELPDemo", "eelp_demo", "Contoso EELP Dev", "EELP Development", "EELP-Test", "EELP Testing",
            "EELP Sandbox", "demo", "Demo 2", "contoso-eelp-demo", "EELP DEMO"]
    PRODUCTION = ["EELP Production", "Production", "PROD", "eelp-prod", "EELPPROD", "eelpprod", "EELP Prd", "EELP Live", "Live",
                  "Go-Live Demo", "Demo Prod", "EELP Pre-Production Test", "preprod-test", "Contoso Live Sandbox", "EELP P-R-O-D"]
    AMBIGUOUS = ["Contoso EELP Pilot", "EELP", "", "   ", "UAT", "EELP Staging", "EELPDEMO", "devops", "contest", "demonstration",
                 "Contoso", "Default", "Testudo", None]

    def test_demo_names_are_accepted(self):
        for n in self.DEMO:
            with self.subTest(name=n):
                self.assertEqual(R.classify(n), "demo")

    def test_production_names_are_refused_even_with_a_demo_word(self):
        for n in self.PRODUCTION:
            with self.subTest(name=n):
                self.assertEqual(R.classify(n), "production")

    def test_names_without_a_demo_word_are_ambiguous(self):
        for n in self.AMBIGUOUS:
            with self.subTest(name=n):
                self.assertEqual(R.classify(n), "ambiguous")

    def test_production_fragment_matches_inside_words(self):
        # conservative on purpose: 'delivery' contains 'live', so 'Delivery Demo' is refused rather than risked
        self.assertEqual(R.classify("Delivery Demo"), "production")


# ------------------------------------------------------------------ refusals happen before anything runs
class RefusalTests(Base):
    def test_production_environment_name_is_refused(self):
        for name in ("EELP Production", "Contoso EELP Prod", "EELP Live", "Demo Prod"):
            with self.subTest(name=name):
                self.assertRefused(demo_doc(display=name), "contains a production word")

    def test_production_site_name_is_refused(self):
        for site in ("https://contoso.sharepoint.com/sites/EELP", "https://contoso.sharepoint.com/sites/EELP-Prod",
                     "https://contoso.sharepoint.com/teams/EELPLiveDemo"):
            with self.subTest(site=site):
                self.assertRefused(demo_doc(site=site), "site name of sharePoint.siteUrl")

    def test_ambiguous_environment_name_is_refused(self):
        self.assertRefused(demo_doc(display="Contoso EELP Pilot"), "is ambiguous")
        self.assertRefused(demo_doc(display="EELP UAT"), "is ambiguous")

    def test_production_word_in_environment_url_or_tenant_host_is_refused(self):
        self.assertRefused(demo_doc(env_url="https://contoso-prod.crm5.dynamics.com/"), "environment.url host")
        self.assertRefused(demo_doc(site="https://contosoprod.sharepoint.com/sites/EELP-Demo"), "SharePoint tenant host")

    def test_default_environment_is_refused(self):
        self.assertRefused(demo_doc(env_id="Default-1b2c3d4e-5f60-4718-8a9b-0c1d2e3f4a5b"), "default environment")

    def test_dataverse_is_refused(self):
        self.assertRefused(demo_doc(ds="Dataverse"), "SharePoint data source only")

    def test_template_and_unfilled_settings_are_refused(self):
        ex = RecordingExecutor()
        code, _ = self.run_reset(self.opts(self.settings(text=D.template_text("SharePoint")), apply=True, confirm="RESET x"), executor=ex)
        self.assertEqual(code, R.EXIT_PREFLIGHT, self.text())
        self.assertIn("unfilled value", self.text())
        self.assertNothingTouched(ex)

    def test_example_domain_settings_are_refused(self):
        doc = demo_doc()
        for x in doc["EnvironmentVariables"]:
            if x["SchemaName"] == "eelp_FinanceMailbox":
                x["Value"] = "finance@example.com"
        self.assertRefused(doc, "example")

    def test_reference_tenant_values_are_refused(self):
        ref = D.reference_values()
        host = next(v for v in ref if v.endswith(".sharepoint.com"))
        self.assertRefused(demo_doc(site="https://%s/sites/EELP-Demo" % host), "settings:")

    def test_example_or_upper_case_demo_accounts_are_refused(self):
        self.assertRefused(demo_doc(), "reserved example domain", demo_user="employee.demo@example.com")
        self.assertRefused(demo_doc(), "lower-case email", demo_manager="Manager.Demo@contoso.com")

    def test_backup_folder_inside_repository_is_refused(self):
        self.assertRefused(demo_doc(), "inside the repository", backup_dir=os.path.join(ROOT, "docs"))

    def test_missing_pwsh_is_refused_with_apply_only(self):
        ex = RecordingExecutor()
        code, _ = self.run_reset(self.opts(apply=True, confirm="RESET " + DEMO_ENV), executor=ex, which=lambda t: None)
        self.assertEqual(code, R.EXIT_PREFLIGHT)
        self.assertIn("pwsh is not installed", self.text())
        self.assertNothingTouched(ex)
        code, _ = self.run_reset(self.opts(), executor=ex, which=lambda t: None)
        self.assertEqual(code, R.EXIT_OK)
        self.assertIn("pwsh is not on PATH", self.text())

    def test_unreadable_settings_file(self):
        code, _ = self.run_reset(self.opts(os.path.join(self.tmp, "missing.json")))
        self.assertEqual(code, R.EXIT_UNREADABLE)


# ------------------------------------------------------------------ dry run performs no mutation
class DryRunTests(Base):
    def test_dry_run_executes_nothing(self):
        ex = RecordingExecutor()
        code, steps = self.run_reset(self.opts(), executor=ex)
        self.assertEqual(code, R.EXIT_OK, self.text())
        self.assertNothingTouched(ex)
        self.assertIn("(DRY RUN)", self.text())
        self.assertIn("DRY RUN: nothing was executed", self.text())
        kinds = [s.kind for s in steps]
        self.assertIn("delete", kinds)
        self.assertEqual(len([s for s in steps if s.kind in ("delete", "change", "backup")]), 3)

    def test_dry_run_is_the_default_on_the_command_line(self):
        r = subprocess.run([sys.executable, TOOL, "--settings", self.settings(), "--backup-dir", self.backup],
                           capture_output=True, text=True, timeout=60, cwd=self.tmp)
        self.assertEqual(r.returncode, R.EXIT_OK, r.stdout + r.stderr)
        self.assertIn("DRY RUN: nothing was executed", r.stdout)
        self.assertFalse(os.path.exists(self.backup))

    def test_plan_order_and_commands(self):
        _, steps = self.run_reset(self.opts())
        titles = [s.title for s in steps]
        delete = next(i for i, s in enumerate(steps) if s.kind == "delete")
        flows_off = next(i for i, t in enumerate(titles) if t.startswith("Turn off every EELP flow"))
        env_type = next(i for i, t in enumerate(titles) if "not Production" in t)
        seed = next(i for i, s in enumerate(steps) if s.argv and "Import-SampleData.ps1" in s.argv[3])
        security = next(i for i, s in enumerate(steps) if s.argv and "Set-EELPSecurity.ps1" in s.argv[3])
        flows_on = next(i for i, t in enumerate(titles) if t.startswith("Turn the flows on"))
        self.assertEqual(steps[0].kind, "local")
        self.assertLess(env_type, flows_off)
        self.assertLess(flows_off, delete)
        self.assertLess(delete, seed)
        self.assertLess(seed, security)
        self.assertLess(security, flows_on)
        argv = steps[delete].argv
        self.assertTrue(argv[3].endswith(os.path.join("scripts", "Reset-EELPDemoData.ps1")))
        self.assertEqual(argv[argv.index("-ConfirmSiteName") + 1], "EELP-Demo")
        self.assertEqual(argv[argv.index("-BackupFolder") + 1], self.backup)
        self.assertIn("-Apply", argv)
        self.assertIn("-GrantBalanceReaders", steps[security].argv)
        sargv = steps[seed].argv
        self.assertEqual(sargv[sargv.index("-DemoUserEmail") + 1], "employee.demo@contoso.com")
        self.assertEqual(sargv[sargv.index("-DemoDirectorEmail") + 1], "director.demo@contoso.com")
        for s in steps:
            if s.argv:
                self.assertEqual(s.argv[:3], ["pwsh", "-NoProfile", "-File"], "every command runs a repository script, never a shell string")

    def test_without_demo_accounts_the_seed_keeps_script_defaults(self):
        _, steps = self.run_reset(self.opts(demo_user=None, demo_manager=None, demo_director=None))
        seed = next(s for s in steps if s.argv and "Import-SampleData.ps1" in s.argv[3])
        self.assertNotIn("-DemoUserEmail", seed.argv)
        self.assertIn("demo accounts not all given", self.text())


# ------------------------------------------------------------------ typed confirmation
class ConfirmationTests(Base):
    def test_wrong_confirmation_aborts_before_any_step(self):
        for typed in ("", "yes", DEMO_ENV, "reset " + DEMO_ENV, "RESET " + DEMO_ENV.lower(), "RESET  " + DEMO_ENV, "RESET " + DEMO_ENV + " ",
                      "RESET Contoso EELP Pilot", "RESET"):
            with self.subTest(typed=typed):
                ex = RecordingExecutor()
                code, steps = self.run_reset(self.opts(apply=True, confirm=typed), executor=ex)
                self.assertEqual(code, R.EXIT_CONFIRM, self.text())
                self.assertIn("ABORTED", self.text())
                self.assertTrue(steps)
                self.assertNothingTouched(ex)

    def test_prompted_confirmation_and_end_of_input(self):
        ex = RecordingExecutor()
        p = Prompt("RESET wrong")
        code, _ = self.run_reset(self.opts(apply=True), executor=ex, prompt=p)
        self.assertEqual(code, R.EXIT_CONFIRM)
        self.assertIn("RESET <environment display name>", p.asked[0])
        self.assertNothingTouched(ex)

        def eof(q):
            raise EOFError
        code, _ = self.run_reset(self.opts(apply=True), executor=ex, prompt=eof)
        self.assertEqual(code, R.EXIT_CONFIRM)
        self.assertNothingTouched(ex)

    def test_correct_confirmation_runs_the_plan_in_order(self):
        ex = RecordingExecutor()
        p = Prompt()  # answers done to every operator step
        code, steps = self.run_reset(self.opts(apply=True, confirm="RESET " + DEMO_ENV), executor=ex, prompt=p)
        self.assertEqual(code, R.EXIT_OK, self.text())
        self.assertEqual(ex.calls[0], ("mkdir", self.backup))
        scripts = [os.path.basename(c[1][3]) for c in ex.calls if c[0] == "run"]
        self.assertEqual(scripts, ["Reset-EELPDemoData.ps1", "Import-SampleData.ps1", "Set-EELPSecurity.ps1"])
        self.assertEqual(len(p.asked), len([s for s in steps if s.kind == "manual"]))
        self.assertIn("COMPLETED", self.text())

    def test_operator_stop_before_delete_executes_no_tenant_command(self):
        ex = RecordingExecutor()
        code, _ = self.run_reset(self.opts(apply=True, confirm="RESET " + DEMO_ENV), executor=ex, prompt=Prompt("done", "stop"))
        self.assertEqual(code, R.EXIT_STEP)
        self.assertIn("STOPPED at DRS-03", self.text())
        self.assertEqual([c[0] for c in ex.calls], ["mkdir"])

    def test_failed_reset_script_stops_before_reseed(self):
        ex = RecordingExecutor(fail_on="Reset-EELPDemoData.ps1")
        code, _ = self.run_reset(self.opts(apply=True, confirm="RESET " + DEMO_ENV), executor=ex, prompt=Prompt())
        self.assertEqual(code, R.EXIT_STEP)
        self.assertIn("FAILED at DRS-04", self.text())
        self.assertFalse(any("Import-SampleData.ps1" in " ".join(c[1]) for c in ex.calls if c[0] == "run"))


# ------------------------------------------------------------------ PowerShell script keeps the same guards
def ps_array(text, var):
    m = re.search(r"\$%s\s*=\s*@\(([^)]*)\)" % var, text)
    return [x.strip().strip("'") for x in m.group(1).replace("\n", " ").split(",")] if m else None


class ScriptTests(unittest.TestCase):
    def setUp(self):
        self.ps = read(PS)

    def test_name_rule_lists_equal_the_python_tool(self):
        self.assertEqual(ps_array(self.ps, "DemoTokens"), list(R.DEMO_TOKENS))
        self.assertEqual(ps_array(self.ps, "ProductionFragments"), list(R.PRODUCTION_FRAGMENTS))

    def test_reset_scope_equals_the_schema(self):
        self.assertEqual(ps_array(self.ps, "ResetLists"), [l["title"] for l in S.LISTS])
        self.assertIn("$ResetLibrary = '%s'" % S.LIBRARY["title"], self.ps)

    def test_dry_run_default_and_no_connection_before_it(self):
        self.assertIn("[switch]$Apply", self.ps)
        self.assertNotIn("DryRun", self.ps.split("param(")[1].split(")\n")[0])
        code = self.ps.split("#>", 1)[1]  # code after the comment-based help
        before = code.split("if (-not $Apply)")[0]
        self.assertNotIn("Connect-PnPOnline", before)
        self.assertNotIn("Remove-PnPListItem", before)
        # the site name rule runs before the dry-run exit, the typed site name before the connection
        self.assertIn("throw \"Refused: site name", before)
        after = code.split("if (-not $Apply)")[1]
        self.assertLess(after.index("$ConfirmSiteName -cne $siteName"), after.index("Connect-PnPOnline"))

    def test_items_go_to_the_recycle_bin_after_the_backup_and_folders_stay(self):
        for line in self.ps.splitlines():
            if "Remove-PnPListItem" in line and not line.strip().startswith("#") and "Remove-PnPListItem -Recycle" not in line:
                self.assertIn("-Recycle", line, line)
        self.assertNotRegex(self.ps, r"Remove-PnP(List|Folder|Group|Field|Web|Site)\b")
        self.assertIn("FileSystemObjectType -eq 'File'", self.ps)
        self.assertLess(self.ps.index("Export-Csv"), self.ps.index("Remove-PnPListItem -List"))
        self.assertIn("function ConvertTo-EELPBackupRow", self.ps)
        self.assertNotRegex(self.ps, r"\[pscustomobject\]\s*\$[\w.]*FieldValues\b")

    def test_powershell_classifier_mirrors_python_on_the_test_names(self):
        # Static mirror of Get-EELPNameClass (PowerShell is not available here): same regular expressions, same order.
        for rx in (r"'([a-z0-9])([A-Z])', '$1 $2'", r"'([A-Z]+)([A-Z][a-z])', '$1 $2'", r"-replace '[^a-z0-9]', ''", r"-split '[^a-z0-9]+'"):
            self.assertIn(rx, self.ps)

    def test_powershell_syntax_when_the_grammar_is_available(self):
        ts = os.environ.get("EELP_TREE_SITTER_DIR", "/opt/kiro-agent/node_modules")
        if not (os.path.exists(os.path.join(ts, "web-tree-sitter", "web-tree-sitter.js")) and shutil.which("node")):
            self.skipTest("tree-sitter PowerShell grammar not available")
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "ps_syntax.mjs"), PS], capture_output=True, text=True, timeout=120)
        self.assertTrue(r.stdout.startswith("OK "), r.stdout + r.stderr)


# ------------------------------------------------------------------ documentation and data hygiene
def seed_counts():
    """Rows per list in the $data table of scripts/Import-SampleData.ps1."""
    counts, cur = {}, None
    for line in read(SEED).splitlines():
        m = re.match(r"\s*'([^']+)' = @\($", line)
        if m:
            cur = m.group(1)
            counts[cur] = 0
        elif cur and re.match(r"\s*@\{ Title = ", line):
            counts[cur] += 1
        elif line.strip() == "}" and cur:
            cur = None
    return counts


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.doc = read(DOC)

    def test_seed_inventory_equals_the_sample_data_script(self):
        counts = seed_counts()
        self.assertEqual(sum(counts.values()), 24)
        self.assertEqual(len(counts), R.SEED_LISTS)
        sec = self.doc[self.doc.index("## 4."):self.doc.index("## 5.")]
        for lst, n in counts.items():
            self.assertRegex(sec, r"\| %s \| %d \|" % (re.escape(lst), n), "docs/packaging-demo.md section 4 lacks %s with %d rows" % (lst, n))
        self.assertIn("| **Total** | **24** |", sec)

    def test_rule_lists_and_exit_codes_are_documented(self):
        for t in R.DEMO_TOKENS + R.PRODUCTION_FRAGMENTS:
            self.assertIn("`%s`" % t, self.doc)
        self.assertIn("RESET <environment display name>", self.doc)
        for code in ("0 plan printed", "1 preflight failed", "2 file unreadable", "3 confirmation missing or wrong", "4 step failed"):
            self.assertIn(code, self.doc)
        self.assertIn("never run against a tenant", self.doc)

    def test_new_files_hold_no_tenant_identifier(self):
        guid = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
        ref = [v for v in D.reference_values() if isinstance(v, str) and len(v) > 6]
        for path in (TOOL, PS, DOC):
            text = read(path)
            with self.subTest(path=os.path.relpath(path, ROOT)):
                self.assertEqual(guid.findall(text), [], "a GUID in a demo reset file")
                for v in ref:
                    self.assertNotIn(v.lower(), text.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
