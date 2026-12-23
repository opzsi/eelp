# EELP packaging and install troubleshooting

For the implementer and the client's EELP administrators during install, upgrade and rollback (release 1.3.0.0). Day-to-day user problems are in `MANUAL.md` section 9; flow failures after go-live in `MANUAL.md` section 8.1 and `docs/flow-deployment-guide.md` section 9.

How to read the tables: **Symptom**, then the **likely cause**, the **check** that confirms it, and the **fix**. Messages in `code` that start with `ERROR`, `FAILED`, `PREFLIGHT FAILED`, `ABORTED` or `STOPPED`, and the script messages quoted from `scripts/`, are the exact text of the EELP tools. Messages from Microsoft products are marked *example wording*: they show the kind of message to expect, the exact text and any code differ by product version and language, and no Microsoft error code is quoted as fact here. Nothing in this guide was observed in a client tenant during this run; the platform rows come from how the components are built, not from a live incident.

## 1. Settings file and guard refusals

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| `ERROR settings: $.EnvironmentVariables[eelp_FinanceMailbox].Value: unfilled value '{{FINANCE_MAILBOX}}'.` and `PREFLIGHT FAILED` | A template value was left in the client file | `python3 tools/deployment_settings.py check <client>.local.json` lists every unfilled value | Replace every `{{...}}` and `<...>` value. First install only: `eelp_ApplicationUrl` may stay `{{APPLICATION_URL}}` with `--application-url-after-publish` (runbook section 3). |
| `... uses a reserved example domain; set the client's mailbox.` | An `example.com`, `example.org` or `example.net` address was copied from documentation | Same command | Use the client's mailbox |
| `... contains the repository reference site from tools/schema.py ...` (or reference app ID, reference environment ID) | Values of the owner's reference tenant were copied | Same command | Use the client's site, app and environment |
| `... is used only by the other data source.` or `... missing: the connection reference is not mapped.` | The file was started from the wrong template, or a reference was deleted | `dataSource` in the file; compare with `packaging/deployment-settings.template.json` | Start again from the template of the data source in use |
| `ABORTED: the confirmation does not match the environment display name in the settings file. Nothing was executed.` | The typed name differs from `environment.displayName` (case, spaces, the URL typed instead of the name) | Compare with the value in the settings file | Type the display name exactly, or check that the settings file is the one for this environment. If the file names a different environment than intended, stop. |
| `--checker-summary is required with --apply and --package` | The solution checker gate has not run for this package | Release record folder | Run the checker and the gate (`docs/packaging-solution-strategy.md` section 5) |
| `installed ... is older than the release 1.2 baseline 1.2.0.0` | The site still runs release 1.0 | `pac solution list`; list columns of the site | `scripts/Update-EELPRelease.ps1` first (`README.md`, Deployment step 2) |
| `--previous-package is required when the installation is managed` | Managed upgrade without the archived package of the installed release | Release record of the installed version | Fetch the archived zip from the release record. Without it, the rollback path for this upgrade is `restore-environment-backup` only; decide that before continuing. |
| `pwsh is not installed or not on PATH` or `pac is not installed or not on PATH` | Workstation tools missing | `pwsh -Version`, `pac help` | Install PowerShell 7 and the Power Platform CLI; reopen the terminal |
| `FAILED at <step>: [Errno 2] No such file or directory: 'pac'` during `--apply` | The tool disappeared from PATH between the check and the step (another terminal profile) | `which pac` (or `where pac` on Windows) in the same terminal | Run the guard from the terminal where `pac` resolves |

## 2. Script and SharePoint problems

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| `PnP.PowerShell is not installed. Run: Install-Module PnP.PowerShell -Scope CurrentUser` | Module missing | `Get-Module -ListAvailable PnP.PowerShell` | Install it as printed |
| `Template rejected by Read-PnPSiteTemplate: ...` | The template does not pass the PnP schema of the installed module version | `python3 tests/validate.py`; module version | Use a released template from the repository (do not edit `template/eelp.pnp.xml` by hand; it is generated). Update PnP.PowerShell if the module is older than the schema version in the template. |
| Sign-in window opens and closes, then an access or consent message (*example wording: "Need admin approval"*) | App registration not consented, or the account is not allowed to use it | Entra ID, App registrations, the app, API permissions | Entra ID administrator grants the delegated SharePoint permissions (`docs/packaging-access-matrix.md` section 2) |
| Script stops with an access denied message from SharePoint (*example wording: "Access denied"*) | The signed-in account is not owner of the site | Site, Settings, Site permissions | Sign in with the site owner account; the scripts use delegated sign-in only |
| `Cannot enforce unique values on <list> / <column>: duplicate values ... Resolve them and run again.` | Existing items share a value that must be unique | Filter the list on the named values | Correct or remove the duplicates, run `Deploy-EELP.ps1` again |
| `... difference(s) remain. Review docs/security-model.md.` from `Set-EELPSecurity.ps1` | A permission could not be applied or someone changed permissions by hand | The warnings printed above the message | Run the script again; if a difference remains, remove the manual permission named in the warning |
| Permission level names not found, or Contribute and Read missing | Site created in a language other than English | Site, Settings, Language settings | Deploy to an English-language site (`docs/packaging-inventory.md` section 4) |
| A user sees "EELP could not load your data" or the operations screens are missing although they are in a group | The user is in the group through a nested Entra ID group | Group members: is the user listed directly? | Add the user directly to EELP Managers, EELP HR, EELP Finance or EELP Administrators (`docs/security-model.md` section 8) |
| A user gets access denied on a list in the app (*example wording*) | The user is not in EELP Employees, or the group was shared to a different security group | Site permissions, EELP Employees members | Add the Entra ID security group of all app users to EELP Employees |

## 3. Connection references and environment variables

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| Import fails or warns that connection references have no connection (*example wording: "connection reference ... is not connected"*) | `ConnectionId` in the pac settings file belongs to another environment, or the connection was created by another account | Power Automate, Connections, in the target environment, signed in as the service account: does the ID exist? | Create the connection as the service account in the target environment, copy its ID into the settings file, run the checker, write the pac settings file again, import again |
| Flows imported from `dist/EELP-Flows-SharePoint_1_3_0_0.zip` fail the import with a schema or missing component message | The generated zip has never been imported; its layout or a workflow attribute may differ from what the environment expects (`dist/README.md`) | The import log | Report the message to the owner; import the flows one by one from `flow/` (`docs/flow-deployment-guide.md` section 5) |
| Flows imported but show the connection as invalid or needing sign-in | The connection expired or the service account password changed | Connections list, status | Fix the connection (re-enter sign-in as the service account) |
| A flow fails at the first action that reads a list (*example wording: "list not found"*) | `eelp_List...` or `eelp_SiteUrl` current value wrong, or the variable has no current value and uses the solution default | Solution, Environment variables, Current value | Set the current value from the settings file. The checker already refuses list titles that differ from the template. |
| Approval mails link to `https://apps.powerapps.com/` instead of the app | `eelp_ApplicationUrl` kept the default after the first install | Current value of `eelp_ApplicationUrl` | Set the web link of the published app (runbook section 4, step 8) |
| Expense claims ask for a receipt or Finance at the wrong amount | `eelp_ExpenseThresholds` not confirmed with the client | Current value | Set the client's policy; every currency of the Currency Code column needs an entry |
| An environment variable appears twice in the solution | A variable created by hand and the same variable imported from a package | Solution, Environment variables, schema names | Keep the packaged one; delete the hand-made one in a development environment, never edit managed components in a client environment |

## 4. Flows that do not turn on or fail at once

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| Turning a flow on fails with a message about a policy (*example wording: "data loss prevention policy"*) | A data policy of the tenant puts SharePoint and Office 365 Outlook or Office 365 Users in different groups, or blocks one of them | Power Platform admin center, Policies, Data policies for the environment | The client's administrator places the three connectors in the same group for this environment. EELP uses no other connector (SharePoint variant). |
| Turning a flow on fails because of an invalid connection | Connection reference not mapped | Section 3, row 1 | As section 3 |
| The approval flows of release 1.2 do not turn on after a rollback | The EELP Approvals connection reference was removed during the 1.3 upgrade | Connection references in the solution | Recreate it with a connection of the service account (`previous-definitions` plan step) |
| A flow is on but never starts | Trigger conditions changed during import, or the flow was turned on before the lists existed | Flow, Settings, Trigger conditions; flow run history | Compare with the definition in `flow/`; turn off and on after the lists exist |
| EELP Get User Context returns status Error and the administrators get one mail per app start | The service account cannot read the members of the EELP groups | Run history of EELP Get User Context, the failed group action | The service account must be a member of EELP Administrators; check that the groups exist with the exact names |
| Approval flows stop with status Error; the Audit Note starts with `No manager is recorded in the directory for` | Requester has no manager in Entra ID | Entra ID user, Manager | Record the manager; reset the item (`MANUAL.md` section 8.1) |
| The account reaches its request limit (runs throttled or delayed) | More than about 50 decisions waiting at the same time on the Microsoft 365 limit | Power Platform admin center, capacity or analytics for the service account | Reduce open decisions or license the service account with Power Automate Premium (`docs/packaging-inventory.md` section 5) |

## 5. Solution import and layers

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| Upgrade imported but the old behaviour stays | An unmanaged change on a managed component (someone edited the flow or app in the client environment) sits above the managed layer | Solution, the component, Advanced, See solution layers: an "Active" unmanaged layer above the EELP solution | Remove the unmanaged layer ("Remove active customizations") after recording what it changed; bring the change into the development environment if it is needed |
| Import refused because the version is lower than the installed one (*example wording*) | A rollback attempted by importing an older managed package | `pac solution list` | Use a rollback strategy (runbook section 7) |
| Import refused because of missing dependencies (*example wording: "missing dependency"*) | The package needs a component that is not in the environment (for example a connector or a table the build depended on) | The import log names the component | Add the dependency to the development environment solution, export again; never fix by hand in the client environment |
| Import refused because the solution belongs to another publisher (*example wording*) | A solution with the EELP unique name (`EELPFlowsSharePoint` or `EELPCore`) from another publisher exists | `pac solution list` and the publisher in Solutions | Do not overwrite; clarify with the owner which solution is the client's |
| `--installed-type managed or unmanaged is required` and the type is unclear | The portal shows a managed flag per solution | `pac solution list` output, or Solutions in the maker portal | Pass the type shown there |
| Unmanaged package refused over managed by the guard (`creates an unmanaged layer`) | The unmanaged export was picked by mistake | File name and `Managed` value printed by the guard | Use the managed export |
| Holding solution left after a staged upgrade (a solution named `<solution>_Upgrade` listed) | The upgrade step was interrupted | `pac solution list` | After fixing the cause: `pac solution upgrade --environment <url> --solution-name EELPCore`, or roll back |
| Canvas app opens with an old version after a managed import | The app was edited in the client environment (unmanaged layer) or the browser cached the old version | Solution layers of the app; open in a private window | Remove the unmanaged layer; reopen |

## 6. Solution checker gate

| Symptom | Likely cause | Check | Fix |
|---|---|---|---|
| `FAILED: Critical 1, ...` from `tools/solution_checker_gate.py` | A Critical finding; it cannot be accepted | The `CRITICAL` line names the rule and the component | Fix in the development environment, export again, run the checker again |
| `REASON 1 High finding(s) without an accepted rule (...)` | High finding | The `HIGH` line names the rule | Fix, or the owner accepts the rule with `--accept RULE=REASON`, recorded in the release record |
| `REASON ... finding(s) without a recognised severity` and `UNCLASSIFIED` lines | The output uses a severity name the gate does not know, or the SARIF shape differs from what the gate reads | The `derivedFrom` text on the line | Check the real output format; if it is valid checker output, extend `tools/solution_checker_gate.py` and its tests before relying on it. Do not import on an unclassified result. |
| `ERROR ...: the checker reports executionSuccessful false` (exit 2) | The checker run did not complete | Checker console output | Run the checker again |
| `ERROR ...: not valid JSON` or `the zip file contains no .sarif file` (exit 2) | The download was interrupted, or the wrong file was passed | Open the file | Download or run again; pass the file from the `--outputDirectory` of `pac solution check` |
| `pac solution check` cannot download its results in some regions | Reported for some geographies in the `microsoft/powerplatform-build-tools` issue tracker (2026) | The `--geo` value and the CLI version | Update the CLI, or run the checker from Power Apps and pass the downloaded results (CSV UTF-8 if it is a workbook) |
| `--strict` fails on Medium findings before production | Expected: production imports allow no open Medium finding | The `NOTE` and `REASON` lines | Fix them, or decide with the owner to import with the pilot criteria and record why |
