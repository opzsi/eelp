# EELP Dataverse Option and Migration Guide

SharePoint Online lists are the default data source of EELP. This folder defines the equivalent Dataverse model so that the data source can be changed without changing the canvas app screens.

## 1. Files

| File | Purpose |
|---|---|
| `tables.json` | Machine-readable table, column, choice and relationship definitions (one table per SharePoint list). |
| `mapping.csv` | One row per SharePoint column with its Dataverse logical name, display name and type. |
| `migration-guide.md` | This guide. |

`tables.json` and `mapping.csv` are generated from `tools/schema.py` together with the SharePoint template, which keeps both data sources aligned. `tests/validate.py` verifies that the same modules and columns exist on both sides.

## 2. Why SharePoint is the default

| Criterion | SharePoint lists | Dataverse |
|---|---|---|
| Licensing | Included with Microsoft 365 | Requires Power Apps premium or per-app licensing for users |
| Deployment | PnP template, minutes | Solution import and table creation |
| Relationships and referential integrity | Text keys only | Native lookups, cascading rules |
| Row-level security | Item permissions (manual) | Security roles and business units |
| Scale | Suitable up to tens of thousands of items per list | Designed for large transactional volumes |

Select Dataverse when relational integrity, row-level security or volume require it.

## 3. Table model

| Module | SharePoint list | Dataverse table (logical name) | Plural display name used in Power Fx |
|---|---|---|---|
| Employee Onboarding | New Hire Requests | `eelp_newhirerequest` | `EELP New Hire Requests` |
| Employee Onboarding | Onboarding Tasks | `eelp_onboardingtask` | `EELP Onboarding Tasks` |
| Leave Management | Leave Requests | `eelp_leaverequest` | `EELP Leave Requests` |
| Leave Management | Leave Balances | `eelp_leavebalance` | `EELP Leave Balances` |
| Asset Management | Assets | `eelp_asset` | `EELP Assets` |
| Asset Management | Asset Assignments | `eelp_assetassignment` | `EELP Asset Assignments` |
| Visitor Management | Visitors | `eelp_visitor` | `EELP Visitors` |
| Expense Claim | Expense Claims | `eelp_expenseclaim` | `EELP Expense Claims` |
| Document Approval | Document Approvals | `eelp_documentapproval` | `EELP Document Approvals` |

Relationships (many-to-one):

| Referencing table | Lookup column | Referenced table | Populated from |
|---|---|---|---|
| `eelp_onboardingtask` | `eelp_newhirerequestid` (display name `New Hire Request`) | `eelp_newhirerequest` | `EelpRequestRef` matched to the request Title |
| `eelp_assetassignment` | `eelp_assetid` (display name `Asset`) | `eelp_asset` | `EelpAssetTag` matched to the asset Title |

The text keys `EelpRequestRef` and `EelpAssetTag` are kept as columns so that the canvas app logic is identical on both sources. The lookup columns add integrity for reporting and for future relational features.

Email columns remain text (lowercase). They are not converted to Dataverse user lookups because the app and flows compare lowercase email strings.

The Onboarding Documents library stays in SharePoint. Dataverse is not used for file storage in this reference.

## 4. Creating the tables

1. Create a solution with unique name `EELPCore` and publisher prefix `eelp`.
2. For each table in `tables.json`: create a custom table with the schema name, display name and plural display name given; set the primary column to `eelp_name` with the display name from `primaryColumn.displayName`; use ownership **User or team**.
3. Add each column from `columns`: use the `displayName`, `logicalName` (schema name is `logicalName` with the prefix casing in `schemaName`), type and, for choices, the listed choice labels in order.
4. Add the two relationships listed under `relationships`.
5. Create the security roles **EELP Employee** (create, read own, update own on requests; read on balances, assets, visitors) and **EELP Manager** (read and update on rows where `Manager Email` equals the user; implement with team or business unit ownership as required by policy).
6. Publish all customisations.

Dataverse display names are used by Power Fx. Do not rename a column after the canvas app is built; if a rename is required, update `tools/schema.py`, regenerate with `python3 tools/build.py`, and rebuild the formulas.

## 5. Data migration

Preferred method: Power Query data flow or Power Automate bulk import, in the order below (parents before children).

| Order | Source list | Target table | Notes |
|---|---|---|---|
| 1 | New Hire Requests | `eelp_newhirerequest` | Map by `mapping.csv`. Keep the SharePoint Title as `eelp_name`. |
| 2 | Onboarding Tasks | `eelp_onboardingtask` | Resolve `New Hire Request` lookup by matching `EelpRequestRef` to `eelp_name`. |
| 3 | Assets | `eelp_asset` | |
| 4 | Asset Assignments | `eelp_assetassignment` | Resolve `Asset` lookup by matching `EelpAssetTag` to the asset `eelp_name`. |
| 5 | Leave Balances | `eelp_leavebalance` | |
| 6 | Leave Requests | `eelp_leaverequest` | Set `Flow Stage` to `Finalized` for decided rows to prevent re-notification. |
| 7 | Expense Claims | `eelp_expenseclaim` | Same rule for `Flow Stage`. |
| 8 | Visitors | `eelp_visitor` | |
| 9 | Document Approvals | `eelp_documentapproval` | |

Type conversions: SharePoint DateTime (date only) to Dataverse Date Only; Number to Decimal (2 places); Currency to Currency; Choice to Choice by label; Note to Multiple lines of text.

Validation after migration: compare row counts per list and table, and compare the sum of `Days`, `Amount` and `Remaining Days`.

Rollback: set `varDataSource` back to `"SharePoint"`. The SharePoint lists are not modified by the migration.

## 6. Flows

The delivered flows in `flow/` trigger on SharePoint lists. For Dataverse, create copies with these replacements:

| SharePoint element | Dataverse replacement |
|---|---|
| Trigger `When an item is created` / `created or modified` | `When a row is added, modified or deleted` (Dataverse), change type `Added or Modified`, table name from section 3, scope Organization |
| `Update item` / `Create item` | `Update a row` / `Add a new row` |
| `Get items` with `$filter` | `List rows` with the equivalent OData filter on logical names (for example `eelp_employeeemail eq '...'`) |
| Choice value `.../Value` | Choice label through the `Choice` option set formatted value (`_eelp_leavestatus_value@OData.Community.Display.V1.FormattedValue`) |

Keep the same trigger conditions and the `Flow Stage` guard so that the update performed by the flow does not start a second run.

## 7. Switching the canvas app

Follow section 7 of `app/app-spec.md`.
