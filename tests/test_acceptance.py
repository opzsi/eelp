#!/usr/bin/env python3
"""Tests for the pilot acceptance pack: packaging/acceptance-checklist.json (derived from the existing documents,
no new feature), the generated results form and document tables, and the offline checker tools/acceptance_check.py
(verdicts PASSED, FAILED, INCOMPLETE, MALFORMED with exit codes 0, 1, 2, 3).

Run: python3 tests/test_acceptance.py        (standard library only; no tenant access; every filled form is synthetic)"""
import copy, json, os, re, subprocess, sys, tempfile, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import acceptance_check as A  # noqa: E402
import deployment_settings as D  # noqa: E402
import schema as S  # noqa: E402

TOOL = os.path.join(ROOT, "tools", "acceptance_check.py")
CHECKLIST = os.path.join(ROOT, "packaging", "acceptance-checklist.json")
TEMPLATE = os.path.join(ROOT, "packaging", "acceptance-results.template.json")
DOC = os.path.join(ROOT, "docs", "packaging-acceptance.md")
SCOPE = os.path.join(ROOT, "docs", "packaging-pilot-scope.md")
FIX = os.path.join(ROOT, "tests", "fixtures", "acceptance")
PASS_FIXTURE = os.path.join(FIX, "synthetic-filled-pass.json")
MIXED_FIXTURE = os.path.join(FIX, "synthetic-filled-mixed.json")
PATH_RX = re.compile(r"^((?:docs|tools|tests|scripts|flow|template|packaging|dataverse|app|dist)/[A-Za-z0-9_./-]+|MANUAL\.md|README\.md)")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def load(path):
    return json.loads(read(path))


CL = A.load_checklist()
ITEMS = {it["id"]: it for it in CL["items"]}


def check(doc):
    return A.evaluate(doc, CL)


def result(doc, rid):
    return next(r for r in doc["results"] if r["id"] == rid)


def headings(path):
    return re.findall(r"^#{2,3} (\d+(?:\.\d+)*)\.? ", read(os.path.join(ROOT, path)), re.M)


class ChecklistTests(unittest.TestCase):
    def test_groups_and_ids(self):
        self.assertEqual([g["id"] for g in CL["groups"]], ["install", "configuration", "access", "smoke-paths", "demo-data", "handover"])
        for g in CL["groups"]:
            ids = [it["id"] for it in CL["items"] if it["group"] == g["id"]]
            self.assertTrue(ids, "group %s has no item" % g["id"])
            self.assertEqual(ids, ["%s-%02d" % (g["prefix"], i) for i in range(1, len(ids) + 1)], "IDs of %s are not consecutive" % g["id"])
        self.assertEqual(CL["release"], S.SOLUTION_VERSION)
        self.assertEqual(CL["states"], list(A.STATES))
        self.assertEqual(sorted(CL["responsibilities"]), sorted(A.RESPONSIBLE))

    def test_every_source_exists_with_its_section(self):
        for it in CL["items"]:
            for src in it["sources"]:
                with self.subTest(item=it["id"], source=src):
                    m = PATH_RX.match(src)
                    self.assertIsNotNone(m, "source does not start with a repository path")
                    path = m.group(1)
                    self.assertTrue(os.path.exists(os.path.join(ROOT, path)), "%s does not exist" % path)
                    sec = re.search(r"sections? (\d+(?:\.\d+)*)", src)
                    if sec and path.endswith(".md"):
                        self.assertIn(sec.group(1), headings(path), "%s has no section %s" % (path, sec.group(1)))
                    for step in re.findall(r"\bO-\d\d\b", src):
                        self.assertIn("## %s OWNER:" % step, read(os.path.join(ROOT, "docs", "packaging-owner-checklist.md")))

    def test_scenarios_exist_and_live_closing_test_is_covered_once(self):
        cases = load(os.path.join(ROOT, "flow", "test-cases.json"))
        cases = cases if isinstance(cases, list) else cases.get("cases") or cases.get("scenarios")
        known = {c["id"] for c in cases}
        used = [s for it in CL["items"] for s in it.get("scenarios", [])]
        for s in used:
            self.assertIn(s, known)
        guide = read(os.path.join(ROOT, "docs", "flow-deployment-guide.md"))
        live = re.search(r"Live closing test:[^\n]*", guide).group(0)
        for s in re.findall(r"\b[A-Z]{2}-\d\d\b", live):
            self.assertEqual(used.count(s), 1, "live closing scenario %s is not covered exactly once" % s)

    def test_every_smoke_item_is_covered_once(self):
        runbook = read(os.path.join(ROOT, "docs", "packaging-deployment-runbook.md"))
        smoke = re.findall(r"^\| (SMOKE-\d\d) \|", runbook, re.M)
        self.assertEqual(smoke, ["SMOKE-%02d" % i for i in range(1, 7)])
        used = [it["smoke"] for it in CL["items"] if "smoke" in it]
        self.assertEqual(sorted(used), smoke)

    def test_counts_in_criteria_follow_schema_and_specification(self):
        sp = D.contract("SharePoint")
        text = " ".join(it["criterion"] for it in CL["items"])
        flows = [f for f in os.listdir(os.path.join(ROOT, "flow")) if f.endswith(".json") and f not in ("environment-variables.json", "test-cases.json")]
        self.assertIn("%d flows" % len(flows), text)
        self.assertIn("All %d EELP flows" % len(flows), text)
        self.assertIn("%d environment variables" % len(sp["env"]), text)
        self.assertIn("%d connection references" % len(sp["conns"]), text)
        self.assertIn("%d lists and 1 library" % len(S.LISTS), text)
        spec = read(os.path.join(ROOT, "app", "app-spec-sharepoint.md"))
        sec = spec[spec.index("## 10. Acceptance tests"):spec.index("## 11.")]
        n = len(re.findall(r"^\| \d+ \|", sec, re.M))
        self.assertIn("The %d app acceptance tests" % n, text)
        self.assertIn("tests 1 to %d" % n, ITEMS["ACC-PTH-11"]["verify"])

    def test_group_names_follow_schema(self):
        text = " ".join(it["criterion"] for it in CL["items"] if it["group"] == "access")
        for g, _ in S.GROUPS:
            self.assertIn(g, text)

    def test_optional_items_say_when_they_apply(self):
        for it in CL["items"]:
            if not it["required"]:
                self.assertTrue(it["criterion"].startswith("When "), "%s is optional but does not say when it applies" % it["id"])

    def test_no_fill_in_value_left_in_definitions_except_commands(self):
        for it in CL["items"]:
            for k in ("criterion", "evidence"):
                self.assertFalse(D.unfilled(it[k]), "%s.%s holds a fill-in value" % (it["id"], k))


class GeneratedFilesTests(unittest.TestCase):
    def test_committed_form_equals_generated(self):
        self.assertEqual(read(TEMPLATE), A.form_text(CL), "run: python3 tools/acceptance_check.py form --out packaging/acceptance-results.template.json")

    def test_document_tables_equal_generated(self):
        d = read(DOC)
        s, e = "<!-- acceptance-items:start -->\n", "<!-- acceptance-items:end -->"
        self.assertEqual(d[d.index(s) + len(s):d.index(e)], A.markdown(CL), "docs/packaging-acceptance.md section 2 is stale")
        for rid in ITEMS:
            self.assertEqual(len(re.findall(r"^\| %s \|" % rid, d, re.M)), 1)

    def test_document_exit_code_table_matches_tool(self):
        d = read(DOC)
        for verdict, code in A.EXIT.items():
            self.assertRegex(d, r"\| %d \| `%s` \|" % (code, verdict))

    def test_blank_form_is_incomplete(self):
        r = check(load(TEMPLATE))
        self.assertEqual(r["verdict"], "INCOMPLETE")
        self.assertEqual(r["counts"]["blank"], len(CL["items"]))
        self.assertEqual(r["missing"], [])

    def test_fixtures_are_labelled_synthetic_and_criteria_current(self):
        for p in (PASS_FIXTURE, MIXED_FIXTURE):
            doc = load(p)
            self.assertTrue(doc["$comment"].startswith("SYNTHETIC EXAMPLE, not a real acceptance run"))
            for r in doc["results"]:
                self.assertEqual(r["criterion"], ITEMS[r["id"]]["criterion"], "%s: copy the current criterion into the fixture" % r["id"])
        self.assertIn("SYNTHETIC EXAMPLES", read(os.path.join(FIX, "README.md")))

    def test_new_files_hold_no_reference_tenant_value_or_price(self):
        for p in (CHECKLIST, TEMPLATE, DOC, SCOPE, PASS_FIXTURE, MIXED_FIXTURE, os.path.join(FIX, "README.md")):
            low = read(p).lower()
            for v in D.reference_values():
                self.assertNotIn(v, low, "%s holds the reference tenant value %s" % (p, v))
        scope = read(SCOPE)
        self.assertNotRegex(scope, r"(?i)(IDR|USD|EUR|SGD|Rp|\$|€)\s?[0-9]", "the scope template must not state a price")
        self.assertIn("`<price set by the owner>`", scope)
        for need in ("Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.", "No managed solution exists yet",
                     "not an offer", "### 1.8 Change requests", "### 1.10 Acceptance and sign-off", "## 3. Handover note template"):
            self.assertIn(need, scope)


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self.ok = load(PASS_FIXTURE)

    def test_pass_fixture(self):
        r = check(self.ok)
        self.assertEqual(r["verdict"], "PASSED", r["errors"])
        self.assertEqual(r["counts"]["pass"], sum(1 for it in CL["items"] if it["required"]))
        self.assertEqual(r["omittedOptional"], [it["id"] for it in CL["items"] if not it["required"]])

    def test_mixed_fixture_lists_fail_blocked_and_blank(self):
        r = check(load(MIXED_FIXTURE))
        self.assertEqual(r["verdict"], "FAILED")
        self.assertEqual([f["id"] for f in r["failed"]], ["ACC-PTH-08"])
        self.assertEqual([b["id"] for b in r["blocked"]], ["ACC-PTH-06"])
        self.assertEqual(r["blank"], ["ACC-HND-07"])
        self.assertEqual(r["errors"], [])
        c = r["counts"]
        self.assertEqual((c["fail"], c["blocked"], c["blank"], c["pass"]), (1, 1, 1, c["inFile"] - 3))

    def test_blocked_with_note_is_incomplete(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-PTH-06").update(result="blocked", note="Seven-day escalation still running; client tester closes it.")
        r = check(d)
        self.assertEqual(r["verdict"], "INCOMPLETE")
        self.assertEqual(r["errors"], [])

    def test_blocked_without_note(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-PTH-06").update(result="blocked", note="  ")
        r = check(d)
        self.assertEqual(r["verdict"], "INCOMPLETE")
        self.assertTrue(any("ACC-PTH-06: result blocked needs a note" in e for e in r["errors"]))

    def test_fail_without_note_still_fails(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-ACS-04").update(result="fail", note="")
        r = check(d)
        self.assertEqual(r["verdict"], "FAILED")
        self.assertTrue(any("ACC-ACS-04: result fail needs a note" in e for e in r["errors"]))

    def test_fail_wins_over_blank_missing_and_errors(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-ACS-04").update(result="fail", note="HR test account opened Expense Claims.")
        result(d, "ACC-CFG-01").update(result="")
        result(d, "ACC-CFG-02").update(verifiedBy="")
        d["results"] = [x for x in d["results"] if x["id"] != "ACC-HND-01"]
        r = check(d)
        self.assertEqual(r["verdict"], "FAILED")
        self.assertEqual(r["blank"], ["ACC-CFG-01"])
        self.assertEqual(r["missing"], ["ACC-HND-01"])
        self.assertEqual(len(r["errors"]), 1)

    def test_blank_result_is_incomplete(self):
        for blank in ("", "   "):
            d = copy.deepcopy(self.ok)
            result(d, "ACC-INS-02")["result"] = blank
            r = check(d)
            self.assertEqual((r["verdict"], r["blank"]), ("INCOMPLETE", ["ACC-INS-02"]))
        d = copy.deepcopy(self.ok)
        del result(d, "ACC-INS-02")["result"]
        self.assertEqual(check(d)["blank"], ["ACC-INS-02"])

    def test_missing_required_item(self):
        d = copy.deepcopy(self.ok)
        d["results"] = [x for x in d["results"] if x["id"] != "ACC-PTH-03"]
        r = check(d)
        self.assertEqual((r["verdict"], r["missing"]), ("INCOMPLETE", ["ACC-PTH-03"]))
        self.assertIn("MISSING ACC-PTH-03: required item is not in the file.", r["lines"])

    def test_optional_item_present_must_be_filled(self):
        d = copy.deepcopy(self.ok)
        d["results"].append({"id": "ACC-DEM-03", "criterion": ITEMS["ACC-DEM-03"]["criterion"], "result": "", "evidence": [], "note": "", "verifiedBy": "", "verifiedOn": ""})
        self.assertEqual(check(d)["verdict"], "INCOMPLETE")
        result(d, "ACC-DEM-03").update(result="pass", evidence=["08-demo/classify.txt"], verifiedBy="Owner (synthetic)", verifiedOn="2030-03-05")
        self.assertEqual(check(d)["verdict"], "PASSED")

    def test_pass_and_fail_need_evidence_verifier_and_date(self):
        for state in ("pass", "fail"):
            for field, value, needle in (("evidence", [], "needs evidence"), ("evidence", [" "], "blank entry"), ("verifiedBy", "", "needs verifiedBy"),
                                         ("verifiedOn", "", "needs verifiedOn"), ("verifiedOn", "06/03/2030", "needs verifiedOn"),
                                         ("verifiedOn", "2030-02-30", "needs verifiedOn"), ("verifiedOn", "2030-04-01", "outside the test window"),
                                         ("evidence", "06-smoke/x.png", "must be a list")):
                with self.subTest(state=state, field=field, value=value):
                    d = copy.deepcopy(self.ok)
                    result(d, "ACC-PTH-07").update({"result": state, "note": "finding", field: value})
                    r = check(d)
                    self.assertTrue(any(needle in e for e in r["errors"]), r["errors"])
                    self.assertEqual(r["verdict"], "FAILED" if state == "fail" else "INCOMPLETE")

    def test_invalid_states(self):
        for bad, hint in (("PASS", "write 'pass'"), ("Passed", None), ("n/a", None), ("skipped", None)):
            d = copy.deepcopy(self.ok)
            result(d, "ACC-INS-01")["result"] = bad
            r = check(d)
            self.assertEqual(r["verdict"], "INCOMPLETE")
            self.assertTrue(any("is not one of pass, fail, blocked" in e for e in r["errors"]))
            if hint:
                self.assertTrue(any(hint in e for e in r["errors"]))

    def test_non_string_fields(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-INS-01")["result"] = True
        result(d, "ACC-INS-04")["note"] = 3
        r = check(d)
        self.assertTrue(any("ACC-INS-01: result must be a string" in e for e in r["errors"]))
        self.assertTrue(any("ACC-INS-04: note must be a string" in e for e in r["errors"]))
        self.assertEqual(r["verdict"], "INCOMPLETE")

    def test_unfilled_values_refused(self):
        for field, value in (("note", "<who unblocks>"), ("verifiedBy", "{{TESTER}}"), ("evidence", ["06-smoke/<file>.png"])):
            d = copy.deepcopy(self.ok)
            result(d, "ACC-CFG-03")[field] = value
            r = check(d)
            self.assertTrue(any("ACC-CFG-03: %s holds the unfilled value" % field in e for e in r["errors"]), r["errors"])
        d = copy.deepcopy(self.ok)
        d["pilot"]["client"] = "<client>"
        self.assertTrue(any("pilot.client: unfilled value" in e for e in check(d)["errors"]))

    def test_pilot_header(self):
        for change, needle in (({"client": ""}, "pilot.client: blank"), ({"testedFrom": "2030-3-4"}, "not a date"),
                               ({"testedFrom": "2030-03-20"}, "is after testedTo"), ({"room": "4"}, "pilot.room: unknown key")):
            d = copy.deepcopy(self.ok)
            d["pilot"].update(change)
            r = check(d)
            self.assertTrue(any(needle in e for e in r["errors"]), (needle, r["errors"]))
            self.assertEqual(r["verdict"], "INCOMPLETE")
        d = copy.deepcopy(self.ok)
        del d["pilot"]
        self.assertTrue(any("header is missing" in e for e in check(d)["errors"]))

    def test_edited_criterion_and_unknown_key(self):
        d = copy.deepcopy(self.ok)
        result(d, "ACC-ACS-03")["criterion"] = "Employees can use the app."
        result(d, "ACC-ACS-05")["comment"] = "x"
        r = check(d)
        self.assertTrue(any("ACC-ACS-03: the criterion text differs" in e for e in r["errors"]))
        self.assertTrue(any("ACC-ACS-05: unknown key 'comment'" in e for e in r["errors"]))
        d = copy.deepcopy(self.ok)
        del result(d, "ACC-ACS-03")["criterion"]  # the copy is informational; leaving it out is allowed
        self.assertEqual(check(d)["verdict"], "PASSED")


class MalformedTests(unittest.TestCase):
    def setUp(self):
        self.ok = load(PASS_FIXTURE)

    def assertMalformed(self, doc, needle):
        with self.assertRaises(A.Malformed) as cm:
            check(doc)
        self.assertIn(needle, str(cm.exception))

    def test_structure(self):
        self.assertMalformed([self.ok], "must be a JSON object")
        for key, value, needle in (("resultsFormat", "eelp-acceptance-results/2", "resultsFormat"), ("checklist", "other", "checklist"),
                                   ("release", "1.2.0.0", "does not match the checklist release"), ("results", {}, "results must be a list"),
                                   ("extra", 1, "unknown top-level key")):
            d = copy.deepcopy(self.ok)
            d[key] = value
            self.assertMalformed(d, needle)
        d = copy.deepcopy(self.ok)
        del d["results"]
        self.assertMalformed(d, "results must be a list")

    def test_entries(self):
        for mutate, needle in ((lambda d: d["results"].append("ACC-INS-01"), "is not an object"),
                               (lambda d: d["results"].append({"result": "pass"}), "has no id"),
                               (lambda d: d["results"].append({"id": "ACC-INS-99", "result": "pass"}), "is not an item"),
                               (lambda d: d["results"].append(copy.deepcopy(d["results"][0])), "is listed twice"),
                               (lambda d: d["results"][0].__setitem__("id", "acc-ins-01"), "is not an item")):
            d = copy.deepcopy(self.ok)
            mutate(d)
            self.assertMalformed(d, needle)

    def test_broken_checklists(self):
        good = load(CHECKLIST)
        cases = ((lambda c: c.__setitem__("checklistFormat", "x"), "is not eelp-acceptance-checklist/1"),
                 (lambda c: c["items"].append(copy.deepcopy(c["items"][0])), "listed twice"),
                 (lambda c: c["items"][0].__setitem__("id", "ACC-CFG-77"), "group prefix"),
                 (lambda c: c["items"][0].__setitem__("responsible", "vendor"), "responsible must be one of"),
                 (lambda c: c["items"][0].__setitem__("required", "yes"), "required must be true or false"),
                 (lambda c: c["items"][0].__setitem__("verify", " "), "verify must be a non-empty string"),
                 (lambda c: c["items"][0].__setitem__("sources", []), "needs at least one source"),
                 (lambda c: c["items"][0].__setitem__("group", "billing"), "unknown group"),
                 (lambda c: c["items"][0].__setitem__("owner", "x"), "unknown key"),
                 (lambda c: c.__setitem__("items", []), "non-empty items list"))
        for mutate, needle in cases:
            c = copy.deepcopy(good)
            mutate(c)
            with tempfile.TemporaryDirectory() as t:
                p = os.path.join(t, "c.json")
                with open(p, "w", encoding="utf-8") as fh:
                    json.dump(c, fh)
                with self.assertRaises(A.Malformed) as cm:
                    A.load_checklist(p)
                self.assertIn(needle, str(cm.exception))


class CommandLineTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, TOOL] + list(args), capture_output=True, text=True, timeout=60)

    def write(self, content, mode="w"):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
            fh.write(content if isinstance(content, (str, bytes)) else json.dumps(content))
        self.addCleanup(os.remove, path)
        return path

    def test_exit_codes_and_output(self):
        ok = self.run_cli("check", PASS_FIXTURE)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("PASSED:", ok.stdout)
        mixed = self.run_cli("check", MIXED_FIXTURE)
        self.assertEqual(mixed.returncode, 1, mixed.stdout)
        for line in ("FAIL ACC-PTH-08:", "BLOCKED ACC-PTH-06:", "BLANK ACC-HND-07:", "pass 39, fail 1, blocked 1, blank 1", "FAILED:"):
            self.assertIn(line, mixed.stdout)
        blank = self.run_cli("check", TEMPLATE)
        self.assertEqual(blank.returncode, 2)
        self.assertIn("INCOMPLETE:", blank.stdout)

    def test_summary_out(self):
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "summary.json")
            p = self.run_cli("check", MIXED_FIXTURE, "--summary-out", out)
            self.assertEqual(p.returncode, 1)
            s = load(out)
        self.assertEqual((s["summaryFormat"], s["verdict"], s["exitCode"]), ("eelp-acceptance-summary/1", "FAILED", 1))
        self.assertEqual(s["failed"], ["ACC-PTH-08"])
        self.assertEqual(s["blank"], ["ACC-HND-07"])
        self.assertEqual(s["blocked"][0]["id"], "ACC-PTH-06")
        self.assertRegex(s["input"]["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(s["input"]["file"], "synthetic-filled-mixed.json")

    def test_malformed_inputs_exit_3(self):
        ok = read(PASS_FIXTURE)
        cases = {"not json": "{results: [", "empty": "", "duplicate key": ok.replace('"release": "1.3.0.0",', '"release": "1.3.0.0", "release": "1.3.0.0",', 1),
                 "root list": "[]", "wrong format": ok.replace("eelp-acceptance-results/1", "eelp-acceptance-results/0")}
        for name, text in cases.items():
            with self.subTest(case=name):
                p = self.run_cli("check", self.write(text))
                self.assertEqual(p.returncode, 3, p.stdout)
                self.assertIn("MALFORMED", p.stdout)
        p = self.run_cli("check", self.write(b"\xff\xfe{}", mode="wb"))
        self.assertEqual(p.returncode, 3)
        self.assertIn("not UTF-8", p.stdout)
        p = self.run_cli("check", os.path.join(FIX, "absent.json"))
        self.assertEqual(p.returncode, 3)
        self.assertIn("cannot read", p.stdout)
        p = self.run_cli("check", PASS_FIXTURE, "--checklist", self.write("{}"))
        self.assertEqual(p.returncode, 3)
        self.assertIn("checklist is not usable", p.stdout)

    def test_byte_order_mark_accepted(self):
        p = self.run_cli("check", self.write("\ufeff" + read(PASS_FIXTURE)))
        self.assertEqual(p.returncode, 0, p.stdout)

    def test_form_and_markdown_commands(self):
        f = self.run_cli("form")
        self.assertEqual((f.returncode, f.stdout), (0, read(TEMPLATE)))
        m = self.run_cli("markdown")
        self.assertEqual(m.returncode, 0)
        self.assertEqual(m.stdout, A.markdown(CL))


if __name__ == "__main__":
    unittest.main(verbosity=2)
