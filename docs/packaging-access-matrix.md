# EELP access matrix for a client install

Applies to release 1.3.0.0. This document tells the client's owner who gets which EELP group or role, why, and how to assign it with the least privilege. It is derived from `tools/schema.py` (groups, permission levels, list security, item grants, Dataverse roles) and from the flow authorisation rules in `docs/flow-deployment-guide.md` section 6. The generated, complete permission detail is `docs/security-model.md`; this document does not change it. `tests/test_packaging_guards.py` fails when the matrix in section 3.2 differs from `tools/schema.py`.

Nothing here was applied to a tenant in this run.

## 1. Principles

- Permissions on the lists, the library and the Dataverse tables protect the data; the app only hides screens (`docs/security-model.md` section 1).
- Least privilege: an employee reaches only their own requests; a manager receives approval tasks, not read access to the team's lists; Human Resources and Finance get the lists of their function only.
- People are assigned through the five EELP groups (SharePoint) or the five EELP roles (Dataverse). No person gets a direct permission on a list; item grants are written by the flows.
- The group and role names are fixed. The flows and the app look them up by exact name; the deployment settings file confirms them (`docs/packaging-inventory.md` section 7).

## 2. Platform roles (both data sources)

| Who | Role | Why | Remove or reduce when |
|---|---|---|---|
| Implementer, during the change window | Owner of the EELP SharePoint site; System Administrator in the target Power Platform environment | `Deploy-EELP.ps1` and `Set-EELPSecurity.ps1` create lists, groups and permission levels; `pac solution import`, `export`, `delete` and `pac admin backup` need environment administration | After handover. The client's owner keeps the site ownership and the environment administration. |
| Client SharePoint administrator (one-time) | SharePoint administrator | Turns external sharing off for the EELP site (section 6); not needed by the scripts | Not retained for EELP |
| Client Entra ID administrator (one-time) | Application administrator or equivalent | Consents the delegated SharePoint permissions of the app registration used as `-ClientId` | Not retained for EELP |
| Service account | Licensed member account with a mailbox; member of EELP Administrators; a security role in the environment that lets it own cloud flows and connections in a solution (Environment Maker is the usual minimum; confirm in the environment) | Owns every flow and connection; sender of notifications; writes items that requesters cannot edit | Never shared for interactive use. Its password and multifactor policy follow the client's service account policy; no credential is stored by EELP. |
| App users | EELP shared with the EELP Employees Entra ID security group as **User** | Run the app | Removed from the group at offboarding (`MANUAL.md` section 8.4) |
| EELP administrators | Co-owner of the app, only if they maintain it | Republishing and repairs | Keep the co-owner list to named administrators |

If the environment is restricted to a security group, add the EELP Employees Entra ID group to it. SharePoint variant: app users need no Dataverse security role for EELP data, because the data is in SharePoint. If sharing the app in the client environment asks for a role (for example Basic User), assigning Basic User grants no access to EELP lists.

## 3. SharePoint permission matrix (SharePoint default)

### 3.1 Groups

| Group | Site permission | Who gets it | Why | Can | Cannot |
|---|---|---|---|---|---|
| EELP Employees | Read | Every app user, through one Entra ID security group (nesting is fine for this group) | Submit and track own requests | Create and read own Leave Requests, Expense Claims, Visitors, Document Approvals, Document Acknowledgements; read Assets and Approval Matrix; read own Leave Balances and own Asset Assignments (item grants) | Read other people's requests; edit an own request after creation (submit and cancel go through EELP Request Action); read ledger, counters, onboarding lists, the onboarding library |
| EELP Managers | Read | People managers, as direct user members; also members of EELP Employees | Raise new hire requests; receive approval tasks of direct reports | Everything EELP Employees can; create and read own New Hire Requests; read the five department folders of Onboarding Documents; Contribute on their own Approval Queue items and Manager onboarding tasks (item grants) | Read the team's leave, expense or visitor lists; decide a queue item that is not assigned or delegated to them |
| EELP HR | Read | Human Resources staff who run onboarding, leave balances, visitors and document approval, as direct user members | Run the HR processes | Maintain all items in New Hire Requests, Onboarding Tasks, Leave Requests, Leave Balances, Leave Balance Transactions, Visitors, Document Approvals, Document Acknowledgements, Approval Queue (EELP Records Manager); edit Approval Matrix and the onboarding library (Contribute); read Assets, Asset Assignments, Operations Counters; open Operations overview; record a decision on any open queue item (absent approver, QD-07) | Read Expense Claims |
| EELP Finance | Read | Finance staff who review high-value claims and record payment, as direct user members | Run the Finance process | Maintain all Expense Claims (EELP Records Manager); read Assets, Operations Counters, the Finance folder; open Operations overview | Read leave, onboarding, visitor or document lists; record a decision on a queue item not assigned to them |
| EELP Administrators | Full Control | Named EELP platform administrators (two is a workable minimum) and the service account, as direct user members | Maintain configuration, resolve items in Error, run the scripts after handover | Everything on every EELP list and folder; open Administration; record a decision on any open queue item | Nothing is withheld; this is why the group stays small |

Membership of EELP Managers, EELP HR, EELP Finance and EELP Administrators must be direct user accounts. EELP Get User Context reads the direct members of each group; a nested Entra ID group grants the list permissions but the app does not recognise its members (`docs/security-model.md` section 8).

The Finance approval stage goes to the accounts in `eelp_FinanceApprovers`, not to the members of EELP Finance. Each of those accounts receives Contribute on its own queue item. Normally they are also members of EELP Finance; the flow does not require it.

### 3.2 Per list (from `tools/schema.py`)

| List or library | EELP Employees | EELP Managers | EELP HR | EELP Finance | EELP Administrators |
|---|---|---|---|---|---|
| New Hire Requests | No access | EELP Submit Own | EELP Records Manager | No access | Full Control |
| Onboarding Tasks | No access | No access | EELP Records Manager | No access | Full Control |
| Leave Requests | EELP Submit Own | No access | EELP Records Manager | No access | Full Control |
| Leave Balances | No access | No access | EELP Records Manager | No access | Full Control |
| Assets | Read | No access | Read | Read | Full Control |
| Asset Assignments | No access | No access | Read | No access | Full Control |
| Visitors | EELP Submit Own | No access | EELP Records Manager | No access | Full Control |
| Expense Claims | EELP Submit Own | No access | No access | EELP Records Manager | Full Control |
| Document Approvals | EELP Submit Own | No access | EELP Records Manager | No access | Full Control |
| Leave Balance Transactions | No access | No access | EELP Records Manager | No access | Full Control |
| Approval Matrix | Read | No access | Contribute | No access | Full Control |
| Approval Queue | No access | No access | EELP Records Manager | No access | Full Control |
| Operations Counters | No access | No access | Read | Read | Full Control |
| Document Acknowledgements | EELP Submit Own | No access | EELP Records Manager | No access | Full Control |
| Onboarding Documents | No access | Read | Contribute | No access | Full Control |

Managers are also members of EELP Employees, so their effective rights are the union of both columns. EELP Submit Own: create, read own, no edit. EELP Records Manager: read and maintain all items, including the Override List Behaviors permission. Item grants added by the flows (approver, delegate, hiring manager, balance owner, assignee, document approver, contract files) are listed in `docs/security-model.md` section 5.2; folder permissions in section 5.3.

### 3.3 Assignment steps (client owner, after `Set-EELPSecurity.ps1` reported compliant)

1. Create or pick one Entra ID security group for all EELP users. Add it to **EELP Employees** (site, Settings, Site permissions, Advanced permission settings, EELP Employees, New, Add users).
2. Add managers, Human Resources staff, Finance staff and administrators to **EELP Managers**, **EELP HR**, **EELP Finance** and **EELP Administrators** as individual user accounts. Add the service account to EELP Administrators.
3. Share the app EELP with the security group from step 1 as User.
4. Put the Finance approver accounts into `eelp_FinanceApprovers` in the deployment settings file and in the environment variable.
5. Record the members of each group (export the group member lists) in the handover record.
6. Run `./scripts/Set-EELPSecurity.ps1 -SiteUrl <site> -ClientId <id> -DryRun`, then without `-DryRun`. The Verification section must list no difference. It never adds or removes members, so step 2 is not undone.
7. Quarterly: repeat step 5 and step 6 and compare (`MANUAL.md` section 8.3).

## 4. Dataverse security roles (Dataverse experimental)

Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. The roles ship in `dataverse/solution/Roles/` and have never been imported. Each role is assigned together with the platform **Basic User** role. Basic = records the user owns, Global = the whole organisation; the full privilege table is `docs/security-model.md` section 6.

| Role | Who gets it | Can | Cannot |
|---|---|---|---|
| EELP Employee | Every app user | Create and read own leave requests, expense claims, visitors, document approvals and acknowledgements; read and write own Approval Queue rows; read own balances and asset assignments; read assets and the approval matrix | Read other users' rows; read the ledger, counters, new hire requests, onboarding tasks or documents |
| EELP Manager | People managers (with EELP Employee) | Create and read own new hire requests and requests; read and write own onboarding tasks and Approval Queue rows; read onboarding documents | Read the team's requests directly |
| EELP HR | Human Resources | Create, read and write at Global level on the HR tables, the Approval Queue and the approval matrix (assign on all of them except the approval matrix); read assets, assignments and counters | Delete rows; any access to expense claims |
| EELP Finance | Finance | Create, read, write, assign expense claims at Global level; read assets and counters | Any HR table |
| EELP Administrator | Administrators and the service account | Every privilege, including delete and share, on every EELP table | Nothing is withheld |

Assignment: Power Platform admin center, Environments, the environment, Settings, Users, select the user, Manage security roles; or assign the role to a Microsoft Entra ID group team. Basic User on every EELP user.

## 5. Separation of duties

| Duty | Who | Control in the repository |
|---|---|---|
| Request | The employee (requester) | EELP Submit Own: no edit after creation; submit and cancel through EELP Request Action, which checks ownership and the allowed transition (RA-02, RA-07) |
| Approve | The manager from Entra ID (leave, expense, onboarding), the Approval Matrix approver (documents), the host (visitors), the accounts in `eelp_FinanceApprovers` (Finance stage) | The flow re-reads the manager and stops a request whose recorded approver differs; the flow trusts the Editor of the queue item, not a value the user types (QD-05, QD-09); document self-approval is refused (DA-03); delegation to the submitter is refused (QD-08) |
| Record a decision for an absent approver | EELP HR, EELP Administrators | Allowed by design (QD-07); the decider is recorded in Decision By and the Audit Note |
| Change balances | EELP Leave Balance Posting only, from the ledger | Corrections are Adjustment entries (`MANUAL.md` section 8.2); EELP Operations Maintenance flags Approved items without a recorded decision as Error |
| Administer | EELP Administrators and the service account | Small named group, quarterly review |

Gaps the client must know (found in the flow logic of this release; no behaviour was changed in this packaging work):

1. **HR and Administrators deciding their own request.** A request counts when the Editor of the queue item is the approver, the delegate, or a direct member of EELP HR or EELP Administrators (`tools/flow_blocks.py`, `authorized`). The submitter is not excluded on the EELP HR and EELP Administrators path, so a member of those groups could record the decision on a queue item of their own request. Compensating control: keep both groups small; in the quarterly review compare Decision By with the requester on decided items.
2. **Finance approver who submits a claim.** The Finance stage creates a queue item for every account in `eelp_FinanceApprovers`, and the first valid decision wins. If the submitter is one of those accounts, they receive a queue item on their own claim. The manager stage before it is still a second person. Compensating control: name at least two Finance approvers and agree with the client that an approver does not decide their own claim; review Decision By against the submitter.
3. **EELP Records Manager can edit items directly.** HR and Finance can edit request and balance items in their lists (the permission level includes Edit Items). The integrity check of EELP Operations Maintenance flags an Approved item without a recorded decision as Error and notifies the administrators; version history keeps every change. The process rule stays: status changes go through the flows, balance changes through the ledger.
4. **Administrators and the service account have Full Control.** Their actions are not separated by EELP; the service account is refused as a decider (QD-09), and its sign-in is for the flows only.

## 6. Guest and external users

EELP has no guest or external-user scenario. Visitors are records created by employees; visitors never sign in.

- Do not add guest accounts (`#EXT#` user principal names) to any EELP group or role, and do not share the app with guests.
- Set external sharing of the EELP site to "Only people in your organization" (SharePoint admin center, Active sites, the site, Settings, External file sharing). This is a client SharePoint administrator step; the EELP scripts do not change tenant sharing settings.
- The service account is a member account of the client tenant, never a guest.
- Mailboxes in the environment variables are client mailboxes; the deployment settings checker refuses example domains but cannot tell an external address from an internal one, so the owner confirms each address.
- If the client later needs external participants (for example a contractor as approver), treat it as a change request: it is not covered by the pilot and needs a licence and a security review.
