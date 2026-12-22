# EELP: Enterprise Employee Lifecycle Platform

EELP is a Microsoft 365 reference solution for the employee lifecycle, built on four services only: **Power Apps**, **Power Automate**, **SharePoint Online** and **Dataverse**. No SPFx: the solution contains no SharePoint Framework code. The canvas app is **EELP**.

SharePoint is the default data source and the only one covered by release claims. Dataverse has its own app build, flow variants and solution source. **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** No Dataverse artefact has run in a tenant; the smoke test is in `docs/flow-deployment-guide.md` section 11. All data in this repository is synthetic; no secret or credential is stored.

Reference site (example value): `https://2s57pg.sharepoint.com/sites/EELP`. Release 1.2 was applied there on 2026-12-22 with `scripts/Update-EELPRelease.ps1`, `scripts/Deploy-EELP.ps1` and `scripts/Set-EELPSecurity.ps1`, and sample data was imported. Four defects found during that deployment are fixed in this repository (`docs/qa-report.md`, section Live deployment of release 1.2); flows and the app are not yet in the tenant.

## Architecture

```
  Employees, managers, HR, Finance, administrators (phone, tablet, desktop)
                                  |
          +-----------------------v------------------------+
          |  EELP (Power Apps canvas app)        |
          |  Home (My workload) | Leave | Expense | Approvals (read-only list)
          |  Onboarding | Assets | Visitors | Documents    |
          |  Operations overview (HR, Finance, admins)     |
          |  Administration diagnostics (admins)           |
          |  Screens bind collections only                 |
          +-----+---------------------------+--------------+
                | loader and creates        | EELPGetUserContext, EELPAttachFile, EELPRequestAction, EELPSubmitDocument
   +------------v-----------+   +-----------v--------------------------------------+
   | SharePoint (default)   |   | Power Automate (13 flows per data source)        |
   | 13 lists, 1 library    |<--| Approvals: StartAndWaitForAnApproval, 7 day       |
   | groups, own-item rules |   |   timeout, escalation, Finance stage              |
   | unique item grants     |   | Ledger posting: exactly-once balance changes      |
   +------------------------+   | Server-side manager, matrix, receipt checks       |
   | Dataverse (alternative)|<--| Maintenance: reminders, integrity, counters       |
   | 14 tables, 5 roles     |   +---------------------------------------------------+
   +------------------------+         Office 365 Users (Get manager V2), Outlook, Approvals
```

One source, `tools/schema.py`, generates the PnP template, the deployment and security plan, the Dataverse model and solution source, both flow variants, three app specifications, the icon files, the security model, the naming and lifecycle document and the flow test scenarios (`python3 tools/build.py`). Generated files are never edited by hand.

## Modules

| Module | Data | App | Flows |
|---|---|---|---|
| Employee Onboarding | New Hire Requests, Onboarding Tasks, Onboarding Documents (department folders) | Onboarding: new hire request, task status | EELP Onboarding Approval, EELP Operations Maintenance (completion) |
| Leave Management | Leave Requests (attachments), Leave Balances, Leave Balance Transactions (ledger) | New leave request, My requests (cancel) | EELP Leave Approval, EELP Leave Balance Posting |
| Expense Claim | Expense Claims (attachments) | Expense claim (receipt), My requests | EELP Expense Approval, EELP Attach File |
| Asset Management | Assets, Asset Assignments | Assets: my assets; assignment, return, loss (administrators) | EELP Asset Status Sync |
| Visitor Management | Visitors (privacy, badge, arrival, departure, retention) | Visitors: registration, reception | EELP Visitor Host Approval, maintenance (redaction) |
| Document Approval | Document Approvals, Approval Matrix, Onboarding Documents | Documents: submission with file | EELP Submit Document, EELP Document Approval |
| Approvals | Approval Queue | Approvals: tasks awaiting the user | All approval flows |
| Operations | Operations Counters | Operations overview | EELP Operations Maintenance |

## Repository layout

| Path | Content |
|---|---|
| `tools/` | `schema.py` (single source), generators, `flow_tests.py` (scenario definitions) |
| `template/` | `eelp.pnp.xml` (PnP template, SITEPAGEPUBLISHING#0), `eelp-plan.json` (plan read by the scripts) |
| `scripts/` | `Update-EELPRelease.ps1`, `Deploy-EELP.ps1`, `Set-EELPSecurity.ps1`, `Import-SampleData.ps1` (all `-SiteUrl -ClientId -DryRun`) |
| `flow/`, `flow/dataverse/` | Thirteen flows per data source, `environment-variables.json`, `test-cases.json` (105 scenarios) |
| `app/` | `app-spec.md` (combined), `app-spec-sharepoint.md`, `app-spec-dataverse.md`, `media/` (18 icons, `NOTICE.md`) |
| `dataverse/` | `tables.json`, `mapping.csv`, `security-roles.json`, `solution/` (pack-ready source), `migration-guide.md` |
| `docs/` | `security-model.md`, `naming-conventions.md`, `app-flow-wiring.md` (generated), `flow-deployment-guide.md`, `visual-qa-checklist.md`, `qa-report.md` |
| `tests/` | `validate.py`, `flowsim.py` (workflow simulator), `ps_syntax.mjs` (PowerShell syntax check) |
| `MANUAL.md` | User and administrator manual in Bahasa Indonesia |

## Data source and licensing

| Build | Specification | Licensing |
|---|---|---|
| SharePoint (default) | `app/app-spec-sharepoint.md` | Standard connectors; included with Microsoft 365 for app users |
| Dataverse | `app/app-spec-dataverse.md` | Premium: every app user needs Power Apps Premium or a per-app licence |
| Switchable | `app/app-spec.md`, `varDataSource` in `App.OnStart` | Premium as soon as Dataverse tables are in the app, even while SharePoint is selected |

Screens, controls, collections and validation are identical in all three builds; only the loader and the write formulas differ. Flow display names are identical on both data sources, so the app's flow calls do not change. Migration: `dataverse/migration-guide.md`.

## Security

Five SharePoint groups (EELP Employees, Managers, HR, Finance, Administrators), two custom permission levels (requesters may create and read their own items but not edit them), broken inheritance on every list with a per-list matrix, own-item settings on personal lists, unique item grants for approvers and assignees, and unique permissions on department folders. Dataverse uses five security roles with a privilege matrix. Approvers are never typed by users: the directory manager comes from Office 365 Users and is re-checked by each flow; document approvers come from the Approval Matrix. Details and scale limits: `docs/security-model.md`.

## App flow wiring (child flows)

The canvas app calls four Power Automate flows with the Power Apps trigger. `docs/app-flow-wiring.md` is generated from the app model and lists every call site (screen, flow, trigger control, formula location, parameters, result check, success and failure behaviour) and, for every screen, which flows it calls and why it does not need the others.

| Flow | Called from | What the app does with the result |
|---|---|---|
| EELP Get User Context | `App.OnStart`; Refresh (`btnReload_Hm`) while the roles are unconfirmed | Sets the role variables that show or hide Onboarding, Operations overview, Administration and the reception actions, and the configuration (HR mailbox, approvals link, expense thresholds, attachment size). On an error or status Error no role is granted and Home shows the reason. |
| EELP Request Action | Submit on New leave request, Expense claim and Onboarding; Submit draft and Cancel on My requests and Onboarding; Cancel visit on Visitors; Cancel of the new draft when its file is refused | Changes Draft to Submitted or a request to Cancelled after the server checks ownership and the transition. On a refusal or error the draft is kept, listed with Submit draft, and the form keeps its entries. Submit draft repeats the form checks that still apply (start date, overlap, 90 day limit). |
| EELP Attach File | Submit on New leave request and Expense claim, when a file is attached | Stores the file on the caller's draft and returns the stored file name. When the file is refused, the new draft is cancelled through Request Action, nothing is submitted, and the form keeps its entries. |
| EELP Submit Document | Submit for approval on Documents | Stores the document in the department folder, links it, and changes Draft to Submitted. On a refusal or error the item stays Draft and the form keeps its entries. |

Every call is wrapped in `IfError` and its `status` is tested. The validator (section 5b of `tests/validate.py`) parses the three app specifications and fails on a missing, unwrapped, unreachable or wrongly parameterised call, on a Submit or Cancel button or an attachments control without its flow, on a request created in a status other than Draft where a flow submits it, and on any difference between the specifications and `docs/app-flow-wiring.md`. Mutation self-tests in the same section break the wiring on purpose (call removed, `IfError` removed, unknown list, list that does not match the gallery, wrong action, missing parameter, fallback record without a response key, status changed, request created as Submitted, failure branch that clears the form, error label hidden, matrix row changed, scenario parameter changed) and fail the run unless the expected error appears.

Onboarding files: New Hire Requests has no attachments, so EELP Attach File refuses it (scenario AT-07). The documents an onboarding needs, for example the employment contract, are submitted on Documents through EELP Submit Document into the department folder of Onboarding Documents.

Run the checks locally (Python 3.11, no tenant access needed):

```
python3 tools/build.py                   # regenerate every generated file after a change in tools/
python3 tests/run_flow_scenarios.py      # simulator: every scenario in flow/test-cases.json
python3 tests/validate.py                # full validation, ends with PASSED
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
7. Build EELP from `app/app-spec-sharepoint.md`, import `app/media/`, run `docs/visual-qa-checklist.md`, publish.

## Evidence

`python3 tests/validate.py` regenerates everything into a temporary folder and compares it with the repository (it never writes into the repository and confirms that `git status` is unchanged). It then checks:

| Area | What is checked | Where |
|---|---|---|
| Template | PnP element names (no `SiteSecurityPermissions`; `pnp:Security` holds one `pnp:Permissions`), content type ID structure (`0x01`+`00`+32 hex, `0x0101`+`00`+32 hex, parents resolve, no duplicates, self-test with a reverted ID), FieldRef rules, attachments on exactly Leave Requests and Expense Claims, no literal year and no technical names in views, groups and list security, folder security, unchanged list URLs | `template/eelp.pnp.xml` |
| Security | Matrix in `docs/security-model.md` equals the template for all 13 lists and the library; no own-item list declares a unique column | `docs/security-model.md` |
| Dataverse | Parity with the lists, option values, alternate keys including the ledger key, file columns, well-formed solution XML, root components, role XML against the privilege matrix | `dataverse/` |
| Flows | Approval action with P7D timeout, no retry and no reassignment, 3 day reminder, escalation, queue and approver grant, audit fields, server-side manager and matrix checks, receipt checks, ledger guards, concurrency 1, retry policy, environment variables, SharePoint and Dataverse parity; unique action names; Title and every required column on each SharePoint Create item and Update item, never copied blindly from another list's trigger item; approval actions of type `OpenApiConnectionWebhook` with the `WebhookApprovalCreationInput/` prefix; no `createArray()`; no mailbox literal outside `example.com`; operations counters generated from one table | `flow/` |
| Flow behaviour | 105 scenarios executed by `tests/flowsim.py` against the generated definitions, including the end-to-end scenarios E2E-OB-01, E2E-OPS-01 and E2E-LV-01 with an assert after every step and a failure path per Power Apps flow, plus four mutation self-tests | `flow/test-cases.json` |
| App flow wiring | Get User Context on start with every response key read and every derived variable used; parameters, `IfError` and result check of every call against the flow definitions; no dead calls; Submit and Cancel buttons and attachments controls wired to their flows; requests created as Draft where a flow submits them; wiring matrix and coverage table equal to the specifications; end-to-end scenarios call the flows with the app's parameters; mutation self-tests for each rule | `app/`, `docs/app-flow-wiring.md` |
| App | Zero Dataverse references in the SharePoint build and zero SharePoint references in the Dataverse build, screens bind collections, no editable manager or approver input, no-manager block with the HR mailbox, attachment rules, create and decision path per module, Operations overview gate, labels, currency rule, contrast ratios, accessibility tables | `app/` |
| Icons | 18 valid 24 x 24 SVG files matching the registry, not-official statement, MIT notice | `app/media/` |
| Wording | No retired status values, retired display names, technical view names or retired labels in any deliverable (list in `docs/naming-conventions.md` section 1); no banned literal terms in the manual; glossary use; manual UI labels exist in the app | `MANUAL.md`, `docs/` |
| Scripts | Parameters, DryRun exit before connecting, no secrets, known columns, choice values and every required column in sample data, PowerShell syntax (tree-sitter grammar), no unconverted `FieldValues` in CSV exports, `Read-PnPSiteTemplate` before `Invoke-PnPSiteTemplate`, unique enforcement turned off on own-item lists before own-item settings, folder principals removed by type inside try/catch | `scripts/` |

Scores and the evidence per category: `docs/qa-report.md`.

## Limits

- **Partly executed live.** On 2026-12-22 the release 1.2 template was applied to the reference site, `Set-EELPSecurity.ps1` reached the compliant verdict and the sample data was imported, after four defects were patched locally on the operator's machine. The operator has since run the SharePoint flows live with further local patches to the flow definitions: the leave and expense approve paths, the onboarding and document submissions up to In Review with their Approval Queue items, and the visitor host path. Those patched definitions are not in this repository; the generator now implements the same fixes (`docs/qa-report.md`, section Live state), and the regenerated definitions have not yet been re-imported. The Dataverse variant, the solution pack and import are still pending. The authoring environment itself has no PowerShell and no tenant access.
- **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** It passes the static checks only (app build, flows, solution source); nothing in it has run in a tenant. Smoke test: `docs/flow-deployment-guide.md` section 11.
- Personal lists (Leave Requests, Expense Claims, New Hire Requests) cannot enforce unique references in SharePoint, because SharePoint forbids unique columns on lists with own-item settings. The app check and the duplicate reference check in the approval flows enforce it instead: a second item with an existing reference stops with Error before approval. If both items are processed at the same moment, both stop with Error; neither is approved.
- The flow simulator executes the generated definitions against mocks. It does not prove connector operation identifiers or parameter names, OData beyond the forms used, polling latency (`docs/flow-deployment-guide.md` section 8) or platform retry behaviour.
- The canvas app is delivered as a build specification, not as an `.msapp` file. Formulas are checked for names, structure and brackets, not executed in Power Apps Studio.
- The 18 icons are EELP equivalents drawn in the Fluent style, not official Microsoft Fluent UI System Icons (`app/media/NOTICE.md` explains the replacement). Creator Kit components are optional and listed without property mappings, because their property names could not be confirmed against Microsoft documentation.
- Approvals are assigned to user accounts; a decision made in Outlook or Teams appears in the app after the flow updates the request. After a 7 day timeout the original approval stays visible in the approver's Approvals list; the approver is told that a response to it is no longer applied.
- Requesters can create list items with any field values (SharePoint has no field-level create permission). They cannot edit them afterwards; status changes go through flows, and the maintenance flow flags any Approved item without a recorded decision as Error.
- The app recognises operations roles only for direct members of the EELP groups (no nested Microsoft Entra ID groups). Permission level names are English; deploy to an English-language site. Operations counters count up to 5,000 items per status.
- SharePoint unique permission scopes grow with approvals and balances; `docs/security-model.md` section 7 gives the thresholds at which archiving or Dataverse is required.
- Dataverse business rules are defined in `dataverse/tables.json` and created in the table designer; they are not part of the generated solution source. The same rules are enforced in the app and the flows.
- Working days exclude weekends, not public holidays. Currencies are not converted; thresholds compare amounts as entered.

## AI assistance disclosure

This repository was produced with AI assistance (Kiro) under the direction of the repository owner, who is responsible for review and acceptance. All data is synthetic. Validate every artefact in a non-production environment before use.
