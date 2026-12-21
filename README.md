# EELP: Enterprise Employee Lifecycle Platform

EELP is a production-inspired Microsoft 365 reference solution for the employee lifecycle. It covers seven modules on a four-service stack: **Power Apps**, **Power Automate**, **SharePoint Online** and **Dataverse**. SharePoint is the default data source; Dataverse is a supported alternative selected by one variable.

All data in this repository is synthetic. No secrets or credentials are stored. SPFx is not included in this solution.

Example target site used in the documentation: `https://2s57pg.sharepoint.com/sites/EELP` (reference value only; nothing in this repository deploys to it automatically).

## Architecture

```
                         +--------------------------------------------+
   Employees, managers   |  Power Apps canvas app "EELP Employee"     |
   (phone, tablet,  ---->|  Dashboard | Home | New Leave Request     |
    desktop)             |  My Requests | Expense Claim | Approvals   |
                         |  Fluent design, responsive containers      |
                         +----------------------+---------------------+
                                                |  collections only (col*)
                                                |  App.OnStart: varDataSource
                         +----------------------v---------------------+
                         |  Data access layer (inside the app)        |
                         |  If(varDataSource = "SharePoint", ...,     |
                         |     "Dataverse", ...)                      |
                         +-----------+------------------+-------------+
                                     |                  |
                  default            |                  |  optional
                  +------------------v---+      +-------v--------------+
                  |  SharePoint Online   |      |  Dataverse           |
                  |  9 lists + library   |      |  9 tables (eelp_*)   |
                  |  PnP template        |      |  relationships, roles|
                  +----------+-----------+      +----------------------+
                             |  item created / modified
                  +----------v-----------+      +----------------------+
                  |  Power Automate      |----->|  Office 365 Outlook  |
                  |  Onboarding approval |      |  Approvals           |
                  |  Leave approval      |      +----------------------+
                  |  Expense approval    |
                  |  Scope_Main/Catch    |
                  +----------------------+
```

## Modules

| Module | Data (SharePoint list / Dataverse table) | Power Apps | Power Automate |
|---|---|---|---|
| Employee Onboarding | New Hire Requests, Onboarding Tasks, Onboarding Documents library (department folders) | Dashboard cards and recent activity | `onboarding-approval.json`: manager approval, task creation, notifications |
| Leave Management | Leave Requests, Leave Balances | New Leave Request, My Requests, Manager Approvals | `leave-approval.json`: manager notification, balance deduction, decision email |
| Asset Management | Assets, Asset Assignments | Home (assigned assets), Dashboard card | None (read model) |
| Visitor Management | Visitors | Home (upcoming visitors), Dashboard card | None (read model) |
| Expense Claim | Expense Claims | Expense Claim, My Requests, Manager Approvals | `expense-approval.json`: manager notification, finance review, decision emails |
| Document Approval | Document Approvals | Dashboard card | None (read model) |
| Dashboard | All of the above through collections | Dashboard screen: summary cards, pending approvals, status charts, recent activity | None |

## Repository layout

| Path | Content |
|---|---|
| `template/eelp.pnp.xml` | PnP provisioning template: site columns, content types, nine lists, library with folders, views |
| `scripts/Deploy-EELP.ps1` | Applies the template (`-SiteUrl`, `-ClientId`, `-DryRun`) |
| `scripts/Import-SampleData.ps1` | Imports synthetic sample data (`-DryRun` supported) |
| `flow/` | Three Power Automate workflow definitions, `environment-variables.json`, `test-cases.json` (19 synthetic cases) |
| `app/app-spec.md` | Build-ready canvas app specification with exact controls and Power Fx |
| `dataverse/` | Table definitions, column mapping, migration guide |
| `tools/` | Generators (`schema.py` is the single source of truth) |
| `tests/validate.py` | Consistency validator |
| `docs/` | `qa-report.md`, `naming-conventions.md`, `flow-deployment-guide.md` |
| `MANUAL.md` | User and administrator manual in Bahasa Indonesia |

## Data source

**Default: SharePoint.** The app starts with `Set(varDataSource, "SharePoint");` in `App.OnStart`. Screens bind only to collections (`colLeaveRequests`, `colLeaveBalances`, `colExpenseClaims`, `colAssets`, `colVisitors`, `colApprovals`, plus `colNewHires`, `colOnboardingTasks`, `colDocumentApprovals` for the Dashboard). The collections are loaded from the selected source, and every write uses `If(varDataSource = "SharePoint", Patch(SharePoint list), Patch(Dataverse table))`.

**Why SharePoint is the default:** it is included in Microsoft 365 licensing, deploys from one PnP template, and needs no premium licence for end users.

**How to switch:** follow section 7 of `app/app-spec.md` and `dataverse/migration-guide.md`: create the tables, migrate data, add the Dataverse data sources, change `varDataSource` to `"Dataverse"`, re-point the flows.

| Changes when switching | Does not change |
|---|---|
| The value of `varDataSource` | Screens, controls, navigation |
| The connector that serves the collections | Validation, balance and overlap checks |
| Flow triggers and actions (SharePoint to Dataverse) | Collection names and columns |
| Security model (item permissions to security roles) | Naming of columns (display names are identical) |

## Deployment steps

Prerequisites: PowerShell 7, the `PnP.PowerShell` module, a SharePoint site you administer, and an Entra ID app registration (public client, delegated SharePoint permissions) whose application (client) identifier you pass as `-ClientId`.

1. Validate the repository: `python3 tests/validate.py`.
2. Dry run the deployment: `./scripts/Deploy-EELP.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId <application-client-id> -DryRun`.
3. Apply the template: the same command without `-DryRun`. Sign-in is interactive; no secret is stored.
4. Import synthetic data: `./scripts/Import-SampleData.ps1 -SiteUrl ... -ClientId ... -DemoUserEmail <your lowercase email> -DemoManagerEmail <manager lowercase email> [-DryRun]`.
5. Import the three flows from `flow/` following `docs/flow-deployment-guide.md`: create the connection references, set the environment variables, confirm connector operations, turn the flows on and run the test cases.
6. Build the canvas app in Power Apps Studio from `app/app-spec.md`, connect the SharePoint lists, publish and share.

## Quality assurance

`python3 tests/validate.py` checks the template (FieldRef rules, prefixed internal names, views, folders), flows (trigger conditions, scopes, terminate, list and column names), Dataverse parity, the app spec (list and column references, collections, `varDataSource` switch, responsive containers, breakpoints, Fluent icons per screen), scripts and credential patterns. The scored assessment is in `docs/qa-report.md`.

Regenerate generated artefacts after editing `tools/schema.py`: `python3 tools/build.py`.

## Limits

Stated plainly:

- The solution was authored and statically validated. It has **not** been imported into Power Apps Studio or Power Automate, and the PnP template has not been applied to a tenant from this environment (no PowerShell was available). Formulas, flow operation identifiers, connector parameter names and Creator Kit property names must be confirmed during the first build.
- The canvas app cannot be shipped as an importable `.msapp` from this repository; it is delivered as a specification.
- Flow definitions are hand-authored workflow definitions. Connection references must be re-bound after import, and the `GetOnChangedItems` trigger operation should be confirmed in the target environment.
- The Fluent look uses native controls with Fluent tokens and imported Fluent System Icons (SVG, not bundled). Creator Kit or modern controls are optional substitutes.
- Collections are limited by the data row limit (2000). Working days exclude weekends but not public holidays. Currencies are not converted.
- Dataverse flows are described, not shipped. Security roles are described, not shipped as a solution.
- Document Approvals, Assets, Visitors and Onboarding Documents are read models in the app; no creation screen is provided for them in this release.

## AI assistance disclosure

This repository was produced with AI assistance (Kiro, an AI coding assistant) under the direction of the repository owner, who is responsible for review and acceptance. Generated content includes the schema, template, flows, specification, scripts, validator and documentation. All data is synthetic. Validate every artefact in a non-production environment before use.
