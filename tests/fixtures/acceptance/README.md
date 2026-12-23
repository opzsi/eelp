# Synthetic acceptance results forms

**SYNTHETIC EXAMPLES. Not a real acceptance run.** No tenant was used. The client (Contoso) is fictitious, and every reference, name, date (in 2030) and evidence file name is invented to show how a filled form looks. These forms are not evidence for any installation.

| File | Content | Verdict of `tools/acceptance_check.py check` |
|---|---|---|
| `synthetic-filled-pass.json` | Every required item `pass`; the four optional items (ACC-INS-03, ACC-DEM-03 to ACC-DEM-05) left out, as for a pilot without a solution zip and without a demo environment | `PASSED`, exit 0 |
| `synthetic-filled-mixed.json` | As above, except ACC-PTH-08 `fail` with a finding note, ACC-PTH-06 `blocked` with a note (the 7-day escalation is still running), ACC-HND-07 blank | `FAILED`, exit 1 |

Every other case (malformed input, missing items, broken filling rules) is built inside `tests/test_acceptance.py` from these two files, so the fixtures stay small. If `packaging/acceptance-checklist.json` changes a criterion, copy the new text into the `criterion` fields of both files; the test fails until they match.
