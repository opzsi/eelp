# Synthetic solution checker fixtures

Every file in this folder is a **synthetic fixture** written by hand for `tests/test_packaging_guards.py`. None of them is output of a real solution checker run, and the rule IDs (`synthetic-rule-...`) are invented. They follow the SARIF 2.1.0 shape that `pac solution check` downloads (a zip with `.sarif` files) and the CSV form described in `docs/packaging-solution-strategy.md` section 5, so the gate in `tools/solution_checker_gate.py` can be tested offline.

| File | Content | Gate result |
|---|---|---|
| `synthetic-pass.sarif` | Medium, Low and Informational findings, severity in `result.properties.severity` | PASS (FAIL with `--strict`) |
| `synthetic-empty-results.sarif` | A completed run without findings | PASS |
| `synthetic-fail-critical.sarif` | One Critical finding | FAIL |
| `synthetic-fail-high-rule-severity.sarif` | High severity carried by the rule metadata (`ruleIndex`) | FAIL, PASS with `--accept` |
| `synthetic-level-only.sarif` | No severity property; SARIF `level` only | Mapped: warning to Medium, note to Low |
| `synthetic-unknown-severity.sarif` | Severity name outside the checker list | FAIL (Unclassified) |
| `synthetic-incomplete-run.sarif` | `executionSuccessful` false | Exit 2 |
| `synthetic-no-runs.sarif` | Empty `runs` | Exit 2 |
| `synthetic-malformed.sarif` | Truncated JSON | Exit 2 |
| `synthetic-pass.csv` | Comma-separated, Medium and Information | PASS |
| `synthetic-fail-high.csv` | Semicolon-separated, lower-case `high` | FAIL |
| `synthetic-no-severity-column.csv` | No Severity column | Exit 2 |
