# EELP packaging QA report (release 1.3.0.0)

Scope: the packaging work of four sessions on `main`: Session 1 `852398d` (inventory, deployment settings contract and checker), Session 2 `88daaf0` (runbook, deployment guard, solution checker gate, solution strategy, access matrix, troubleshooting), Session 3 `9c080bc` (demo setup and reset, owner checklist, completed Indonesian manual, this report, screenshots) and Session 4, the commit that brings this report to its current state (pilot acceptance pack and its offline checker, pilot scope and handover note templates, edge-case fixes in the deployment settings checker). The packaging work changed no app, flow, template or script behaviour; Session 4 tightened the offline settings checker only (section 7). The product QA report for the app and flows is `docs/qa-report.md`; this report does not repeat or rescore it.

**Nothing in this report was verified against a tenant.** No tenant was accessed, nothing was exported, imported, published or bought, and nothing was made public.

## 1. Verified offline

Every suite below was run on the final working tree of Session 4 on the authoring machine (Linux, Python 3.11.15, Node.js 24 with the tree-sitter PowerShell grammar and js-yaml available locally). Commands are run from the repository root.

| Suite | Command | Result of the final run | What it proves |
|---|---|---|---|
| Validator | `python3 tests/validate.py` | `PASSED` (regenerates everything and compares; 116 flow scenarios, mutation self-tests, 24 seed rows, 4 PowerShell files parsed, 20 + 19 YAML files parsed, repository unchanged) | Generated files equal the generators; template, security, flow, app and wording rules |
| Flow simulator | `python3 tests/run_flow_scenarios.py` | 116 executed, 116 passed, 0 failed | Flow definitions against mocks |
| App persona simulator | `python3 tests/app_scenarios.py` | 6 personas x 3 specifications, 1086 checks, 0 failed | Role gates of the three app specifications |
| Deployment settings tests | `python3 tests/test_deployment_settings.py` | 85 tests, OK (70 before Session 4) | Settings contract, templates, checker failure cases, edge cases of section 4 |
| Packaging guard tests | `python3 tests/test_packaging_guards.py` | 69 tests, OK | Guard dry run executes nothing, typed confirmation, settings refusal, version rules, checker gate edge cases, packaging documents follow `tools/schema.py` |
| Demo reset tests | `python3 tests/test_demo_reset.py` | 35 tests, OK, 0 skipped (the PowerShell syntax test runs only where the tree-sitter grammar exists; in CI it is skipped) | Production, ambiguous, default and Dataverse targets refused with `--apply` and a correct confirmation; wrong confirmations abort; dry run creates nothing and calls no executor; plan order; script parity with the tool and `tools/schema.py`; seed counts; no GUID or reference tenant value in the demo files |
| Packaging document tests | `python3 tests/test_packaging_docs.py` | 8 tests, OK | Indonesian manual sections 1 to 17 written, every table of contents link resolves to a heading; owner checklist flags O-01 to O-11 as OWNER and not done; every screenshot is a real PNG described in its README; new documents name only existing paths and no reference tenant value |

| Pilot acceptance tests | `python3 tests/test_acceptance.py` | 37 tests, OK | Checklist derived from existing documents (sources and sections exist, scenario IDs in `flow/test-cases.json`, every SMOKE item and live closing scenario covered once, counts follow `tools/schema.py` and the app specification); generated form and document tables current; verdicts PASSED, FAILED, INCOMPLETE, MALFORMED with exit codes 0 to 3; every filling rule; malformed and non-UTF-8 input |

Total: 234 unit tests (85 + 69 + 35 + 8 + 37), 116 flow scenarios, 1086 persona checks, validator `PASSED`.

## 2. CI

`.github/workflows/validate.yml` runs all eight suites on every push and pull request, without secrets or tenant access. Session 3 added the demo reset and packaging document steps; Session 4 added the pilot acceptance step. The runs of the Session 1, 2 and 3 commits (`852398d`, `88daaf0`, `9c080bc`) concluded `success`. The run of the Session 4 commit was not yet known when this file was written; it is reported in the final message of that session.

## 3. Secret and tenant identifier scan

Method: every line added by `852398d`, `c6b2f7f` (one-line inventory count change) and `88daaf0` (`git show -p`), every new or changed text file of Session 3 (PNG files excluded; their content is the synthetic output listed in `docs/screenshots/README.md`, inspected by eye), and every line added in Session 4 (`git diff` of the working tree before the commit, new files included), was checked against:

- the credential patterns of `tests/validate.py` section 10 (client secret, password, API key and account key assignments, private key blocks, JSON web tokens, AWS access keys, shared access signatures, Entra client secret shape, GitHub tokens);
- the repository's reference tenant values as returned by `reference_values()` in `tools/deployment_settings.py` (reference site host, live app ID, live environment ID with and without the `Default-` prefix);
- every GUID and every `*.sharepoint.com` or `*.crmN.dynamics.com` host name, listed and classified by hand.

| Change | Added lines | Credential patterns | Reference tenant values | GUIDs found | Host names |
|---|---|---|---|---|---|
| `852398d` | 1819 | none | none | 7 made-up GUIDs of the synthetic Contoso settings in `tests/test_deployment_settings.py`; the all-zero GUID that the checker refuses | `contoso`, `contoso-eelp`, `contoso-my`, and the fill-in forms `<tenant>-admin`, `<tenant>-my` |
| `c6b2f7f` | 1 | none | none | none | none |
| `88daaf0` | 2809 | none | none | none | `contoso-eelp` |
| Session 3 | about 1,770 | none | none | 1: the synthetic environment GUID of the test settings, reused in `tests/test_demo_reset.py` with a `Default-` prefix to test the default-environment refusal | `contoso`, `contoso-eelp`, `contoso-eelp-demo`, `contoso-prod`, `contosoprod` (the last two only in refusal tests) |
| Session 4 | about 3,100 | none | none | none new (the tests reuse the synthetic values of `tests/test_deployment_settings.py`) | only the fill-in form `<tenant>.sharepoint.com` and the existing admin and OneDrive host suffixes in the checker |

Result: no secret and no real tenant identifier in any packaging change.

Pre-existing, flagged and not rewritten: `README.md` (section Release 1.3 status and Deployment step 7) names the live app ID and the live environment ID of the reference tenant, and `README.md`, `tools/schema.py` and the help text of the PowerShell scripts name the reference site host as an example value. These predate the packaging work. Git history was not rewritten. The deployment settings checker and the demo reset refuse these values in a client file, and `tests/test_demo_reset.py` and `tests/test_packaging_docs.py` assert that the new files do not contain them. Whether to remove them from `README.md` is the owner's decision.

## 4. Contributor check

`git log --format='%an <%ae>|%cn <%ce>'` over the whole history lists one identity, `Muhamad Fahrurrozi <39186543+afahru@users.noreply.github.com>` (afahru), as author and committer, and no `Co-authored-by` trailer. The validator enforces the same rule on every CI run.

## 5. Known gaps and risks

| # | Gap or risk | Effect on a pilot | Closed by |
|---|---|---|---|
| 1 | **No managed solution exported.** The canvas app exists as specification and YAML source only; no `.msapp`, no managed zip | The app must be built in Power Apps Studio (19 screens, 1,558 controls in the SharePoint specification) before any client import; this is labour, not packaging | O-01, O-02 |
| 2 | **Solution checker not run live.** The gate was tested on synthetic fixtures only; the format of a real portal download was not seen | The gate may report a real file as unusable (exit 2) | O-03, O-04 |
| 3 | **`pac` commands unverified.** No Power Platform CLI in the authoring environment; flag names follow Microsoft documentation and may differ by CLI version (for example `--environment` and `--url`) | A guard step can fail on a flag name; the guard stops at the first failure | First dry run and apply in the demo environment (O-07) |
| 4 | **PowerShell never executed here.** No dry run of any script ran in the authoring environment; `Reset-EELPDemoData.ps1` has never run; `Remove-PnPListItem -Recycle` behaviour is assumed from PnP documentation | A script defect shows only in the demo environment | O-07, O-09, first demo reset |
| 5 | **Separation of duties gaps (Session 2, `docs/packaging-access-matrix.md` section 5):** EELP HR and EELP Administrators can decide their own request; a Finance approver can receive their own claim; EELP Records Manager can edit items directly; Administrators and the service account hold Full Control | Compensating controls only (small groups, quarterly review of Decision By against the requester); no behaviour changed | Client acceptance in writing (O-08); a later release |
| 6 | **`dist/EELP-Flows-SharePoint_1_3_0_0.zip` never imported.** Generated unmanaged solution | First import may fail; the fallback is the manual flow import in `docs/flow-deployment-guide.md` | O-01 (import into the development environment) |
| 7 | Live app still on release 1.2; release 1.3 flows not imported anywhere | Release 1.3 behaviour is proven only by simulators | O-01, acceptance tests (`docs/PACKAGING-MANUAL-ID.md` section 12) |
| 8 | Dataverse variant experimental | Not sellable as delivered | Runtime smoke test, `docs/flow-deployment-guide.md` section 11 |
| 9 | Acceptance test 14 in `app/app-spec-sharepoint.md` section 10 still expects an approval in Outlook and Teams, while release 1.3 decides on the Approval Queue | A tester may fail a correct build; the Indonesian manual section 12.2 tells testers to judge it by release 1.3 behaviour. The specification is generated and was not changed in packaging work | Generator change in a product release |
| 10 | Demo visibility: sample rows are created by the importing account, so a demo employee cannot read them on own-item lists (from the list settings, not observed live) | Employee-perspective demos need fresh requests | Documented in `docs/packaging-demo.md` section 4 |
| 11 | The demo reset name rule cannot see the environment type | A production environment named like a demo would pass the name check | Operator step DRS-02; separate demo environments |
| 12 | No git tags; release 1.2 baseline is commit `439f554` | Rollback references a commit, not a tag | Owner tags (`docs/packaging-solution-strategy.md` section 3) |
| 13 | **Acceptance pack never used.** The checklist and `tools/acceptance_check.py` were tested on synthetic forms only; no acceptance test has been run for release 1.3 | An item may prove impractical in a real tenant (for example the 7-day escalation of ACC-PTH-06 inside a short window); the checker cannot judge whether evidence is true | First pilot; changes to a criterion are change requests (`docs/packaging-pilot-scope.md` section 1.8) |
| 14 | **Pilot scope is a template.** No price, no offer sent, nothing published; the stated limits in its section 1.7 copy this report and go stale when an owner step is done | An outdated limit misstates the pack to a client | Owner re-reads this section before sending (`docs/packaging-pilot-scope.md` section 2) |
| 15 | The settings checker of Session 4 is stricter (section 7): a settings file that passed before may now fail on white space, an invisible character or a non-ASCII number | Re-check existing client files before the next guard run | Run `tools/deployment_settings.py check` again; the messages name the character |

## 6. Readiness verdict for a fixed-price pilot

**Ready with owner steps** for a SharePoint pilot, with the owner steps as the first, separately priced milestone. **Not ready** to be sold as an importable, pre-tested package, and not ready for the Dataverse variant.

Reasons:

- Ready: the configuration contract, the settings checker, the guarded install, upgrade and rollback plans, the checker gate, the demo reset, the acceptance checklist with its checker, the scope and handover templates and the documentation are complete and pass 234 offline unit tests, 116 flow scenarios and the validator; every client-specific value has one place and one check; every destructive step is dry run by default, needs a typed confirmation and takes a backup first; the access model and its gaps are written down for the client.
- With owner steps: the pilot cannot start in the client tenant until O-01 to O-04 have produced a managed solution with a passing checker gate, and O-07 has imported it once into a clean demo environment. Until then the client-facing claims are limited to what `docs/packaging-inventory.md` section 1 states.
- Price risk: the Studio build of the app (gap 1) and the first live run of the `pac` and PowerShell steps (gaps 3, 4, 6) are where the effort is uncertain. Budget them in the first milestone, and keep the manual flow import as the fallback.

## 7. Session 4: deployment settings checker edge cases

The edge cases asked for (Unicode, white-space-only values, nested fill-in variants, duplicate keys, boundary lengths) were probed against `tools/deployment_settings.py` as of `9c080bc` before any change. Real gaps were fixed in the checker, and each fix has a test in `EdgeCaseTests` of `tests/test_deployment_settings.py` (15 new tests, 70 to 85). Run against the checker of `9c080bc` with the new tests kept, the suite reports 42 failures and 4 errors (crashes); with the fixed checker all 85 tests pass.

| Finding before the fix | Effect | Fix | Test |
|---|---|---|---|
| `eelp_VisitorRetentionDays` = `nan` or `inf` crashed the checker (`int()` of NaN or Infinity) | Traceback instead of a finding | Numbers must be plain ASCII decimals | `test_fix_number_rules_refuse_what_float_accepts` |
| `float()` accepted `1e3`, `1_000`, `+30`, `.5`, `30.`, Arabic-Indic and full-width digits; `inf` passed as attachment size; `nan:nan` passed as a threshold | The flow expressions do not read these values the same way | The same rule, also for each threshold | The same, and `test_fix_threshold_numbers_refuse_nan_and_non_ascii_digits` |
| `IDR:...; USD:...` passed | The flow splits at `;` and matches `startsWith(item(), 'USD:')`, so the USD threshold is never found | A space in the thresholds is refused | `test_fix_threshold_with_space_refused` |
| `a@contoso.com; b@contoso.com` passed as Finance approvers | The flow splits at `;` without trimming, so the second approver never matches | A space around an entry is refused | `test_fix_finance_approvers_with_space_refused` |
| Leading or trailing white space passed in the display name and in numbers | The guard asks the operator to type the display name exactly | Refused in every value | `test_fix_leading_or_trailing_white_space_refused` |
| A final line break passed in email and GUID values (`$` matches before a final newline); a tab passed in URLs (`urlsplit` drops it); zero-width space, no-break space, byte order mark and direction marks passed everywhere | Invisible in review, copied into the variable | Control, format and non-standard space characters are refused with their code point; value rules use `fullmatch`; URLs refuse any white space | `test_fix_control_and_invisible_characters_refused`, `test_fix_anchors_refuse_a_final_line_break` |
| `<client> EELP Pilot`, `<<NAME>>` and `{ {NAME} }` passed; `https://<tenant>.sharepoint.com/...` was reported as a bad host instead of an unfilled value | A fill-in value could reach the guard | The token rule finds embedded, nested and spaced tokens; the guard shares it through `TOKEN_RE` | `test_fix_embedded_and_nested_fill_in_tokens` |
| ` <finance mailbox> ` was reported as unfilled and also ran the email rule | A second, misleading message | One `unfilled()` helper that strips, used everywhere | `test_fix_padded_token_reported_once_as_unfilled` |
| No length limit on email addresses | A 65-character local part passed | RFC 5321 limits: 64 before `@`, 63 per domain label, 254 in total; both sides of each boundary tested | `test_fix_email_length_limits` |
| A file with a UTF-8 byte order mark (Windows Notepad, `Set-Content -Encoding utf8BOM`) was refused as malformed JSON | A correct file was refused | One leading byte order mark is accepted in `parse()`, so the guard and the demo reset accept it too; two are still refused | `test_fix_byte_order_mark_accepted` |
| A no-break space inside a group name gave no hint | Hard to see why `EELP HR` is reported missing | The character is named | `test_unicode_letters_accepted_lookalikes_refused_fix_for_no_break_space` |

Already covered before Session 4 (pinned by new tests, no checker change): duplicate keys inside nested objects and keys that differ only by a JSON escape (`test_covered_duplicate_keys_nested_and_escaped`; top-level duplicates were already tested), a Cyrillic look-alike letter in a mail domain, white-space-only values in sections and connection IDs (`test_covered_whitespace_only_values`), and number boundaries: retention 1 accepted and 0 refused, attachment size 10 MB accepted and 10.5 MB refused on Dataverse (`test_covered_number_boundaries`).

Deliberately not changed: a single brace (`{NAME}`) is not a fill-in token of this contract and stays a value; display names have no length limit, because this repository documents none for Power Platform environments.
