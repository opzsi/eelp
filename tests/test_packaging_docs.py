#!/usr/bin/env python3
"""Tests for the packaging documents added in the final packaging session: the Indonesian manual is complete and its
table of contents resolves, the owner checklist flags every owner step and states that none was done, the screenshot
folder holds real PNG files that its README describes, and the new documents name only existing repository paths.

Run: python3 tests/test_packaging_docs.py        (standard library only; no tenant access)"""
import os, re, struct, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANUAL = "docs/PACKAGING-MANUAL-ID.md"
OWNER = "docs/packaging-owner-checklist.md"
DEMO = "docs/packaging-demo.md"
QA = "docs/packaging-qa-report.md"
SHOTS = "docs/screenshots"
ACCEPTANCE = "docs/packaging-acceptance.md"
SCOPE = "docs/packaging-pilot-scope.md"
NEW_DOCS = [MANUAL, OWNER, DEMO, QA, SHOTS + "/README.md", ACCEPTANCE, SCOPE, "tests/fixtures/acceptance/README.md"]


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def slug(heading):
    """GitHub heading anchor: lower case, punctuation removed (letters, digits, spaces, hyphens and underscores kept), spaces to hyphens."""
    h = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return h.replace(" ", "-")


def png_size(path):
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", head[16:24])


class ManualTests(unittest.TestCase):
    def setUp(self):
        self.text = read(MANUAL)

    def test_table_of_contents_links_resolve_and_cover_every_heading(self):
        heads = re.findall(r"^#{2,3} (.+)$", self.text, re.M)
        anchors = {slug(h) for h in heads}
        links = re.findall(r"\]\(#([^)]+)\)", self.text)
        self.assertTrue(links, "no table of contents")
        for a in links:
            self.assertIn(a, anchors, "anchor #%s does not match a heading" % a)
        toc = self.text[self.text.index("## Daftar isi"):]
        toc = toc[:toc.index("\n## ", 5)]
        for h in heads:
            if h != "Daftar isi":
                self.assertIn("(#%s)" % slug(h), toc, "heading %r is not in the table of contents" % h)

    def test_sections_one_to_seventeen_are_written(self):
        nums = [int(n) for n in re.findall(r"^## (\d+)\. ", self.text, re.M)]
        self.assertEqual(nums, list(range(1, 18)))
        for marker in ("tahap berikutnya", "kerangka", "Dilengkapi pada"):
            self.assertNotIn(marker, self.text)
        sections = re.split(r"^## \d+\. ", self.text, flags=re.M)[1:]
        for s in sections:
            body = s.split("\n", 1)[1].strip()
            self.assertGreater(len(body), 300, "section %r is too short to be written out" % s.split("\n", 1)[0])

    def test_manual_points_to_the_new_documents_and_keeps_the_honest_statements(self):
        for rel in (OWNER, DEMO, QA, "tools/demo_reset.py", ACCEPTANCE, SCOPE, "tools/acceptance_check.py", "packaging/acceptance-checklist.json"):
            self.assertIn("`%s`" % rel, self.text)
        self.assertIn("Solution checker belum pernah dijalankan", self.text)
        self.assertIn("Tidak satu pun langkah ini dikerjakan", self.text)


class OwnerChecklistTests(unittest.TestCase):
    def setUp(self):
        self.text = read(OWNER)

    def test_every_step_is_flagged_owner_and_reported_not_done(self):
        steps = re.findall(r"^## (O-\d\d) OWNER: ", self.text, re.M)
        self.assertEqual(steps, ["O-%02d" % i for i in range(1, 12)])
        status = self.text[self.text.index("## Status of every owner step"):]
        for s in steps:
            self.assertRegex(status, r"\| %s [^|]*\| Not done" % s)
        self.assertIn("**Not done in this run.**", self.text)
        self.assertIn("nothing was published", self.text)

    def test_required_topics_have_evidence(self):
        for topic in ("Export solution", "Managed", "Solution checker", "solution_checker_gate.py", "New connection", "Connection references",
                      "Environment variables", "Current value", "EELP Administrators", "Set-EELPSecurity.ps1", "clean demo", "SMOKE-06", "Sign-off", "Never commit"):
            self.assertIn(topic, self.text)
        self.assertGreaterEqual(self.text.count("Evidence:") + self.text.count("Evidence to capture"), 10)


class ScreenshotTests(unittest.TestCase):
    def test_every_png_is_real_and_described(self):
        folder = os.path.join(ROOT, SHOTS)
        pngs = sorted(f for f in os.listdir(folder) if f.endswith(".png"))
        self.assertGreaterEqual(len(pngs), 6)
        readme = read(SHOTS + "/README.md")
        for f in pngs:
            with self.subTest(png=f):
                size = png_size(os.path.join(folder, f))
                self.assertIsNotNone(size, "not a PNG file")
                w, h = size
                self.assertGreaterEqual(w, 800)
                self.assertGreaterEqual(h, 200)
                self.assertIn("`%s`" % f, readme)
        for f in re.findall(r"`([\w.-]+\.png)`", readme):
            self.assertIn(f, pngs, "README describes %s, which does not exist" % f)
        self.assertIn("No tenant", readme)
        self.assertIn("synthetic", readme.lower())


class PathTests(unittest.TestCase):
    def test_referenced_repository_paths_exist(self):
        rx = re.compile(r"`((?:docs|tools|tests|scripts|flow|template|packaging|dataverse|app|dist)/[A-Za-z0-9_./-]+)`")
        for rel in NEW_DOCS:
            for path in set(rx.findall(read(rel))):
                with self.subTest(doc=rel, path=path):
                    self.assertTrue(os.path.exists(os.path.join(ROOT, path.rstrip("/"))), "%s names %s, which does not exist" % (rel, path))

    def test_new_documents_hold_no_reference_tenant_value(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import deployment_settings as D
        for rel in NEW_DOCS:
            text = read(rel).lower()
            for v in D.reference_values():
                self.assertNotIn(v, text, "%s holds the reference tenant value %s" % (rel, v))


if __name__ == "__main__":
    unittest.main(verbosity=2)
