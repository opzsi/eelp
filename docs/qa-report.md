# EELP quality assurance report, release 1.2

Scope: every artefact in the repository after the fixes for the independent QA review of release 1.0, which failed the 8.5 minimum gate in all eight categories (Architecture 7.6, Data model 7.4, App UX 7.2, Fluent design 7.4, Responsive behavior 7.6, Flow logic 6.9, Documentation 8.0, Enterprise language 7.7).

Update 2026-12-22: release 1.2 was deployed to the reference site `https://2s57pg.sharepoint.com/sites/EELP`. Four defects were found during that deployment and patched locally on the operator's machine; this revision fixes them in the repository at generator level (section Live deployment of release 1.2). Scores are unchanged: the live run supplies evidence for the template and the security script, but it also found four defects, and the repository versions of the fixes have not yet been re-run live.

Update, code and naming hardening: an independent code and naming audit scored release 1.2 at 8.3 against a 9.5 gate (naming strong, generator drift critical). The owner's flow fixes from live testing existed only as local, uncommitted patches. This revision implements them in the generator and adds a validator check for each finding (section Code and naming audit). This report does not score code and naming quality; the independent re-audit does.

Update, audit round 2: the independent re-audit scored 9.25 against the 9.5 gate, so the gate is not met. This revision addresses its remaining repository items: CI runs the validator and the flow simulator on every push and pull request (`.github/workflows/validate.yml`); `tools/build_flows.py` and `tools/build_app_spec.py` are split into modules by responsibility, proven byte-identical in generated output before any other change; conditions no longer wrap a boolean expression in `equals(..., true)`; the app has one name, EELP; COUNTERS is the declared single source of the counter actions; the Dataverse variant is marked experimental. This report does not score the result; the independent audit does.

Method: `python3 tests/validate.py` (automated, repeatable) plus review of the generated artefacts. Scores are the author's assessment against the rubric below; they are not independent scores and should be re-scored by the reviewer.

## Rubric

| Score | Meaning |
|---|---|
| 9 to 10 | Verified in a live tenant, no known defects |
| 8.5 to 8.9 | Complete, and verified by automated checks that would fail if the property were broken; the parts that depend on the platform are pending live evidence with a stated closing test |
| 7 to 8.4 | Complete design with unverified assumptions that could require rework |
| Below 7 | Incomplete or inconsistent |

Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. Every score below covers the SharePoint variant; Dataverse evidence is static only.

No category scores 9 or more: only the template, the security script and the sample data have run live, the run needed four local patches, and the flows and the app are not in the tenant yet. Gate: **8.5 minimum per category**.

## Environment constraint

The authoring environment had no PowerShell runtime, no Power Platform CLI and no network route to the tenant or to public package sources. The live run of 2026-12-22 was done by the operator on their own machine; its results are reported below as the operator stated them, without logs in this repository. Consequences, stated once for all categories:

- The `-DryRun` runs of the four scripts could not be executed. The scripts were checked for syntax with the tree-sitter PowerShell grammar (`tests/ps_syntax.mjs`; all four parse without errors, and the check reports an error for a deliberately broken file) and statically by the validator (parameters, DryRun exit before any connection, columns, choice values).
- `pac solution pack` and import, the flow import and the app build are pending live evidence. The template application and the security script ran live with local patches; a re-run of the committed versions is pending.

## Scores

| Category | Score | Evidence | Pending live evidence and closing test | Reason if below gate |
|---|---|---|---|---|
| Architecture | 8.6 | One source `tools/schema.py` generates 119 files (`tools/build.py`); the validator builds into a temporary folder, compares every generated file and confirms `git status` is unchanged (`tests/validate.py`). Three app builds, two flow variants with identical names and actions, plan file read by all scripts (`template/eelp-plan.json`). | Partly closed on 2026-12-22: on the reference site the template was applied and `Set-EELPSecurity.ps1` printed "Site is compliant", but only after four local patches. Remaining: re-run the committed `Update-EELPRelease.ps1`, `Deploy-EELP.ps1` and `Set-EELPSecurity.ps1` on a copy of the reference site without local changes; all three finish without errors and the Verification prints "Site is compliant". | |
| Data model | 8.5 | Content type IDs `0x0100`+32 hex and `0x010100`+32 hex with parent resolution and duplicate checks; reverting one ID to the `0x010000` form makes the validator fail with three errors. Ledger list and table with unique Idempotency Key and Dataverse alternate key, Balance Year whole number, Document URL hyperlink, amounts as number plus ISO currency code, audit columns, 14 Dataverse tables with option values, file columns, alternate keys and relationships (`dataverse/tables.json`, `dataverse/solution/Other/Solution.xml`). Migration of type and value changes for the deployed site (`scripts/Update-EELPRelease.ps1`). Own-item lists declare no unique columns (SharePoint forbids the combination, found live); the validator rejects any such declaration and the approval flows stop duplicate references instead (LV-21, EX-14, OB-08). | `pac solution pack --zipfile out/EELPCore.zip --folder dataverse/solution --packagetype Unmanaged`, then `pac solution import`; import completes without missing dependencies. `Update-EELPRelease.ps1` on a site copy converts the four column types and keeps every value (compare the CSV backup with the list). | At the gate, not above: Dataverse business rules are declared in `tables.json` and created manually; they are enforced in the app and the flows as well. Two data model defects (template element name, unique columns on own-item lists) were found only in the live run. |
| App UX | 8.6 | Eleven screens; every module has a create path and a decision path (validator check per module); approver read-only from Office 365 Users or the Approval Matrix, no editable approver input (validator check); no-manager block naming the HR mailbox from the environment variable; attachments with type check and receipt rule; draft-first submission; cancellation and reversal; Home (My workload) separated from the gated Operations overview; administration diagnostics (`app/app-spec.md`). | Build from `app/app-spec-sharepoint.md` in Power Apps Studio; run the 16 acceptance tests in section 9 of the specification. | |
| Fluent design | 8.5 | Token set, type scale, radius, elevation; 15 contrast pairs recomputed by the validator; 18 SVG icons bundled with exact media names, each marked as an EELP equivalent, MIT notice and replacement procedure (`app/media/NOTICE.md`); Creator Kit property mappings removed because they could not be confirmed against Microsoft documentation; visual checklist (`docs/visual-qa-checklist.md`). | Run `docs/visual-qa-checklist.md` sections 2 to 4 at 390, 800 and 1366 px with screenshots. | At the gate, not above: the icons are equivalents rather than the official set, and no visual review in Studio has taken place. |
| Responsive behavior | 8.5 | Container-only layout, breakpoints 640 and 1024, bottom bar limited to five primary items with the rest reachable from Common tasks, icon rail and labelled rail, `WrapCount` and width formulas per breakpoint, 44 px phone targets; validator checks the structure on every screen of all three builds. | `docs/visual-qa-checklist.md` section 1 at the three widths and in both orientations. | At the gate, not above: container wrap behaviour is verified structurally only. |
| Flow logic | 8.6 | Thirteen flows per data source: StartAndWaitForAnApproval with P7D timeout, no retry, reassignment disabled, escalation to the manager's manager, per-approver queue items, Finance second stage, per-currency receipt and Finance thresholds, server-side Get manager (V2) check with Error and audit note, Approval Matrix check, requester status changes only through EELP Request Action, ledger with exactly-once posting, reversal of the posted amount, single-writer concurrency 1, 3 day reminders and an integrity check in the maintenance flow (`flow/`). 89 scenarios executed against the generated JSON by `tests/flowsim.py` (the simulator rejects a SharePoint write without Title or a required column and an approval action that is not a webhook), including double run, failure after the ledger write, failure after the balance update, insufficient balance, reversal, escalation at 168 hours, reminder after 72 hours, tampering attempts, per-currency thresholds and duplicate references on own-item lists; four mutation self-tests prove the scenarios fail when a guard is removed (`flow/test-cases.json`). | Partly closed by the operator's live runs with locally patched definitions (section Live state). Remaining: re-import the regenerated definitions and repeat LV-01, LV-03, LV-04, LV-06, LV-08, LV-15, LV-22, EX-02, EX-04 and DA-01 with real accounts (`docs/flow-deployment-guide.md` section 10); confirm the operation identifiers listed in section 5. | |
| Documentation | 8.6 | README limits match the delivered state with evidence pointers (`README.md`); manual rewritten in formal Indonesian with one localisation rule, glossary and operations procedures (`MANUAL.md`); generated security model and lifecycle (`docs/security-model.md`, `docs/naming-conventions.md`); flow, Dataverse and visual guides (`docs/flow-deployment-guide.md`, `dataverse/migration-guide.md`). | A native-speaker reviewer in Human Resources confirms `MANUAL.md` sections 5 and 8 against the built app. | |
| Enterprise language | 8.5 | One lifecycle (Draft, Submitted, Approved, Rejected, Completed, Cancelled, Error) plus named module states; retired status values, retired display names, technical view names and retired labels are absent from every deliverable (validator grep; list in `docs/naming-conventions.md`); business view names; formal, action-oriented messages; currency and date rules; banned literal Indonesian terms absent and manual labels checked against the app (`docs/naming-conventions.md`, `MANUAL.md`). | Reviewer reads the notification catalogue and five screens in the built app against `docs/visual-qa-checklist.md` section 5. | At the gate, not above: no native-speaker review of the Indonesian manual yet. |

## Gate result

All eight categories are at or above 8.5 on the evidence available in the repository. Every category still depends on live execution for a score of 9 or more. Data model, Fluent design, Responsive behavior and Enterprise language sit exactly at the gate for the reasons in the last column.

## Live deployment of release 1.2 (2026-12-22)

Target: `https://2s57pg.sharepoint.com/sites/EELP`. Results as reported by the operator:

| Step | Result |
|---|---|
| Release 1.2 template | Applied, after defect 1 was patched locally |
| `Update-EELPRelease.ps1` backup | Failed with defect 2; patched locally |
| `Set-EELPSecurity.ps1` | Reached the verdict "Site is compliant", after defects 3 and 4 were patched locally. The site owner user remains on the department folders; this is accepted and is now listed by the script |
| Sample data | Imported |
| Flows | Imported later by the operator with local patches; see section Live state |
| EELP app | Screens still being built |

Defects found live and fixed in the repository. Each fix is in the generator or in the hand-written script, and the validator now fails if the defect returns (verified by reintroducing each defect in a scratch copy):

| # | Defect found live | Fix in the repository | Validator check |
|---|---|---|---|
| 1 | PnP rejected `template/eelp.pnp.xml` as not valid: `pnp:Security` contained `pnp:SiteSecurityPermissions`, which is the XSD type name, not an element | `tools/build_template.py` writes `pnp:Permissions`; template regenerated. `scripts/Deploy-EELP.ps1` rejects the old element offline and runs `Read-PnPSiteTemplate` before it connects; every release must pass this gate before deployment (`README.md`, `MANUAL.md` section 6) | `SiteSecurityPermissions` anywhere in the template fails; `pnp:Security` must hold exactly one `pnp:Permissions` after `pnp:SiteGroups`, with no element outside the schema; self-test with the old element; `Read-PnPSiteTemplate` must precede `Invoke-PnPSiteTemplate` |
| 2 | `Update-EELPRelease.ps1` backup failed with "Object reference not set to an instance of an object": `[pscustomobject]$_.FieldValues` passed lookup, user, URL and null values to `Export-Csv` | The script is hand-written (not generated). `ConvertTo-EELPBackupValue` and `ConvertTo-EELPBackupRow` convert every value to a string (lookup as `id;#value`, user as email, URL as `url, description`, dates as ISO 8601, arrays joined) before `Export-Csv` | Any `[pscustomobject]...FieldValues` cast or `FieldValues` on an `Export-Csv` line in any script fails; the update script must export only the converted rows |
| 3 | `Set-EELPSecurity.ps1` failed with "A list for which users can only view their own items cannot have fields that enforce unique values": `Deploy-EELP.ps1` had enforced unique Title on Leave Requests and Expense Claims | `tools/schema.py`: no unique Title on the own-item lists (New Hire Requests, Leave Requests, Expense Claims), plus a generator guard that refuses unique columns on any own-item list; unique columns remain on Leave Balances, Assets, Asset Assignments, Approval Matrix, Operations Counters and the ledger key. `Set-EELPSecurity.ps1` turns off unique enforcement on own-item lists before it sets ReadSecurity and WriteSecurity and reports any that remain; `Deploy-EELP.ps1` refuses to enforce them and indexes Title. Reference uniqueness on these lists is enforced by the app check and a new duplicate reference check in the leave, expense and onboarding approval flows (`docs/naming-conventions.md` section 5, `docs/security-model.md` section 5.1) | No own-item list may declare unique columns in the plan or the schema; unique enforcement must be turned off before ReadSecurity in the script; the three approval flows must run the duplicate reference check directly after `Mark_In_Review`; scenarios LV-21, EX-14 and OB-08 fail when the check is removed |
| 4 | `Set-EELPSecurity.ps1` called `Set-PnPFolderPermission -Group` for every unplanned folder principal; for a user this failed with "Group cannot be found" and stopped the run | The principal type decides: `-Group` for SharePoint groups, `-User` with the login name for users and security groups. Each removal is inside try/catch; a failure is logged, listed and counted as a difference without stopping the run. Site collection administrators (the site owner) stay on the folders and are listed under "Department folder principals not named in the plan" | Folder removals must use both `-Group` and `-User`, choose by `PrincipalType`, sit inside try/catch and be reported |

Not verified: the four repository fixes and the duplicate reference check have not run in the tenant. The duplicate reference check depends on the flows, which are not imported yet; until then, reference uniqueness on the three personal lists rests on the app check (which sees only the requester's own items) and the reference format (timestamp to the second plus four random digits).

## Live state (as reported by the operator)

Reported by the owner for the SharePoint variant, without run logs in this repository. The runs used flow definitions with local patches that were never committed; this revision reimplements those patches in `tools/build_flows.py` from the owner's brief. The regenerated definitions in `flow/` have not been re-imported, so the proof below applies to the patched definitions, not yet to the committed ones.

| Path | Live state |
|---|---|
| Leave approval, approve path | Proven live |
| Expense approval, approve path | Proven live |
| Onboarding approval | Submission reaches In Review and creates the Approval Queue item; the decision path is not reported |
| Document approval | Submission reaches In Review and creates the Approval Queue item; the decision path is not reported |
| Visitor host approval, host path | Proven live |
| Reject paths, timeout and escalation, Finance stage, cancellation and reversal, Operations Maintenance | Not reported as run live |
| Dataverse variant | Not run. Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. Smoke test: `docs/flow-deployment-guide.md` section 11 |
| App UX | The independent UX gate review (gate 9.0) has been published. The App UX score in this report remains the author's assessment and is not raised on that basis |

Asset smoke test (2026-12-22): in the live definition, `Update_Asset_Status` (EELP Asset Status Sync, update of an Assets item) filled Title from the trigger item, so asset `AST-0003` was renamed to the assignment reference `ASG-SMOKE`. The status Assigned was correct, but the assignment then went to Error. The committed generator already read Title from `Get_Asset`; the live definition was one of the uncommitted local patches. This revision hardens the generator and the checks so the defect cannot return:

| Layer | Change |
|---|---|
| Generator | `Update_Asset_Status` writes Title explicitly from `Get_Asset` (the asset row found by `EelpAssetTag`). `SP.update()` and `DV.update()` refuse, at build time, any update of another list than the trigger list whose Title expression contains the trigger Title |
| Validator | `check_target_titles`: an update on another list (SharePoint PatchItem/PatchFileItem `item/Title`, Dataverse UpdateRecord `item/eelp_name`) must not reference the trigger Title in any form; self-tests for both variants |
| Simulator | An update in a list-triggered run that changes the Title of an item in another list fails the action, as the live run did. Scenarios AS-06 (ASG-SMOKE assigns AST-0003: Title kept, Assigned, assignment Active) and AS-07 (then returned: asset still found, Available, no Error); self-test with the trigger Title reintroduced |

Audit: every update of another list than the trigger list in both variants (Approval Queue close and expire, Approval Queue reminder stamp, Assets, Leave Balances, Leave Requests from the ledger, Operations Counters, Onboarding Documents library file status, Document Approvals from the app, the maintenance integrity flags and redaction, Request Action) reads Title from the target item, the stored queue item, the loop item or a fixed counter name, or does not write it. None uses the trigger Title. Not verified live: the regenerated asset flow has not been re-imported.

Trigger timing: the SharePoint triggers poll, so a submission waits up to one polling interval of the flow owner's plan before it reaches In Review (`docs/flow-deployment-guide.md` section 8).

## Code and naming audit (8.3) findings and fixes

Each fix is in the generator (`tools/build_flows.py`, `tools/schema.py`, `tools/build_docs.py`, `tools/build_app_spec.py`) or in a hand-written file, and has a validator check. Each check was proven by reintroducing the defect in a scratch copy of the repository, regenerating, and running the validator: the unmodified copy passes, every mutated copy fails with the error shown.

| Finding | Fix | Validator check | Proof (defect reintroduced, validator error) |
|---|---|---|---|
| Update item (PatchItem) without Title and the required columns of the target list; values for Approval Queue, Assets, Leave Balances and Operations Counters taken from the trigger item of another list | `SP.update()` adds Title and every required column, read from a named source: the trigger item (only for the trigger list; the generator refuses any other list), a fresh Get item, the looped item, or explicit context. Queue items are closed with the values stored in `varQueueItems` at creation, the source module and stage of the action, and `eelp_AdministratorEmail` as the fallback mailbox. Writes after a 7 day wait re-read the item first. Applied Transaction Keys is never copied | Every SharePoint Create item and Update item carries Title and every required column; an Update item on another list must not copy a column from the trigger item; only `Update_Balance` writes Applied Transaction Keys; the simulator rejects incomplete writes | Completion removed from `SP.update()`: 783 errors, for example "Mark_In_Review: PatchItem on New Hire Requests lacks required field Title", and 100 failing scenarios. Asset update pointed at the trigger item: "Update_Asset_Status: PatchItem on Assets copies EelpAssetName from the trigger item of Asset Assignments", AS-01 fails. Escalation update pointed at the trigger item: LV-22 fails ("EelpLeaveStatus is 'Approved', expected 'Cancelled'") |
| Duplicate action name `Reset_Finance_Outcome` (expense approval) | Removed the outer reset; the Finance stage resets the outcome itself | Action names unique across the whole definition, nested scopes and both variants included | Outer reset restored: "action name Reset_Finance_Outcome is used 2 times" in both variants |
| Approval action typed `OpenApiConnection` with the `ApprovalCreationInput/` prefix | `start_approval()` writes `OpenApiConnectionWebhook` and `WebhookApprovalCreationInput/` | Approval type and parameter prefix; the simulator refuses any other shape | Type reverted: "StartAndWaitForAnApproval must have type OpenApiConnectionWebhook, found OpenApiConnection" (142 errors). Prefix reverted: "approval parameters must start with WebhookApprovalCreationInput/" (162 errors) |
| `createArray()` as the empty array, SharePoint and Dataverse | `json('[]')` everywhere (`EMPTY_ARRAY`) | `createArray()` without arguments fails in `flow/` and `dataverse/solution/` | Reverted: "uses createArray() without arguments" (28 errors across both variants and the solution copies) |
| Personal mailbox as fallback in the owner's local patches | Fallbacks use `eelp_AdministratorEmail` | No `@opzsi.com` literal, and no mailbox literal outside `example.com`, in `flow/` and `dataverse/solution/` | `ozi@opzsi.com` reintroduced as the submitter fallback: "contains a personal mailbox literal (@opzsi.com)" (25 errors) |
| Sample data without required columns | Scenario MT-02 completed (task category and assignee) | Every row in `scripts/Import-SampleData.ps1` and every stored row in `flow/test-cases.json` carries Title and the required columns | Host email removed from a sample visitor: "a Visitors row ('Eka Kurniawan') lacks required column(s) EelpHostEmail". Category removed from MT-02: "a Onboarding Tasks row (Role orientation plan) lacks required column(s) EelpTaskCategory, EelpAssignedToEmail" |
| Operations counters C01 to C12 | Business action names (`Count_Pending_Leave` and so on) generated from the `COUNTERS` table; per-counter actions kept, reason in `docs/flow-deployment-guide.md` section 12 | `Count_` actions equal the `COUNTERS` keys; each counts its row's list, column and value; each write carries the row's counter name; numbered names fail | Numbered keys restored: "counter actions ['C01', ...] differ from build_flows.COUNTERS" and "action Count_C01 uses a numbered counter name" (122 errors) |
| Two site columns displayed as Decision Comment; display names differing from internal names undocumented; `EelpTaskState` unexplained | `EelpApprovalComment` displayed as Approval Comment; field glossary generated from `NAME_EXCEPTIONS` (`docs/naming-conventions.md` section 7), including the `EelpTaskState` exception | Unique site column display names; every display name that differs from its internal name needs a `NAME_EXCEPTIONS` entry | Duplicate restored: "Site columns EelpApprovalComment, EelpManagerComment share the display name 'Decision Comment'". Glossary entry removed: "Column EelpDays is displayed as 'Working Days' without an entry in NAME_EXCEPTIONS" |
| Naming document examples not true to the code (`eelp_FinanceApprovalThreshold` does not exist; `varBpPhone`, `varSp` abbreviated) | Example `eelp_ExpenseThresholds` (the generator asserts it exists); product name EELP and app name EELP stated separately; `varBreakpointPhone`, `varBreakpointTablet`, `varSpacing` in all three app builds | The naming document is generated and compared; the app specification checks require the renamed variables | Covered by the regeneration comparison: a hand edit of `docs/naming-conventions.md` fails as a differing generated file |
| Build output and backups at risk of being committed | `.gitignore` covers `__pycache__/`, `*.pyc` and `eelp-backup*/`; none is tracked | No tracked `__pycache__`, `.pyc` or `eelp-backup` path; `.gitignore` must hold the three patterns | A `.pyc` added to the index: "tools/__pycache__/probe.cpython-311.pyc is tracked by git". Pattern removed: ".gitignore lacks eelp-backup*/" |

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
| 10 | Dashboard mixed purposes | My workload for all, Operations overview gated, counters maintained by a flow, one app name (EELP) | `flow/operations-maintenance.json` |
| 11 | Hard-coded year in a view | Balance Overview sorted by year; Balance Year whole number | `template/eelp.pnp.xml` |
| 12 | Icons not bundled, unconfirmed Creator Kit claims | 18 SVG equivalents with notice; property mappings removed; visual checklist | `app/media/NOTICE.md`, `docs/visual-qa-checklist.md` |
| 13 | Manual with literal translations | Manual rewritten; localisation rule; glossary; operations procedures | `MANUAL.md` |
| 14 | Inconsistent naming | Lifecycle, status renames with migration, Task Status, Document URL, business view names, Common tasks, no silent default, currency rule, reference collision handling | `docs/naming-conventions.md` |

## Pending live evidence

Each item has a closing test; none has been run from the authoring environment. The live results of 2026-12-22 are noted where they apply.

| Item | Closing test | Pass condition |
|---|---|---|
| Committed scripts after the live fixes | On a copy of the reference site, without local changes: `Deploy-EELP.ps1` (the `Read-PnPSiteTemplate` gate passes), `Update-EELPRelease.ps1` (CSV backups written for every original list), `Set-EELPSecurity.ps1` twice | No error; the folder exception list names only site collection administrators; the second security run reports zero changes and "Site is compliant" |
| Duplicate reference check | After the flow import, create two Leave Requests with the same reference as two different users | The second request has status Error with the duplicate reference audit note, no approval and no ledger entry |
| Script DryRun | `pwsh ./scripts/<script>.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId <id> -DryRun` for each of the four scripts | Each prints its plan and ends with "Dry run complete. No connection was made" |
| Release update | `Update-EELPRelease.ps1`, then `Deploy-EELP.ps1` on a copy of the reference site | Column types converted, values preserved against the CSV backup, template applied, all lists verified. Applied live on 2026-12-22 with local patches; re-run of the committed versions pending |
| Security | `Set-EELPSecurity.ps1` twice | Second run reports zero changes and "Site is compliant". First run reached "Site is compliant" live on 2026-12-22 with local patches |
| Solution | `pac solution pack` and `pac solution import` (`dataverse/migration-guide.md` section 5) | Import without missing dependencies |
| Flows | Scenarios listed under Flow logic, with real accounts | Items match the expectations in `flow/test-cases.json` |
| App | Build in Studio, acceptance tests, `docs/visual-qa-checklist.md` | All tests pass at three widths |
