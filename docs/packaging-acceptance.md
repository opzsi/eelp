# EELP pilot acceptance test pack (release 1.3.0.0)

This pack defines what the client checks before signing the acceptance of a fixed-price EELP pilot on the SharePoint data source. It has a readable form (this document) and a machine-readable form, `packaging/acceptance-checklist.json`, with 46 items (42 required, 4 optional). A blank results form, `packaging/acceptance-results.template.json`, is filled outside the repository during acceptance and checked offline with `tools/acceptance_check.py`.

**State in this run.** No acceptance test was run. No tenant was accessed, nothing was installed, published or bought. The checker was tested on synthetic forms only (`tests/test_acceptance.py`, `tests/fixtures/acceptance/`). Every item comes from an existing document named in its `sources` field: the runbook (`docs/packaging-deployment-runbook.md` sections 3, 4 and 8), the access matrix (`docs/packaging-access-matrix.md`), the owner checklist (`docs/packaging-owner-checklist.md`), the live closing test of `docs/flow-deployment-guide.md` section 10, the app acceptance tests of `app/app-spec-sharepoint.md` section 10, and the Indonesian manual (`docs/PACKAGING-MANUAL-ID.md` sections 12 and 13). No item adds a feature or changes app or flow behaviour.

Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. This pack covers the SharePoint data source only; a Dataverse pilot needs its own checklist after that smoke test.

## 1. How the pack fits with the other checklists

| Checklist | Proves | Who runs it | Relation to this pack |
|---|---|---|---|
| Owner steps O-01 to O-11 (`docs/packaging-owner-checklist.md`) | The managed package exists, is gated and is imported once | Owner | ACC-INS-03 and ACC-HND-01 take their evidence from O-02 to O-04 and O-11 |
| Smoke checklist SMOKE-01 to SMOKE-06 (runbook section 8) | The installation is wired | Implementer, right after install | Each SMOKE item is one acceptance item (field `smoke`): ACC-PTH-01, -02, -03, -07, -09, -10 |
| Live closing test (`docs/flow-deployment-guide.md` section 10) | The flows behave as simulated, with real accounts | Client | LV-01, LV-03, LV-08, LV-15, EX-04 and DA-01 are ACC-PTH-03 to -09 (field `scenarios`) |
| App acceptance tests 1 to 34 (`app/app-spec-sharepoint.md` section 10) | The app behaves as specified | Client | One aggregate item, ACC-PTH-11, with the result sheet as evidence; navigation per role is ACC-ACS-06 |
| This pack | The pilot can be signed | Client signs, owner countersigns | Sign-off block: `docs/packaging-pilot-scope.md` section 1.10 |

Responsibilities (field `responsible`, defined in the checklist file):

| Value | Who | Typical items |
|---|---|---|
| `owner` | EELP owner on the supplier side; holds the tenant rights for the owner steps and signs for the supplier | Package and checker gate, demo environment, release record, support terms |
| `implementer` | Implementation team; runs the repository tools, the guard and the scripts, keeps the release record | Install, configuration in the solution, security script, smoke items |
| `client` | Client representative and client administrators; provide prerequisites and accounts, run the tests with their own accounts, sign | Mailbox confirmation, service account, permission tests, flow paths, app tests, handover ownership |

The responsible party performs the check and records the evidence; the client representative signs the whole form at the end, and the owner countersigns.

## 2. Acceptance items

The tables below are generated from `packaging/acceptance-checklist.json` by `python3 tools/acceptance_check.py markdown`; `tests/test_acceptance.py` fails when they differ, so edit the JSON file and regenerate. Optional items apply only in the situation their criterion names (a solution zip is installed; the pilot includes a demo environment). When they do not apply, delete them from the filled form; when they stay in the form, they are filled like every other item.

<!-- acceptance-items:start -->
### 2.1 Install (`ACC-INS-NN`, 7 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-INS-01 | The repository validator passes at the release commit that is installed. | Run python3 tests/validate.py on a checkout of the release commit; it prints PASSED. | Console output of the validator and the commit hash (git rev-parse HEAD). | implementer | yes |
| ACC-INS-02 | The install dry run of the deployment guard prints the plan without an ERROR line and exits with code 0. | Run python3 tools/deployment_guard.py install --settings &lt;client&gt;.local.json [...] without --apply and read the whole plan. | Dry-run console log in 04-import/ of the release record. | implementer | yes |
| ACC-INS-03 | When a solution zip is installed: the guard names the package EELPFlowsSharePoint 1.3.0.0 with the expected managed flag, and the solution checker gate summary of that zip is PASS. | Read the 'Package ...' line of the dry run; run python3 tools/solution_checker_gate.py on the real checker output (O-03, O-04). Not applicable when the flows are imported by hand; then omit this item. | Guard line naming the package, SHA-256 of the zip, gate-summary.json, list of accepted rules with reasons. | owner | optional |
| ACC-INS-04 | scripts/Deploy-EELP.ps1 completed against the client site without an exception and its list verification reports no difference (14 lists and 1 library). | Read the end of the script output; open Site contents and compare with docs/packaging-inventory.md section 3.3. | Script console output; Site contents screenshot. | implementer | yes |
| ACC-INS-05 | The EELP solution is present in the client environment at version 1.3.0.0 and contains 13 flows, 3 connection references and 26 environment variables. | pac solution list --environment &lt;environment-url&gt;; open the solution in the maker portal and count the objects. | pac solution list output; screenshot of the solution object list. | implementer | yes |
| ACC-INS-06 | The flows were turned on in the documented order. | Follow docs/flow-deployment-guide.md section 5 step 6 and tick each flow as it is turned on. | The ticked order list with times. | implementer | yes |
| ACC-INS-07 | The app EELP is published and shared with the EELP Employees Entra ID security group as User; co-owners are named EELP Administrators only. | Power Apps, Apps, EELP, Share: read the share list. | Screenshot of the share panel (users and roles). | implementer | yes |

### 2.2 Configuration (`ACC-CFG-NN`, 6 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-CFG-01 | The client deployment settings file passes the checker in strict mode with the published app link filled in. | python3 tools/deployment_settings.py check &lt;client&gt;.local.json --strict prints PASSED: 0 error(s), 0 warning(s). | Checker output in 03-settings/ of the release record (the file itself stays outside the repository). | implementer | yes |
| ACC-CFG-02 | The current value of every environment variable in the solution equals the settings file, including eelp_ApplicationUrl set to the web link of the published app. | Maker portal, the solution, Environment variables: compare each Current value with the settings file. | Screenshots of the environment variables page. | implementer | yes |
| ACC-CFG-03 | Each of the 3 connection references is mapped to a connection of the service account with status Connected. | Maker portal, the solution, Connection references; Connections list signed in as the service account. | Screenshot of the connection references and of the connection list (name, owner, status). | implementer | yes |
| ACC-CFG-04 | Every mailbox and account in the settings file (administrator, Human Resources, Finance, IT service, Facilities, Finance approvers, service account) is a client mailbox or account confirmed by the client. | The client reads the list of addresses from the settings file and confirms each one in writing. | Signed or emailed confirmation listing the addresses. | client | yes |
| ACC-CFG-05 | The service account is a licensed member account of the client tenant with a mailbox, not a guest, member of EELP Administrators, and holds an environment role that lets it own flows and connections. | Microsoft 365 admin center (licence, mailbox, account type); Power Platform admin center, the environment, Users (role). | Screenshots of the licence and the environment role. | client | yes |
| ACC-CFG-06 | Every test requester has a manager recorded in Microsoft Entra ID, and the test chain employee, manager, manager's manager exists. | Entra ID, Users, each test account, Manager. | List of test accounts with their recorded manager. | client | yes |

### 2.3 Access and roles (`ACC-ACS-NN`, 8 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-ACS-01 | scripts/Set-EELPSecurity.ps1 reports compliant: its Verification section lists no difference after the group members were added. | Run it with -DryRun, then without; read the Verification section. | Verification output in 05-access/. | implementer | yes |
| ACC-ACS-02 | EELP Employees holds the client's Entra ID security group of all app users; EELP Managers, EELP HR, EELP Finance and EELP Administrators hold direct user accounts only; the service account is in EELP Administrators. | Site permissions, each EELP group: read the members; no nested group in the four role groups. | Exported member list of each of the five groups. | implementer | yes |
| ACC-ACS-03 | An account in EELP Employees only cannot read another person's leave request, expense claim or visitor, opened directly in the SharePoint list, not only through the app. | Sign in as a test employee and open the list URLs; another person's items are not shown. | Screenshot of the list view as the test employee; account used. | client | yes |
| ACC-ACS-04 | A member of EELP HR who is not in EELP Finance cannot open Expense Claims. | Sign in as the test HR account and open the Expense Claims list URL. | Screenshot of the access denied page; account used. | client | yes |
| ACC-ACS-05 | A member of EELP Finance who is not in EELP HR cannot open Leave Requests, New Hire Requests or Visitors. | Sign in as the test Finance account and open each list URL. | Screenshots of the access denied pages; account used. | client | yes |
| ACC-ACS-06 | The app navigation follows the groups: an EELP Employees-only account has no Operations overview, Onboarding or Administration; EELP HR and EELP Finance open Operations overview; EELP Administrators open Administration. | Sign in with one test account per group; app specification section 10 tests 4, 7, 8 and 34. | Screenshot of the navigation per account. | client | yes |
| ACC-ACS-07 | External sharing of the EELP site is set to Only people in your organization, and no guest (#EXT#) account is in an EELP group or in the app share list. | SharePoint admin center, Active sites, the site, Settings, External file sharing; group member exports of ACC-ACS-02. | Screenshot of the external sharing setting. | client | yes |
| ACC-ACS-08 | The client has acknowledged in writing the four separation-of-duties gaps of this release and the compensating controls. | Present docs/packaging-access-matrix.md section 5; the client signs the accepted-risk list. | Signed accepted-risk list. | client | yes |

### 2.4 Smoke and acceptance paths: leave, expense, document (`ACC-PTH-NN`, 12 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-PTH-01 | All 13 EELP flows are On and each connection reference shows a connection. | Solution flow list and connection references page. | Screenshot of the flow list (13 On) and the connection references (Connected). | implementer | yes |
| ACC-PTH-02 | A member of EELP Administrators opens EELP without a load error; Administration shows release 1.3.0.0 and the user context status Loaded. | Open the published app as the administrator test account. | Screenshot of Administration. | implementer | yes |
| ACC-PTH-03 | Leave approve path: an employee with a Leave Balances row submits one leave request, the manager approves on Approvals; within about 15 minutes the request is Approved and exactly one Deduction is Posted. | Compare the request and the Leave Balance Transactions items with LV-01 in flow/test-cases.json. | Request reference, screenshots of the Approved request and of the Posted Deduction, time from decision to Approved. | client | yes |
| ACC-PTH-04 | Leave idempotency: a repeated run on the same approved request still posts exactly one Deduction. | Repeat LV-03 of flow/test-cases.json with real accounts and compare the ledger items. | Request reference; export of the Leave Balance Transactions rows of that request. | client | yes |
| ACC-PTH-05 | Leave cancellation after approval: the request is Cancelled and exactly one Reversal entry restores the balance. | Repeat LV-08 of flow/test-cases.json; app specification section 10 test 18. | Request reference; ledger export; balance before and after. | client | yes |
| ACC-PTH-06 | Leave escalation: an approval left unanswered for 7 days escalates to the next manager. | Start LV-15 at the beginning of the pilot (it needs 7 days) and compare with flow/test-cases.json. | Request reference; escalation mail header; Audit Note of the request. | client | yes |
| ACC-PTH-07 | Expense approve path: a claim below the receipt threshold approved by the manager is Approved and the Finance mailbox receives the payment request. | Compare with EX-01 in flow/test-cases.json. | Claim reference; screenshot of the Approved claim; header of the payment request mail. | client | yes |
| ACC-PTH-08 | Expense above the Finance threshold: after the manager approves, a second approval goes to the accounts in eelp_FinanceApprovers, and the claim is Approved only after the Finance decision. | Repeat EX-04 of flow/test-cases.json; app specification section 10 test 17. | Claim reference; screenshots of both queue items and the final status. | client | yes |
| ACC-PTH-09 | Document approve path: a document submitted to a department folder with an active Approval Matrix rule and approved by the matrix approver leaves the request and the library file Approved. | Compare with DA-01 in flow/test-cases.json. | Document request reference; screenshots of the request and of the library file status. | client | yes |
| ACC-PTH-10 | Failure channel quiet: during the smoke and acceptance window no item is in Error without an explained cause and no unexplained failure mail reached the EELP administrator mailbox. | Error view of each list; search of the administrator mailbox for EELP failure notices in the test window. | Screenshots of the empty Error views; mailbox search result. | implementer | yes |
| ACC-PTH-11 | The 34 app acceptance tests have been run, and none failed with an effect on data, security or leave balances; minor findings (display, text) are listed with a deadline and accepted in writing. | Run app/app-spec-sharepoint.md section 10 tests 1 to 34. Judge test 14 by release 1.3 behaviour: the approver receives a mail with a link and decides on Approvals, not in Outlook or Teams. | Result sheet with one row per test (ID, date, account, result, reference, screenshot file); findings list. | client | yes |
| ACC-PTH-12 | The visual QA checklist passes at 390, 800 and 1366 px in day and night mode. | docs/visual-qa-checklist.md, run by the app builder before publishing and repeated briefly by the client. | Filled visual QA checklist with screenshots. | implementer | yes |

### 2.5 Demo data and test data (`ACC-DEM-NN`, 5 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-DEM-01 | Acceptance tests use synthetic content agreed with the client and real test accounts; no real employee data; test records are cancelled or marked afterwards. | Review the result sheet references against the agreed test data list. | Agreed test data list; note of the records cancelled or marked. | client | yes |
| ACC-DEM-02 | Acceptance runs in a client test environment, not production; a demo environment is used only after a reset. | Compare environment.displayName of the settings file and the environment type in the Power Platform admin center. | Screenshot of the environment type; name of the environment used. | implementer | yes |
| ACC-DEM-03 | When the pilot includes a demo environment: its environment and site names pass the demo name rule and its type is Sandbox or Developer. | python3 tools/demo_reset.py classify "&lt;environment display name&gt;" and the same for the site name; admin center environment type (DRS-02). | classify output for both names; screenshot of the environment type. | owner | optional |
| ACC-DEM-04 | When the pilot includes a demo environment: scripts/Import-SampleData.ps1 created the 24 sample rows in 11 lists, then Set-EELPSecurity.ps1 -GrantBalanceReaders ran. | Dry run first, then the import; count the Created lines. | Import-SampleData.ps1 output with 24 Created lines; Set-EELPSecurity.ps1 output. | owner | optional |
| ACC-DEM-05 | When the pilot includes a demo environment: the demo reset dry run prints its plan for the demo target and refuses the client production environment name. | python3 tools/demo_reset.py --settings &lt;demo&gt;.local.json ... without --apply; python3 tools/demo_reset.py classify "&lt;production environment name&gt;" reports a refusal. | Dry-run log; classify output for the production name. | owner | optional |

### 2.6 Handover documents and ownership (`ACC-HND-NN`, 8 items)

| ID | Criterion | How to verify | Evidence to capture | Responsible | Required |
|---|---|---|---|---|---|
| ACC-HND-01 | The release record is stored outside the repository with access limited to the owner and the client's EELP Administrators, in the folder structure 01-export to 07-acceptance with README.txt. | Open the storage location and compare with docs/packaging-owner-checklist.md O-11. | Folder listing; access list of the location. | owner | yes |
| ACC-HND-02 | The handover documents are delivered and the recipient of each is recorded: MANUAL.md, docs/PACKAGING-MANUAL-ID.md, the runbook, the access matrix, the troubleshooting guide and the demo guide. | Handover note, section Delivered (docs/packaging-pilot-scope.md section 3.2). | Signed handover note. | implementer | yes |
| ACC-HND-03 | The client settings file is handed to the client's EELP Administrators through a secure channel, not open email. | Record the channel and the recipient in the handover note. | Handover note entry. | implementer | yes |
| ACC-HND-04 | At least one client member of EELP Administrators is co-owner of every EELP flow and of the app. | Maker portal, each flow, Owners; the app, Share. | Screenshots of the owner lists. | client | yes |
| ACC-HND-05 | The implementer's site ownership and System Administrator role are removed or reduced as agreed in the contract, and the client has changed the service account password under its own policy. | Site permissions and environment users after the handover date; client confirmation of the password change. | Screenshots of the reduced access; client confirmation (no password in any record). | client | yes |
| ACC-HND-06 | The accepted-risk list is signed: separation-of-duties gaps, solution checker High findings accepted with reasons, and minor acceptance findings with deadlines. | Compare with ACC-ACS-08, gate-summary.json and the findings list of ACC-PTH-11. | Signed accepted-risk list. | client | yes |
| ACC-HND-07 | The first quarterly access review is scheduled with a named owner. | Calendar entry or written plan naming the reviewer (MANUAL.md section 8.3). | The scheduled entry. | client | yes |
| ACC-HND-08 | The support terms after the pilot are agreed in writing: defect period and definition, reporting channel and response times, and what is a change request. | Read the signed pilot scope (docs/packaging-pilot-scope.md sections 1.8 and 1.9) and the contract. | Signed scope or contract reference. | owner | yes |
<!-- acceptance-items:end -->

## 3. States and filling rules

| State | Meaning | Required in the form |
|---|---|---|
| `pass` | The criterion is met and the evidence is in the release record | `evidence` (at least one file name), `verifiedBy`, `verifiedOn` |
| `fail` | The criterion is not met | `evidence`, `verifiedBy`, `verifiedOn`, and a `note` that states the finding (and the defect number, if one was raised) |
| `blocked` | The check cannot be done yet | A `note` that states what blocks the item and who unblocks it; no date or evidence needed |
| blank (`""`) | Not done | Not allowed in a form sent to sign-off |

Further rules, all enforced by the checker:

- Every required item is in the form; optional items may be deleted, nothing else.
- The pilot header (`client`, `environment`, `testedFrom`, `testedTo`) is filled; `verifiedOn` lies inside the test window.
- No `{{...}}` or `<...>` fill-in value is left anywhere (the same token rule as `tools/deployment_settings.py`).
- The `criterion` text copied into the form is not edited. Acceptance is against the checklist text; a changed criterion is a change request (`docs/packaging-pilot-scope.md` section 1.8), not an edit of the form.
- States are lower case. `PASS` is refused with a hint, and there is no `n/a` state: an item that does not apply is either optional (delete it) or a scope change.
- Evidence entries are file names in the release record (`docs/packaging-owner-checklist.md` O-11), never the content itself. The form holds no mailbox address, connection ID or password; keep it with the release record, outside the repository.

## 4. Checking a filled form

```
cp packaging/acceptance-results.template.json <release-folder>/07-acceptance/<client>-acceptance.json
# fill it in during the test window, then:
python3 tools/acceptance_check.py check <release-folder>/07-acceptance/<client>-acceptance.json \
    --summary-out <release-folder>/07-acceptance/acceptance-summary.json
```

The checker prints one line per item that is not `pass` (`FAIL`, `BLOCKED`, `BLANK`, `MISSING`), one `ERROR` line per broken filling rule, a summary line with the counts, and the verdict.

| Exit code | Verdict | Meaning | Next |
|---|---|---|---|
| 0 | `PASSED` | Every item in the form is `pass`, every required item is present, no filling error | Print the form, sign the block in `docs/packaging-pilot-scope.md` section 1.10 |
| 1 | `FAILED` | At least one item is `fail` (wins over every other finding; blank and blocked items and errors are still listed) | Fix, test the item again, set the new result; the pilot is not accepted meanwhile |
| 2 | `INCOMPLETE` | Nothing failed, but an item is blank, blocked or missing, or a filling rule is broken | Fill, unblock or correct the listed items |
| 3 | `MALFORMED` | The file cannot be read, is not JSON (duplicate keys included), or is not an EELP results form: wrong `resultsFormat`, `checklist` or `release`, `results` not a list, an entry without `id`, an unknown or duplicate item ID, an unknown top-level key; also when the checklist itself is broken | Start again from the template; do not repair the structure by hand |

`--summary-out` writes the verdict, the counts, the failed, blocked, blank and missing IDs, the errors and the SHA-256 of the checked file (format `eelp-acceptance-summary/1`). Keep it next to the signed form: the hash ties the signature to one version of the file.

What the checker does not do: it does not open the evidence, does not contact the tenant and cannot tell whether a `pass` is true. The evidence review and the signature remain human steps.

Synthetic examples, clearly labelled and never used as evidence: `tests/fixtures/acceptance/synthetic-filled-pass.json` (verdict `PASSED`, optional demo items left out) and `tests/fixtures/acceptance/synthetic-filled-mixed.json` (verdict `FAILED`: one fail, one blocked, one blank).

## 5. Tests

`python3 tests/test_acceptance.py` (standard library only, also in CI) checks the checklist against the documents it is derived from (every source path and section exists, every scenario ID is in `flow/test-cases.json`, every SMOKE item and every live closing scenario is covered once, the counts of flows, variables and connection references follow `tools/schema.py`, the app test count follows the app specification), that this document and the template equal the generated output, and the checker on every verdict, filling rule and malformed input. Results of the last run: `docs/packaging-qa-report.md`.
