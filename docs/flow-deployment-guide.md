# EELP Flow Import and Deployment Guide

Applies to `flow/onboarding-approval.json`, `flow/leave-approval.json` and `flow/expense-approval.json`. The definitions are authored files that have not been imported into a live environment. Follow this guide in a development environment first.

## 1. Prerequisites

| Item | Requirement |
|---|---|
| Environment | A Power Platform environment **with Dataverse** (the Approvals connector stores approvals in Dataverse) |
| Solution | An unmanaged solution named `EELPCore`, publisher prefix `eelp` |
| Site | The EELP SharePoint site provisioned with `scripts/Deploy-EELP.ps1` |
| Licences | Power Automate licence for the flow owner; standard connectors only (SharePoint, Office 365 Outlook, Approvals) |
| Service identity | A dedicated, licensed service account that owns the flows (not a personal account) and has Edit permission on the site |

## 2. Connection references

Create three connection references in the solution, then create one connection for each, signed in as the service account.

| Connection reference logical name | Connector | Used by | Minimum permission |
|---|---|---|---|
| `eelp_SharePointOnline` | SharePoint (`shared_sharepointonline`) | All flows: triggers, Get items, Create item, Update item | Edit on the EELP site lists |
| `eelp_Office365Outlook` | Office 365 Outlook (`shared_office365`) | All flows: Send an email (V2) | Send as or send on behalf for the sender mailbox |
| `eelp_Approvals` | Approvals (`shared_approvals`) | Onboarding flow only | Standard; Dataverse present in the environment |

`flow/environment-variables.json` lists the same references under `connectionReferences`.

## 3. Environment variables

Create these in the solution (type Text unless noted), using the schema names exactly. The flows read them through parameters whose names follow the pattern `Display Name (schema_name)`.

| Schema name | Type | Default | Purpose |
|---|---|---|---|
| `eelp_SiteUrl` | Text | `https://2s57pg.sharepoint.com/sites/EELP` (example) | Target EELP site |
| `eelp_ListNewHireRequests` | Text | `New Hire Requests` | List title |
| `eelp_ListOnboardingTasks` | Text | `Onboarding Tasks` | List title |
| `eelp_ListLeaveRequests` | Text | `Leave Requests` | List title |
| `eelp_ListLeaveBalances` | Text | `Leave Balances` | List title |
| `eelp_ListAssets` | Text | `Assets` | List title |
| `eelp_ListAssetAssignments` | Text | `Asset Assignments` | List title |
| `eelp_ListVisitors` | Text | `Visitors` | List title |
| `eelp_ListExpenseClaims` | Text | `Expense Claims` | List title |
| `eelp_ListDocumentApprovals` | Text | `Document Approvals` | List title |
| `eelp_AdministratorEmail` | Text | example address on example.com (set per environment) | Failure notifications |
| `eelp_HumanResourcesMailbox` | Text | example address on example.com (set per environment) | Onboarding and balance notices |
| `eelp_FinanceMailbox` | Text | example address on example.com (set per environment) | Expense review and payment requests |
| `eelp_ApplicationUrl` | Text | example address on example.com (set per environment) | Link to the published canvas app |
| `eelp_ExpenseReviewThreshold` | Decimal | `1000` | Finance review threshold |

Set the current value per environment (development, test, production) in the solution deployment settings file, never in the flow.

## 4. Import steps

1. In the solution, create a cloud flow for each definition (`EELP Onboarding Approval`, `EELP Leave Approval`, `EELP Expense Approval`). Where tenant tooling supports it, import the `definition` object of the file through the Power Automate management API or the solution editor; otherwise recreate the actions from the definition.
2. Bind each connector action to the connection references in section 2.
3. Confirm every `OpenApiConnection` operation identifier against the connector in your environment (in particular `GetOnNewItems`, `GetOnChangedItems`, `GetItems`, `PostItem`, `PatchItem`, `SendEmailV2`, `StartAndWaitForAnApproval`). Adjust parameter names if the connector version differs.
4. Confirm the trigger conditions appear under **Settings > Trigger conditions** (section 7 shows the expressions).
5. Set the environment variable values (section 3).
6. Turn the flows on and run the test cases (section 9).

## 5. Approvals connector configuration

| Setting | Value in the onboarding flow |
|---|---|
| Action | Start and wait for an approval (`StartAndWaitForAnApproval`) |
| Approval type | `Basic` (Approve/Reject, first to respond) |
| Title | `Onboarding approval: <employee name> (<job title>)` |
| Assigned to | `EelpManagerEmail` of the request |
| Details | Request reference, employee name, department, hire start date |
| Enable notifications | Yes (email and mobile push) |
| Enable reassignment | Yes |
| Outcome handling | `outcome` equal to `Approve` leads to the approved branch; any other value leads to the rejected branch |
| Comment | `responses[0].comments` is stored in `EelpApprovalComment` |
| Retry policy | None. A retry would create a second approval request. |
| Timeout | The approval waits up to 30 days (platform limit for flow run duration). Add a parallel delay branch if a shorter service level is required. |

Leave and expense decisions are taken in the canvas app (Manager Approvals screen), not through the Approvals connector. The flows only notify and finalise.

## 6. Retry policy, concurrency and idempotency

| Topic | Design |
|---|---|
| Retry | Every SharePoint and Outlook action uses an exponential retry policy: 4 attempts, interval PT10S, minimum PT5S, maximum PT1H. After the final failure the run enters `Scope_Catch`. |
| Trigger concurrency | The trigger is limited to one concurrent run (`runs = 1`), so two edits of the same item are never processed in parallel. |
| Loop concurrency | The task-creation loop runs one repetition at a time to keep ordering deterministic. |
| Re-trigger loop guard | Leave and expense flows update `Flow Stage` themselves. The trigger condition only passes (`Pending` or `Submitted`) when the stage is `None`, and (`Approved` or `Rejected`) when the stage is not `Finalized`. The flow's own update therefore cannot start a second run. |
| Idempotency of task creation | Before creating tasks, the onboarding flow reads Onboarding Tasks for the same `EelpRequestRef`. If any exist, none are created. A resubmitted run does not produce duplicate tasks. |
| Idempotency of balance deduction | Deduction happens only in the branch that sets `Flow Stage = Finalized` afterwards, and the trigger condition excludes `Finalized`. If the run fails between deduction and finalisation, an administrator must verify the balance before resubmitting. |
| Known limitation | The onboarding flow triggers on item creation. A request created as Draft and later edited to Submitted does not start the flow. Create requests with status Submitted, or change the trigger to a changed-items trigger with a stage guard. |
| Polling | SharePoint triggers poll. The effective interval depends on the licence plan, so notifications are not instantaneous. |

## 7. Trigger conditions

Leave (`EelpLeaveStatus`) and expense (`EelpExpenseStatus`, pending value `Submitted`) use the same pattern:

```
@or(
  and(equals(coalesce(status, ''), 'Pending'), equals(coalesce(stage, 'None'), 'None')),
  and(or(equals(coalesce(status, ''), 'Approved'), equals(coalesce(status, ''), 'Rejected')), not(equals(coalesce(stage, 'None'), 'Finalized')))
)
```

Onboarding: `@equals(triggerOutputs()?['body/EelpRequestStatus/Value'], 'Submitted')` on item creation.

## 8. Failure handling

Each flow: `Scope_Main` holds the business logic. `Scope_Catch` runs after `Scope_Main` Failed or TimedOut, sets the item status to `Error`, and emails the administrator with the run name and the `result('Scope_Main')` diagnostic. `Terminate_Failed` then ends the run as Failed, so monitoring and run history show the failure. To recover, correct the cause, set the item status back to its pending value and (for leave and expense) the Flow Stage to `None`.

## 9. Test cases

`flow/test-cases.json` defines 19 synthetic cases (5 or more per flow). `tests/validate.py` evaluates each trigger condition against the case item and checks that the named actions exist. The table summarises the cases; execute each in a test environment by creating the item described.

### 9.1 Onboarding

| ID | Input (synthetic) | Expected outcome |
|---|---|---|
| OB-01 | New Hire Request `NH-TEST-001`, status Submitted, manager approves | Status Approved, five tasks created, notification sent |
| OB-02 | Same, manager rejects with a comment | Status Rejected, comment stored, no tasks, Human Resources notified |
| OB-03 | Status Draft | No run |
| OB-04 | Status Submitted with tasks already present for `NH-TEST-001` | No duplicate tasks |
| OB-05 | SharePoint unavailable | Status Error, administrator email, run Failed |

### 9.2 Leave

| ID | Input (synthetic) | Expected outcome |
|---|---|---|
| LV-01 | Pending, stage None | Manager notified, stage ManagerNotified |
| LV-02 | Pending, stage ManagerNotified | No run (loop guard) |
| LV-03 | Approved, stage ManagerNotified, Annual, 3 days, balance 14 remaining | Balance 11 remaining, employee email, stage Finalized |
| LV-04 | Approved, stage Finalized | No run |
| LV-05 | Rejected, stage ManagerNotified | Rejection email, balance unchanged |
| LV-06 | Cancelled | No run |
| LV-07 | Approved Unpaid | No deduction |
| LV-08 | Approved Sick, no balance record | Human Resources notified |
| LV-09 | Email service unavailable | Status Error, run Failed |

### 9.3 Expense

| ID | Input (synthetic) | Expected outcome |
|---|---|---|
| EX-01 | Submitted, 245.50 USD | Manager notified; Finance not notified |
| EX-02 | Submitted, 1200 USD | Manager and Finance notified |
| EX-03 | Approved, stage ManagerNotified | Finance payment request, employee email, stage Finalized |
| EX-04 | Rejected, stage ManagerNotified | Rejection email only |
| EX-05 | Approved, stage Finalized | No run |
| EX-06 | SharePoint update fails | Status Error, run Failed |

## 10. Rollback

Turn the flows off, restore the previous solution version, and reset affected items: set status to the pending value and Flow Stage to `None`. Balance corrections are manual edits in Leave Balances.
