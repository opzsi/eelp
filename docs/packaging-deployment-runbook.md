# EELP deployment runbook: install, upgrade, rollback

Applies to release 1.3.0.0 in a client tenant. This runbook orders the existing deployment steps (`README.md` section Deployment, `docs/flow-deployment-guide.md`, `docs/studio-build-checklist.md`) into guarded install, upgrade and rollback procedures, and adds backup, confirmation and decision points. It does not replace those documents; where a step is described there, this runbook points to it.

## 1. State in this run

- Nothing in this runbook was executed against a tenant. No environment was contacted, no solution was imported, exported or checked, and `pac` and PowerShell were not available where the guard was written.
- `tools/deployment_guard.py` was tested offline only (`tests/test_packaging_guards.py`): dry run, confirmation, settings refusal, version rules, plan order and failure handling, with a recording executor in place of the real commands.
- No managed solution exists yet (owner-export-needed). Until it does, the SharePoint install uses the generated unmanaged flow solution `dist/EELP-Flows-SharePoint_1_3_0_0.zip` (never imported into a tenant; `dist/README.md`) or imports the flow definitions by hand, and the app is built in Studio.
- "The EELP solution" below is `EELPFlowsSharePoint` for the SharePoint variant and `EELPCore` for the Dataverse variant (`docs/packaging-solution-strategy.md` section 2). The guard checks the unique name of every package against the data source.
- Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. The guard plans it only with `--allow-experimental-dataverse`, for a test environment.

## 2. The guard

`tools/deployment_guard.py` holds every decision that can be made offline, so the decisions are tested. The tenant-facing work stays in the existing PowerShell scripts and in `pac`; the guard calls them as argument lists, never through a shell.

| Property | Behaviour |
|---|---|
| Default | Dry run. The guard checks, prints the plan with every command line, and executes nothing: no command, no file, no tenant contact. |
| Mutating run | Only with `--apply`. |
| Confirmation | With `--apply`, the operator types the environment display name from the settings file (`environment.displayName`), exactly, case-sensitive. Any other answer, an empty answer or end of input aborts with exit code 3 before the first step. `--confirm-environment <name>` supplies the same answer without the prompt. |
| Settings | The settings file must pass `tools/deployment_settings.py check`. A template, an unfilled `{{...}}` or `<...>` value, a reserved example domain, the all-zero GUID or a value of the repository's own reference tenant is refused (exit code 1). |
| Operator steps | Steps that only a person can do (Studio build, flow import by hand, checks in the portal, smoke items) are printed in order. With `--apply` each one waits until the operator types `done`; any other answer stops the run. |
| Failure | The first command with a non-zero exit code stops the run; later steps are not executed (exit code 4). Section 9 lists the recovery per stage. |
| Records | Backups and the pac settings file go to `--backup-dir` (default `./eelp-backup-<timestamp>`, ignored by git). A folder inside the repository with another name is refused. |

Exit codes: 0 plan printed or completed, 1 preflight failed, 2 file unreadable, 3 confirmation missing or wrong, 4 step failed or stopped.

Step kinds in the printed plan: `local file, no tenant`; `tenant read` (`pac solution list`, `pac solution export`); `tenant backup` (`pac admin backup`); `TENANT CHANGE` (scripts without `-DryRun`, `pac solution import`); `TENANT DELETE` (`pac solution delete`); `operator step`.

## 3. Preflight

Run on the implementer workstation before every install, upgrade or rollback. Steps 1 to 4 are offline.

| # | Check | Command | Pass |
|---|---|---|---|
| 1 | Repository | `python3 tests/validate.py` | `PASSED` |
| 2 | Settings file | `python3 tools/deployment_settings.py check <client>.local.json --strict` | `PASSED: 0 error(s), 0 warning(s)` (the Dataverse warning is expected for the experimental variant only) |
| 3 | Package (when a solution zip is used) | `python3 tools/solution_checker_gate.py <checker-output> --summary-out <record>/gate-summary.json` | `PASSED`; `--strict` for production (`docs/packaging-solution-strategy.md` section 5) |
| 4 | Plan | `python3 tools/deployment_guard.py <install|upgrade|rollback> --settings <client>.local.json ...` (dry run) | `Plan: ...` printed, exit code 0, no `ERROR` line |
| 5 | Tools | `pwsh -Version` (7.x), `Get-Module -ListAvailable PnP.PowerShell` in PowerShell, `pac help` | All present. The guard checks that `pwsh` and `pac` are on PATH; `Deploy-EELP.ps1` checks the PnP module itself. |
| 6 | Sign-in | `pac auth create --name eelp-<client> --environment <environment-url>`, then `pac auth list` | The selected profile is the client environment of the settings file. Older CLI versions use `--url`. |
| 7 | Installed version | `pac solution list --environment <environment-url>` | Install: the EELP solution absent. Upgrade or rollback: version and managed or unmanaged as passed to the guard. |
| 8 | Prerequisites | `docs/packaging-inventory.md` section 4 | Site exists and the implementer owns it; service account licensed with mailbox; app registration consented; managers recorded in Entra ID; mailboxes exist |
| 9 | Change window | Agreed with the client | No approval open that must not be interrupted (approval flows poll every 15 minutes, `docs/flow-deployment-guide.md` section 6) |

The guard repeats steps 2, 3 (summary verdict) and 4 internally and adds: version rules (section 5 and 7), package identity (unique name of the data source, version, managed flag read from `solution.xml` inside the zip without extracting it), tool presence, and the backup folder location.

First install only: `eelp_ApplicationUrl` needs the link of the published app, which does not exist before the install. Leave it at `{{APPLICATION_URL}}` and pass `--application-url-after-publish` to `install`. The guard then accepts that one unfilled value, leaves the variable out of the pac settings file (the import keeps the solution default) and adds an operator step to set the real link after publishing. Any other unfilled value is still refused, and the option is refused for upgrade and rollback.

## 4. Install (new client environment)

```
python3 tools/deployment_guard.py install --settings <client>.local.json [--application-url-after-publish] \
    [--package <solution zip> --checker-summary <gate-summary.json>] [--backup-dir <folder>]
```

Review the dry run, then repeat the same command with `--apply`. The plan, in order:

1. Create the backup folder (local).
2. `pac solution list`, then confirm that the EELP solution is not listed. If it is, stop: this is an upgrade.
3. `scripts/Deploy-EELP.ps1 -SiteUrl <site> -ClientId <id>`: offline template checks, the `Read-PnPSiteTemplate` gate, then lists, library, unique and indexed columns, list verification.
4. `scripts/Set-EELPSecurity.ps1 -SiteUrl <site> -ClientId <id>`: groups, permission levels, list, own-item and folder permissions, verification. Then add the group members (`docs/packaging-access-matrix.md` section 3).
5. With a package: write `pac-settings.local.json` into the backup folder (the `EnvironmentVariables` and `ConnectionReferences` arrays of the settings file), then `pac solution import --environment <url> --path <zip> --settings-file <file>` (unmanaged packages add `--publish-changes`), then check every connection reference and variable in the solution. The import does not pass `--activate-plugins`: the flows are turned on by hand in step 6, in the documented order. For the current SharePoint state the package is `dist/EELP-Flows-SharePoint_1_3_0_0.zip`; the guard warns that it is unmanaged and has never been imported. Without a package: create the solution, its variables and references, and import the 13 flow definitions by hand (`docs/flow-deployment-guide.md` sections 3 to 5).
6. Turn the flows on in the order of `docs/flow-deployment-guide.md` section 5 step 6.
7. Build the app in Studio (without a package) or open the imported app, publish, and share EELP with the EELP Employees Entra ID security group as User. Co-owner only for EELP Administrators.
8. First install with `--application-url-after-publish`: copy the web link of the published app into the settings file, run the checker again, set the current value of `eelp_ApplicationUrl` in the solution.
9. Smoke checklist (section 8).

Dataverse (experimental): `--package` is required (`pac solution pack` of `dataverse/solution/`), there are no PnP steps, and the EELP security roles are assigned after the import together with Basic User. Data migration is `dataverse/migration-guide.md`.

## 5. Upgrade (installed release 1.2.0.0 or later)

```
python3 tools/deployment_guard.py upgrade --settings <client>.local.json \
    --installed-version <x.y.z.b> --installed-type managed|unmanaged \
    [--previous-package <archived zip of the installed release>] \
    [--package <new zip> --checker-summary <gate-summary.json>] [--allow-major] [--no-environment-backup]
```

Version rules enforced by the guard:

| Rule | Result |
|---|---|
| Installed older than 1.2.0.0 (release 1.0 site) | Refused: run `scripts/Update-EELPRelease.ps1` first (`README.md` Deployment step 2) |
| Installed equal to or newer than the repository release | Refused: nothing to upgrade, or it is a rollback |
| Major version changes | Refused without `--allow-major` |
| New package major.minor.patch differs from `SOLUTION_VERSION` | Refused |
| Installation managed, new package unmanaged | Refused (unmanaged layer over managed) |
| Installation managed, no `--previous-package` | Refused: a managed solution cannot be exported, so the archived zip of the installed release is the solution backup |
| Installation managed, no `--package` | Refused: managed components are replaced by the new managed zip, never edited by hand |
| `--no-environment-backup` with Dataverse | Refused |

The plan, in order:

1. Backup folder; `pac solution list` and confirmation of the installed version and type.
2. **Backup before any change:**
   - unmanaged installation: `pac solution export --environment <url> --name <solution> --path <backup>/<solution>-<installed>-unmanaged-backup.zip`;
   - managed installation: copy of the archived package (`--previous-package`, version checked against `--installed-version`) into the backup folder;
   - `pac admin backup --environment <url> --label "EELP before upgrade <target>"`. Not every environment type accepts a manual backup; if the command is refused, the run stops. Record the time of the latest system backup from the admin center and, for the SharePoint variant only, run again with `--no-environment-backup`;
   - SharePoint snapshot (operator step): `Get-PnPSiteTemplate -Out <backup>/eelp-site-before.pnp.xml -Handlers Fields,ContentTypes,Lists,SiteSecurity`, and a list export to Excel or CSV where the client wants an item copy. SharePoint also keeps version history and a 93 day recycle bin (`MANUAL.md` section 8.5).
3. `Deploy-EELP.ps1` and `Set-EELPSecurity.ps1` (release 1.3 creates and secures Document Acknowledgements). Both are idempotent.
4. With a package: pac settings file, then `pac solution import ...`, adding `--stage-and-upgrade` for a managed package (old components that the new version no longer contains are removed). Without a package: turn off and re-import the changed flow definitions; for 1.2 to 1.3 these are the five approval flows and EELP Operations Maintenance (`docs/flow-deployment-guide.md` section 5 step 7).
5. From release 1.2: let approval runs started under 1.2 finish or cancel them (they still wait on Microsoft Approvals), then remove the EELP Approvals connection reference.
6. Flows on in the documented order; app rebuilt or updated in Studio per `docs/studio-build-checklist.md` when no package is used. If the four Power Apps flows were added to an earlier app version, remove and add them again (`docs/flow-deployment-guide.md` section 5 step 7).
7. Smoke checklist (section 8).

## 6. Decision points

| When | Question | Go | No go |
|---|---|---|---|
| Before `--apply` | Dry run without `ERROR`, checker gate PASS, backup target agreed, change window agreed | Run with `--apply` | Fix the finding; nothing was changed |
| After the backup steps | Backup zip, environment backup (or recorded system backup time) and site snapshot exist in the backup folder | Continue | Stop (type anything but `done`); nothing was changed yet |
| After `Deploy-EELP.ps1` or `Set-EELPSecurity.ps1` | The script ended without an exception; the verification lists no difference | Continue | Section 9, rows 3 and 4. The template is additive; no rollback of SharePoint is needed to retry. |
| After `pac solution import` | Import succeeded; every connection reference connected; every variable value matches the settings file | Continue | Section 9, row 5 |
| After the flows are on | All 13 flows On, no run failed | Smoke checklist | Section 9, row 6 |
| Smoke checklist | SMOKE-01 to SMOKE-06 pass | Release accepted for acceptance testing | Fix forward when the cause is a value or a connection (minutes, no data at risk). Roll back (section 7) when a flow or the app misbehaves and the fix is not known within the change window, or when data is being written wrongly. |

Roll back early when items are being written with wrong values: each further run adds records to correct. Turn the affected flow off first; that stops new writes without losing the item state.

## 7. Rollback

```
python3 tools/deployment_guard.py rollback --settings <client>.local.json --strategy <strategy> --rollback-to <x.y.z.b> \
    --installed-type managed|unmanaged [--previous-package <zip>] [--pac-settings <archived pac settings>] [--baseline-ref <git ref>] [--allow-solution-delete]
```

The rollback runs from the checkout of the installed release (the repository release must equal the installed version) and returns to an older one.

| Strategy | Use when | What it does | Data |
|---|---|---|---|
| `previous-definitions` | SharePoint variant without a managed package; the only path back to the release 1.2 baseline | Backups, flows of the current release off, previous flow definitions imported from the git ref (`--baseline-ref`, default `439f554` for 1.2.0.0), for 1.2 the EELP Approvals connection reference recreated, previous app version restored (Power Apps, Details, Versions, Restore) | SharePoint data stays. Lists and columns the newer release added stay; the previous release ignores them (`MANUAL.md` section 8.6). |
| `reimport-unmanaged` | Unmanaged installation (test or pilot without managed package) and an unmanaged export of the previous release | Backup export of the current state, then `pac solution import` of the previous unmanaged zip with `--publish-changes` | An unmanaged import does not remove components the newer release added; remove them by hand as listed in the release notes. |
| `delete-and-reimport-managed` | Managed SharePoint installation and the archived managed zip and pac settings file of the previous release | Backups, flows off, `pac solution delete --solution-name <solution>`, `pac solution import` of the previous managed zip with its archived settings, app shared again | SharePoint data stays in the lists. Flow run history and the app's version history in the environment are removed with the solution. Refused on Dataverse. Needs `--allow-solution-delete`. |
| `restore-environment-backup` | Dataverse variant, or a managed installation without the previous package | Operator steps only: flows off, restore of the backup taken before the change in the Power Platform admin center, version and connections checked, flows on | A restore overwrites the whole environment: everything written after the backup time is lost, including other solutions in it. SharePoint lists are not part of an environment backup. |

Rules that apply to every strategy:

- A managed solution is never imported over a newer installed version as a way back: use one of the strategies above.
- Leave balances are never corrected by hand after a rollback. Reset items in Error as in `docs/flow-deployment-guide.md` section 9; balance corrections are ledger Adjustment entries (`MANUAL.md` section 8.2).
- After the rollback, run the smoke checklist against the restored release.

## 8. Post-install smoke checklist

Smoke items prove that the installation is wired; they are not the acceptance tests (`docs/flow-deployment-guide.md` section 10, app specification section 10). Use synthetic content agreed with the client, real accounts, and cancel or mark the records afterwards. The scenario IDs refer to `flow/test-cases.json`.

| ID | Item | Pass |
|---|---|---|
| SMOKE-01 | Every EELP flow is On; each connection reference shows a connection | All 13 On, all Connected |
| SMOKE-02 | A member of EELP Administrators opens EELP | No load error; Administration shows release 1.3.0.0 and the user context status Loaded |
| SMOKE-03 | Leave approve path (LV-01): an employee with a Leave Balances row submits one leave request, the manager approves on Approvals | Within about 15 minutes the request is Approved and one Deduction is Posted |
| SMOKE-04 | Expense approve path (EX-01): a claim below the receipt threshold, approved by the manager | Claim Approved; the Finance mailbox receives the payment request |
| SMOKE-05 | Document approve path (DA-01): a document submitted to a department folder with an active Approval Matrix rule, approved by the matrix approver | Request and library file Approved |
| SMOKE-06 | Failure channel quiet | No item in Error; no failure mail to the EELP administrator mailbox during SMOKE-03 to SMOKE-05 |

## 9. Failure recovery

| # | Stage that failed | State left behind | Recovery |
|---|---|---|---|
| 1 | Preflight (exit 1) or confirmation (exit 3) | Nothing changed | Fix the finding, run the dry run again |
| 2 | Backup step (`pac solution export` or `pac admin backup`) | Nothing changed in EELP; a partial file may be in the backup folder | Delete the partial file, check the sign-in profile (`pac auth list`) and the permissions (`docs/packaging-access-matrix.md` section 2), run again. Do not continue without a backup. |
| 3 | `Deploy-EELP.ps1` | Template partly applied (lists and columns are additive) | Read the exception; fix the cause (`docs/packaging-troubleshooting.md`); run the guard again. The script checks the current state, so a second run completes the rest. |
| 4 | `Set-EELPSecurity.ps1` | Some groups or permissions applied | Run again; it is idempotent and ends with a verification. Until it is compliant, do not add members to the groups. |
| 5 | `pac solution import` | Import rolled back by the platform for a failed synchronous import, or partly applied for an upgrade | Read the import log (`pac solution import` prints the job result; the maker portal shows the import history). Fix connection references or missing dependencies, then import again. If a staged upgrade left the solution in holding state, complete it with `pac solution upgrade --environment <url> --solution-name <solution>` once the cause is fixed, or roll back (section 7). |
| 6 | Flows do not turn on, or the first runs fail | Components installed, behaviour wrong | `docs/packaging-troubleshooting.md`. Leave the failing flow off; items it should have processed stay Submitted and run when it is turned on. |
| 7 | Smoke item fails | Release installed | Decision point in section 6: fix forward or roll back |
| 8 | Operator stopped at a step (exit 4) | Everything before that step was done | The printed step ID shows where. Run the guard again after fixing; steps before it are idempotent (scripts, import of the same version) or read-only. |
