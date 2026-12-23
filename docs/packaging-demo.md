# EELP demo tenant setup and demo data reset

Applies to release 1.3.0.0, SharePoint data source. This document describes how to prepare a demo environment for a sales or pilot demonstration, which synthetic data the repository loads into it, and how to reset that data between demonstrations without any risk to a production environment.

## 1. State in this run

- The demo reset was never run against a tenant. `tools/demo_reset.py` was tested offline only (`tests/test_demo_reset.py`, recording executor in place of the real commands); `scripts/Reset-EELPDemoData.ps1` was checked for syntax with the tree-sitter PowerShell grammar and by static tests, but PowerShell and PnP.PowerShell were not available, so it has not executed.
- No demo environment was created, nothing was imported, published or bought. The steps below are for the owner (`docs/packaging-owner-checklist.md`).
- Every value in this document is a fill-in value in angle brackets (`<tenant>`, `<org>`) or a fictitious name (Contoso). No tenant identifier is used.
- Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. There is no Dataverse sample data and no Dataverse demo reset.

## 2. Demo environment prerequisites

| # | Prerequisite | Why | Check |
|---|---|---|---|
| 1 | A Power Platform environment of type **Sandbox** or **Developer**, with a Dataverse database, whose display name contains a demo word, for example `Contoso EELP Demo` | The reset tool refuses any other name (section 6); environment variables and connection references live in Dataverse also for the SharePoint variant | Power Platform admin center, Environments: Type column and Name |
| 2 | Never the tenant's default environment | The default environment is shared by every maker in the tenant; the reset tool refuses an `environment.id` that starts with `Default-` | Admin center, the environment, Details |
| 3 | A dedicated SharePoint site whose name contains a demo word, for example `https://<tenant>.sharepoint.com/sites/EELP-Demo`, English language, the implementer as owner | Permission level names are English; the reset tool refuses other site names | Site settings, Site information |
| 4 | Three demo accounts with a manager chain in Microsoft Entra ID: demo employee, their manager, the manager's manager (director) | The approval flows read the manager from the directory; the sample new hire request is approved by the director | Entra admin center, the user, Manager |
| 5 | A licensed service account with a mailbox that owns the flows and connections | Same as a client install (`docs/packaging-access-matrix.md` section 2) | Microsoft 365 admin center, the user, Licenses |
| 6 | An Entra ID app registration (public client, delegated SharePoint permissions) for `-ClientId` | The PowerShell scripts sign in interactively; no secret is used | Entra admin center, App registrations |
| 7 | A deployment settings file for the demo environment, outside the repository, passing `python3 tools/deployment_settings.py check <demo>.local.json --strict` | The reset tool and the deployment guard read the target from it | Checker prints `PASSED` |
| 8 | PowerShell 7 with `PnP.PowerShell` and Python 3.11 on the implementer workstation | The tool calls the scripts through `pwsh` | `pwsh -Version`, `python3 --version` |

## 3. Setup order

1. Create the demo environment and the demo site (prerequisites 1 to 3).
2. Fill the deployment settings file for the demo environment and run the checker (prerequisite 7).
3. Install with the deployment guard, dry run first: `python3 tools/deployment_guard.py install --settings <demo>.local.json --application-url-after-publish`, then the same command with `--apply` (`docs/packaging-deployment-runbook.md` section 4). For a demo, the unmanaged `dist/EELP-Flows-SharePoint_1_3_0_0.zip` is acceptable as `--package` once the solution checker gate has passed on it (`docs/packaging-owner-checklist.md` step O-04).
4. Add the demo accounts to the EELP groups: the demo employee to EELP Employees, the demo manager to EELP Managers and EELP Employees, a demo HR account to EELP HR if HR screens are shown (`docs/packaging-access-matrix.md` section 3.3).
5. Load the sample data with the demo accounts: `./scripts/Import-SampleData.ps1 -SiteUrl <site> -ClientId <id> -DemoUserEmail <employee> -DemoManagerEmail <manager> -DemoDirectorEmail <director> -DryRun`, then without `-DryRun`.
6. Give the demo employee Read on own balances: `./scripts/Set-EELPSecurity.ps1 -SiteUrl <site> -ClientId <id> -GrantBalanceReaders`.
7. Turn the flows on in the documented order and run SMOKE-01 and SMOKE-02 (`docs/packaging-deployment-runbook.md` section 8).
8. Before each demonstration: reset (section 5).

## 4. Seed data inventory

Derived from `scripts/Import-SampleData.ps1` (`tests/test_demo_reset.py` fails when the counts below differ from the script). All records are fictitious. Titles that carry a date use the import date (`<yyyyMMdd>`), so each import creates new references.

| List | Rows | Content |
|---|---|---|
| New Hire Requests | 2 | NH-...-1001 Financial Analyst, Finance, Draft; NH-...-1002 Human Resources Partner, HR, Completed |
| Onboarding Tasks | 3 | Tasks of NH-...-1002: two IT tasks Completed, one Manager task In Progress |
| Leave Requests | 2 | LV-...-2001 Annual, 5 days, Draft; LV-...-2002 Sick, 2 days, Approved |
| Leave Balances | 2 | Annual (18 entitled, 4 used, 14 remaining) and Sick (12, 2, 10) of the demo employee for the current year |
| Leave Balance Transactions | 1 | The Posted Deduction of 2 days for LV-...-2002 |
| Assets | 3 | AST-0001 laptop and AST-0002 monitor Assigned, AST-0003 phone Available |
| Asset Assignments | 2 | AST-0001 and AST-0002 Active for the demo employee |
| Visitors | 2 | Two Expected visitors hosted by the demo employee, privacy consent given |
| Expense Claims | 2 | EX-...-4001 Travel IDR 1,250,000 Draft; EX-...-4002 Training USD 245.50 Approved |
| Document Approvals | 2 | Remote Work Policy, HR, Draft; Facilities Services Agreement, Operations, Approved |
| Approval Matrix | 3 | Active rules: Policy for HR and Contract for Operations (demo manager), Invoice for Finance (demo director) |
| **Total** | **24** | 11 lists |

Not seeded (0 rows after a reset; filled by use of the app and the flows): Approval Queue, Document Acknowledgements, Operations Counters (EELP Operations Maintenance creates the counters on its next run, every 30 minutes) and the files of the Onboarding Documents library. How many rows a used demo site holds before a reset is unknown in advance; `reset-summary.json` records it per list.

Visibility in the demo, known from the list settings and not verified live: Leave Requests, Expense Claims, New Hire Requests, Visitors and Document Approvals let requesters read only items they created. The sample rows are created by the account that runs `Import-SampleData.ps1`, so the demo employee does not see them as own requests; members of EELP HR, EELP Finance (claims) and EELP Administrators do. For an employee-perspective demo, create fresh requests in EELP as the demo employee. The two sample Asset Assignments carry the correlation value `sample-load`, which EELP Asset Status Sync skips, so they get no assignee grant from the flow (same as a first import).

## 5. Reset plan

```
python3 tools/demo_reset.py --settings <demo>.local.json \
    --demo-user-email <employee> --demo-manager-email <manager> --demo-director-email <director> [--backup-dir <folder>]
```

Without `--apply` this is a dry run: the tool checks the settings and the names (section 6), prints the plan and executes nothing (no command, no folder, no tenant contact). Review it, then run the same command with `--apply` and type `RESET <environment display name>` when asked, for example `RESET Contoso EELP Demo` (case-sensitive; `--confirm "RESET <environment display name>"` supplies the same answer without the prompt). The plan, in order:

| Step | Kind | What happens |
|---|---|---|
| DRS-01 | local file, no tenant | Backup folder created (default `./eelp-backup-demo-reset-<timestamp>`, ignored by git) |
| DRS-02 | operator step | Confirm in the admin center that the environment type is Sandbox, Developer or Trial, not Production, and that the site is the agreed demo site (the tool cannot read the environment type offline) |
| DRS-03 | operator step | Turn off all 13 EELP flows, so deleting and re-creating items starts no approval, posting or maintenance run |
| DRS-04 | TENANT DELETE | `scripts/Reset-EELPDemoData.ps1 -SiteUrl <site> -ClientId <id> -BackupFolder <folder> -ConfirmSiteName <site name> -Apply`: exports every EELP list (all 14) and the files of Onboarding Documents to CSV, then moves the items to the site recycle bin. Folders, lists, columns, views, groups and permissions stay. |
| DRS-05 | operator step | Check one CSV per list and `reset-summary.json` in the backup folder, and the removed items in the recycle bin |
| DRS-06 | TENANT CHANGE | `scripts/Import-SampleData.ps1` with the demo accounts: the 24 rows of section 4 |
| DRS-07 | TENANT CHANGE | `scripts/Set-EELPSecurity.ps1 -GrantBalanceReaders`: permissions re-applied and verified, balance read grants |
| DRS-08 | operator step | Flows on in the documented order |
| DRS-09 | operator step | SMOKE-01 and SMOKE-02 pass; the sample data script printed Created for the 24 rows |

Each operator step waits until the operator types `done`; any other answer stops the run. The first failing command stops the run.

Exit codes: 0 plan printed or completed, 1 preflight failed, 2 file unreadable, 3 confirmation missing or wrong, 4 step failed or stopped.

## 6. Safeguards: a demo reset never reaches production

| Safeguard | Where | Result |
|---|---|---|
| Dry run by default | `tools/demo_reset.py`; `scripts/Reset-EELPDemoData.ps1` without `-Apply` | Nothing executed; the script exits before it connects |
| Typed confirmation `RESET <environment display name>` | `tools/demo_reset.py --apply` | Any other answer, an empty answer or end of input: exit 3, nothing executed |
| Allowlist: the environment display name and the site name must each contain a demo word as a separate word: `demo`, `dev`, `development`, `test`, `testing`, `sandbox` | Tool (both names), script (site name) | Refused as ambiguous otherwise, for example `Contoso EELP Pilot`, `EELP`, `EELP UAT`, `EELP Staging` |
| Denylist: no checked name may contain `prod`, `live` or `prd`, anywhere and in any case | Tool: display name, site name, environment URL host label, SharePoint tenant host label. Script: site name, and the site title after sign-in | Refused, even when a demo word is present (`Demo Prod`, `Go-Live Demo`, `EELPPROD`, `Pre-Production Test`) |
| Default environment | Tool | `environment.id` starting with `Default-` is refused whatever the name |
| Settings must pass the checker | Tool | Unfilled `{{...}}` values, example domains and the repository's reference tenant values are refused |
| Typed site name | Script | `-ConfirmSiteName` must equal the site name exactly before the script connects |
| EELP site check | Script, after sign-in | No Approval Queue list: refused, nothing changed |
| Backup before delete | Script | Every list is exported before the first item is removed; a failed export stops the run |
| Recycle bin, not permanent delete | Script | `Remove-PnPListItem -Recycle`: items are restorable from the site recycle bin for the tenant's retention period (93 days by default) |
| SharePoint only | Tool | `dataSource` Dataverse is refused |

Rules of the name check: words are split at spaces, hyphens, underscores, dots and camel case (`EELPDemo` is `eelp demo`); an all-capital run without a separator (`EELPDEMO`) is one word and therefore ambiguous. The production check looks at the name with every separator removed, so it also catches `P-R-O-D`. It is conservative: `Delivery Demo` contains `live` and is refused. Rename the environment or site rather than weakening the rule. To test a name: `python3 tools/demo_reset.py classify "<name>"`.

The name rule cannot see the environment type. Step DRS-02 is the human check for it, and the owner keeps demo and production in different environments and sites.

## 7. Failure recovery

| Stage | State | Recovery |
|---|---|---|
| Preflight (exit 1) or confirmation (exit 3) | Nothing changed | Fix the finding; dry run again |
| DRS-03 stopped | Possibly some flows off | Turn them on again, or continue later |
| DRS-04 fails during the export | Nothing deleted (export runs before delete) | Read the error, delete the partial CSV files, run again |
| DRS-04 fails during the delete | Some items in the recycle bin | Run the tool again (the remaining items are exported and removed), or restore from the site recycle bin (Site contents, Recycle bin, select, Restore) |
| DRS-06 fails | Some sample rows created | Run again: `Import-SampleData.ps1` skips rows whose Title exists |
| DRS-07 fails | Permissions partly re-applied | Run again; it is idempotent and ends with a verification |
| Wrong data deleted | Items in the recycle bin, CSV in the backup folder | Restore from the recycle bin; the CSV files are the second copy |

## 8. Tests and limits

`python3 tests/test_demo_reset.py` covers: the name rule (demo, production and ambiguous names), refusal of production, ambiguous, default and Dataverse targets with `--apply` and a correct confirmation (refused before any prompt), refusal of template, example and reference values, wrong confirmations, dry run without executor calls or folder creation, plan order, operator stop and failing command, equality of the name lists and the reset scope between the tool, the PowerShell script and `tools/schema.py`, the seed counts of section 4, and that the tool, the script and this document hold no GUID and no reference tenant value.

Not verified, because nothing ran against a tenant: `Remove-PnPListItem -Recycle` and `Get-PnPListItem` behaviour on the demo site, whether polling triggers process items changed while the flows were off once they are turned on again (the sample rows are Draft or already finalised, so the approval flows should not act on them, but this was not observed), and the duration of a reset on a used demo site.
