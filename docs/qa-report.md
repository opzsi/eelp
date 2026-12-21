# EELP quality assurance report, release 1.2

Scope: every artefact in the repository after the fixes for the independent QA review of release 1.0, which failed the 8.5 minimum gate in all eight categories (Architecture 7.6, Data model 7.4, App UX 7.2, Fluent design 7.4, Responsive behavior 7.6, Flow logic 6.9, Documentation 8.0, Enterprise language 7.7).

Method: `python3 tests/validate.py` (automated, repeatable) plus review of the generated artefacts. Scores are the author's assessment against the rubric below; they are not independent scores and should be re-scored by the reviewer.

## Rubric

| Score | Meaning |
|---|---|
| 9 to 10 | Verified in a live tenant, no known defects |
| 8.5 to 8.9 | Complete, and verified by automated checks that would fail if the property were broken; the parts that depend on the platform are pending live evidence with a stated closing test |
| 7 to 8.4 | Complete design with unverified assumptions that could require rework |
| Below 7 | Incomplete or inconsistent |

No category scores 9 or more, because release 1.2 has not been executed in a tenant. Gate: **8.5 minimum per category**.

## Environment constraint

The authoring environment had no PowerShell runtime, no Power Platform CLI and no network route to the tenant or to public package sources. Consequences, stated once for all categories:

- The `-DryRun` runs of the four scripts could not be executed. The scripts were checked for syntax with the tree-sitter PowerShell grammar (`tests/ps_syntax.mjs`; all four parse without errors, and the check reports an error for a deliberately broken file) and statically by the validator (parameters, DryRun exit before any connection, columns, choice values).
- `pac solution pack` and import, the template re-application, the flow import and the app build are pending live evidence.

## Scores

| Category | Score | Evidence | Pending live evidence and closing test | Reason if below gate |
|---|---|---|---|---|
| Architecture | 8.6 | One source `tools/schema.py` generates 119 files (`tools/build.py`); the validator builds into a temporary folder, compares every generated file and confirms `git status` is unchanged (`tests/validate.py`). Three app builds, two flow variants with identical names and actions, plan file read by all scripts (`template/eelp-plan.json`). | Apply release 1.2 to a copy of the reference site: `Update-EELPRelease.ps1`, `Deploy-EELP.ps1`, `Set-EELPSecurity.ps1` without errors; the final Verification prints "Site is compliant". | |
| Data model | 8.5 | Content type IDs `0x0100`+32 hex and `0x010100`+32 hex with parent resolution and duplicate checks; reverting one ID to the `0x010000` form makes the validator fail with three errors. Ledger list and table with unique Idempotency Key and Dataverse alternate key, Balance Year whole number, Document URL hyperlink, amounts as number plus ISO currency code, audit columns, 14 Dataverse tables with option values, file columns, alternate keys and relationships (`dataverse/tables.json`, `dataverse/solution/Other/Solution.xml`). Migration of type and value changes for the deployed site (`scripts/Update-EELPRelease.ps1`). | `pac solution pack --zipfile out/EELPCore.zip --folder dataverse/solution --packagetype Unmanaged`, then `pac solution import`; import completes without missing dependencies. `Update-EELPRelease.ps1` on a site copy converts the four column types and keeps every value (compare the CSV backup with the list). | At the gate, not above: Dataverse business rules are declared in `tables.json` and created manually; they are enforced in the app and the flows as well. |
| App UX | 8.6 | Eleven screens; every module has a create path and a decision path (validator check per module); approver read-only from Office 365 Users or the Approval Matrix, no editable approver input (validator check); no-manager block naming the HR mailbox from the environment variable; attachments with type check and receipt rule; draft-first submission; cancellation and reversal; Home (My workload) separated from the gated Operations overview; administration diagnostics (`app/app-spec.md`). | Build from `app/app-spec-sharepoint.md` in Power Apps Studio; run the 16 acceptance tests in section 9 of the specification. | |
| Fluent design | 8.5 | Token set, type scale, radius, elevation; 15 contrast pairs recomputed by the validator; 18 SVG icons bundled with exact media names, each marked as an EELP equivalent, MIT notice and replacement procedure (`app/media/NOTICE.md`); Creator Kit property mappings removed because they could not be confirmed against Microsoft documentation; visual checklist (`docs/visual-qa-checklist.md`). | Run `docs/visual-qa-checklist.md` sections 2 to 4 at 390, 800 and 1366 px with screenshots. | At the gate, not above: the icons are equivalents rather than the official set, and no visual review in Studio has taken place. |
| Responsive behavior | 8.5 | Container-only layout, breakpoints 640 and 1024, bottom bar limited to five primary items with the rest reachable from Common tasks, icon rail and labelled rail, `WrapCount` and width formulas per breakpoint, 44 px phone targets; validator checks the structure on every screen of all three builds. | `docs/visual-qa-checklist.md` section 1 at the three widths and in both orientations. | At the gate, not above: container wrap behaviour is verified structurally only. |
| Flow logic | 8.6 | Thirteen flows per data source: StartAndWaitForAnApproval with P7D timeout, no retry, reassignment disabled, escalation to the manager's manager, per-approver queue items, Finance second stage, per-currency receipt and Finance thresholds, server-side Get manager (V2) check with Error and audit note, Approval Matrix check, requester status changes only through EELP Request Action, ledger with exactly-once posting, reversal of the posted amount, single-writer concurrency 1, 3 day reminders and an integrity check in the maintenance flow (`flow/`). 83 scenarios executed against the generated JSON by `tests/flowsim.py`, including double run, failure after the ledger write, failure after the balance update, insufficient balance, reversal, escalation at 168 hours, reminder after 72 hours, tampering attempts and per-currency thresholds; three mutation self-tests prove the scenarios fail when a guard is removed (`flow/test-cases.json`). | Import into a test environment and repeat LV-01, LV-03, LV-04, LV-06, LV-08, LV-15, EX-02, EX-04 and DA-01 with real accounts (`docs/flow-deployment-guide.md` section 10); confirm the operation identifiers listed in section 5. | |
| Documentation | 8.6 | README limits match the delivered state with evidence pointers (`README.md`); manual rewritten in formal Indonesian with one localisation rule, glossary and operations procedures (`MANUAL.md`); generated security model and lifecycle (`docs/security-model.md`, `docs/naming-conventions.md`); flow, Dataverse and visual guides (`docs/flow-deployment-guide.md`, `dataverse/migration-guide.md`). | A native-speaker reviewer in Human Resources confirms `MANUAL.md` sections 5 and 8 against the built app. | |
| Enterprise language | 8.5 | One lifecycle (Draft, Submitted, Approved, Rejected, Completed, Cancelled, Error) plus named module states; retired status values, retired display names, technical view names and retired labels are absent from every deliverable (validator grep; list in `docs/naming-conventions.md`); business view names; formal, action-oriented messages; currency and date rules; banned literal Indonesian terms absent and manual labels checked against the app (`docs/naming-conventions.md`, `MANUAL.md`). | Reviewer reads the notification catalogue and five screens in the built app against `docs/visual-qa-checklist.md` section 5. | At the gate, not above: no native-speaker review of the Indonesian manual yet. |

## Gate result

All eight categories are at or above 8.5 on the evidence available in the repository. Every category still depends on live execution for a score of 9 or more. Data model, Fluent design, Responsive behavior and Enterprise language sit exactly at the gate for the reasons in the last column.

## Pre-release review

Before this report was written, two reviewers working from a clean context (one technical, one language) read the repository without the author's notes. Their findings and the disposition:

| Finding | Disposition |
|---|---|
| Approval flows with trigger concurrency 1 would queue every request behind one open decision | Fixed: approval flows allow 25 parallel runs; single writers stay at 1 (validator rule) |
| Requesters could edit their own status, days or amount after submission | Fixed: EELP Submit Own has no Edit Items; submission and cancellation through EELP Request Action (RA-01 to RA-07); Approved items without a recorded decision are flagged Error (MT-06) |
| Reversal used the current day count on the request | Fixed: reversal uses the posted deduction from the ledger |
| Several Finance approvers broke the queue and the grant | Fixed: one queue item and one grant per approver account |
| The parallel reminder branch delayed every decision by 3 days | Fixed: reminders are sent by the maintenance flow (MT-05); LV-13 proves the decision is applied at hour 80 |
| Employees could not read new balance rows | Fixed: EELP Leave Balance Access grants Read on creation (BA-01) |
| Document approvers could not open the file | Fixed: Read grant on the file and a link to it in the approval |
| Thresholds ignored the currency | Fixed: `eelp_ExpenseThresholds` per currency (EX-12, EX-13) |
| Uniqueness on a site column; uniqueness and index in one call | Fixed: list-level, index first, duplicate check |
| Column conversion could stop halfway because content types reference the column | Fixed: content type links removed and restored; failure stops with the backup path |
| Solution layout: inline definitions in Customizations.xml, no workflow metadata files | Fixed: placeholders plus `.json.data.xml` files; connection reference root components and default forms remain to be confirmed by `pac solution pack` |
| HR cannot see other users' items because only Manage Lists bypasses own-item settings | Not changed: SharePoint documents that users with the Cancel Checkout (Override List Behaviors) permission read and edit all items; EELP Records Manager includes it. Closing test: an EELP HR member who is not a site owner sees every Visitors item. |
| Nested groups not recognised; English role names; counters capped at 5,000; open approval after timeout | Documented as limits (`README.md`, `docs/security-model.md`, `docs/flow-deployment-guide.md`); the approver is told when a request is escalated |
| Minor flow defects (integer size check, contract file without administrators, UPN for grants, folder permission drift, clamped adjustments) | Fixed |
| 21 language findings in the manual, 9 in the app copy | Fixed: manual revised throughout (localisation rule, terminology, headings, glossary); app messages unified with one error pattern, specific failure messages, future tense, consistent casing |

## Review findings and fixes

| Fix | Finding | Change | Evidence |
|---|---|---|---|
| 1 | Invalid `0x010000` content type IDs; validator mutated the repository | IDs `0x0100`+GUID; structural ID checks with self-test; temporary build and comparison; `git status` check; SITEPAGEPUBLISHING#0 declared; checks for view years, attachments, wording, editable approvers, view names, icon files | `tests/validate.py` |
| 2 | Editable manager email | `Office365Users.ManagerV2` only, read-only display, submission blocked without a manager; flows re-derive the manager and stop mismatches with Error and audit note | `app/app-spec.md`, `flow/leave-approval.json` |
| 3 | No SharePoint security | Five groups, two permission levels, per-list matrix, own-item settings, approver item grants, folder permissions, scale limits, idempotent script | `docs/security-model.md`, `scripts/Set-EELPSecurity.ps1` |
| 4 | Balance deduction not atomic or idempotent | Ledger with unique key, single posting writer, applied-key check, fresh reads, floor at zero, reversal | `flow/leave-balance-posting.json` |
| 5 | Data source switch not clean | Three app builds; zero cross-references verified | `app/app-spec-sharepoint.md`, `app/app-spec-dataverse.md` |
| 6 | No Dataverse solution | Solution source with tables, keys, roles, environment variables, connection references and flows | `dataverse/solution/Other/Solution.xml` |
| 7 | No real approvals | Approvals with timeout, reminder, escalation, Finance stage, audit fields | `flow/expense-approval.json` |
| 8 | Read-only modules | Write paths for assets, visitors, documents and onboarding documents | `app/app-spec.md` |
| 9 | No attachments | Attachments on Leave Requests and Expense Claims, Dataverse file columns, receipt rule in app and flow | `template/eelp.pnp.xml` |
| 10 | Dashboard mixed purposes | My workload for all, Operations overview gated, counters maintained by a flow, app renamed EELP Workplace | `flow/operations-maintenance.json` |
| 11 | Hard-coded year in a view | Balance Overview sorted by year; Balance Year whole number | `template/eelp.pnp.xml` |
| 12 | Icons not bundled, unconfirmed Creator Kit claims | 18 SVG equivalents with notice; property mappings removed; visual checklist | `app/media/NOTICE.md`, `docs/visual-qa-checklist.md` |
| 13 | Manual with literal translations | Manual rewritten; localisation rule; glossary; operations procedures | `MANUAL.md` |
| 14 | Inconsistent naming | Lifecycle, status renames with migration, Task Status, Document URL, business view names, Common tasks, no silent default, currency rule, reference collision handling | `docs/naming-conventions.md` |

## Pending live evidence

Each item has a closing test; none has been run from the authoring environment.

| Item | Closing test | Pass condition |
|---|---|---|
| Script DryRun | `pwsh ./scripts/<script>.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId <id> -DryRun` for each of the four scripts | Each prints its plan and ends with "Dry run complete. No connection was made" |
| Release update | `Update-EELPRelease.ps1`, then `Deploy-EELP.ps1` on a copy of the reference site | Column types converted, values preserved against the CSV backup, template applied, all lists verified |
| Security | `Set-EELPSecurity.ps1` twice | Second run reports zero changes and "Site is compliant" |
| Solution | `pac solution pack` and `pac solution import` (`dataverse/migration-guide.md` section 5) | Import without missing dependencies |
| Flows | Scenarios listed under Flow logic, with real accounts | Items match the expectations in `flow/test-cases.json` |
| App | Build in Studio, acceptance tests, `docs/visual-qa-checklist.md` | All tests pass at three widths |
