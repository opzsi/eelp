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
| `flow/`, `flow/dataverse/` | Thirteen flows per data source, `environment-variables.json`, `test-cases.json` (87 scenarios) |
| `app/` | `app-spec.md` (combined), `app-spec-sharepoint.md`, `app-spec-dataverse.md`, `media/` (18 icons, `NOTICE.md`) |
| `dataverse/` | `tables.json`, `mapping.csv`, `security-roles.json`, `solution/` (pack-ready source), `migration-guide.md` |
| `docs/` | `security-model.md`, `naming-conventions.md`, `flow-deployment-guide.md`, `visual-qa-checklist.md`, `qa-report.md` |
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
| Flow behaviour | 87 scenarios executed by `tests/flowsim.py` against the generated definitions, plus three mutation self-tests | `flow/test-cases.json` |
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
