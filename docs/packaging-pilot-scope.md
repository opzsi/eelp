# EELP fixed-price pilot: scope template and handover note template

Applies to release 1.3.0.0, SharePoint data source. Section 1 is a scope template for a fixed-price implementation pilot of EELP in the client's own tenant; section 2 explains how to fill it; section 3 is the handover note template used at the end of the pilot.

**This is a template in the repository, not an offer.** Nothing here was sent, published or priced. No price is stated: every amount is a fill-in field that the owner sets. Fill-in fields are written as `<...>`; replace each one, or strike the line, before the document leaves the owner. The statements in section 1.7 describe the actual state of the pack (`docs/packaging-qa-report.md`, `docs/packaging-inventory.md` section 1) and must not be removed to make the offer look stronger; update them only when the underlying fact changes.

## 1. Pilot scope template

### 1.1 Parties, dates and price

| Field | Value |
|---|---|
| Client | `<client legal name>` |
| Client representative (signs acceptance) | `<name, role, email>` |
| Supplier | `<supplier legal name>` |
| EELP owner (signs for the supplier) | `<name, role, email>` |
| Pilot start and end | `<start date>` to `<end date>`; acceptance window `<dates>` (at least 8 working days, because ACC-PTH-06 needs 7 days without an answer) |
| Release | EELP 1.3.0.0, repository commit `<commit>` |
| Data source | SharePoint (Dataverse is excluded, section 1.3) |
| Environments | Test: `<environment display name>`; production: `<in scope: yes or no>`; demo: `<in scope: yes or no>` |
| Fixed price | `<price set by the owner>` `<currency>`, `<taxes included or excluded>` |
| Milestones and payment | M1 package ready: `<amount set by the owner>`; M2 installed and smoke-tested: `<amount set by the owner>`; M3 accepted and handed over: `<amount set by the owner>` (section 2 explains the milestones) |
| Offer valid until | `<date>` |

### 1.2 In scope

1. **Package (M1).** Owner steps O-01 to O-04 and O-07 of `docs/packaging-owner-checklist.md`: the canvas app EELP built in Power Apps Studio from `app/app-spec-sharepoint.md` and `app/src/` inside the solution `EELPFlowsSharePoint`, the managed export of release 1.3.0.0, solution checker run live and passed through `tools/solution_checker_gate.py`, and one import into a clean demo or test environment.
2. **Install in the client test environment (M2).** The SharePoint site content from `template/eelp.pnp.xml` (14 lists, 1 library) through `scripts/Deploy-EELP.ps1`; groups and permissions through `scripts/Set-EELPSecurity.ps1`; the solution with 13 flows, 26 environment variables and 3 connection references, configured from a client settings file that passes `tools/deployment_settings.py check --strict`; the app published and shared; the smoke checklist SMOKE-01 to SMOKE-06 (`docs/packaging-deployment-runbook.md` section 8).
3. **Modules as delivered in release 1.3.0.0.** Onboarding, leave with balance ledger, expense claims with Finance stage, assets, visitors, document approval and acknowledgement, the Approval Queue and Approvals screen, Operations overview and Administration. Behaviour is the behaviour of the release commit; nothing is added.
4. **Access set-up.** The five EELP groups filled with the members the client names (`docs/packaging-access-matrix.md` section 3.3), the service account roles, the external sharing setting checked.
5. **Acceptance support (M3).** The acceptance pack `docs/packaging-acceptance.md`: the implementer runs the implementer items, supports the client testers, records evidence, and fixes defects found in the acceptance window.
6. **Handover (M3).** The documents and records of section 3, client co-owners on the flows and the app, implementer access reduced as agreed.
7. **Production install** (only when marked yes in section 1.1): the same steps as item 2 in the production environment after acceptance, with the smoke checklist repeated there.
8. **Demo environment** (only when marked yes): set-up, sample data and reset as in `docs/packaging-demo.md`.
9. **Training**: `<number>` sessions of `<hours>` for `<audience>`, based on `MANUAL.md`.

### 1.3 Out of scope

- The Dataverse data source. Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. A trial in a test environment can be agreed as a change request; it needs premium licences (`docs/packaging-inventory.md` section 5).
- New features, new lists or columns, renamed EELP groups, changed approval rules beyond the configuration values of the settings file.
- Decisions directly in Outlook or Teams (release 1.3 decides on the Approvals screen).
- Guest or external users, a SharePoint site in a language other than English, the default environment.
- Changes to the separation-of-duties behaviour listed in `docs/packaging-access-matrix.md` section 5; they are accepted risks in this pilot.
- Integration with other systems (HR, payroll, finance, identity provisioning), migration of existing records, import of real employee data beyond the client's own entry in the app.
- Buying or assigning licences, Microsoft support cases, tenant-wide settings outside the EELP site and environment.
- Hosting: EELP runs in the client's tenant only; the supplier operates no service and stores no client data.
- Support beyond the period in section 1.9, and any later EELP release.

### 1.4 Assumptions

- The prerequisites of section 1.6 are in place on the start date. A delay on the client side moves the dates; it does not change the price unless section 1.8 is applied.
- The SharePoint build uses standard connectors only. The client confirms its plans against the current Microsoft Power Platform licensing guide (`docs/packaging-inventory.md` section 5); nothing in this pilot buys a licence.
- Capacity: one service account supports about 50 approval decisions waiting at the same time under the Microsoft 365 request limit (`docs/packaging-inventory.md` section 5). More needs a premium licence for the service account, which is the client's decision.
- Approval flows poll every 15 minutes, so a decision shows on the request within about 15 minutes.
- The release does not change during the pilot except for defect fixes; a defect fix keeps the release number and is re-tested with the affected acceptance items.
- Test data is synthetic and agreed with the client (ACC-DEM-01).

### 1.5 Client responsibilities

| # | Responsibility | Needed by |
|---|---|---|
| C-1 | A Microsoft 365 tenant with SharePoint Online, Exchange Online and Microsoft Entra ID; a Power Platform environment with a Dataverse database for the solution (also for the SharePoint data source) | Start |
| C-2 | An English-language SharePoint site that the implementer owns during the change window | Start |
| C-3 | A dedicated, licensed service account with a mailbox, as a member account | Start |
| C-4 | One-time consent of the Entra ID app registration used by the scripts (client Entra ID administrator) and the external sharing setting of the site (client SharePoint administrator) | Before install |
| C-5 | Shared mailboxes or distribution lists for administrators, Human Resources, Finance, IT service and Facilities; the Finance approver accounts; expense thresholds per currency; visitor retention days | Before install |
| C-6 | The manager attribute in Entra ID for every requester; test accounts for employee, manager, manager's manager, HR, Finance and Administrators | Before acceptance |
| C-7 | Named members for EELP Managers, EELP HR, EELP Finance and EELP Administrators, and one Entra ID security group for all users | Before install |
| C-8 | Testers available in the acceptance window; written decisions on findings within `<working days>` | Acceptance window |
| C-9 | A storage location for the release record with access limited to the owner and the client's EELP Administrators | Before install |
| C-10 | Written acknowledgement of the accepted risks (section 1.7) | Before sign-off |
| C-11 | After handover: changing the service account password, the quarterly access review | Handover |

### 1.6 Prerequisites checked before day 1

The implementer checks these with the client before the start date; a missing item moves the start date.

| Prerequisite | Source | Status |
|---|---|---|
| Tenant, site, environment, service account, app registration, mailboxes, manager attribute | `docs/packaging-inventory.md` section 4 | `<confirmed on date>` |
| Platform roles for the change window (site owner, System Administrator) | `docs/packaging-access-matrix.md` section 2 | `<confirmed on date>` |
| Implementer workstation: Python 3.11, PowerShell 7 with PnP.PowerShell, Power Platform CLI | `docs/packaging-inventory.md` section 4 | `<confirmed on date>` |
| Repository at the release commit; `python3 tests/validate.py` prints PASSED | `docs/packaging-deployment-runbook.md` section 3 | `<confirmed on date>` |
| Change window agreed | `docs/packaging-deployment-runbook.md` section 3 row 9 | `<dates>` |

### 1.7 Exclusions and stated limits

These facts are part of the offer. They come from `docs/packaging-qa-report.md` section 5 and `docs/packaging-inventory.md` section 1.

1. **No managed solution exists yet.** The canvas app exists as a specification and YAML source, not as an `.msapp`. Building the app in Studio and exporting the managed solution are owner steps (O-01, O-02) inside milestone M1. Until then the only package is the generated unmanaged flow solution `dist/EELP-Flows-SharePoint_1_3_0_0.zip`, which has never been imported into a tenant; the fallback is the manual flow import of `docs/flow-deployment-guide.md`.
2. **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** It is not offered in this pilot.
3. **Nothing has run against a tenant yet.** The settings checker, the deployment guard, the solution checker gate, the demo reset and the acceptance checker are tested offline on synthetic inputs only. Solution checker has not been run against a real solution; `pac` flag names and the PowerShell scripts are unverified in this release and may need adjustment on first use. This effort risk belongs to M1.
4. **Release 1.3 is not installed anywhere.** Its flow behaviour is proven by the flow simulator (116 scenarios) and the app persona simulator; the live closing test is part of acceptance (ACC-PTH-03 to ACC-PTH-09).
5. **Separation of duties has four known gaps** (`docs/packaging-access-matrix.md` section 5): EELP HR and EELP Administrators can decide their own request, a Finance approver can receive their own claim, EELP Records Manager can edit items directly, and Administrators and the service account hold Full Control. Compensating controls only; the client accepts them in writing (ACC-ACS-08).
6. **App acceptance test 14** in the app specification still expects an approval in Outlook and Teams; it is judged by release 1.3 behaviour (ACC-PTH-11).

### 1.8 Change requests

- A change request is any work outside section 1.2, any change to an acceptance criterion in `packaging/acceptance-checklist.json`, and any change of an assumption in section 1.4 that adds effort.
- A defect is behaviour of the installed release that differs from the release documents of the commit in section 1.1. Defects found in the acceptance window are fixed within the fixed price; they are not change requests.
- Procedure: the requester describes the change in writing; the owner answers within `<working days>` with effort, price `<set by the owner per request>`, schedule effect and risk; work starts only after both parties approve the answer in writing. Each approved change gets a number (CR-01, CR-02, ...) and is listed in the handover note.
- Typical change requests: a Dataverse trial, external participants (needs a licence and a security review, `docs/packaging-access-matrix.md` section 6), new lists or columns, integration with another system, a later EELP release, a production install when it was marked no.

### 1.9 Support during and after the pilot

| Field | Value |
|---|---|
| Defect period after acceptance | `<number>` working days |
| What counts as a defect | Section 1.8 |
| Reporting channel | `<channel>` |
| Response times | `<times>`; `MANUAL.md` section 8.7 suggests 1 working day for items in Error and failed flows, 2 working days for balances and claims |
| Support hours | `<hours and time zone>` |
| Ownership during operation | `MANUAL.md` section 8.7: EELP Administrators for Error items and failed flows, EELP HR for balances and the Approval Matrix, EELP Finance for claims, client IT identity team for managers in the directory |
| After the defect period | `<support contract reference, or none>` |

### 1.10 Acceptance and sign-off

Acceptance follows `docs/packaging-acceptance.md`. The client fills the results form; `python3 tools/acceptance_check.py check <form> --summary-out <summary>` must report its verdict, and the verdict and the SHA-256 from the summary are written into the block below.

| Option | Condition |
|---|---|
| Accepted | Verdict `PASSED` (exit 0) |
| Accepted with listed exceptions | Verdict `INCOMPLETE` (exit 2) only because of `blocked` items, each with a note, an owner and a date, listed below; no `fail` item. The exceptions are closed by `<date>` |
| Not accepted | Verdict `FAILED` (exit 1), or `INCOMPLETE` for any other reason |

`<Deemed acceptance rule, if the owner uses one: for example acceptance after a number of working days without a written finding. Strike this line if not used.>`

| Field | Value |
|---|---|
| Release and commit | EELP 1.3.0.0, `<commit>` |
| Environment | `<environment display name>` |
| Results form and SHA-256 | `<file name>`, `<sha256 from acceptance-summary.json>` |
| Checker verdict | `<PASSED / INCOMPLETE / FAILED>`, exit `<code>` |
| Counts | pass `<n>`, fail `<n>`, blocked `<n>`, blank `<n>`, missing `<n>` |
| Exceptions (blocked items) | `<ID, note, owner, date>` |
| Accepted risks | Separation-of-duties gaps (section 1.7 item 5), accepted solution checker rules `<rules>`, minor findings `<list>` |
| Decision | `<Accepted / Accepted with listed exceptions / Not accepted>` |
| Client representative | `<name>`, `<date>`, signature |
| EELP owner | `<name>`, `<date>`, signature |

## 2. Filling the template

- **Milestones.** The QA report (`docs/packaging-qa-report.md` section 6) rates the pack ready with owner steps: the uncertain effort is the Studio build of the app and the first live run of `pac` and the scripts. M1 isolates that effort: it ends when a managed solution with a passing checker gate has been imported once into a clean environment. M2 ends with SMOKE-01 to SMOKE-06 passed in the client test environment. M3 ends with the signed block of section 1.10 and the signed handover note.
- **Price.** The owner sets the amounts. Nothing in the repository proposes a figure, and none is to be derived from the effort statements here.
- **Optional parts.** Strike section 1.2 items 7 and 8 when production or the demo environment are not in scope, and delete the optional acceptance items (ACC-INS-03 when no solution zip is installed, ACC-DEM-03 to ACC-DEM-05 without a demo environment) from the results form.
- **Section 1.7.** Re-read `docs/packaging-qa-report.md` section 5 before sending. If an owner step has been completed since (for example a managed solution exists), change the statement to the new fact and keep the evidence in the release record.
- **Storage.** A filled copy holds client names and possibly prices; keep it outside the repository, with the release record (`docs/packaging-owner-checklist.md` O-11).

## 3. Handover note template

Filled at the end of M3, after the acceptance is signed. It records what the client received and who owns what from the handover date. Source of the content: `docs/PACKAGING-MANUAL-ID.md` sections 13.1 to 13.4.

### 3.1 Header

| Field | Value |
|---|---|
| Client | `<client>` |
| Environment and site | `<environment display name>`, `<site URL>` |
| Release, commit and package | EELP 1.3.0.0, `<commit>`, `<package file name and SHA-256, or: manual flow import>` |
| Acceptance | `<decision from section 1.10>`, signed on `<date>`, summary SHA-256 `<sha256>` |
| Handover date | `<date>` |

### 3.2 Delivered

| Item | Content | Recipient | Date | Channel |
|---|---|---|---|---|
| User and administrator manual | `MANUAL.md` | `<key users, EELP Administrators>` | `<date>` | `<channel>` |
| Implementation pack | `docs/PACKAGING-MANUAL-ID.md`, `docs/packaging-deployment-runbook.md`, `docs/packaging-access-matrix.md`, `docs/packaging-troubleshooting.md`, `docs/packaging-demo.md` | `<EELP Administrators>` | `<date>` | `<channel>` |
| Release record | The folder of O-11 (01-export to 07-acceptance, README.txt) | `<client EELP owner>` | `<date>` | `<storage location>` |
| Client settings file | The `.local.json` of the client; holds mailboxes and connection IDs | `<EELP Administrators>` | `<date>` | Secure channel `<name>`, not open email |
| Group member lists | Export of the five EELP groups on the handover date | `<client data owner>` | `<date>` | `<channel>` |
| Accepted-risk list | Section 3.5 | `<client EELP owner>` | `<date>` | Signed with this note |

### 3.3 Ownership from the handover date

| Component | Owner after handover | Check |
|---|---|---|
| Service account | Client; password changed under the client policy on `<date>` (no password in this note) | `<yes / no>` |
| Flows and connections | Service account; client co-owner `<name>` on every flow | `<yes / no>` |
| App EELP | Co-owners: `<named client administrators>` | `<yes / no>` |
| SharePoint site and environment | Client administrators `<names>` | `<yes / no>` |
| Repository | Remains with the repository owner; the client receives copies of documents and the release package, not write access | Not applicable to the client |

### 3.4 Implementer access after handover

| Access | Before | After | Date |
|---|---|---|---|
| Site owner of the EELP site | `<implementer accounts>` | `<removed / reduced to ...>` | `<date>` |
| System Administrator in the environment | `<implementer accounts>` | `<removed / reduced to ...>` | `<date>` |
| Membership of EELP Administrators | `<implementer accounts>` | `<removed / kept for the support period until ...>` | `<date>` |

### 3.5 Open items and accepted risks

| # | Item | Type | Owner | Due |
|---|---|---|---|---|
| 1 | Separation-of-duties gaps of `docs/packaging-access-matrix.md` section 5; compensating control: quarterly review of Decision By against the requester | Accepted risk | `<client EELP owner>` | Quarterly |
| 2 | `<accepted solution checker rule and reason>` | Accepted risk | `<owner>` | `<date>` |
| 3 | `<minor acceptance finding>` | Finding with deadline | `<owner>` | `<date>` |
| 4 | `<blocked acceptance item, if accepted with exceptions>` | Exception | `<owner>` | `<date>` |
| 5 | `<approved change request CR-nn, if any>` | Change request | `<owner>` | `<date>` |

### 3.6 Support

| Field | Value |
|---|---|
| Defect period | `<from section 1.9>`, ends on `<date>` |
| Reporting channel and response times | `<from section 1.9>` |
| First quarterly access review | `<date>`, reviewer `<name>` (`MANUAL.md` section 8.3) |

### 3.7 Signatures

| Role | Name | Date | Signature |
|---|---|---|---|
| Client representative | `<name>` | `<date>` | |
| Client EELP owner (receives the release record) | `<name>` | `<date>` | |
| EELP owner (supplier) | `<name>` | `<date>` | |
