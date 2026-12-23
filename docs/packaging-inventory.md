# EELP packaging inventory (release 1.3.0.0)

This document lists every component that an EELP implementation pilot delivers into a client tenant, where it lives in this repository, and how far it is packaged. EELP is sold as a fixed-price implementation pilot: the implementer deploys these components into the client's own Microsoft 365 tenant and Power Platform environment. It is not a hosted service.

Maintained by hand. `tests/test_deployment_settings.py` fails when a flow, list, environment variable or connection reference from `tools/schema.py` is missing from this document.

## 1. State of this pack

Read this section before quoting the pack to a client.

- **No managed solution was exported from a live tenant in this run.** The repository holds source files (flow definitions, PnP template, Dataverse solution source, app specification and canvas YAML). A managed solution `.zip` that contains the canvas app, the SharePoint flows, the environment variable definitions and the connection references has to be exported by the owner from a tenant where EELP is built (section 8).
- **Nothing was installed in a tenant in this run.** No tenant was accessed, nothing was published and nothing was bought. The live history of the reference site (release 1.2 template, security script and sample data, applied by the operator with local patches) is in `docs/qa-report.md`; it is not repeated here and it is not evidence for release 1.3.
- **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** No Dataverse artefact has run in a tenant. Do not sell the Dataverse build as a delivered capability.
- **The canvas app is a specification plus Power Apps YAML paste source, not an `.msapp`.** It is built by hand in Power Apps Studio (`docs/studio-build-checklist.md`, `app/src/README.md`).

## 2. Status markers

| Marker | Meaning |
|---|---|
| **ships** | The file in this repository is the deliverable and can be applied as it is (script, template, definition, document). |
| **spec-only** | The repository holds a specification or source that a person must build or create by hand in the tenant; there is no importable package. |
| **owner-export-needed** | The component only becomes a portable package after the owner builds it in a tenant and exports it (managed solution). |

Release scope: **SharePoint default** components are covered by release claims. **Dataverse experimental** components pass static checks only and are excluded from release claims.

## 3. Component inventory

### 3.1 Canvas app EELP

| Item | Path | Status | Scope | Notes |
|---|---|---|---|---|
| App specification, SharePoint build | `app/app-spec-sharepoint.md` | spec-only | SharePoint default | 19 screens, 1,558 controls. The build to use when Dataverse is not licensed. |
| App specification, Dataverse build | `app/app-spec-dataverse.md` | spec-only | Dataverse experimental | Same screens; Dataverse loaders and writes. Premium licence for every user. |
| App specification, switchable build | `app/app-spec.md` | spec-only | Not recommended for the pilot | Contains Dataverse tables, so it is a premium app even while `varDataSource` is `"SharePoint"`. |
| Canvas source (Power Apps YAML) | `app/src/` (`App.pa.yaml` and 19 screen files) | spec-only | SharePoint default | Paste source for Studio code view. Not importable: no supported tool packs this format into an `.msapp`. Never pasted into Studio by the authoring environment. |
| Flow solution package | `dist/EELP-Flows-SharePoint_1_3_0_0.zip`, `dist/README.md` | generated, never imported | SharePoint default | Unmanaged solution `EELPFlowsSharePoint`: 13 flows (off on import), 3 connection references, 26 environment variables. No `.msapp` is shipped; reasons in `dist/README.md`. |
| Canvas source, paste-ready (Power Apps YAML) | `app/src/paste/` (19 screen files, `README.md`) | spec-only | SharePoint default | For the live app as it is: no media, no theme variables, no App.OnStart dependency, classic controls, command bar from 900 px. Never pasted into Studio by the authoring environment. |
| Icons | `app/media/` (36 icons, 72 SVG files, `NOTICE.md`) | ships | Both | Imported into Media in Studio by hand. EELP equivalents, not official Fluent UI icons. |
| Design tokens | `app/theme/fluent-tokens.json` | ships | Both | Identical to `App.OnStart` (validator check). |
| Studio build order | `docs/studio-build-checklist.md` | ships | Both | Order of data sources, flows, media and screens. |
| Built and published app | Client tenant | owner-export-needed | SharePoint default | Exported inside the managed solution after the Studio build and the acceptance tests. The live app of the reference tenant still runs the release 1.2 build with six screens. |

### 3.2 Cloud flows (13 per data source)

Display names are identical on both data sources, so the app's flow calls do not change. SharePoint definitions are in `flow/`; Dataverse definitions are in `flow/dataverse/` and inside the solution source `dataverse/solution/Workflows/`. All are generated by `tools/build.py` and executed against mocks by `tests/flowsim.py` (SharePoint definitions only).

| Flow | Kind | SharePoint file | SharePoint status | Dataverse status |
|---|---|---|---|---|
| EELP Onboarding Approval | Automated (New Hire Requests) | `flow/onboarding-approval.json` | ships (definition) | experimental (solution source) |
| EELP Leave Approval | Automated (Leave Requests) | `flow/leave-approval.json` | ships (definition) | experimental (solution source) |
| EELP Leave Balance Posting | Automated (Leave Balance Transactions) | `flow/leave-balance-posting.json` | ships (definition) | experimental (solution source) |
| EELP Expense Approval | Automated (Expense Claims) | `flow/expense-approval.json` | ships (definition) | experimental (solution source) |
| EELP Document Approval | Automated (Document Approvals) | `flow/document-approval.json` | ships (definition) | experimental (solution source) |
| EELP Visitor Host Approval | Automated (Visitors) | `flow/visitor-host-approval.json` | ships (definition) | experimental (solution source) |
| EELP Asset Status Sync | Automated (Asset Assignments) | `flow/asset-status-sync.json` | ships (definition) | experimental (solution source) |
| EELP Get User Context | Instant, called by EELP | `flow/get-user-context.json` | ships (definition) | experimental (solution source) |
| EELP Attach File | Instant, called by EELP | `flow/attach-file.json` | ships (definition) | experimental (solution source) |
| EELP Submit Document | Instant, called by EELP | `flow/submit-document.json` | ships (definition) | experimental (solution source) |
| EELP Request Action | Instant, called by EELP | `flow/request-action.json` | ships (definition) | experimental (solution source) |
| EELP Leave Balance Access | Automated (Leave Balances) | `flow/leave-balance-access.json` | ships (definition) | experimental (solution source) |
| EELP Operations Maintenance | Scheduled, every 30 minutes | `flow/operations-maintenance.json` | ships (definition) | experimental (solution source) |

"ships (definition)" means the workflow definition JSON is the deliverable. It is imported into a solution in the client environment by hand or through the Power Automate management API (`docs/flow-deployment-guide.md` section 5); the repository holds no SharePoint-variant solution `.zip`. A solution that carries the 13 SharePoint flows with their connection references is **owner-export-needed**. The release 1.3 definitions of the five approval flows and EELP Operations Maintenance have run only in the simulator.

Supporting files: `flow/environment-variables.json` (generated contract of environment variables and connection references), `flow/test-cases.json` (116 scenarios), `docs/flow-deployment-guide.md`, `docs/app-flow-wiring.md`.

### 3.3 SharePoint lists and library (SharePoint default)

Created by `template/eelp.pnp.xml` through `scripts/Deploy-EELP.ps1`. Status: **ships**. List titles and URLs are fixed: the scripts, the app and the flows use them, and the deployment settings checker refuses a different title.

| List | URL | Module | Item security | Attachments | Title variable |
|---|---|---|---|---|---|
| New Hire Requests | `Lists/NewHireRequests` | Employee Onboarding | Own items | No | `eelp_ListNewHireRequests` |
| Onboarding Tasks | `Lists/OnboardingTasks` | Employee Onboarding | Item grants by flow | No | `eelp_ListOnboardingTasks` |
| Leave Requests | `Lists/LeaveRequests` | Leave Management | Own items | Yes | `eelp_ListLeaveRequests` |
| Leave Balances | `Lists/LeaveBalances` | Leave Management | Item grants by flow or script | No | `eelp_ListLeaveBalances` |
| Leave Balance Transactions | `Lists/LeaveBalanceTransactions` | Leave Management | List permissions | No | `eelp_ListLeaveBalanceTransactions` |
| Assets | `Lists/Assets` | Asset Management | List permissions | No | `eelp_ListAssets` |
| Asset Assignments | `Lists/AssetAssignments` | Asset Management | Item grants by flow | No | `eelp_ListAssetAssignments` |
| Visitors | `Lists/Visitors` | Visitor Management | Own items | No | `eelp_ListVisitors` |
| Expense Claims | `Lists/ExpenseClaims` | Expense Claim | Own items | Yes | `eelp_ListExpenseClaims` |
| Document Approvals | `Lists/DocumentApprovals` | Document Approval | Own items | No | `eelp_ListDocumentApprovals` |
| Approval Matrix | `Lists/ApprovalMatrix` | Document Approval | List permissions | No | `eelp_ListApprovalMatrix` |
| Approval Queue | `Lists/ApprovalQueue` | Approvals | Item grants by flow | No | `eelp_ListApprovalQueue` |
| Operations Counters | `Lists/OperationsCounters` | Operations Overview | List permissions | No | `eelp_ListOperationsCounters` |
| Document Acknowledgements | `Lists/DocumentAcknowledgements` | Document Approval | Own items | No | none (written and read by the app only) |
| Onboarding Documents (library) | `OnboardingDocuments` | Employee Onboarding | Department folders HR, IT, Finance, Operations, Sales with unique permissions | Files | `eelp_LibraryOnboardingDocuments` |

The per-group permission matrix is generated in `docs/security-model.md` section 4.

### 3.4 SharePoint groups and permission levels (SharePoint default)

Applied by `scripts/Set-EELPSecurity.ps1` from `template/eelp-plan.json`. Status: **ships**. The group names are fixed: EELP Get User Context and the approval flows look them up by name.

| Group | Site permission | Members (client decision) |
|---|---|---|
| EELP Employees | Read | Every app user, for example through a Microsoft Entra ID security group |
| EELP Managers | Read | People managers (also members of EELP Employees) |
| EELP HR | Read | Human Resources staff |
| EELP Finance | Read | Finance staff |
| EELP Administrators | Full Control | EELP platform administrators and the flow service account |

Custom permission levels: **EELP Submit Own** (create and read own items, no edit) and **EELP Records Manager** (read and maintain all items in a personal list). Item grants (approver Contribute on the Approval Queue item, assignee Read, contract file restriction) are applied at run time by the flows. The app recognises direct group members only; nested Entra ID groups inside a SharePoint group are not resolved (`docs/security-model.md` section 8). Membership itself is not part of the pack; the client names the members during the pilot.

### 3.5 Dataverse model (Dataverse experimental)

| Item | Path | Status | Notes |
|---|---|---|---|
| 15 tables | `dataverse/tables.json`, `dataverse/solution/Entities/` | ships as solution source, experimental | `eelp_newhirerequest`, `eelp_onboardingtask`, `eelp_leaverequest`, `eelp_leavebalance`, `eelp_leavebalancetransaction`, `eelp_asset`, `eelp_assetassignment`, `eelp_visitor`, `eelp_expenseclaim`, `eelp_documentapproval`, `eelp_approvalrule`, `eelp_approvaltask`, `eelp_operationscounter`, `eelp_documentacknowledgement`, `eelp_onboardingdocument` |
| 5 security roles | `dataverse/security-roles.json`, `dataverse/solution/Roles/` | ships as solution source, experimental | EELP Employee, EELP Manager, EELP HR, EELP Finance, EELP Administrator; combine each with the platform Basic User role. Privilege matrix: `docs/security-model.md` section 6. |
| Environment variable definitions (11) | `dataverse/solution/environmentvariabledefinitions/` | ships as solution source, experimental | The variables with scope "both". |
| Connection references (3) | `dataverse/solution/Other/Customizations.xml` | ships as solution source, experimental | `eelp_Dataverse`, `eelp_Office365Outlook`, `eelp_Office365Users` |
| Solution manifest | `dataverse/solution/Other/Solution.xml` | ships as solution source, experimental | Unmanaged `EELPCore` 1.3.0.0, publisher `eelp`, option value prefix 10000. Never packed with `pac solution pack` and never imported. |
| Business rules (6) | `dataverse/tables.json` (`businessRules`) | spec-only | Created by hand in the table designer; not in the solution source. The same rules are enforced in the app and the flows. |
| Column mapping and migration | `dataverse/mapping.csv`, `dataverse/migration-guide.md` | ships | SharePoint column to Dataverse logical name. |

### 3.6 Environment variables

The single source is `ENV_VARS` in `tools/schema.py`; the generated list is `flow/environment-variables.json`. Current values are set per environment through the deployment settings file (section 7), never inside a flow. SharePoint data source: 26 variables. Dataverse data source: 11 variables.

| Schema name | Type | Data source | Value in the template | Checked as |
|---|---|---|---|---|
| `eelp_SiteUrl` | String | SharePoint | `{{SITE_URL}}` | SharePoint Online site address; must equal `sharePoint.siteUrl` |
| `eelp_AdministratorEmail` | String | Both | `{{ADMINISTRATOR_EMAIL}}` | Email address, not a reserved example domain |
| `eelp_HumanResourcesMailbox` | String | Both | `{{HUMAN_RESOURCES_MAILBOX}}` | Email address |
| `eelp_FinanceMailbox` | String | Both | `{{FINANCE_MAILBOX}}` | Email address |
| `eelp_FinanceApprovers` | String | Both | `{{FINANCE_APPROVERS}}` | Semicolon-separated email addresses, no duplicate |
| `eelp_ItServiceMailbox` | String | Both | `{{IT_SERVICE_MAILBOX}}` | Email address |
| `eelp_FacilitiesMailbox` | String | Both | `{{FACILITIES_MAILBOX}}` | Email address |
| `eelp_ApplicationUrl` | String | Both | `{{APPLICATION_URL}}` | Deep link `https://apps.powerapps.com/play/...` to the published app |
| `eelp_ApprovalsCenterUrl` | String | Both | repository default | https URL (shown on Administration only) |
| `eelp_ExpenseThresholds` | String | Both | repository default `IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300` | `code:receipt:finance` for every Currency Code value; a client policy decision, confirm before go-live |
| `eelp_VisitorRetentionDays` | Decimal | Both | `30` | Whole number of at least 1; a privacy decision of the client |
| `eelp_MaxAttachmentMegabytes` | Decimal | Both | `10` | Greater than 0; at most 10 on Dataverse (file column limit) |
| `eelp_ListNewHireRequests`, `eelp_ListOnboardingTasks`, `eelp_ListLeaveRequests`, `eelp_ListLeaveBalances`, `eelp_ListAssets`, `eelp_ListAssetAssignments`, `eelp_ListVisitors`, `eelp_ListExpenseClaims`, `eelp_ListDocumentApprovals`, `eelp_ListLeaveBalanceTransactions`, `eelp_ListApprovalMatrix`, `eelp_ListApprovalQueue`, `eelp_ListOperationsCounters` | String | SharePoint | list title | Must equal the title the template creates |
| `eelp_LibraryOnboardingDocuments` | String | SharePoint | `Onboarding Documents` | Must equal the library title |

Status: the definitions of the 11 "both" variables **ship** in the Dataverse solution source (experimental). For the SharePoint default, the 26 definitions are created in the client solution by hand and are **owner-export-needed** until a managed solution carries them.

### 3.7 Connection references

| Logical name | Connector | Data source | Connector tier |
|---|---|---|---|
| `eelp_SharePointOnline` | SharePoint (`shared_sharepointonline`) | SharePoint | Standard |
| `eelp_Dataverse` | Microsoft Dataverse (`shared_commondataserviceforapps`) | Dataverse | Premium |
| `eelp_Office365Outlook` | Office 365 Outlook (`shared_office365`) | Both | Standard |
| `eelp_Office365Users` | Office 365 Users (`shared_office365users`) | Both | Standard |

One connection per reference, signed in as the service account. Release 1.3 no longer uses Microsoft Approvals; an EELP Approvals connection reference left from release 1.2 is removed (`docs/flow-deployment-guide.md` section 5). Status: SharePoint **owner-export-needed** (no SharePoint-variant solution in the repository); Dataverse ships in the solution source, experimental.

### 3.8 PnP template and plan

| Item | Path | Status | Notes |
|---|---|---|---|
| Provisioning template | `template/eelp.pnp.xml` | ships | Site columns, content types, 14 lists, library, views, groups and list security. Generated. Must pass `Read-PnPSiteTemplate` before deployment (gate inside `Deploy-EELP.ps1`). |
| Deployment and security plan | `template/eelp-plan.json` | ships | Read by all scripts; groups, permission levels, matrix, item grants, legacy migrations, scale limits. Generated. |

### 3.9 Scripts (PowerShell 7, PnP.PowerShell, delegated interactive sign-in)

| Script | Purpose | Status |
|---|---|---|
| `scripts/Deploy-EELP.ps1` | Template schema gate, apply template, unique and indexed columns, list verification | ships |
| `scripts/Set-EELPSecurity.ps1` | Groups, permission levels, list and folder permissions, own-item settings, verification; idempotent | ships |
| `scripts/Update-EELPRelease.ps1` | Only for a site that still runs release 1.0: CSV backup, column type and value migration | ships |
| `scripts/Import-SampleData.ps1` | Synthetic sample data (section 3.10) | ships |
| `scripts/Reset-EELPDemoData.ps1` | Demo sites only: CSV backup of every EELP list, then items to the recycle bin; started by `tools/demo_reset.py` (`docs/packaging-demo.md`) | ships; never executed |

The first four take `-SiteUrl`, `-ClientId` and `-DryRun`, read no secret, and were checked for syntax with the tree-sitter PowerShell grammar. `Reset-EELPDemoData.ps1` is a dry run unless `-Apply` is given, refuses site names that are not demo names, and was checked with the same grammar. None of their dry runs has been executed from the authoring environment (no PowerShell there).

### 3.10 Sample data

`scripts/Import-SampleData.ps1` writes 24 synthetic rows into 11 lists (New Hire Requests, Onboarding Tasks, Leave Requests, Leave Balances, Leave Balance Transactions, Assets, Asset Assignments, Visitors, Expense Claims, Document Approvals, Approval Matrix). Addresses use `example.com` unless the demo user, manager and director addresses are passed. SharePoint only; there is no Dataverse sample data. Status: **ships**. For a client pilot, import it into a test site only.

### 3.11 Packaging and quality files

| Item | Path | Status |
|---|---|---|
| This inventory | `docs/packaging-inventory.md` | ships |
| Implementer manual in Bahasa Indonesia | `docs/PACKAGING-MANUAL-ID.md` | ships; sections 1 to 17 written, including acceptance, handover, questions, demo, owner steps and glossary |
| Demo environment setup and demo data reset | `docs/packaging-demo.md`, `tools/demo_reset.py`, `tests/test_demo_reset.py` | ships; tested offline only, never run against a tenant |
| Owner click checklist (steps only the owner can do in a tenant, with evidence) | `docs/packaging-owner-checklist.md` | ships; none of its steps done |
| Packaging QA report and screenshots | `docs/packaging-qa-report.md`, `docs/screenshots/`, `tools/render_packaging_screens.py`, `tests/test_packaging_docs.py` | ships; screenshots show offline output on synthetic inputs |
| Pilot acceptance checklist, blank results form and offline checker | `docs/packaging-acceptance.md`, `packaging/acceptance-checklist.json`, `packaging/acceptance-results.template.json`, `tools/acceptance_check.py`, `tests/test_acceptance.py`, synthetic forms in `tests/fixtures/acceptance/` | ships; tested on synthetic forms only, never used in an acceptance |
| Pilot scope template and handover note template | `docs/packaging-pilot-scope.md` | ships as a template; no price, not an offer |
| Install, upgrade and rollback runbook | `docs/packaging-deployment-runbook.md` | ships; never executed against a tenant |
| Deployment guard (dry run by default, typed environment confirmation, backups before changes) | `tools/deployment_guard.py` | ships; tested offline only |
| Solution strategy, versioning, solution checker gate criteria | `docs/packaging-solution-strategy.md` | ships; solution checker not run against a real solution |
| Solution checker gate (offline classifier of checker output) | `tools/solution_checker_gate.py`, synthetic fixtures in `tests/fixtures/solution-checker/` | ships; tested on synthetic fixtures only |
| Access matrix for a client install (platform roles, SharePoint groups, Dataverse roles, separation of duties, guest stance) | `docs/packaging-access-matrix.md` | ships |
| Packaging and install troubleshooting | `docs/packaging-troubleshooting.md` | ships |
| Guard and gate tests | `tests/test_packaging_guards.py` | ships; run in CI |
| Deployment settings templates | `packaging/deployment-settings.template.json` (SharePoint), `packaging/deployment-settings.dataverse.template.json` (Dataverse, experimental) | ships |
| Deployment settings checker | `tools/deployment_settings.py` | ships |
| Deployment settings checker tests | `tests/test_deployment_settings.py` | ships |
| Repository validator and simulators | `tests/validate.py`, `tests/run_flow_scenarios.py`, `tests/app_scenarios.py` | ships |
| CI | `.github/workflows/validate.yml` | ships; runs all of the above on push and pull request |
| Manuals and guides | `MANUAL.md`, `docs/flow-deployment-guide.md`, `docs/security-model.md`, `docs/visual-qa-checklist.md`, `dataverse/migration-guide.md`, `docs/qa-report.md` | ships |

## 4. Dependencies and prerequisites

Client tenant (provided by the client before the pilot starts):

| Prerequisite | Why |
|---|---|
| Microsoft 365 tenant with SharePoint Online, Exchange Online and Microsoft Entra ID | Lists, library, notification mail, directory |
| An English-language SharePoint site the implementer owns, `https://<tenant>.sharepoint.com/sites/<name>` | Permission level names in the scripts are the English names |
| Manager attribute filled in Microsoft Entra ID for every requester | The approval flows call Get manager (V2) and stop with Error when no manager is recorded |
| Power Platform environment with a Dataverse database | Solutions, environment variables and connection references are stored in Dataverse, also for the SharePoint data source; needs Dataverse database capacity in the tenant |
| Dedicated, licensed service account with a mailbox, member of EELP Administrators | Owns every flow and connection; sender of notifications |
| Entra ID app registration (public client, delegated SharePoint permissions) | Its application (client) ID is passed to the scripts as `-ClientId`; no secret |
| Shared mailboxes or distribution lists for administrators, Human Resources, Finance, IT service and Facilities | Values of the mailbox environment variables |
| Names of the Finance approvers, expense thresholds per currency, visitor retention days | Business values in the deployment settings |

Implementer workstation:

| Tool | Used for |
|---|---|
| Python 3.11 (standard library only) | `tests/validate.py`, the simulators, `tools/deployment_settings.py` |
| PowerShell 7 and the `PnP.PowerShell` module | The four scripts |
| Power Apps Studio (browser) | Building the app from the specification |
| Power Platform CLI (`pac`) | Dataverse variant only: `pac solution pack` and `pac solution import` |
| Node.js 20 and `js-yaml` (optional) | YAML parse check of `app/src/` and `app/src/paste/` inside `tests/validate.py` |

## 5. Licensing notes

These notes describe connector tiers as stated by Microsoft for these connectors; confirm the client's plans against the current Microsoft Power Platform licensing guide before quoting. Nothing in this pack buys or assigns a licence.

| Build | App users | Flow owner (service account) |
|---|---|---|
| SharePoint (default) | Standard connectors only (SharePoint, Office 365 Users, Power Automate flows that use standard connectors). Covered by Microsoft 365 plans that include Power Apps and Power Automate use rights. | Standard connectors only. Microsoft 365 use rights; daily Power Platform request limit applies (see below). |
| Dataverse (experimental) | Premium: every user needs Power Apps Premium or a per-app licence. | The Dataverse connector is premium; automated and scheduled flows that use it need a premium Power Automate licence for the owner (Power Automate Premium or a process licence). |
| Switchable (`app/app-spec.md`) | Premium for every user, even while `varDataSource` is `"SharePoint"`, because the app contains Dataverse tables. | As the data source used. |

Capacity: each decision waiting in an approval flow costs about 96 actions per day (one poll every 15 minutes). With the Microsoft 365 limit of 6,000 Power Platform requests per user per day, the service account supports about 50 decisions waiting at the same time; a premium Power Automate licence for the owner raises the limit (`README.md`, section Limits).

Correction made with this inventory: `docs/flow-deployment-guide.md` section 1 used to list the Dataverse connector among the standard connectors. It is premium, and the guide now says so.

## 6. SharePoint default and Dataverse experimental

| Aspect | SharePoint (default) | Dataverse (experimental) |
|---|---|---|
| Release claims | Covered | Excluded until the smoke test in `docs/flow-deployment-guide.md` section 11 passes |
| Data | 14 lists and 1 library from the PnP template | 15 tables from the solution source |
| Security | 5 SharePoint groups, 2 permission levels, item grants | 5 security roles plus Basic User |
| Flows | 13 definitions, 116 simulated scenarios | 13 definitions, static checks only |
| Environment variables | 26 | 11 |
| Connection references | `eelp_SharePointOnline`, `eelp_Office365Outlook`, `eelp_Office365Users` | `eelp_Dataverse`, `eelp_Office365Outlook`, `eelp_Office365Users` |
| App build | `app/app-spec-sharepoint.md` and `app/src/` | `app/app-spec-dataverse.md` (no YAML source) |
| Licence | Standard | Premium for users and flow owner |
| Deployment settings template | `packaging/deployment-settings.template.json` | `packaging/deployment-settings.dataverse.template.json` |

## 7. Deployment settings contract

The deployment settings file holds every per-client value of one deployment. It contains no secret. The template is generated from `tools/schema.py` by `tools/deployment_settings.py`; `tests/test_deployment_settings.py` fails when a committed template differs from the generated one. The templates live in `packaging/`, outside the generated paths of `tools/build.py`, so `tests/validate.py` does not compare them.

Commands:

```
python3 tools/deployment_settings.py template --data-source SharePoint --out <client>.local.json   # start a client file (or copy the template)
python3 tools/deployment_settings.py check <client>.local.json                                     # exit 0 pass, 1 errors, 2 file unreadable
python3 tools/deployment_settings.py check <client>.local.json --strict                            # warnings fail as well
python3 tests/test_deployment_settings.py                                                          # checker tests
```

Keep filled files outside the repository; `packaging/*.local.json` is ignored by git as a safety net.

Keys:

| Key | Content | Rule |
|---|---|---|
| `$comment` | Free text | Optional, ignored |
| `settingsFormat` | `eelp-deployment-settings/1` | Exact value |
| `release` | `1.3.0.0` | Equals `SOLUTION_VERSION` in `tools/schema.py` |
| `dataSource` | `SharePoint` or `Dataverse` | Exact spelling (the values of `varDataSource`); Dataverse gives a warning |
| `environment.displayName` | Environment name shown in the Power Platform admin center | Non-empty |
| `environment.id` | Environment ID | GUID, or `Default-<tenant GUID>` for the default environment |
| `environment.url` | Environment URL | `https://<org>.crm<n>.dynamics.com/` |
| `sharePoint.siteUrl` | EELP site (SharePoint only) | `https://<tenant>.sharepoint.com/sites/<name>` or `/teams/<name>`; no admin or OneDrive host, page, query or fragment |
| `sharePoint.pnpClientId` | Application (client) ID of the app registration for the scripts (SharePoint only) | GUID |
| `serviceAccount` | User principal name of the flow owner | Email address |
| `securityGroups` (SharePoint) or `securityRoles` (Dataverse) | The names that must exist | Exactly the five EELP names of the data source; the names are fixed, so this list confirms them rather than renaming them |
| `EnvironmentVariables` | `[{"SchemaName", "Value"}]` | Every variable of the data source exactly once; values are strings; value rules in section 3.6 |
| `ConnectionReferences` | `[{"LogicalName", "ConnectionId", "ConnectorId"}]` | Every reference of the data source exactly once; `ConnectorId` is `/providers/Microsoft.PowerApps/apis/<connector>`; `ConnectionId` non-empty without white space |

`EnvironmentVariables` and `ConnectionReferences` use the key names of the Power Platform CLI deployment settings file (`pac solution create-settings`), so the two arrays can be copied into a settings file for `pac solution import --settings-file`. The other keys are EELP-specific; pass only the two arrays to `pac`.

Errors and warnings (choice documented here):

| Finding | Result | Reason |
|---|---|---|
| Malformed JSON, duplicate JSON key at any level, root not an object | Error | The file cannot be trusted (one leading UTF-8 byte order mark, as Windows editors write it, is accepted) |
| Unknown key at any level | Error | A mistyped key leaves the intended setting unset while the file looks complete |
| Key name that suggests a secret, or a value that looks like a token, client secret, private key or signature | Error | Connections are signed in interactively; secrets never belong in the file |
| `{{...}}` or `<...>` value left in | Error | Unfilled value |
| Fill-in token embedded, nested or spaced (`https://<tenant>.sharepoint.com/...`, `<<NAME>>`, `{ {NAME} }`) | Error | Unfilled value |
| Leading or trailing white space, a control character (tab, line break), an invisible format character (zero-width space, byte order mark, direction mark) or a non-standard space (no-break space) in any value | Error | The value is copied verbatim into the environment variable or compared with a typed confirmation, and the character cannot be seen in review |
| Space inside `eelp_ExpenseThresholds` or around an entry of `eelp_FinanceApprovers` | Error | The flows split at `;` without trimming, so the entry would never match |
| Number that is not a plain ASCII decimal (`NaN`, `Infinity`, `1e3`, `1_000`, non-ASCII digits) | Error | The flow expressions do not read it the same way |
| Email address over the RFC 5321 lengths (64 before `@`, 63 per domain label, 254 in total) | Error | Not a deliverable address |
| Reserved example domain (`example.com`, `example.org`, `example.net`), all-zero GUID | Error | Not a client value |
| The repository's own reference site, app or environment value from `tools/schema.py` | Error | Prevents deploying a client against the reference tenant |
| Missing variable or connection reference, variable or reference of the other data source, duplicate entry | Error | Unmapped or wrong contract |
| Invalid group or role name (with an exact-spelling hint for case differences), missing or duplicate name | Error | The flows and the app look the names up exactly |
| Invalid data source value | Error | The app accepts `SharePoint` or `Dataverse` only |
| Invalid email, URL, GUID, number or threshold string | Error | The flows would fail at run time |
| List or library title different from the template | Error | The scripts create fixed titles |
| `dataSource` is `Dataverse` | Warning | Experimental, excluded from release claims |
| Email address with capital letters | Warning | EELP compares addresses in lowercase |
| Receipt threshold above the Finance approval threshold | Warning | Allowed, but usually a typing mistake |

The checker does not contact the tenant. It cannot confirm that a mailbox, site, environment, connection or app registration exists; those checks belong to the deployment steps.

## 8. Owner-export-needed items and how to close them

| Item | Closing step | Evidence |
|---|---|---|
| Managed solution with the canvas app, the 13 SharePoint flows, 26 environment variable definitions and 3 connection references | Build EELP in a development environment of the owner (Studio checklist, flow import, variables, references), run the acceptance tests, then export the solution as managed | Exported `.zip` with its version, and an import log from a second, clean environment |
| Published app deep link | Publish the app in the client environment and copy the link | Value of `eelp_ApplicationUrl` passes the checker |
| Dataverse variant | `pac solution pack`, `pac solution import`, then the smoke test in `docs/flow-deployment-guide.md` section 11 | Only after it passes may the Dataverse variant leave experimental status |

## 9. Keeping this inventory current

When `tools/schema.py` adds or removes a list, flow, environment variable or connection reference, run `python3 tools/build.py`, regenerate both templates with `python3 tools/deployment_settings.py template --data-source <SharePoint|Dataverse> --out packaging/<file>`, update sections 3 and 6 here, and run `python3 tests/test_deployment_settings.py` and `python3 tests/validate.py`.
