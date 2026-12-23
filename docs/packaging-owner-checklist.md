# EELP owner click checklist (release 1.3.0.0)

Every step in this checklist is an **OWNER** step: it needs a signed-in person with rights in a Microsoft 365 tenant and a Power Platform environment, so it cannot be done from this repository. The steps are in the order they have to happen, each with the clicks or commands and the evidence to keep.

**Not done in this run.** None of these steps was performed while the packaging pack was prepared. No tenant was accessed, no solution was exported, checked or imported, no connection, environment variable, group member or role was set, nothing was published, shared or bought, and nothing was made public. Every value below is a fill-in value in angle brackets or a fictitious example (Contoso).

Menu names follow the Power Apps maker portal (`make.powerapps.com`), the Power Platform admin center and SharePoint as documented by Microsoft at the time of writing; Microsoft renames menus from time to time. `pac` commands were not run in this work (no Power Platform CLI and no tenant in the authoring environment): before each one, run `pac <command> help` and adjust the flag names if your CLI version differs.

## 0. Before you start

| Item | Value to have ready |
|---|---|
| Development environment | Where EELP is built and the managed solution is exported, for example `Contoso EELP Dev` (unmanaged components live only here) |
| Clean demo or test environment | Type Sandbox or Developer, empty of EELP, for example `Contoso EELP Demo` (`docs/packaging-demo.md` section 2) |
| Demo SharePoint site | `https://<tenant>.sharepoint.com/sites/EELP-Demo`, English, you as owner |
| Service account | `<service-account>@<client-domain>`, licensed, with a mailbox |
| Repository checkout | This repository at the release commit; `python3 tests/validate.py` prints `PASSED` |
| Release record folder | Created in step O-11 first, so evidence can be saved as you go |

## O-01 OWNER: put the app into the solution in the development environment

The managed export must contain the canvas app, so the app must exist in the solution first.

1. Import `dist/EELP-Flows-SharePoint_1_3_0_0.zip` into the development environment (maker portal, choose the environment top right, **Solutions**, **Import solution**, **Browse**, select the zip, **Next**, map each connection reference to a connection of the service account, **Import**), or create the flows by hand (`docs/flow-deployment-guide.md` sections 3 to 5).
2. Build EELP in Power Apps Studio inside that solution (**Solutions**, open **EELPFlowsSharePoint**, **New**, **App**, **Canvas app**), following `docs/studio-build-checklist.md` and `app/src/README.md`. Run `docs/visual-qa-checklist.md`, then **Save** and **Publish**.
3. If the app was built outside the solution: open the solution, **Add existing**, **App**, **Canvas app**, select EELP, **Add**.

Evidence: screenshot of the solution object list showing the app, 13 flows, 3 connection references and 26 environment variables; the visual QA checklist with results.

## O-02 OWNER: set the version and export the managed solution

1. Solution, **Settings**, **Version** (strategy section 3): check that the version is `1.3.0.0` (the value of `SOLUTION_VERSION` in `tools/schema.py`). A re-export of the same release without functional change is `1.3.0.1` (`docs/packaging-solution-strategy.md` section 3).
2. **Solutions**, select **EELPFlowsSharePoint** (tick the row), **Export solution** on the command bar.
3. **Publish** when the panel offers it, wait for it to finish, then **Next**.
4. Choose **Managed**, confirm the version number, **Export**. When the notification bar says the export is ready, select **Download**.
5. Also export **Unmanaged** once and keep it in the release record: it is the source backup of the development environment, never imported into a client environment.

Command alternative, as in `docs/packaging-solution-strategy.md` section 4 (not run in this work):

```
pac auth create --name eelp-dev --environment <dev-environment-url>
pac solution online-version --environment <dev-environment-url> --solution-name EELPFlowsSharePoint --solution-version 1.3.0.0
pac solution export --environment <dev-environment-url> --name EELPFlowsSharePoint --path <release-folder>/01-export/EELPFlowsSharePoint_1_3_0_0.zip
pac solution export --environment <dev-environment-url> --name EELPFlowsSharePoint --path <release-folder>/01-export/EELPFlowsSharePoint_1_3_0_0_managed.zip --managed
pac solution create-settings --solution-zip <release-folder>/01-export/EELPFlowsSharePoint_1_3_0_0_managed.zip --settings-file <release-folder>/01-export/pac-settings.reference.json
```

Compare the names in `pac-settings.reference.json` with `flow/environment-variables.json`: 26 variables and 3 connection references for the SharePoint variant.

6. Confirm the package identity offline with the dry run of the guard; it reads `solution.xml` inside the zip without extracting it: `python3 tools/deployment_guard.py install --settings <demo>.local.json --package <managed zip>` must print `Package ...: EELPFlowsSharePoint 1.3.0.0, managed.`
7. Record the hash: `sha256sum <zip>` (Linux, macOS) or `Get-FileHash -Algorithm SHA256 <zip>` (PowerShell).

Evidence: the managed zip, the unmanaged zip, `pac-settings.reference.json`, `SHA256SUMS.txt`, a screenshot of the export panel with Managed selected, the guard line naming the package.

## O-03 OWNER: run solution checker live

1. Maker portal: **Solutions**, select **EELPFlowsSharePoint** in the development environment, **Solution checker**, **Run**. When it finishes, **Solution checker**, **View results**, then **Download results**.
2. Or with the CLI (not run in this work):

```
pac solution check --path <release-folder>/01-export/EELPFlowsSharePoint_1_3_0_0_managed.zip --outputDirectory <release-folder>/02-checker --geo <geo>
```

3. Record the CLI version: `pac help` prints it in the first lines; save that output.

Evidence: the downloaded results file unchanged, the CLI version, the date and the environment name.

## O-04 OWNER: feed the checker output to the gate

```
python3 tools/solution_checker_gate.py <release-folder>/02-checker/<results file> --summary-out <release-folder>/02-checker/gate-summary.json
```

| Exit code | Meaning | Next |
|---|---|---|
| 0 | `PASSED`: no Critical, no unaccepted High, no unknown severity | Continue |
| 1 | `FAILED` | Fix in the development environment, export again (O-02), check again |
| 2 | Output unusable (malformed, empty, incomplete run) | Run the checker again; a portal download in another format can be tried |

A High finding may be accepted only with a written reason: `--accept <RULE>=<reason>`. For production use add `--strict` (Medium fails as well). The gate reads SARIF, a zip of SARIF files and CSV; it has only been tested on synthetic fixtures (`tests/fixtures/solution-checker/`), so if the real download is refused as unusable, keep the file and report it as a gap rather than editing it.

Evidence: `gate-summary.json` (holds the SHA-256 of the results file), the console output, the list of accepted rules with reasons and the name of the person who accepted them.

## O-05 OWNER: create the connections in the demo environment

Connections belong to an environment and a user, so they are created in the target environment, signed in as the service account.

1. Open a private browser window, sign in to `make.powerapps.com` as the service account, choose the demo environment.
2. **Connections** (in the left navigation, under **More** if it is not shown), **New connection**. Create one connection each for **SharePoint**, **Office 365 Outlook** and **Office 365 Users**; sign in as the service account when asked.
3. For each connection, select it and copy the connection ID from the browser address bar: the part after `/connections/<connector>/` and before `/details`. Check the format against the template value names in `packaging/deployment-settings.template.json`.
4. Check that each connection shows status **Connected**.

Evidence: screenshot of the connection list (name, owner, status), the three connection IDs written into the settings file only (they are client data; not in the repository).

## O-06 OWNER: fill the settings file with connection references and environment variables

1. Copy `packaging/deployment-settings.template.json` to the release record folder (outside the repository), for example `<release-folder>/03-settings/<client>-demo.local.json`.
2. Fill `environment.*`, `sharePoint.*`, `serviceAccount`, every `EnvironmentVariables` value and every `ConnectionReferences` `ConnectionId` (`docs/PACKAGING-MANUAL-ID.md` sections 4.2 to 4.4). On the first install `eelp_ApplicationUrl` stays `{{APPLICATION_URL}}`.
3. Check:

```
python3 tools/deployment_settings.py check <release-folder>/03-settings/<client>-demo.local.json --strict
```

Evidence: the checker output with `PASSED` (on the first install the single unfilled value `eelp_ApplicationUrl` is reported; the guard accepts it with `--application-url-after-publish`).

## O-07 OWNER: import into the clean demo environment

1. Dry run, read the whole plan:

```
python3 tools/deployment_guard.py install --settings <settings> --application-url-after-publish \
    --package <release-folder>/01-export/EELPFlowsSharePoint_1_3_0_0_managed.zip \
    --checker-summary <release-folder>/02-checker/gate-summary.json --backup-dir <release-folder>/04-import/eelp-backup-install
```

2. `pac auth create --name eelp-demo --environment <demo-environment-url>`, then `pac auth list`: the active profile must be the demo environment.
3. Run the same command with `--apply` and type the environment display name when asked. Answer `done` to each operator step only after doing it. The guard runs `Deploy-EELP.ps1`, `Set-EELPSecurity.ps1` and `pac solution import` with the pac settings file written from your settings file.
4. After the import, verify in the maker portal: **Solutions**, **EELPFlowsSharePoint**: shows **Managed** and version 1.3.0.0; **Connection references**: each one shows the service account connection; **Environment variables**: each **Current value** equals the settings file. If a value is wrong: select the variable, under **Current value** select **New value** (or edit the existing one), enter the value, **Save**. Never change the default value in a managed solution.
5. Turn the flows on in the documented order (`docs/flow-deployment-guide.md` section 5 step 6).
6. Publish and share the app: Power Apps, **Apps**, EELP, **Share**, add the EELP Employees Entra ID security group as **User**, **Share**. Copy the web link (**Details**, **Web link**) into `eelp_ApplicationUrl` in the settings file, check again (O-06 step 3), and set the same link as the current value of `eelp_ApplicationUrl` in the solution.

Evidence: the dry-run and apply console logs, `pac solution list` output after the import, screenshots of the connection references and environment variables pages, the flow list with every flow On.

## O-08 OWNER: assign groups and roles

Follow `docs/packaging-access-matrix.md` section 3.3:

1. Site, **Settings** (gear), **Site permissions**, **Advanced permissions settings**, **EELP Employees**, **New**, **Add users**: add the Entra ID security group of all EELP users.
2. The same for **EELP Managers**, **EELP HR**, **EELP Finance** and **EELP Administrators**, with individual user accounts only (nested groups are not recognised by the app). Add the service account to EELP Administrators.
3. Put the Finance approver accounts into `eelp_FinanceApprovers` (settings file and current value).
4. `./scripts/Set-EELPSecurity.ps1 -SiteUrl <site> -ClientId <id> -DryRun`, then without `-DryRun`: the Verification section must list no difference.
5. Power Platform admin center: the environment, **Settings**, **Users + permissions**, **Users**: the service account holds the role that lets it own flows and connections (Environment Maker is the usual minimum). If the environment is restricted to a security group, add the EELP Employees group.
6. SharePoint admin center, **Active sites**, the site, **Settings**, **External file sharing**: **Only people in your organization**.

Evidence: exported member list of each group, the Verification output of `Set-EELPSecurity.ps1`, a screenshot of the external sharing setting, the separation-of-duties gaps (`docs/packaging-access-matrix.md` section 5) acknowledged in writing by the client.

## O-09 OWNER: load the demo data (demo environment only)

`docs/packaging-demo.md` section 3 steps 4 to 7: demo accounts into the groups, `Import-SampleData.ps1` with the demo accounts (dry run first), `Set-EELPSecurity.ps1 -GrantBalanceReaders`. Before later demonstrations use the reset (`python3 tools/demo_reset.py`, dry run first).

Evidence: the `Import-SampleData.ps1` output with the 24 Created lines.

## O-10 OWNER: smoke test and sign-off

Run SMOKE-01 to SMOKE-06 (`docs/packaging-deployment-runbook.md` section 8) with real accounts and synthetic content.

| ID | Evidence to capture |
|---|---|
| SMOKE-01 | Screenshot of the solution flow list: 13 flows On; connection references Connected |
| SMOKE-02 | Screenshot of Administration as an EELP Administrators member: release 1.3.0.0, status Loaded |
| SMOKE-03 | Leave request reference, screenshot of the request Approved and of the Posted Deduction in Leave Balance Transactions, time from decision to Approved |
| SMOKE-04 | Claim reference, screenshot of the claim Approved, the payment request mail in the Finance mailbox (header only) |
| SMOKE-05 | Document request reference, screenshot of the request and the library file Approved |
| SMOKE-06 | Search of the administrator mailbox for EELP failure notices in the test window (none), Error view of each list empty |

Sign-off sheet (keep as a signed PDF in the release record):

| Field | Value |
|---|---|
| Environment display name and URL | |
| Solution and version, managed | EELPFlowsSharePoint 1.3.0.0, managed |
| Package SHA-256 | |
| Checker gate verdict and summary file | |
| SMOKE-01 to SMOKE-06 | pass or fail per item, with the evidence file names |
| Open findings and accepted risks | |
| Signed by (owner), date | |
| Signed by (client representative), date | |

The smoke test proves the wiring only; acceptance testing follows (`docs/PACKAGING-MANUAL-ID.md` section 12).

## O-11 OWNER: store the artifacts

Store the record outside this repository, in a location with access limited to the owner and the client's EELP Administrators, for example a document library of the client's project site. Never commit any of it to git: it holds client mailbox addresses, connection IDs and tenant names. The package part (folders 01 and 02) is the release record of `docs/packaging-solution-strategy.md` sections 5.4 and 6 and is kept for as long as the release is installed anywhere; the other folders belong to the client installation.

```
EELP-1.3.0.0-<client>/
  01-export/    managed zip, unmanaged zip, pac-settings.reference.json, SHA256SUMS.txt, export screenshot
  02-checker/   checker results as downloaded, gate-summary.json, gate console output, pac version, accepted rules
  03-settings/  <client>-demo.local.json, checker output
  04-import/    guard dry-run and apply logs, eelp-backup-install/ (pac settings file, backups), pac solution list output
  05-access/    group member exports, Set-EELPSecurity verification output, external sharing screenshot
  06-smoke/     evidence per SMOKE item, signed sign-off sheet
  07-acceptance/ filled acceptance results form, acceptance-summary.json, signed sign-off block and handover note (docs/packaging-acceptance.md, docs/packaging-pilot-scope.md)
  README.txt    who did what and when; repository commit of the release
```

Optional, not a tenant step: tag the release commit in git (`git tag v1.3.0 <commit>`), as described in `docs/packaging-solution-strategy.md` section 3. No tag was created in this work.

## Status of every owner step in this run

| Step | Status |
|---|---|
| O-01 App in the solution | Not done |
| O-02 Managed export | Not done; no managed solution exists |
| O-03 Solution checker live | Not done; only synthetic fixtures were gated |
| O-04 Gate on real output | Not done |
| O-05 Connections | Not done |
| O-06 Settings file | Not done; only synthetic test files exist |
| O-07 Import into a clean demo environment | Not done; `dist/EELP-Flows-SharePoint_1_3_0_0.zip` has never been imported |
| O-08 Groups and roles | Not done |
| O-09 Demo data | Not done |
| O-10 Smoke test and sign-off | Not done |
| O-11 Artifact storage | Not done |
