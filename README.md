# EELP: Enterprise Employee Lifecycle Platform

EELP is a Microsoft 365 reference solution for the employee lifecycle, built on four services only: **Power Apps**, **Power Automate**, **SharePoint Online** and **Dataverse**. No SPFx: the solution contains no SharePoint Framework code. The canvas app is **EELP**.

SharePoint is the default data source and the only one covered by release claims. Dataverse has its own app build, flow variants and solution source. **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** No Dataverse artefact has run in a tenant; the smoke test is in `docs/flow-deployment-guide.md` section 11. All data in this repository is synthetic; no secret or credential is stored.

Reference site (example value): `https://2s57pg.sharepoint.com/sites/EELP`. Release 1.2 was applied there on 2026-12-22 with `scripts/Update-EELPRelease.ps1`, `scripts/Deploy-EELP.ps1` and `scripts/Set-EELPSecurity.ps1`, and sample data was imported. Four defects found during that deployment are fixed in this repository (`docs/qa-report.md`, section Live deployment of release 1.2).

## Release 1.3 status: specification ready, live app not yet updated

Release 1.3 turns the app specification into an enterprise workspace. It is a **specification in this repository**; the live app has not changed.

| Item | State |
|---|---|
| Live canvas app | EELP, app ID `bfcd97d9-68e8-4eea-a0e3-43d2a4d5515e`, environment `Default-f036fafc-8f94-4bf2-be83-7358053ccf04`. It runs the release 1.2 build with six screens (Home, Operations overview, New leave request, My requests, Expense claim, Approvals). Onboarding, Assets, Visitors and Documents screens are missing there, although their SharePoint data and flows exist. |
| Release 1.3 specification | 19 screens in `app/app-spec-sharepoint.md` (and the Dataverse and combined builds): application shell, role-based home, My work, approvals inbox, operable grids, KPI drill-down, record detail with audit timeline, onboarding pipeline and journey, asset register, visitor console, document register with acknowledgement, administration. |
| Canvas source | `app/src/`: `App.pa.yaml` and one Power Apps YAML file per screen with every property and formula; procedure in `app/src/README.md`. `app/src/paste/`: the paste-ready variant for the live app as it is today (no media files, no theme variables, no App.OnStart, classic controls, command bar from 900 px with a phone command row); steps in `app/src/paste/README.md`. Neither is an `.msapp`: no supported tool packs this format into an app. Neither has been pasted into Studio by the authoring environment. |
| Download package | `dist/EELP-Flows-SharePoint_1_3_0_0.zip`: unmanaged solution with the 13 SharePoint flows, connection references and environment variables (generated, never imported). No `.msapp`: no supported tool builds one from source, and its data source definitions are tenant metadata; evidence, import steps and risks in `dist/README.md`. |
| Next step | Somebody builds the specification into the live app in Power Apps Studio, in the order of `docs/studio-build-checklist.md`, and re-imports the changed flows. Nothing is published automatically. |
| Flows | Changed: the five approval flows record decisions on the Approval Queue instead of waiting on Microsoft Approvals (section In-app decisions), and EELP Operations Maintenance skips reminders for tasks with a requested decision. The four Power Apps flows are unchanged. Not yet imported into the tenant. |
| Data | One new list, Document Acknowledgements (column `Acknowledged On`), and two new Approval Queue columns, Requested Decision and Delegate Email (Decision Comment, Decision By, Decision On and Audit Note are added to the queue). Approvers get Contribute on their own queue item; EELP HR becomes EELP Records Manager on Approval Queue. `scripts/Deploy-EELP.ps1` (template) creates the columns and `scripts/Set-EELPSecurity.ps1` applies the permissions. |

## Architecture

```
  Employees, managers, HR, Finance, administrators (phone, tablet, desktop)
                                  |
          +-----------------------v------------------------+
          |  EELP (Power Apps canvas app, 19 screens)      |
          |  Shell: header, breadcrumb, command bar, left  |
          |  navigation, right detail panel, day and night |
          |  Home (role-based) | My work | Approvals inbox |
          |  Leave | Expenses | Onboarding (pipeline,      |
          |  journey) | Assets | Visitors | Documents      |
          |  Record detail with audit timeline             |
          |  Operations overview (drill-down) | Admin      |
          |  Screens bind collections only                 |
          +-----+---------------------------+--------------+
                | loader and creates        | EELPGetUserContext, EELPAttachFile, EELPRequestAction, EELPSubmitDocument
   +------------v-----------+   +-----------v--------------------------------------+
   | SharePoint (default)   |   | Power Automate (13 flows per data source)        |
   | 14 lists, 1 library    |<--| Decisions on the Approval Queue: 15 minute poll,  |
   | groups, own-item rules |   |   editor check, 7 day deadline, escalation,       |
   |                        |   |   Finance stage                                   |
   | unique item grants     |   | Ledger posting: exactly-once balance changes      |
   +------------------------+   | Server-side manager, matrix, receipt checks       |
   | Dataverse (alternative)|<--| Maintenance: reminders, integrity, counters       |
   | 15 tables, 5 roles     |   +---------------------------------------------------+
   +------------------------+         Office 365 Users (Get manager V2), Outlook
```

One source, `tools/schema.py` with the app model in `tools/app_*.py`, generates the PnP template, the deployment and security plan, the Dataverse model and solution source, both flow variants, three app specifications, the Fluent design tokens (`app/theme/fluent-tokens.json`), the icon files, the security model, the naming and lifecycle document, the app flow wiring, the Studio build checklist and the flow test scenarios (`python3 tools/build.py`). Generated files are never edited by hand.

## App structure (release 1.3)

| Capability | How the specification implements it |
|---|---|
| Application shell | Every screen: header (screen icon, app name, title, day and night switch, user and home role), command bar with breadcrumb `Home / section / page`, screen commands and Refresh, left navigation with sections for every permitted module, right detail panel on list screens, phone bottom navigation. Fluent tokens for day and night in `app/theme/fluent-tokens.json`; 36 icons, each with a day and a night drawing. |
| Role-based home | EELP Get User Context sets the roles; Home shows Employee, Manager or Human Resources tiles (chips switch when a user holds several roles). Every tile opens a filtered list. |
| KPI drill-down | Every Operations overview figure (12 counters) opens its list with a saved view and a filter chip preselected (specification section 8.3). |
| Approvals inbox | Approval Queue for the approver, and every open or expired task for EELP HR and EELP Administrators; service-level pills (overdue, due today, due soon, on track, decision pending), KPI tiles, chips by service level and module; approve, reject with a required reason, delegate to a colleague; bulk approve, bulk reject with one reason and bulk delegate to one colleague; bulk email; detail panel; record with decision timeline. |
| Operable grids | Every list screen: saved views by role, search, filter chips with counts, sort, record count, status pills, row selection with bulk actions, column header, empty, loading and error states. |
| Record detail | One screen for every module with tabs Overview (next step, key facts), Details (every field), Timeline (creation, approval tasks, decisions, reception and assignment events, flow processing notes) and Related (approval tasks, tasks, versions, assignments, balance transactions). |
| Onboarding | Pipeline by journey phase (preboarding, day 1, week 1, first 30 days, days 31 to 90); journey detail with milestones to day 90 and the checklist by owner team (IT, HR, Facilities, Manager); task status updates and bulk completion. |
| Assets | My assets, asset register, assignment history; assign, return with condition, report lost; record with assignment timeline. |
| Visitors | Today console (expected, on site, departed, awaiting host), pre-registration, check in with badge, check out, bulk check out, cancellation. |
| Documents | Register with version, expiry status (valid, expiring within 30 days, expired), read-and-acknowledge per version, bulk acknowledgement, new version from an approved or rejected document, versions in the record detail. |
| My work | One list of the user's requests, tasks, approvals, hosted visitors, assets and documents to acknowledge; Open goes to the module list filtered to the reference. |
| Administration | Data source, release, last load and its duration, theme and breakpoint, roles, home role, and the row count of every collection against the 2000 row limit. |

Every module has a list, a record detail and a form (specification section 8.1); the validator fails when one is missing.

## In-app decisions (Approval Queue)

| Step | Who | What happens |
|---|---|---|
| Request | Approval flow | One Approval Queue item per approver, Contribute on it, Decision requested email with the app link, 7 day deadline |
| Decide | Approver, delegate, EELP HR or EELP Administrators, in the app | Fresh read of the item (refused when closed, pending or not the user's); Approve, Reject (reason required) or Delegate (colleague from the directory, not the user, not the submitter) writes Requested Decision, Decision Comment and Delegate Email; bulk approve and bulk reject repeat the checks per row and report skipped and failed rows |
| Apply | Approval flow, every 15 minutes | Checks the Editor of the item (set by SharePoint, not by the user) against the approver or delegate, EELP HR and EELP Administrators; requires the reason; validates the delegate; applies the first valid decision; refuses the rest with an audit note and an email to the requester and EELP Administrators |
| Close | Approval flow | Queue items Approved, Rejected or Expired (then escalation); request updated and the requester emailed as before; later requests on closed items are ignored |

Why polling: the approval runs must continue inside their own stage logic (escalation, Finance second stage, balance posting); an Until loop with a 15 minute Wait is a supported Power Automate pattern that keeps that logic in one run, at the cost of up to 15 minutes latency and about 96 actions per waiting decision per day (see Limits). Scenarios QD-01 to QD-11 and validator self-tests cover the path.

## Modules

| Module | Data | App | Flows |
|---|---|---|---|
| Employee Onboarding | New Hire Requests, Onboarding Tasks, Onboarding Documents (department folders) | Onboarding (pipeline), New hire request, Onboarding journey | EELP Onboarding Approval, EELP Operations Maintenance (completion) |
| Leave Management | Leave Requests (attachments), Leave Balances, Leave Balance Transactions (ledger) | Leave register, New leave request | EELP Leave Approval, EELP Leave Balance Posting |
| Expense Claim | Expense Claims (attachments) | Expense register, Expense claim | EELP Expense Approval, EELP Attach File |
| Asset Management | Assets, Asset Assignments | Assets (my assets, register, assignments), Asset assignment | EELP Asset Status Sync |
| Visitor Management | Visitors (privacy, badge, arrival, departure, retention) | Visitors console, Visitor registration | EELP Visitor Host Approval, maintenance (redaction) |
| Document Approval | Document Approvals, Approval Matrix, Onboarding Documents, Document Acknowledgements | Documents register, Document submission | EELP Submit Document, EELP Document Approval |
| Approvals | Approval Queue | Approvals inbox | All approval flows |
| Operations | Operations Counters | Operations overview (drill-down) | EELP Operations Maintenance |

## Repository layout

| Path | Content |
|---|---|
| `tools/` | `schema.py` (single source), generators, `flow_tests.py` (scenario definitions) |
| `template/` | `eelp.pnp.xml` (PnP template, SITEPAGEPUBLISHING#0), `eelp-plan.json` (plan read by the scripts) |
| `scripts/` | `Update-EELPRelease.ps1`, `Deploy-EELP.ps1`, `Set-EELPSecurity.ps1`, `Import-SampleData.ps1` (all `-SiteUrl -ClientId -DryRun`); `Reset-EELPDemoData.ps1` (demo sites only, dry run unless `-Apply`, started by `tools/demo_reset.py`) |
| `flow/`, `flow/dataverse/` | Thirteen flows per data source, `environment-variables.json`, `test-cases.json` (116 scenarios) |
| `app/` | `app-spec.md` (combined), `app-spec-sharepoint.md`, `app-spec-dataverse.md`, `theme/fluent-tokens.json` (day and night tokens), `media/` (36 icons in 72 day and night files, `NOTICE.md`) |
| `dataverse/` | `tables.json`, `mapping.csv`, `security-roles.json`, `solution/` (pack-ready source), `migration-guide.md` |
| `docs/` | `security-model.md`, `naming-conventions.md`, `app-flow-wiring.md`, `studio-build-checklist.md` (generated), `flow-deployment-guide.md`, `visual-qa-checklist.md`, `qa-report.md` |
| `tests/` | `validate.py`, `flowsim.py` (workflow simulator), `app_scenarios.py` and `app_scenarios.json` (app persona simulator), `ps_syntax.mjs` (PowerShell syntax check), `test_deployment_settings.py`, `test_packaging_guards.py`, `test_demo_reset.py`, `test_packaging_docs.py`, `test_acceptance.py` (packaging tests), `fixtures/` (synthetic checker and acceptance inputs) |
| `packaging/` | Deployment settings templates for the SharePoint and Dataverse data sources (written by `tools/deployment_settings.py`), the pilot acceptance checklist and its blank results form (written by `tools/acceptance_check.py`); outside the generated paths of `tools/build.py` |
| `MANUAL.md` | User and administrator manual in Bahasa Indonesia |

## Data source and licensing

| Build | Specification | Licensing |
|---|---|---|
| SharePoint (default) | `app/app-spec-sharepoint.md` | Standard connectors; included with Microsoft 365 for app users |
| Dataverse | `app/app-spec-dataverse.md` | Premium: every app user needs Power Apps Premium or a per-app licence |
| Switchable | `app/app-spec.md`, `varDataSource` in `App.OnStart` | Premium as soon as Dataverse tables are in the app, even while SharePoint is selected |

Screens, controls, collections and validation are identical in all three builds; only the loaders and the write formulas differ. Flow display names are identical on both data sources, so the app's flow calls do not change. Migration: `dataverse/migration-guide.md`.

## Security

Five SharePoint groups (EELP Employees, Managers, HR, Finance, Administrators), two custom permission levels (requesters may create and read their own items but not edit them), broken inheritance on every list with a per-list matrix, own-item settings on personal lists, unique item grants for approvers and assignees, and unique permissions on department folders. Dataverse uses five security roles with a privilege matrix. Approvers are never typed by users: the directory manager comes from Office 365 Users and is re-checked by each flow; document approvers come from the Approval Matrix. Details and scale limits: `docs/security-model.md`.

## App flow wiring (child flows)

The canvas app calls four Power Automate flows with the Power Apps trigger. `docs/app-flow-wiring.md` is generated from the app model and lists every call site (screen, flow, trigger control, formula location, parameters, result check, success and failure behaviour) and, for every screen, which flows it calls and why it does not need the others.

| Flow | Called from | What the app does with the result |
|---|---|---|
| EELP Get User Context | `App.OnStart`; Refresh (`btnRefresh_<suffix>` on every screen) while the roles are unconfirmed | Sets the role variables that choose the home role, the navigation, the saved views, the organisation collections and the reception actions, and the configuration (HR mailbox, approvals link, expense thresholds, attachment size). On an error or status Error no role is granted and Home shows the reason. |
| EELP Request Action | Submit on New leave request, Expense claim and New hire request; Submit draft and Cancel on the Leave, Expense and Onboarding registers; Cancel visit on Visitors; Cancel of the new draft when its file is refused | Changes Draft to Submitted or a request to Cancelled after the server checks ownership and the transition. On a refusal or error the draft is kept, listed with Submit draft, and the form keeps its entries. Submit draft repeats the form checks that still apply (start date, overlap, 90 day limit). |
| EELP Attach File | Submit on New leave request and Expense claim, when a file is attached | Stores the file on the caller's draft and returns the stored file name. When the file is refused, the new draft is cancelled through Request Action, nothing is submitted, and the form keeps its entries. |
| EELP Submit Document | Submit for approval on Document submission (new documents and new versions) | Stores the document in the department folder, links it, and changes Draft to Submitted. On a refusal or error the item stays Draft and the form keeps its entries. |

Every call is wrapped in `IfError` and its `status` is tested. The validator (section 5b of `tests/validate.py`) parses the three app specifications and fails on a missing, unwrapped, unreachable or wrongly parameterised call, on a Submit or Cancel button or an attachments control without its flow, on a request created in a status other than Draft where a flow submits it, and on any difference between the specifications and `docs/app-flow-wiring.md`. Mutation self-tests in the same section break the wiring on purpose (call removed, `IfError` removed, unknown list, list that does not match the gallery, wrong action, missing parameter, fallback record without a response key, status changed, request created as Submitted, failure branch that clears the form, error label hidden, matrix row changed, scenario parameter changed) and fail the run unless the expected error appears.

Onboarding files: New Hire Requests has no attachments, so EELP Attach File refuses it (scenario AT-07). The documents an onboarding needs, for example the employment contract, are submitted on Documents through EELP Submit Document into the department folder of Onboarding Documents.

Run the checks locally (Python 3.11, no tenant access needed):

```
python3 tools/build.py                   # regenerate every generated file after a change in tools/
python3 tests/run_flow_scenarios.py      # flow simulator: every scenario in flow/test-cases.json
python3 tests/app_scenarios.py           # app persona simulator: every persona in tests/app_scenarios.json
python3 tests/validate.py                # full validation, ends with PASSED
python3 tests/test_deployment_settings.py   # deployment settings checker and templates
python3 tests/test_packaging_guards.py      # deployment guard and solution checker gate
python3 tests/test_demo_reset.py           # demo data reset safeguards
python3 tests/test_packaging_docs.py        # packaging documents and screenshots
python3 tests/test_acceptance.py            # pilot acceptance checklist and its offline checker
```

Named end-to-end scenarios (state asserted after every step):

| Scenario | Steps |
|---|---|
| E2E-OB-01 Onboarding full approval | Get User Context (hiring manager, `ismanager` true); new hire request saved as Draft (the approval does not start); Request Action Submit (Submitted); Attach File on the new hire request is refused (Denied, no attachment); Onboarding Approval approved by the directory manager (Approved, five tasks); the employment contract saved as a Draft document and sent with Submit Document (stored in the Finance folder with HR-only permissions, Submitted); Document Approval approved (request and library file Approved); Operations Maintenance leaves the request Approved while a task is open and sets Completed when every task is closed |
| E2E-OPS-01 Operations maintenance success | Get User Context (employee); expense claim saved as Draft; Attach File stores the receipt as evidence (Stored, still Draft); Request Action Submit (Submitted); a policy document sent with Submit Document (Submitted); Operations Maintenance counts one claim and one document awaiting decision and completes an onboarding request whose tasks are closed; Get User Context (HR, Operations overview allowed); expense and document approved; Operations Maintenance counts zero awaiting decision and one claim awaiting payment, flags nothing, and every run succeeds |
| E2E-LV-01 Leave submit and cancel | Get User Context; leave saved as Draft; Attach File; Request Action Submit; approval and ledger deduction; Request Action Cancel; one reversal restores the balance |

There is no maintenance request entity in EELP: EELP Operations Maintenance is the scheduled flow that counts, verifies and completes the work the app submits, which is what E2E-OPS-01 exercises. Failure paths per flow: UC-03 (Get User Context), RA-10 (Request Action), AT-06 (Attach File), SD-05 (Submit Document); refused file followed by the cancellation of the new draft: AT-08; cancellation: RA-03, RA-06, RA-08, RA-09, RA-11, E2E-LV-01, and OB-09 and VS-06 (cancelled while the approval is open, so the decision is not applied).

## Deployment

Prerequisites: PowerShell 7, `PnP.PowerShell`, a site you own, an Entra ID app registration (public client, delegated SharePoint permissions) passed as `-ClientId`, and a Power Platform environment with Dataverse for Approvals.

1. `python3 tests/validate.py` must print `PASSED`.
1. Every release must pass the PnP schema gate before it is deployed: `Read-PnPSiteTemplate -Path ./template/eelp.pnp.xml` must load the template without an error. `Deploy-EELP.ps1` runs this gate itself before it connects and stops if the template is rejected or `PnP.PowerShell` is missing (the validator checks element names offline, but only PnP itself validates against the full schema).
2. Existing release 1.0 site: `./scripts/Update-EELPRelease.ps1 -SiteUrl <url> -ClientId <id> -DryRun`, then without `-DryRun` (backs up to CSV, converts column types, replaces retired values, renames views).
3. `./scripts/Deploy-EELP.ps1 -SiteUrl <url> -ClientId <id> -DryRun`, then without `-DryRun`.
4. `./scripts/Set-EELPSecurity.ps1 -SiteUrl <url> -ClientId <id> -DryRun`, then without `-DryRun` (idempotent, ends with a verification).
5. Optional: `./scripts/Import-SampleData.ps1 ... -DemoUserEmail <you> -DemoManagerEmail <your manager> -DemoDirectorEmail <their manager>`.
6. Import the flows following `docs/flow-deployment-guide.md`.
7. Build or update EELP from `app/app-spec-sharepoint.md` in the order of `docs/studio-build-checklist.md` (live app `bfcd97d9-68e8-4eea-a0e3-43d2a4d5515e`), import `app/media/`, run `docs/visual-qa-checklist.md`, publish.

## Packaging

EELP is delivered as a fixed-price implementation pilot into the client's own tenant, not as a hosted service. The packaging pack describes what ships and holds the per-client configuration contract:

| Document or file | Content |
|---|---|
| `docs/packaging-inventory.md` | Every component (app, 13 flows per data source, lists and library, groups, Dataverse tables and roles, environment variables, connection references, template, scripts, sample data), each marked ships, spec-only or owner-export-needed; prerequisites; licensing notes; the deployment settings contract |
| `packaging/deployment-settings.template.json` | Deployment settings template, SharePoint data source (fill-in tokens only, no secret, no tenant value) |
| `packaging/deployment-settings.dataverse.template.json` | The same for the Dataverse data source (experimental) |
| `tools/deployment_settings.py` | `check <file>` validates a filled settings file against the contract derived from `tools/schema.py`; `template` rewrites the templates |
| `tests/test_deployment_settings.py` | Checker tests, including failure cases; run in CI |
| `docs/PACKAGING-MANUAL-ID.md` | Implementer manual in Bahasa Indonesia, complete (sections 1 to 17 with a table of contents: the pack, prerequisites, configuration contract, install, upgrade, rollback, solution strategy, checker, roles, troubleshooting, pilot acceptance, handover and support, questions, demo environment, owner steps, glossary) |
| `docs/packaging-deployment-runbook.md` | Install, upgrade and rollback runbook: preflight, backups before any change, decision points, smoke checklist, failure recovery |
| `tools/deployment_guard.py` | Plans and runs install, upgrade and rollback; dry run by default, `--apply` only after the environment display name is typed; refuses unfilled or example settings |
| `docs/packaging-solution-strategy.md` | Managed and unmanaged use, versioning rules (release 1.2 baseline `439f554`), solution checker commands and pass or fail criteria |
| `tools/solution_checker_gate.py` | Classifies solution checker output (SARIF, zip of SARIF, CSV) offline: exit 0 pass, 1 fail, 2 unusable |
| `docs/packaging-access-matrix.md` | Platform roles, SharePoint groups and Dataverse roles for a client install, separation of duties, guest stance |
| `docs/packaging-troubleshooting.md` | Symptom, likely cause, check and fix for install and upgrade problems |
| `tests/test_packaging_guards.py` | Guard and gate tests (dry run executes nothing, wrong confirmation aborts, settings refusal, checker edge cases); run in CI |
| `docs/packaging-demo.md` | Demo environment prerequisites and setup order, seed data inventory (24 rows in 11 lists), demo data reset plan and its safeguards |
| `tools/demo_reset.py`, `scripts/Reset-EELPDemoData.ps1` | Demo data reset: dry run by default, `--apply` only after `RESET <environment display name>` is typed; refuses production names (`prod`, `live`, `prd`), names without a demo word, the default environment and Dataverse |
| `tests/test_demo_reset.py` | Demo reset tests (production and ambiguous names refused, wrong confirmation, dry run without mutation, plan order, script parity); run in CI |
| `docs/packaging-owner-checklist.md` | Every step only the owner can do in a tenant (managed export, live solution checker, connections, variables, groups and roles, import into a clean demo environment, smoke sign-off, artefact storage), with clicks, commands and evidence; none done yet |
| `docs/packaging-qa-report.md` | What was verified offline (suites and counts), CI, secret and tenant-ID scan of the packaging changes, known gaps, readiness verdict |
| `docs/screenshots/` | PNG screenshots of real offline packaging output on synthetic inputs (overview, settings check pass and fail, checker gate on synthetic fixtures, guard and demo reset dry runs); captions in `docs/screenshots/README.md` |
| `tests/test_packaging_docs.py` | Manual table of contents, owner checklist flags, screenshot files; run in CI |
| `docs/packaging-acceptance.md` | Pilot acceptance test pack: 46 items (42 required) in six groups (install, configuration, access and roles, smoke and acceptance paths for leave, expense and document, demo and test data, handover), each with criterion, how to verify, evidence, responsibility (owner, implementer, client) and states pass, fail, blocked |
| `packaging/acceptance-checklist.json`, `packaging/acceptance-results.template.json` | The same checklist, machine-readable, and the blank results form a client copy is filled from (outside the repository) |
| `tools/acceptance_check.py` | `check <form>` validates a filled results form offline: exit 0 passed, 1 failed, 2 incomplete (blank, blocked, missing or a broken filling rule), 3 malformed; `--summary-out` writes the verdict, counts and SHA-256 |
| `tests/test_acceptance.py`, `tests/fixtures/acceptance/` | Checklist derivation, generated files, every verdict and malformed input, on clearly labelled synthetic forms; run in CI |
| `docs/packaging-pilot-scope.md` | Fixed-price pilot scope template (in and out of scope, assumptions, client responsibilities, prerequisites, stated limits, change requests, support, acceptance sign-off; price left to the owner) and handover note template; a template only, not an offer |

State of the pack, proven offline: the settings checker, the deployment guard, the solution checker gate and the demo reset pass their offline tests on synthetic inputs, also in CI (`docs/packaging-qa-report.md`). Not run live: no managed solution has been exported from a live tenant, nothing was installed in a tenant while the pack was prepared, solution checker has not been run against a real solution, the guard and the runbook have not been executed against a tenant, and the Dataverse variant stays experimental. A managed solution with the app, the SharePoint flows, the environment variable definitions and the connection references is owner-export-needed (`docs/packaging-inventory.md` section 8).

## Evidence

`python3 tests/validate.py` regenerates everything into a temporary folder and compares it with the repository (it never writes into the repository and confirms that `git status` is unchanged). It then checks:

| Area | What is checked | Where |
|---|---|---|
| Template | PnP element names (no `SiteSecurityPermissions`; `pnp:Security` holds one `pnp:Permissions`), content type ID structure (`0x01`+`00`+32 hex, `0x0101`+`00`+32 hex, parents resolve, no duplicates, self-test with a reverted ID), FieldRef rules, attachments on exactly Leave Requests and Expense Claims, no literal year and no technical names in views, groups and list security, folder security, unchanged list URLs | `template/eelp.pnp.xml` |
| Security | Matrix in `docs/security-model.md` equals the template for all 14 lists and the library; no own-item list declares a unique column | `docs/security-model.md` |
| Dataverse | Parity with the lists, option values, alternate keys including the ledger key, file columns, well-formed solution XML, root components, role XML against the privilege matrix | `dataverse/` |
| Flows | No Microsoft Approvals action; every approval stage polls the Approval Queue (Until with a 15 minute Wait, deadline, count limit) with the editor authorisation, reason, delegate and already-decided checks and the decision, delegation and refusal notifications; 3 day reminder, escalation, queue and Contribute approver grant, audit fields, server-side manager and matrix checks, receipt checks, ledger guards, concurrency 1, retry policy, environment variables, SharePoint and Dataverse parity; unique action names; Title and every required column on each SharePoint Create item and Update item, never copied blindly from another list's trigger item; approval actions of type `OpenApiConnectionWebhook` with the `WebhookApprovalCreationInput/` prefix; no `createArray()`; no mailbox literal outside `example.com`; operations counters generated from one table | `flow/` |
| Flow behaviour | 116 scenarios executed by `tests/flowsim.py` against the generated definitions, including the end-to-end scenarios E2E-OB-01, E2E-OPS-01 and E2E-LV-01 with an assert after every step and a failure path per Power Apps flow, plus eight mutation self-tests | `flow/test-cases.json` |
| App flow wiring | Get User Context on start with every response key read and every derived variable used; parameters, `IfError` and result check of every call against the flow definitions; no dead calls; Submit and Cancel buttons and attachments controls wired to their flows; requests created as Draft where a flow submits them; wiring matrix and coverage table equal to the specifications; end-to-end scenarios call the flows with the app's parameters; mutation self-tests for each rule | `app/`, `docs/app-flow-wiring.md` |
| App | Zero Dataverse references in the SharePoint build and zero SharePoint references in the Dataverse build, screens bind collections, no editable manager or approver input, no-manager block with the HR mailbox, attachment rules, create and decision path per module, Operations overview gate, labels, currency rule, contrast ratios for day and night, accessibility tables | `app/` |
| App structure | Shell on every screen (header, breadcrumb, command bar, day and night switch, refresh, navigation); every image with a night drawing and every button with an icon; every module with list, detail and form; every list screen with saved views and an operable grid (search, chips, sort, pill, count, empty, loading and error states) and a detail panel; record detail tabs and timeline; approvals inbox on the Approval Queue with service-level pills and row selection; every operations figure and home tile drilled down to an existing screen, view and chip that its audience can use; tokens equal to `app/theme/fluent-tokens.json`; four mutation self-tests | `app/` |
| Paste-ready canvas source | No media name, no `varTheme`, `varSpacing`, `varDark` or breakpoint variable, no Image control; classic controls only (Attachments on the three upload forms excepted); navigation shell, command bar `App.Width >= 900` and phone command row on every screen; start-up once on `scrHome`, other screens wait for it; record tabs and timeline, home role sections, approvals decision and bulk controls, chips and row check boxes kept; every referenced control defined; YAML parse; four mutation self-tests | `app/src/paste/` |
| Canvas source | One Power Apps YAML file per screen with exactly the controls of the specification, every property present, every formula starting with `=`, App.OnStart identical to the specification, and a YAML parse of every file (js-yaml, when available) | `app/src/` |
| App decisions | Approve, Approve in the row, Reject, Delegate, Approve selected and Reject selected write Requested Decision on the Approval Queue after a fresh read with the authorisation, already-decided and pending guards; reason required to reject; delegate from the directory, not the user or the submitter; Decision pending pill; no Microsoft Approvals link; two mutation self-tests | `app/` |
| App personas | 6 personas (employee, manager, EELP HR, EELP Finance, EELP Administrators, user context failure) evaluated against the role gates of the three specifications: navigation, home roles, saved views, default views, visible figures, drill-down reachability and screen guards | `tests/app_scenarios.json` |
| Icons | 36 icons, each a valid 24 x 24 SVG day and night file matching the registry, not-official statement, MIT notice | `app/media/` |
| Wording | No retired status values, retired display names, technical view names or retired labels in any deliverable (list in `docs/naming-conventions.md` section 1); no banned literal terms in the manual; glossary use; manual UI labels exist in the app | `MANUAL.md`, `docs/` |
| Scripts | Parameters, DryRun exit before connecting, no secrets, known columns, choice values and every required column in sample data, PowerShell syntax (tree-sitter grammar), no unconverted `FieldValues` in CSV exports, `Read-PnPSiteTemplate` before `Invoke-PnPSiteTemplate`, unique enforcement turned off on own-item lists before own-item settings, folder principals removed by type inside try/catch | `scripts/` |

Scores and the evidence per category: `docs/qa-report.md`.

## Limits

- **Partly executed live.** On 2026-12-22 the release 1.2 template was applied to the reference site, `Set-EELPSecurity.ps1` reached the compliant verdict and the sample data was imported, after four defects were patched locally on the operator's machine. The operator has since run the SharePoint flows live with further local patches to the flow definitions: the leave and expense approve paths, the onboarding and document submissions up to In Review with their Approval Queue items, and the visitor host path. Those patched definitions are not in this repository; the generator now implements the same fixes (`docs/qa-report.md`, section Live state), and the regenerated definitions have not yet been re-imported. The Dataverse variant, the solution pack and import are still pending. The authoring environment itself has no PowerShell and no tenant access.
- **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** It passes the static checks only (app build, flows, solution source); nothing in it has run in a tenant. Smoke test: `docs/flow-deployment-guide.md` section 11.
- Personal lists (Leave Requests, Expense Claims, New Hire Requests) cannot enforce unique references in SharePoint, because SharePoint forbids unique columns on lists with own-item settings. The app check and the duplicate reference check in the approval flows enforce it instead: a second item with an existing reference stops with Error before approval. If both items are processed at the same moment, both stop with Error; neither is approved.
- The flow simulator executes the generated definitions against mocks. It does not prove connector operation identifiers or parameter names, OData beyond the forms used, polling latency (`docs/flow-deployment-guide.md` section 8) or platform retry behaviour.
- The canvas app is delivered as a build specification, not as an `.msapp` file. Formulas are checked for names, structure and brackets and the role gates by the persona simulator; they are not executed in Power Apps Studio. The live app still runs the release 1.2 build until it is rebuilt in Studio (`docs/studio-build-checklist.md`).
- In-app decisions take up to 15 minutes to reach the request (poll interval). Each waiting decision costs about 96 flow actions per day; with the Microsoft 365 per-user limit of 6,000 Power Platform requests per day the service account supports about 50 decisions waiting at the same time; a Power Automate Premium licence for the flow owner raises the limit. Outlook and Teams actionable approvals are no longer offered; approvers receive an email with the app link.
- The flows authorise a decision by the Editor of the queue item. A flow change to the item between the user's write and the next poll makes the Editor the service account, so the request is refused and the user decides again (the reminder skips items with a requested decision to avoid this). Approvers hold Contribute on their own task item and could change its other columns outside the app; the flows read only the three decision columns.
- The new approval flows and the Approval Queue changes have run only in the simulator; they have not been imported into the tenant.
- Acknowledgement covers documents the user can read: own submissions, and every document for EELP HR and EELP Administrators. Employees see approved policies of other submitters only after read access to approved policy files is widened, which is a security decision outside this release.
- The record timeline is assembled from dates, decision fields, the Approval Queue tasks the user may read and the flow processing notes; the full history is the item version history.
- The 36 icons are EELP equivalents drawn in the Fluent style, not official Microsoft Fluent UI System Icons (`app/media/NOTICE.md` explains the replacement). Creator Kit components are optional and listed without property mappings, because their property names could not be confirmed against Microsoft documentation.
- Approvals are assigned to user accounts. After 7 days without a decision the queue items are Expired and the request is escalated; the original approver is told that a decision on the expired task is no longer applied.
- Requesters can create list items with any field values (SharePoint has no field-level create permission). They cannot edit them afterwards; status changes go through flows, and the maintenance flow flags any Approved item without a recorded decision as Error.
- The app recognises operations roles only for direct members of the EELP groups (no nested Microsoft Entra ID groups). Permission level names are English; deploy to an English-language site. Operations counters count up to 5,000 items per status.
- SharePoint unique permission scopes grow with approvals and balances; `docs/security-model.md` section 7 gives the thresholds at which archiving or Dataverse is required.
- Dataverse business rules are defined in `dataverse/tables.json` and created in the table designer; they are not part of the generated solution source. The same rules are enforced in the app and the flows.
- Working days exclude weekends, not public holidays. Currencies are not converted; thresholds compare amounts as entered.

## AI assistance disclosure

This repository was produced with AI assistance (Kiro) under the direction of the repository owner, who is responsible for review and acceptance. All data is synthetic. Validate every artefact in a non-production environment before use.
