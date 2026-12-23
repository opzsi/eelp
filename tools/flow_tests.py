"""Synthetic flow test scenarios. tools/build.py writes them to flow/test-cases.json; tests/validate.py executes
every scenario against the generated SharePoint flow definitions with tests/flowsim.py.

All people, mailboxes and records are fictitious (example.com)."""
import copy

from schema import LISTS, required_columns, seed_row_problems, unique_columns

EMP, MGR, DIR, OTHER = "employee.one@example.com", "manager.one@example.com", "director.one@example.com", "other.manager@example.com"
NOMGR, RECEP, FIN = "employee.nomanager@example.com", "reception.desk@example.com", "finance.approver@example.com"
HR, FINBOX, ADMIN = "human-resources@example.com", "finance-operations@example.com", "eelp-administrators@example.com"
DIRECTORY = {EMP: MGR, MGR: DIR, RECEP: MGR, "submitter.one@example.com": MGR, "approver.one@example.com": DIR}
# unique columns exactly as deployed (plan uniqueColumns); own-item lists have none
UNIQUE = {l["title"]: unique_columns(l) for l in LISTS if unique_columns(l)}
# required columns as deployed; the simulator rejects a PostItem or PatchItem without them, like SharePoint
REQUIRED = {l["title"]: required_columns(l["title"]) for l in LISTS}


def leave(**kw):
    d = dict(ID=1, Title="LV-T-001", EelpEmployeeEmail=EMP, EelpLeaveType="Annual", EelpLeaveStart="2030-04-01", EelpLeaveEnd="2030-04-03", EelpDays=3,
             EelpReason="Family commitment.", EelpLeaveStatus="Submitted", EelpManagerEmail=MGR, EelpFlowStage="Not Started", Author=EMP)
    d.update(kw)
    return d


def balance(**kw):
    d = dict(ID=1, Title="LB-2030-ANNUAL-EMPLOYEE.ONE", EelpEmployeeEmail=EMP, EelpLeaveType="Annual", EelpBalanceYear=2030, EelpEntitledDays=18,
             EelpUsedDays=4, EelpRemainingDays=14, EelpAppliedKeys="")
    d.update(kw)
    return d


def claim(**kw):
    d = dict(ID=1, Title="EX-T-001", EelpEmployeeEmail=EMP, EelpExpenseCategory="Travel", EelpAmount=245.5, EelpCurrencyCode="USD", EelpExpenseDate="2030-02-20",
             EelpExpenseNotes="Client site visit, return rail travel.", EelpExpenseStatus="Submitted", EelpManagerEmail=MGR, EelpFlowStage="Not Started", Author=EMP)
    d.update(kw)
    return d


def ok(by=MGR, hours=4, comments="Approved."):
    return dict(outcome="Approve", by=by, hours=hours, comments=comments, expectAssignedTo=by)


def no(by=MGR, hours=4, comments="Please choose other dates; the team is at capacity."):
    return dict(outcome="Reject", by=by, hours=hours, comments=comments, expectAssignedTo=by)


def silent(to):
    return dict(outcome="None", hours=400, expectAssignedTo=to)


LV, LP, EX = "leave-approval.json", "leave-balance-posting.json", "expense-approval.json"
LR, LB, LT, Q = "Leave Requests", "Leave Balances", "Leave Balance Transactions", "Approval Queue"


def item(lst, iid, **fields):
    return {"item": [lst, iid], "fields": fields}


def count(lst, where, n):
    return {"count": [lst, where], "equals": n}


def mails(to, contains, n=1):
    return {"mail": {"to": to, "subjectContains": contains}, "equals": n}


def note(lst, iid, text):
    return {"noteContains": [lst, iid, text]}


S = []


def sc(id_, title, flow, store, steps, expect, approvals=(), failures=None, groups=None):
    # generator guard: every stored row is seed data and must carry every required column with a non-blank, valid value
    bad = ["list '%s' row %d (ID %s, Title %r): %s" % (lst, n, r.get("ID"), r.get("Title"), msg)
           for lst, rows in store.items() if lst != "attachments" for n, r in enumerate(rows, 1) for _, msg in seed_row_problems(lst, r)]
    bad += ["step %d creates %s (Title %r): %s" % (n, st["create"][0], st["create"][1].get("Title"), msg)
            for n, st in enumerate(steps, 1) if "create" in st for _, msg in seed_row_problems(*st["create"])]
    if bad:
        raise ValueError("Scenario %s has invalid seed rows: %s" % (id_, "; ".join(bad)))
    S.append(dict(id=id_, title=title, flow=flow, store=store, directory=DIRECTORY, unique=UNIQUE, required=REQUIRED, groups=groups or {}, approvals=list(approvals),
                  failures=failures or {}, steps=steps, expect=expect))


RUN = lambda f, lst=None, iid=1, resubmit=False: dict(run=f, item=[lst, iid], resubmit=resubmit)
POLL = lambda f, lst: dict(poll=f, list=lst)
SET = lambda lst, iid, **v: dict(set=[lst, iid, v])

# ---------------------------------------------------------------- leave and ledger
sc("LV-01", "Approved leave: one deduction posted from the ledger", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpFlowStage="Finalized", EelpDecisionBy=MGR), count(LT, {"EelpTransactionType": "Deduction"}, 1),
    count(LT, {"EelpTransactionStatus": "Posted"}, 1), item(LB, 1, EelpRemainingDays=11, EelpUsedDays=7), {"approvals": [MGR]},
    count(Q, {"EelpQueueStatus": "Approved"}, 1), {"grant": [Q, "addroleassignment"], "min": 1}, mails(EMP, "Leave request approved"), {"runs": ["Succeeded", "Succeeded"]}],
   approvals=[ok()])
sc("LV-02", "Rejected leave: no ledger entry, balance unchanged", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Rejected", EelpFlowStage="Finalized"), count(LT, {}, 0), item(LB, 1, EelpRemainingDays=14), mails(EMP, "not approved")],
   approvals=[no()])
sc("LV-03", "Double run: resubmitting the approval and the posting deducts exactly once", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), RUN(LV, LR, resubmit=True), POLL(LP, LT), RUN(LP, LT, 1, resubmit=True), RUN(LP, LT, 1, resubmit=True)],
   [count(LT, {"EelpTransactionType": "Deduction"}, 1), item(LB, 1, EelpRemainingDays=11, EelpUsedDays=7), item(LT, 1, EelpTransactionStatus="Posted"),
    {"runs": ["Succeeded"] * 5}],
   approvals=[ok(), ok()])
sc("LV-04", "Failure after the ledger write: resubmission keeps one deduction", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), SET(LR, 1, EelpLeaveStatus="Submitted", EelpFlowStage="Not Started"), RUN(LV, LR), POLL(LP, LT)],
   [count(LT, {"EelpTransactionType": "Deduction"}, 1), item(LB, 1, EelpRemainingDays=11), item(LR, 1, EelpLeaveStatus="Approved"),
    mails(ADMIN, "EELP flow failure"), {"runs": ["Failed", "Succeeded", "Succeeded"]}],
   approvals=[ok(), ok()], failures={"Update_Request_Approved": 1})
sc("LV-05", "Failure after the balance update: retry completes the entry without a second deduction", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT), SET(LT, 1, EelpTransactionStatus="Submitted"), RUN(LP, LT, 1, resubmit=True)],
   [item(LB, 1, EelpRemainingDays=11, EelpUsedDays=7), item(LT, 1, EelpTransactionStatus="Posted"), note(LT, 1, "already contained this transaction"),
    {"runs": ["Succeeded", "Failed", "Succeeded"]}],
   approvals=[ok()], failures={"Mark_Entry_Posted": 1})
sc("LV-06", "Insufficient balance at posting: entry rejected, floor kept, Human Resources notified", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), SET(LB, 1, EelpRemainingDays=2), POLL(LP, LT)],
   [item(LT, 1, EelpTransactionStatus="Rejected"), item(LB, 1, EelpRemainingDays=2, EelpUsedDays=4), item(LR, 1, EelpLeaveStatus="Error"),
    mails(HR, "insufficient balance")], approvals=[ok()])
sc("LV-07", "Insufficient balance at submission: rejected before any approval", LV, {LR: [leave(EelpDays=20, EelpLeaveEnd="2030-04-26")], LB: [balance()]},
   [RUN(LV, LR)], [item(LR, 1, EelpLeaveStatus="Rejected"), {"approvals": []}, count(LT, {}, 0), note(LR, 1, "Rejected automatically")])
sc("LV-08", "Cancellation after approval: one reversal restores the balance", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT), SET(LR, 1, EelpLeaveStatus="Cancelled"), RUN(LV, LR), RUN(LV, LR, resubmit=False), POLL(LP, LT)],
   [count(LT, {"EelpTransactionType": "Reversal"}, 1), count(LT, {"EelpTransactionStatus": "Posted"}, 2), item(LB, 1, EelpRemainingDays=14, EelpUsedDays=4),
    item(LR, 1, EelpFlowStage="Closed"), {"fired": [True, True, True, False, True]}, mails(EMP, "Leave cancelled")], approvals=[ok()])
sc("LV-09", "Reversal resubmitted: still exactly one reversal", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT), SET(LR, 1, EelpLeaveStatus="Cancelled"), RUN(LV, LR), SET(LR, 1, EelpFlowStage="Finalized"), RUN(LV, LR), POLL(LP, LT)],
   [count(LT, {"EelpTransactionType": "Reversal"}, 1), item(LB, 1, EelpRemainingDays=14)], approvals=[ok()])
sc("LV-10", "Unpaid leave: no balance check and no ledger entry", LV, {LR: [leave(EelpLeaveType="Unpaid")], LB: []}, [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved"), count(LT, {}, 0)], approvals=[ok()])
sc("LV-11", "Manager mismatch: stopped with Error and audit note, Human Resources notified", LV, {LR: [leave(EelpManagerEmail=OTHER)], LB: [balance()]},
   [RUN(LV, LR)], [item(LR, 1, EelpLeaveStatus="Error"), note(LR, 1, "Manager mismatch"), mails(HR, "manager mismatch"), {"approvals": []}])
sc("LV-12", "No manager in the directory: stopped with Error, Human Resources notified", LV,
   {LR: [leave(EelpEmployeeEmail=NOMGR, Author=NOMGR)], LB: [balance(EelpEmployeeEmail=NOMGR)]},
   [RUN(LV, LR)], [item(LR, 1, EelpLeaveStatus="Error"), note(LR, 1, "No manager is recorded"), mails(HR, "manager not recorded"), {"approvals": []}])
sc("LV-13", "Decision on day 4 is applied immediately (no waiting branch in the run)", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=MGR), {"runEndsBefore": 81}], approvals=[ok(hours=80)])
sc("LV-14", "The approval flow itself sends no reminder", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR)],
   [mails(MGR, "Reminder", 0), item(LR, 1, EelpLeaveStatus="Approved")], approvals=[ok(hours=20)])
sc("LV-15", "Timeout after 7 days: escalated to the manager's manager, who approves", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT)],
   [{"approvals": [MGR, DIR]}, item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=DIR), count(Q, {"EelpQueueStatus": "Expired"}, 1),
    item(LB, 1, EelpRemainingDays=11), note(LR, 1, "no decision from"), {"approvalAt": [[0, 0, 1], [1, 168, 169]]}], approvals=[silent(MGR), ok(by=DIR)])
sc("LV-16", "No decision after escalation: Error, Human Resources notified", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Error"), mails(HR, "has no decision"), count(LT, {}, 0)], approvals=[silent(MGR), silent(DIR)])
sc("LV-17", "Employee cancels while the approval is open: decision not applied", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Cancelled", EelpFlowStage="Closed"), count(LT, {}, 0)],
   approvals=[dict(ok(), sideEffects=[{"set": [LR, 1, {"EelpLeaveStatus": "Cancelled"}]}])])
sc("LV-18", "Loop guard: the flow's own updates do not start another run", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR), RUN(LV, LR)],
   [{"fired": [True, False]}], approvals=[ok()])
sc("LV-19", "Draft request: no run", LV, {LR: [leave(EelpLeaveStatus="Draft")]}, [RUN(LV, LR)], [{"fired": [False]}])
sc("LV-20", "SharePoint unavailable: status Error, administrators notified, run Failed", LV, {LR: [leave()], LB: [balance()]}, [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Error"), mails(ADMIN, "EELP flow failure"), {"runs": ["Failed"]}], failures={"Mark_In_Review": 1})
sc("LP-01", "Balance correction through an Adjustment entry", LP, {LB: [balance()], LT: [dict(ID=1, Title="ADJ-2030-001|Adjustment", EelpIdempotencyKey="ADJ-2030-001|Adjustment",
   EelpRequestRef="ADJ-2030-001", EelpEmployeeEmail=EMP, EelpLeaveType="Annual", EelpBalanceYear=2030, EelpTransactionType="Adjustment", EelpDaysDelta=2,
   EelpTransactionStatus="Submitted")]}, [RUN(LP, LT)],
   [item(LB, 1, EelpEntitledDays=20, EelpRemainingDays=16, EelpUsedDays=4), item(LT, 1, EelpTransactionStatus="Posted", EelpRemainingAfter=16)])
sc("LP-02", "Missing balance record: entry Error, Human Resources notified", LP, {LB: [], LT: [dict(ID=1, Title="LV-X|Deduction", EelpIdempotencyKey="LV-X|Deduction",
   EelpRequestRef="LV-X", EelpEmployeeEmail=EMP, EelpLeaveType="Sick", EelpBalanceYear=2030, EelpTransactionType="Deduction", EelpDaysDelta=-1, EelpTransactionStatus="Submitted")]},
   [RUN(LP, LT)], [item(LT, 1, EelpTransactionStatus="Error"), mails(HR, "balance record missing")])
sc("LP-03", "Duplicate ledger key is refused by the unique column", LP, {LB: [balance()], LT: [dict(ID=1, Title="LV-T-001|Deduction", EelpIdempotencyKey="LV-T-001|Deduction",
   EelpRequestRef="LV-T-001", EelpEmployeeEmail=EMP, EelpLeaveType="Annual", EelpBalanceYear=2030, EelpTransactionType="Deduction", EelpDaysDelta=-3, EelpTransactionStatus="Posted")],
   LR: [leave()]}, [RUN(LV, LR)], [count(LT, {}, 1), item(LR, 1, EelpLeaveStatus="Approved")], approvals=[ok()])

# ---------------------------------------------------------------- expense
EC = "Expense Claims"
RECEIPT = {"attachments": [[EC, 1, "receipt.pdf"]]}
sc("EX-01", "Below the receipt threshold: manager approval only, Finance asked to pay", EX, {EC: [claim(EelpAmount=40)]}, [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Approved", EelpDecisionBy=MGR), {"approvals": [MGR]}, mails(FINBOX, "Approved expense claim for payment")], approvals=[ok()])
sc("EX-02", "Above the receipt threshold without a receipt: returned to draft", EX, {EC: [claim()]}, [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Draft", EelpFlowStage="Not Started"), note(EC, 1, "require a receipt"), mails(EMP, "Receipt required"), {"approvals": []}])
sc("EX-03", "Receipt attached, below the Finance threshold: approved by the manager", EX, dict({EC: [claim()]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Approved"), {"approvals": [MGR]}], approvals=[ok()])
sc("EX-04", "Above the Finance threshold: manager then Finance approve", EX, dict({EC: [claim(EelpAmount=1200)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Approved", EelpDecisionBy=FIN), {"approvals": [MGR, FIN]}, note(EC, 1, "Finance decision: Approve")], approvals=[ok(), ok(by=FIN)])
sc("EX-05", "Finance rejects after manager approval", EX, dict({EC: [claim(EelpAmount=1200)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Rejected", EelpDecisionBy=FIN), mails(FINBOX, "for payment", 0)], approvals=[ok(), no(by=FIN, comments="Exceeds the travel policy rate.")])
sc("EX-06", "Manager rejects: no Finance stage", EX, dict({EC: [claim(EelpAmount=1200)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Rejected", EelpDecisionBy=MGR), {"approvals": [MGR]}], approvals=[no()])
sc("EX-07", "Receipt removed before the Finance stage: Error", EX, dict({EC: [claim(EelpAmount=1200)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Error"), note(EC, 1, "receipt was removed"), {"approvals": [MGR]}],
   approvals=[dict(ok(), sideEffects=[{"removeAttachments": [EC, 1]}])])
sc("EX-08", "Manager timeout: escalation approves, then Finance approves", EX, dict({EC: [claim(EelpAmount=1500)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Approved"), {"approvals": [MGR, DIR, FIN]}], approvals=[silent(MGR), ok(by=DIR), ok(by=FIN)])
sc("EX-09", "Manager mismatch on a claim", EX, dict({EC: [claim(EelpManagerEmail=OTHER)]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Error"), note(EC, 1, "Manager mismatch"), {"approvals": []}])
sc("EX-10", "Loop guard and draft filter", EX, {EC: [claim(EelpExpenseStatus="Draft")]}, [RUN(EX, EC)], [{"fired": [False]}])
sc("EX-11", "SharePoint failure: Error and administrator mail", EX, dict({EC: [claim()]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Error"), {"runs": ["Failed"]}], failures={"Get_Receipts": 1})

# ---------------------------------------------------------------- document approval
DA, AM, OD = "Document Approvals", "Approval Matrix", "Onboarding Documents"
SUB, APR = "submitter.one@example.com", "approver.one@example.com"


def doc(**kw):
    d = dict(ID=1, Title="Remote Work Policy", EelpDocumentType="Policy", EelpDepartment="HR", EelpDocumentVersion="2.0", EelpExpiryDate="2031-03-01",
             EelpSubmitterEmail=SUB, EelpApproverEmail=APR, EelpApprovalStatus="Submitted", EelpRequestRef="DA-T-001", EelpFlowStage="Not Started", Author=SUB)
    d.update(kw)
    return d


RULE = dict(ID=1, Title="Policy HR", EelpDocumentType="Policy", EelpDepartment="HR", EelpApproverEmail=APR, EelpMatrixActive=True)
FILE = dict(ID=1, FileLeafRef="DA-T-001-remote-work-policy.pdf", EelpRequestRef="DA-T-001", EelpApprovalStatus="Submitted")
DF = "document-approval.json"
sc("DA-01", "Approver from the matrix approves: request and library file Approved", DF, {DA: [doc()], AM: [RULE], OD: [FILE]}, [RUN(DF, DA)],
   [item(DA, 1, EelpApprovalStatus="Approved", EelpDecisionBy=APR), item(OD, 1, EelpApprovalStatus="Approved"), {"approvals": [APR]}], approvals=[ok(by=APR)])
sc("DA-02", "Recorded approver differs from the matrix: Error", DF, {DA: [doc(EelpApproverEmail=OTHER)], AM: [RULE]}, [RUN(DF, DA)],
   [item(DA, 1, EelpApprovalStatus="Error"), note(DA, 1, "Approver check failed"), {"approvals": []}])
sc("DA-03", "Self-approval blocked", DF, {DA: [doc(EelpApproverEmail=SUB)], AM: [dict(RULE, EelpApproverEmail=SUB)]}, [RUN(DF, DA)],
   [item(DA, 1, EelpApprovalStatus="Error"), {"approvals": []}])
sc("DA-04", "No active rule: Error", DF, {DA: [doc()], AM: [dict(RULE, EelpMatrixActive=False)]}, [RUN(DF, DA)],
   [item(DA, 1, EelpApprovalStatus="Error"), note(DA, 1, "no active rule")])
sc("DA-05", "Approver rejects", DF, {DA: [doc()], AM: [RULE]}, [RUN(DF, DA)], [item(DA, 1, EelpApprovalStatus="Rejected")], approvals=[no(by=APR)])
sc("DA-06", "No decision after escalation: Error", DF, {DA: [doc()], AM: [RULE]}, [RUN(DF, DA)],
   [item(DA, 1, EelpApprovalStatus="Error"), {"approvals": [APR, DIR]}], approvals=[silent(APR), silent(DIR)])

# ---------------------------------------------------------------- onboarding
NH, OT, OF = "New Hire Requests", "Onboarding Tasks", "onboarding-approval.json"


def nh(**kw):
    d = dict(ID=1, Title="NH-T-001", EelpEmployeeName="Test Employee One", EelpJobTitle="Financial Analyst", EelpDepartment="Finance", EelpHireStartDate="2030-05-06",
             EelpManagerEmail=MGR, EelpApproverEmail=DIR, EelpRequestStatus="Submitted", EelpFlowStage="Not Started", Author=MGR)
    d.update(kw)
    return d


sc("OB-01", "Approved by the hiring manager's manager: five tasks to the category mailboxes", OF, {NH: [nh()]}, [RUN(OF, NH)],
   [item(NH, 1, EelpRequestStatus="Approved", EelpDecisionBy=DIR), count(OT, {}, 5), count(OT, {"EelpAssignedToEmail": "it-service@example.com"}, 2),
    count(OT, {"EelpAssignedToEmail": "facilities@example.com"}, 1), count(OT, {"EelpAssignedToEmail": MGR, "EelpTaskCategory": "Manager"}, 1),
    {"grant": [OT, "addroleassignment"], "min": 1}, {"approvals": [DIR]}], approvals=[ok(by=DIR)])
sc("OB-02", "Rejected: no tasks", OF, {NH: [nh()]}, [RUN(OF, NH)], [item(NH, 1, EelpRequestStatus="Rejected"), count(OT, {}, 0)], approvals=[no(by=DIR)])
sc("OB-03", "Draft: no run", OF, {NH: [nh(EelpRequestStatus="Draft")]}, [RUN(OF, NH)], [{"fired": [False]}])
sc("OB-04", "Resubmitted after approval: no duplicate tasks", OF, {NH: [nh()]}, [RUN(OF, NH), RUN(OF, NH, resubmit=True)], [count(OT, {}, 5)], approvals=[ok(by=DIR), ok(by=DIR)])
sc("OB-05", "Hiring manager differs from the author: Error", OF, {NH: [nh(Author=RECEP)]}, [RUN(OF, NH)],
   [item(NH, 1, EelpRequestStatus="Error"), note(NH, 1, "Manager mismatch"), {"approvals": []}])
sc("OB-06", "Recorded approver is not the directory manager: Error", OF, {NH: [nh(EelpApproverEmail=OTHER)]}, [RUN(OF, NH)],
   [item(NH, 1, EelpRequestStatus="Error")])
sc("OB-07", "SharePoint failure: Error", OF, {NH: [nh()]}, [RUN(OF, NH)], [item(NH, 1, EelpRequestStatus="Error"), {"runs": ["Failed"]}], failures={"Mark_In_Review": 1})

# ---------------------------------------------------------------- visitors
VI, VF = "Visitors", "visitor-host-approval.json"


def visit(**kw):
    d = dict(ID=1, Title="Eka Kurniawan", EelpVisitorCompany="Northwind Supplies", EelpHostEmail=EMP, EelpVisitDate="2030-03-10", EelpVisitPurpose="Quarterly supplier review",
             EelpVisitorStatus="Submitted", EelpPrivacyConsent=True, EelpFlowStage="Not Started", Author=EMP)
    d.update(kw)
    return d


sc("VS-01", "Registered by the host: Expected without a separate approval, retention date set", VF, {VI: [visit()]}, [RUN(VF, VI)],
   [item(VI, 1, EelpVisitorStatus="Expected", EelpRetentionDate="2030-04-09", EelpRequestRef="VS-1"), {"approvals": []}])
sc("VS-02", "Registered by reception: host confirms", VF, {VI: [visit(Author=RECEP)]}, [RUN(VF, VI)],
   [item(VI, 1, EelpVisitorStatus="Expected", EelpDecisionBy=EMP), {"approvals": [EMP]}, mails(RECEP, "Visitor registration")], approvals=[ok(by=EMP)])
sc("VS-03", "Host declines", VF, {VI: [visit(Author=RECEP)]}, [RUN(VF, VI)], [item(VI, 1, EelpVisitorStatus="Rejected")], approvals=[no(by=EMP)])
sc("VS-04", "Host does not respond in 7 days: Cancelled", VF, {VI: [visit(Author=RECEP)]}, [RUN(VF, VI)],
   [item(VI, 1, EelpVisitorStatus="Cancelled"), note(VI, 1, "did not confirm")], approvals=[silent(EMP)])
sc("VS-05", "Privacy notice not acknowledged: Error", VF, {VI: [visit(EelpPrivacyConsent=False)]}, [RUN(VF, VI)], [item(VI, 1, EelpVisitorStatus="Error")])

# ---------------------------------------------------------------- assets
AA, AT, AF = "Asset Assignments", "Assets", "asset-status-sync.json"
ASSET = dict(ID=1, Title="AST-0001", EelpAssetName="Business laptop 14 inch", EelpAssetCategory="Laptop", EelpAssetStatus="Available")


def asg(**kw):
    d = dict(ID=1, Title="AS-T-001", EelpAssetTag="AST-0001", EelpAssigneeEmail=EMP, EelpAssignedDate="2030-03-01", EelpAssignmentStatus="Active")
    d.update(kw)
    return d


sc("AS-01", "New assignment: asset Assigned, assignee granted read access, re-trigger suppressed", AF, {AT: [ASSET], AA: [asg()]}, [RUN(AF, AA), RUN(AF, AA)],
   [item(AT, 1, EelpAssetStatus="Assigned"), {"grant": [AA, "addroleassignment"], "min": 1}, mails(EMP, "Asset assigned"), {"fired": [True, False]}])
sc("AS-02", "Return: asset Available", AF, {AT: [dict(ASSET, EelpAssetStatus="Assigned")], AA: [asg(EelpAssignmentStatus="Returned", EelpCorrelationId="run-0")]}, [RUN(AF, AA)],
   [item(AT, 1, EelpAssetStatus="Available")])
sc("AS-03", "Second active assignment of the same asset: Error", AF, {AT: [dict(ASSET, EelpAssetStatus="Assigned")], AA: [asg(EelpCorrelationId="run-0"), asg(ID=2, Title="AS-T-002")]},
   [RUN(AF, AA, 2)], [item(AA, 2, EelpAssignmentStatus="Error"), note(AA, 2, "already has an active assignment")])
sc("AS-04", "Unknown asset tag: Error", AF, {AT: [], AA: [asg()]}, [RUN(AF, AA)], [item(AA, 1, EelpAssignmentStatus="Error")])
sc("AS-05", "Lost: asset Retired", AF, {AT: [dict(ASSET, EelpAssetStatus="Assigned")], AA: [asg(EelpAssignmentStatus="Lost", EelpCorrelationId="run-0")]}, [RUN(AF, AA)],
   [item(AT, 1, EelpAssetStatus="Retired")])
# live defect 2026-12-22: Update_Asset_Status wrote the assignment reference (trigger Title) over the asset tag, and the
# assignment then went to Error. The simulator also fails any cross-list update that changes the target Title.
SMOKE_ASSETS = [dict(ASSET), dict(ASSET, ID=2, Title="AST-0002", EelpAssetName="Monitor 27 inch", EelpAssetCategory="Monitor"),
                dict(ASSET, ID=3, Title="AST-0003", EelpAssetName="Docking station", EelpAssetCategory="Other")]
SMOKE_ASG = asg(Title="ASG-SMOKE", EelpAssetTag="AST-0003")
sc("AS-06", "Assignment ASG-SMOKE of asset AST-0003: asset keeps Title AST-0003, status Assigned, assignment not Error", AF,
   {AT: SMOKE_ASSETS, AA: [SMOKE_ASG]}, [RUN(AF, AA), RUN(AF, AA)],
   [item(AT, 3, Title="AST-0003", EelpAssetStatus="Assigned", EelpAssetName="Docking station", EelpAssetCategory="Other"),
    item(AT, 1, Title="AST-0001", EelpAssetStatus="Available"), item(AT, 2, Title="AST-0002", EelpAssetStatus="Available"),
    item(AA, 1, Title="ASG-SMOKE", EelpAssetTag="AST-0003", EelpAssignmentStatus="Active"), count(AT, {"Title": "ASG-SMOKE"}, 0),
    count(AA, {"EelpAssignmentStatus": "Error"}, 0), mails(EMP, "Asset assigned to you: AST-0003"), {"runs": ["Succeeded"]}, {"fired": [True, False]}])
sc("AS-07", "Asset AST-0003 assigned through ASG-SMOKE, then returned: asset still found by its tag, Available, no Error downstream", AF,
   {AT: SMOKE_ASSETS, AA: [SMOKE_ASG]}, [RUN(AF, AA), {"set": [AA, 1, {"EelpAssignmentStatus": "Returned"}]}, RUN(AF, AA)],
   [item(AT, 3, Title="AST-0003", EelpAssetStatus="Available"), item(AA, 1, Title="ASG-SMOKE", EelpAssignmentStatus="Returned"),
    count(AT, {"Title": "ASG-SMOKE"}, 0), count(AA, {"EelpAssignmentStatus": "Error"}, 0), {"runs": ["Succeeded", "Succeeded"]}])

# ---------------------------------------------------------------- Power Apps flows
CF, ATF, SDF = "get-user-context.json", "attach-file.json", "submit-document.json"
PA = lambda f, caller, **inp: dict(run=f, caller=caller, inputs=inp)
sc("UC-01", "Human Resources member: Operations Overview allowed", CF, {}, [PA(CF, "hr.partner@example.com")],
   [{"response": {"status": "Loaded", "ishr": "true", "isfinance": "false", "isadministrator": "false", "hrmailbox": HR, "expensethresholds": "IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300"}}],
   groups={"EELP HR": ["hr.partner@example.com"]})
sc("UC-02", "Employee without an operations group", CF, {}, [PA(CF, EMP)], [{"response": {"status": "Loaded", "ishr": "false", "isfinance": "false", "isadministrator": "false", "ismanager": "false"}}])
sc("AT-01", "PDF on own draft claim: stored", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file={"name": "receipt.pdf", "contentBytes": "JVBERi0xLjQ="})],
   [{"response": {"status": "Stored", "filename": "receipt.pdf"}}, {"attachments": [EC, 1], "equals": 1}])
sc("AT-02", "Executable file: rejected", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file={"name": "setup.exe", "contentBytes": "TVqQAAMAAAAEAAAA"})], [{"response": {"status": "Rejected"}}, {"attachments": [EC, 1], "equals": 0}])
sc("AT-03", "Another employee's draft: denied", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, OTHER, text="Expense Claims", text_1="1", file={"name": "receipt.pdf", "contentBytes": "JVBERi0xLjQ="})], [{"response": {"status": "Denied"}}])
sc("AT-04", "Submitted claim: denied (attachments only on drafts)", ATF, {EC: [claim()]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file={"name": "receipt.pdf", "contentBytes": "JVBERi0xLjQ="})], [{"response": {"status": "Denied"}}])
sc("AT-05", "File above the size limit: rejected", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file={"name": "scan.png", "contentBytes": "A" * 14500000})], [{"response": {"status": "Rejected"}}])
sc("SD-01", "Document stored in the department folder and submitted", SDF, {DA: [doc(EelpApprovalStatus="Draft")]},
   [PA(SDF, SUB, text="1", file={"name": "remote-work-policy.pdf", "contentBytes": "JVBERi0xLjQ="})],
   [{"response": {"status": "Submitted", "filename": "DA-T-001-remote-work-policy.pdf"}}, item(DA, 1, EelpApprovalStatus="Submitted", EelpFlowStage="Not Started"), {"file": "/OnboardingDocuments/HR"},
    {"grant": [DA, "validateUpdateListItem"], "min": 1}])
sc("SD-02", "Contract file: unique permissions for Human Resources only", SDF, {DA: [doc(EelpApprovalStatus="Draft", EelpDocumentType="Contract")]},
   [PA(SDF, SUB, text="1", file={"name": "employment-contract.pdf", "contentBytes": "JVBERi0xLjQ="})],
   [{"response": {"status": "Submitted"}}, {"grant": ["Onboarding Documents", "breakroleinheritance"], "min": 1}])
sc("SD-03", "Not the submitter: denied", SDF, {DA: [doc(EelpApprovalStatus="Draft")]},
   [PA(SDF, OTHER, text="1", file={"name": "remote-work-policy.pdf", "contentBytes": "JVBERi0xLjQ="})], [{"response": {"status": "Denied"}}, item(DA, 1, EelpApprovalStatus="Draft")])

# ---------------------------------------------------------------- maintenance
MF = "operations-maintenance.json"
sc("MT-01", "Counters refreshed and updated in place", MF, {LR: [leave(), leave(ID=2, Title="LV-T-002")], "Operations Counters": []},
   [dict(run=MF, schedule=True), dict(run=MF, schedule=True)],
   [item("Operations Counters", 1, Title="Leave requests awaiting decision", EelpCounterValue=2), count("Operations Counters", {}, 12)])
sc("MT-02", "Onboarding completed when all tasks are closed", MF, {NH: [nh(EelpRequestStatus="Approved", EelpDecisionBy=DIR), nh(ID=2, Title="NH-T-002", EelpRequestStatus="Approved", EelpDecisionBy=DIR)],
   OT: [dict(ID=1, Title="Role orientation plan", EelpRequestRef="NH-T-001", EelpTaskCategory="Manager", EelpAssignedToEmail=MGR, EelpTaskState="Completed"),
        dict(ID=2, Title="Workspace and building access", EelpRequestRef="NH-T-001", EelpTaskCategory="Facilities", EelpAssignedToEmail="facilities@example.com", EelpTaskState="Cancelled"),
        dict(ID=3, Title="Role orientation plan", EelpRequestRef="NH-T-002", EelpTaskCategory="Manager", EelpAssignedToEmail=MGR, EelpTaskState="In Progress")]},
   [dict(run=MF, schedule=True)], [item(NH, 1, EelpRequestStatus="Completed"), item(NH, 2, EelpRequestStatus="Approved")])
sc("MT-03", "Visitor personal data redacted after the retention date", MF, {VI: [visit(EelpVisitorStatus="Checked Out", EelpRetentionDate="2030-02-01"),
                                                                              visit(ID=2, Title="Farah Nugraha", EelpRetentionDate="2030-06-01")]},
   [dict(run=MF, schedule=True)], [item(VI, 1, Title="Redacted visitor", EelpVisitorCompany=""), item(VI, 2, Title="Farah Nugraha")])

sc("MT-04", "Closed approval tasks older than 180 days are deleted; open tasks stay", MF, {Q: [
   dict(ID=1, Title="LV-OLD-MANAGER", EelpSourceModule="Leave", EelpRequestRef="LV-OLD", EelpSubmitterEmail=EMP, EelpApproverEmail=MGR, EelpApprovalStage="Manager", EelpQueueStatus="Approved", Modified="2029-06-01"),
   dict(ID=2, Title="LV-NEW-MANAGER", EelpSourceModule="Leave", EelpRequestRef="LV-NEW", EelpSubmitterEmail=EMP, EelpApproverEmail=MGR, EelpApprovalStage="Manager", EelpQueueStatus="Submitted", Modified="2029-06-01")]},
   [dict(run=MF, schedule=True)], [count(Q, {}, 1), item(Q, 2, EelpQueueStatus="Submitted")])

sc("EX-12", "IDR claim uses the IDR thresholds: receipt required, no Finance stage below 15,000,000", EX,
   dict({EC: [claim(EelpAmount=1250000, EelpCurrencyCode="IDR")]}, **RECEIPT), [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Approved"), {"approvals": [MGR]}], approvals=[ok()])
sc("EX-13", "IDR claim without a receipt above 500,000 IDR: returned to draft", EX, {EC: [claim(EelpAmount=750000, EelpCurrencyCode="IDR")]}, [RUN(EX, EC)],
   [item(EC, 1, EelpExpenseStatus="Draft"), note(EC, 1, "500000 IDR")])

# ---------------------------------------------------------------- duplicate references on own-item lists (no unique column there)
sc("LV-22", "Cancelled while the manager decision is outstanding: the escalation keeps the cancellation and applies no decision", LV,
   {LR: [leave()], LB: [balance()]}, [RUN(LV, LR), POLL(LP, LT)],
   [{"approvals": [MGR, DIR]}, item(LR, 1, EelpLeaveStatus="Cancelled", EelpFlowStage="Closed"), count(LT, {}, 0), item(LB, 1, EelpRemainingDays=14),
    note(LR, 1, "cancelled the request before the decision was applied")],
   approvals=[dict(silent(MGR), sideEffects=[{"set": [LR, 1, {"EelpLeaveStatus": "Cancelled"}]}]), ok(by=DIR)])
sc("LV-21", "Second leave request with an existing reference: Error before approval, no ledger entry", LV,
   {LR: [leave(EelpLeaveStatus="Approved", EelpFlowStage="Finalized", EelpDecisionBy=MGR), leave(ID=2, EelpDays=2)], LB: [balance()]}, [RUN(LV, LR, 2), POLL(LP, LT)],
   [item(LR, 2, EelpLeaveStatus="Error", EelpFlowStage="Finalized"), note(LR, 2, "already used by another item"), item(LR, 1, EelpLeaveStatus="Approved"),
    count(LT, {}, 0), item(LB, 1, EelpRemainingDays=14), {"approvals": []}, mails(ADMIN, "duplicate reference")])
sc("EX-14", "Second expense claim with an existing reference: Error before approval", EX,
   dict({EC: [claim(), claim(ID=2, EelpAmount=40)]}, **RECEIPT), [RUN(EX, EC, 2)],
   [item(EC, 2, EelpExpenseStatus="Error"), note(EC, 2, "already used by another item"), item(EC, 1, EelpExpenseStatus="Submitted"), {"approvals": []},
    mails(EMP, "duplicate reference")])
sc("OB-08", "Second new hire request with an existing reference: Error, no tasks", OF, {NH: [nh(), nh(ID=2)]}, [RUN(OF, NH, 2)],
   [item(NH, 2, EelpRequestStatus="Error"), note(NH, 2, "already used by another item"), count(OT, {}, 0), {"approvals": []}])

# ---------------------------------------------------------------- request action (requesters cannot edit their items)
RA = "request-action.json"
sc("RA-01", "Requester submits own draft; the approval flow then starts", RA, {LR: [leave(EelpLeaveStatus="Draft")], LB: [balance()]},
   [PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Submit"), RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved"), {"fired": [True, True]}], approvals=[ok()])
sc("RA-02", "Another user cannot submit the draft", RA, {LR: [leave(EelpLeaveStatus="Draft")]}, [PA(RA, OTHER, text="Leave Requests", text_1="1", text_2="Submit")],
   [{"response": {"status": "Denied"}}, item(LR, 1, EelpLeaveStatus="Draft")])
sc("RA-03", "Approved leave that has not started can be cancelled", RA, {LR: [leave(EelpLeaveStatus="Approved", EelpFlowStage="Finalized")]},
   [PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Cancel")], [{"response": {"status": "Completed"}}, item(LR, 1, EelpLeaveStatus="Cancelled")])
sc("RA-04", "Approved leave in the past cannot be cancelled", RA, {LR: [leave(EelpLeaveStatus="Approved", EelpLeaveStart="2030-01-06", EelpLeaveEnd="2030-01-08")]},
   [PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Cancel")], [{"response": {"status": "Denied"}}, item(LR, 1, EelpLeaveStatus="Approved")])
sc("RA-05", "An approved claim cannot be cancelled by the requester", RA, {EC: [claim(EelpExpenseStatus="Approved")]},
   [PA(RA, EMP, text="Expense Claims", text_1="1", text_2="Cancel")], [{"response": {"status": "Denied"}}, item(EC, 1, EelpExpenseStatus="Approved")])
sc("RA-06", "The registrant cancels an expected visit", RA, {VI: [visit(EelpVisitorStatus="Expected", Author=RECEP)]},
   [PA(RA, RECEP, text="Visitors", text_1="1", text_2="Cancel")], [{"response": {"status": "Completed"}}, item(VI, 1, EelpVisitorStatus="Cancelled")])
sc("RA-07", "A Submit action cannot skip the approval (Approved to Submitted is refused)", RA, {EC: [claim(EelpExpenseStatus="Rejected")]},
   [PA(RA, EMP, text="Expense Claims", text_1="1", text_2="Submit")], [{"response": {"status": "Denied"}}])
BAF = "leave-balance-access.json"
sc("BA-01", "A new balance row is readable by its employee only", BAF, {LB: [balance()]}, [POLL(BAF, LB)], [{"grant": [LB, "addroleassignment"], "min": 1}])
sc("MT-05", "Reminder after 3 days, sent once", MF, {Q: [dict(ID=1, Title="LV-T-001-MANAGER", EelpSourceModule="Leave", EelpRequestRef="LV-T-001", EelpSubmitterEmail=EMP,
   EelpApproverEmail=MGR, EelpApprovalStage="Manager", EelpQueueStatus="Submitted", EelpQueueSummary="Annual leave", EelpDueDate="2030-03-11", Created="2030-03-04T08:00:00Z", Modified="2030-03-04")]},
   [dict(run=MF, schedule=True), {"advance": 73}, dict(run=MF, schedule=True), {"advance": 1}, dict(run=MF, schedule=True)],
   [mails(MGR, "Reminder: decision outstanding", 1), count(Q, {"EelpQueueStatus": "Submitted"}, 1)])
sc("MT-06", "An approval set outside the approval process is flagged", MF, {LR: [leave(EelpLeaveStatus="Approved", EelpFlowStage="Not Started")]},
   [dict(run=MF, schedule=True)], [item(LR, 1, EelpLeaveStatus="Error"), note(LR, 1, "outside the approval process"), mails(ADMIN, "unverified approval")])

# ---------------------------------------------------------------- Power Apps flows: failure paths and boundaries (docs/app-flow-wiring.md)
PDF = {"name": "receipt.pdf", "contentBytes": "JVBERi0xLjQ="}
HRP = "hr.partner@example.com"
sc("UC-03", "Group lookup fails: status Error, no role granted, configuration still returned, administrators notified", CF, {}, [PA(CF, EMP)],
   [{"response": {"status": "Error", "ishr": "false", "isfinance": "false", "isadministrator": "false", "ismanager": "false", "hrmailbox": HR}},
    mails(ADMIN, "EELP flow failure"), {"runs": ["Failed"]}], failures={"Check_Is_HR": 1})
sc("UC-04", "Hiring manager in EELP Managers: Onboarding allowed, no operations group", CF, {}, [PA(CF, MGR)],
   [{"response": {"status": "Loaded", "ismanager": "true", "ishr": "false", "isadministrator": "false"}}], groups={"EELP Managers": [MGR]})
sc("RA-08", "The hiring manager cancels a submitted new hire request", RA, {NH: [nh()]},
   [PA(RA, MGR, text="New Hire Requests", text_1="1", text_2="Cancel")], [{"response": {"status": "Completed"}}, item(NH, 1, EelpRequestStatus="Cancelled")])
sc("RA-09", "A leave draft left by a failed submission is cancelled; no approval or reversal run starts", RA, {LR: [leave(EelpLeaveStatus="Draft")], LB: [balance()]},
   [PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Cancel"), RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Cancelled", EelpFlowStage="Not Started"), {"fired": [True, False]}, count(LT, {}, 0), item(LB, 1, EelpRemainingDays=14)])
sc("RA-10", "SharePoint unavailable during Request Action: status Error to the app, request unchanged, administrators notified", RA, {LR: [leave(EelpLeaveStatus="Draft")]},
   [PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Submit")],
   [{"response": {"status": "Error"}}, item(LR, 1, EelpLeaveStatus="Draft"), mails(ADMIN, "EELP flow failure"), {"runs": ["Failed"]}], failures={"Get_LeaveRequests_Request": 1})
sc("RA-11", "Only the registrant can cancel a visit (the host did not register it)", RA, {VI: [visit(EelpVisitorStatus="Expected", Author=RECEP)]},
   [PA(RA, EMP, text="Visitors", text_1="1", text_2="Cancel")], [{"response": {"status": "Denied"}}, item(VI, 1, EelpVisitorStatus="Expected")])
sc("AT-06", "Storing the file fails: status Error to the app, no attachment, the draft stays Draft", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file=PDF)],
   [{"response": {"status": "Error", "filename": ""}}, {"attachments": [EC, 1], "equals": 0}, item(EC, 1, EelpExpenseStatus="Draft"), {"runs": ["Failed"]}],
   failures={"Store_ExpenseClaims_File": 1})
sc("AT-07", "New Hire Requests is not an attachment target: denied (onboarding files go through Submit Document)", ATF, {NH: [nh(EelpRequestStatus="Draft")]},
   [PA(ATF, MGR, text="New Hire Requests", text_1="1", file=PDF)], [{"response": {"status": "Denied", "filename": ""}}, {"attachments": [NH, 1], "equals": 0}])
sc("AT-08", "Refused receipt: the app cancels the new draft through Request Action, so no unsent draft is left", ATF, {EC: [claim(EelpExpenseStatus="Draft")]},
   [PA(ATF, EMP, text="Expense Claims", text_1="1", file={"name": "setup.exe", "contentBytes": "TVqQAAMAAAAEAAAA"}),
    {"assert": [{"response": {"status": "Rejected", "filename": ""}}, {"attachments": [EC, 1], "equals": 0}], "label": "Attach File refuses the file"},
    PA(RA, EMP, text="Expense Claims", text_1="1", text_2="Cancel")],
   [{"response": {"status": "Completed"}}, item(EC, 1, EelpExpenseStatus="Cancelled"), {"runs": ["Succeeded", "Succeeded"]}])
sc("SD-04", "Executable document: rejected, the request stays Draft and no file is stored", SDF, {DA: [doc(EelpApprovalStatus="Draft")]},
   [PA(SDF, SUB, text="1", file={"name": "setup.exe", "contentBytes": "TVqQAAMAAAAEAAAA"})],
   [{"response": {"status": "Rejected", "filename": ""}}, item(DA, 1, EelpApprovalStatus="Draft"), count(OD, {}, 0)])
sc("SD-05", "Storing the document fails: status Error to the app, the request stays Draft, administrators notified", SDF, {DA: [doc(EelpApprovalStatus="Draft")]},
   [PA(SDF, SUB, text="1", file={"name": "remote-work-policy.pdf", "contentBytes": "JVBERi0xLjQ="})],
   [{"response": {"status": "Error", "filename": ""}}, item(DA, 1, EelpApprovalStatus="Draft", EelpFlowStage="Not Started"), mails(ADMIN, "EELP flow failure"), {"runs": ["Failed"]}],
   failures={"Create_Department_File": 1})

sc("OB-09", "Hiring manager cancels while the approval is open: decision not applied, no tasks", OF, {NH: [nh()]}, [RUN(OF, NH)],
   [item(NH, 1, EelpRequestStatus="Cancelled", EelpFlowStage="Closed"), count(OT, {}, 0), note(NH, 1, "cancelled the request before the decision was applied"),
    mails(MGR, "Onboarding approved", 0)],
   approvals=[dict(ok(by=DIR), sideEffects=[{"set": [NH, 1, {"EelpRequestStatus": "Cancelled"}]}])])
sc("VS-06", "Registrant cancels while the host confirmation is open: the visit stays Cancelled", VF, {VI: [visit(Author=RECEP)]}, [RUN(VF, VI)],
   [item(VI, 1, EelpVisitorStatus="Cancelled", EelpFlowStage="Closed"), note(VI, 1, "cancelled the visit before the host decision"), mails(RECEP, "Visitor registration", 0)],
   approvals=[dict(ok(by=EMP), sideEffects=[{"set": [VI, 1, {"EelpVisitorStatus": "Cancelled"}]}])])

# ---------------------------------------------------------------- end-to-end scenarios: the app's call sequence, state asserted after every step
CREATE = lambda lst, **v: dict(create=[lst, v])
CHECK = lambda label, *ex: {"assert": list(ex), "label": label}
RESP = lambda **v: {"response": v}

# Onboarding full approval. The hiring manager opens EELP (Get User Context), saves the new hire request as a draft and
# submits it (Request Action, as btnNewHireSubmit_Ob does); the directory manager approves. EELP Attach File refuses New Hire
# Requests, so the required onboarding file, the employment contract, is stored and submitted with Submit Document (Documents
# screen) and approved by the Approval Matrix approver. When every onboarding task is closed, Operations Maintenance completes the request.
CONTRACT_RULE = dict(RULE, Title="Contract Finance", EelpDocumentType="Contract", EelpDepartment="Finance")
CONTRACT = doc(Title="Employment contract Test Employee One", EelpDocumentType="Contract", EelpDepartment="Finance", EelpDocumentVersion="1.0",
               EelpExpiryDate="2031-05-06", EelpSubmitterEmail=MGR, EelpApprovalStatus="Draft", EelpRequestRef="DA-E2E-001", Author=MGR)
sc("E2E-OB-01", "Onboarding full approval: Get User Context, Request Action submit, Attach File boundary, Submit Document, approvals, completion", OF,
   {NH: [], OT: [], DA: [], AM: [CONTRACT_RULE], OD: []},
   [PA(CF, MGR),
    CHECK("Get User Context", RESP(status="Loaded", ismanager="true", ishr="false")),
    CREATE(NH, **nh(Title="NH-E2E-001", EelpRequestStatus="Draft")),
    RUN(OF, NH),
    CHECK("draft saved, approval not started", item(NH, 1, EelpRequestStatus="Draft", EelpFlowStage="Not Started"), {"fired": [True, False]}),
    PA(RA, MGR, text="New Hire Requests", text_1="1", text_2="Submit"),
    CHECK("Request Action submit", RESP(status="Completed"), item(NH, 1, EelpRequestStatus="Submitted", EelpFlowStage="Not Started")),
    PA(ATF, MGR, text="New Hire Requests", text_1="1", file={"name": "offer-letter.pdf", "contentBytes": "JVBERi0xLjQ="}),
    CHECK("Attach File refuses New Hire Requests", RESP(status="Denied", filename=""), {"attachments": [NH, 1], "equals": 0}, item(NH, 1, EelpRequestStatus="Submitted")),
    RUN(OF, NH),
    CHECK("onboarding approved", item(NH, 1, EelpRequestStatus="Approved", EelpDecisionBy=DIR), count(OT, {}, 5), {"approvals": [DIR]}),
    CREATE(DA, **CONTRACT),
    PA(SDF, MGR, text="1", file={"name": "employment-contract.pdf", "contentBytes": "JVBERi0xLjQ="}),
    CHECK("Submit Document", RESP(status="Submitted", filename="DA-E2E-001-employment-contract.pdf"), item(DA, 1, EelpApprovalStatus="Submitted", EelpFlowStage="Not Started"),
          {"file": "/OnboardingDocuments/Finance"}, {"grant": [OD, "breakroleinheritance"], "min": 1}, item(OD, 1, EelpRequestRef="DA-E2E-001", EelpApprovalStatus="Submitted")),
    RUN(DF, DA),
    CHECK("contract approved", item(DA, 1, EelpApprovalStatus="Approved", EelpDecisionBy=APR), item(OD, 1, EelpApprovalStatus="Approved"), {"approvals": [DIR, APR]}),
    SET(OT, 1, EelpTaskState="Completed"), SET(OT, 2, EelpTaskState="Completed"), SET(OT, 3, EelpTaskState="Completed"), SET(OT, 4, EelpTaskState="Completed"),
    dict(run=MF, schedule=True),
    CHECK("one task still open: not completed", item(NH, 1, EelpRequestStatus="Approved")),
    SET(OT, 5, EelpTaskState="Cancelled"),
    dict(run=MF, schedule=True)],
   [item(NH, 1, EelpRequestStatus="Completed"), item(DA, 1, EelpApprovalStatus="Approved"), count(NH, {"EelpRequestStatus": "Error"}, 0),
    {"runs": ["Succeeded"] * 8}],
   approvals=[ok(by=DIR), ok(by=APR)], groups={"EELP Managers": [MGR]})

# Operations maintenance success. An employee opens EELP, saves an expense claim, attaches the receipt as evidence (Attach File),
# submits it (Request Action); a submitter sends a policy for approval (Submit Document). Operations Maintenance counts the open
# work, completes an onboarding request whose tasks are closed, and after the approvals counts the result without flagging
# any approved item (each carries its recorded decision). An HR member opens EELP and may view the counters.
OPS_NH = nh(Title="NH-OPS-001", EelpRequestStatus="Approved", EelpDecisionBy=DIR, EelpFlowStage="Finalized")
OPS_TASKS = [dict(ID=1, Title="Role orientation plan", EelpRequestRef="NH-OPS-001", EelpTaskCategory="Manager", EelpAssignedToEmail=MGR, EelpTaskState="Completed"),
             dict(ID=2, Title="Laptop and accounts", EelpRequestRef="NH-OPS-001", EelpTaskCategory="IT", EelpAssignedToEmail="it-service@example.com", EelpTaskState="Completed")]
OC = "Operations Counters"
counter = lambda name, n: count(OC, {"Title": name, "EelpCounterValue": n}, 1)
sc("E2E-OPS-01", "Operations maintenance success: requests from Request Action, Attach File and Submit Document counted, verified and completed", MF,
   {EC: [], DA: [], AM: [RULE], NH: [OPS_NH], OT: OPS_TASKS, OC: []},
   [PA(CF, EMP),
    CHECK("Get User Context (employee)", RESP(status="Loaded", ishr="false", isfinance="false", isadministrator="false")),
    CREATE(EC, **claim(EelpExpenseStatus="Draft")),
    PA(ATF, EMP, text="Expense Claims", text_1="1", file=PDF),
    CHECK("Attach File stores the evidence", RESP(status="Stored", filename="receipt.pdf"), {"attachments": [EC, 1], "equals": 1}, item(EC, 1, EelpExpenseStatus="Draft")),
    PA(RA, EMP, text="Expense Claims", text_1="1", text_2="Submit"),
    CHECK("Request Action submit", RESP(status="Completed"), item(EC, 1, EelpExpenseStatus="Submitted", EelpFlowStage="Not Started")),
    CREATE(DA, **doc(EelpApprovalStatus="Draft")),
    PA(SDF, SUB, text="1", file={"name": "remote-work-policy.pdf", "contentBytes": "JVBERi0xLjQ="}),
    CHECK("Submit Document", RESP(status="Submitted"), item(DA, 1, EelpApprovalStatus="Submitted"), {"file": "/OnboardingDocuments/HR"}),
    dict(run=MF, schedule=True),
    CHECK("maintenance counts the open work and completes onboarding", counter("Expense claims awaiting decision", 1), counter("Documents awaiting decision", 1),
          counter("Expense claims awaiting payment", 0), item(NH, 1, EelpRequestStatus="Completed"), item(EC, 1, EelpExpenseStatus="Submitted"), count(OC, {}, 12)),
    PA(CF, HRP),
    CHECK("Get User Context (HR): Operations overview allowed", RESP(status="Loaded", ishr="true")),
    RUN(EX, EC), RUN(DF, DA),
    CHECK("approvals applied", item(EC, 1, EelpExpenseStatus="Approved", EelpDecisionBy=MGR), item(DA, 1, EelpApprovalStatus="Approved", EelpDecisionBy=APR)),
    dict(run=MF, schedule=True)],
   [counter("Expense claims awaiting decision", 0), counter("Documents awaiting decision", 0), counter("Expense claims awaiting payment", 1), count(OC, {}, 12),
    item(EC, 1, EelpExpenseStatus="Approved"), item(DA, 1, EelpApprovalStatus="Approved"), item(NH, 1, EelpRequestStatus="Completed"),
    mails(ADMIN, "unverified approval", 0), mails(ADMIN, "EELP flow failure", 0), mails(FINBOX, "Approved expense claim for payment"),
    {"runs": ["Succeeded"] * 9}],
   approvals=[ok(), ok(by=APR)], groups={"EELP HR": [HRP]})

# Leave submitted with a supporting document, approved, then cancelled through Request Action: the balance is restored once.
sc("E2E-LV-01", "Leave submitted, approved and cancelled through Request Action: deduction and one reversal", LV,
   {LR: [], LB: [balance()]},
   [PA(CF, EMP),
    CHECK("Get User Context", RESP(status="Loaded")),
    CREATE(LR, **leave(EelpLeaveStatus="Draft")),
    PA(ATF, EMP, text="Leave Requests", text_1="1", file={"name": "medical-note.pdf", "contentBytes": "JVBERi0xLjQ="}),
    CHECK("Attach File", RESP(status="Stored", filename="medical-note.pdf"), {"attachments": [LR, 1], "equals": 1}, item(LR, 1, EelpLeaveStatus="Draft")),
    PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Submit"),
    CHECK("Request Action submit", RESP(status="Completed"), item(LR, 1, EelpLeaveStatus="Submitted")),
    RUN(LV, LR), POLL(LP, LT),
    CHECK("approved and deducted", item(LR, 1, EelpLeaveStatus="Approved"), item(LB, 1, EelpRemainingDays=11)),
    PA(RA, EMP, text="Leave Requests", text_1="1", text_2="Cancel"),
    CHECK("Request Action cancel", RESP(status="Completed"), item(LR, 1, EelpLeaveStatus="Cancelled")),
    RUN(LV, LR), POLL(LP, LT)],
   [item(LB, 1, EelpRemainingDays=14, EelpUsedDays=4), count(LT, {"EelpTransactionType": "Reversal"}, 1), count(LT, {"EelpTransactionType": "Deduction"}, 1),
    item(LR, 1, EelpFlowStage="Closed"), mails(EMP, "Leave cancelled")],
   approvals=[ok()])


# ---------------------------------------------------------------- in-app decisions on the Approval Queue (release 1.3)
# The app writes Requested Decision (Approve, Reject, Delegate), Decision Comment and Delegate Email on the queue item;
# the approval flow reads the item every 15 minutes, checks who changed it (Editor) and applies or refuses the request.
DEL, INTRUDER, HRP2 = "delegate.one@example.com", "intruder@example.com", "hr.partner@example.com"


def decide(*ds, expect=MGR, **kw):
    """One decision request with the app writes that follow it: each (outcome, by, hours[, comments][, to][, editor])."""
    out = []
    for d in ds:
        out.append(dict(outcome=d[0], by=d[1], hours=d[2], comments=d[3] if len(d) > 3 else "", to=d[4] if len(d) > 4 else None, editor=d[5] if len(d) > 5 else None))
    return dict(decisions=out, expectAssignedTo=expect, **kw)


sc("QD-01", "Approve in the app: the approver's queue write is applied at the next poll and the leave is approved", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=MGR), item(Q, 1, EelpQueueStatus="Approved", EelpRequestedDecision="Processed", EelpDecisionBy=MGR),
    note(Q, 1, "Approve by manager.one@example.com"), mails(MGR, "EELP decision requested"), mails(EMP, "approved"), count(LT, {"EelpTransactionType": "Deduction"}, 1),
    {"runEndsBefore": 2}],
   approvals=[decide(("Approve", MGR, 1, "Agreed."))])
sc("QD-02", "Reject in the app without a reason is refused; the rejection with a reason is applied and reaches the employee", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Rejected", EelpManagerComment="The team is at capacity in that week."), item(Q, 1, EelpQueueStatus="Rejected", EelpRequestedDecision="Processed"),
    note(Q, 1, "A rejection needs a reason"), mails(MGR, "decision request refused"), count(LT, {}, 0)],
   approvals=[decide(("Reject", MGR, 1, "  "), ("Reject", MGR, 2, "The team is at capacity in that week."))])
sc("QD-03", "Delegate in the app: the queue item moves to the delegate, who is granted access, notified and approves", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=DEL), item(Q, 1, EelpApproverEmail=DEL, EelpQueueStatus="Approved", EelpDecisionBy=DEL),
    note(Q, 1, "Delegated by manager.one@example.com to delegate.one@example.com"), mails(DEL, "EELP decision delegated to you"), note(LR, 1, "delegated by"),
    {"grants": ["Approval Queue", 1, 2]}],
   approvals=[decide(("Delegate", MGR, 1, "", DEL), ("Approve", DEL, 3, "Covered by the team."))])
sc("QD-04", "Bulk approve: two queue items approved in the same minute; each request is decided once and posted once", LV,
   {LR: [leave(), leave(ID=2, Title="LV-T-002", EelpLeaveStart="2030-05-06", EelpLeaveEnd="2030-05-07", EelpDays=2)], LB: [balance()]},
   [RUN(LV, LR, 1), RUN(LV, LR, 2), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved"), item(LR, 2, EelpLeaveStatus="Approved"), count(Q, {"EelpQueueStatus": "Approved"}, 2),
    count(LT, {"EelpTransactionType": "Deduction"}, 2), item(LB, 1, EelpRemainingDays=9)],
   approvals=[decide(("Approve", MGR, 1, "Bulk approval.")), decide(("Approve", MGR, 1, "Bulk approval."))])
sc("QD-05", "Unauthorized decision: a write by someone who is not the approver, the delegate, EELP HR or EELP Administrators is refused", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=MGR), note(Q, 1, "Refused"), note(Q, 1, "Only the assigned approver"),
    mails(ADMIN, "decision request refused"), note(LR, 1, "refused")],
   approvals=[decide(("Approve", INTRUDER, 1, "Approved."), ("Approve", MGR, 2, "Approved."))])
sc("QD-06", "Double decision: a second request after the decision is ignored; the request is decided and posted once", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=MGR), item(Q, 1, EelpQueueStatus="Approved", EelpDecisionBy=MGR, EelpRequestedDecision="Reject"),
    count(LT, {"EelpTransactionType": "Deduction"}, 1), mails(EMP, "not approved", 0)],
   approvals=[decide(("Approve", MGR, 1, "Approved."), ("Reject", MGR, 5, "Changed my mind."))])
sc("QD-07", "EELP HR decides on behalf of an absent approver: the decision is applied and recorded with the HR decider", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=HRP2), item(Q, 1, EelpQueueStatus="Approved", EelpDecisionBy=HRP2)],
   approvals=[decide(("Approve", HRP2, 2, "Approved on behalf of the manager, who is on leave."))], groups={"EELP HR": [HRP2]})
sc("QD-08", "Delegation to the submitter is refused, so nobody approves their own request", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=MGR), item(Q, 1, EelpApproverEmail=MGR), note(Q, 1, "neither the submitter")],
   approvals=[decide(("Delegate", MGR, 1, "", EMP), ("Approve", MGR, 2, "Approved."))])
sc("QD-09", "Forged decider: a queue write whose editor is the flow account (not a person) is refused", LV, {LR: [leave()], LB: [balance()]},
   [RUN(LV, LR)],
   [item(LR, 1, EelpLeaveStatus="Rejected", EelpDecisionBy=MGR), note(Q, 1, "Refused")],
   approvals=[decide(("Approve", MGR, 1, "Approved.", None, "service.account@example.com"), ("Reject", MGR, 2, "Dates conflict with the audit."))])
sc("QD-10", "Expense in the app: manager approves, Finance rejects with a reason; both decisions are queue writes", EX, {"Expense Claims": [claim(EelpAmount=1500)],
   "attachments": [["Expense Claims", 1, "receipt.pdf"]]},
   [RUN(EX, "Expense Claims")],
   [item("Expense Claims", 1, EelpExpenseStatus="Rejected", EelpDecisionBy=FIN, EelpManagerComment="Exceeds the travel policy rate."), {"approvals": [MGR, FIN]},
    count(Q, {"EelpQueueStatus": "Approved"}, 1), count(Q, {"EelpQueueStatus": "Rejected"}, 1)],
   approvals=[decide(("Approve", MGR, 1, "Fine.")), decide(("Reject", FIN, 2, "Exceeds the travel policy rate."), expect=FIN)])

sc("QD-11", "Bulk delegate: two tasks delegated to one colleague in the same minute; the delegate approves both", LV,
   {LR: [leave(), leave(ID=2, Title="LV-T-002", EelpLeaveStart="2030-05-06", EelpLeaveEnd="2030-05-07", EelpDays=2)], LB: [balance()]},
   [RUN(LV, LR, 1), RUN(LV, LR, 2), POLL(LP, LT)],
   [item(LR, 1, EelpLeaveStatus="Approved", EelpDecisionBy=DEL), item(LR, 2, EelpLeaveStatus="Approved", EelpDecisionBy=DEL), count(Q, {"EelpApproverEmail": DEL}, 2),
    mails(DEL, "EELP decision delegated to you", 2), item(LB, 1, EelpRemainingDays=9)],
   approvals=[decide(("Delegate", MGR, 1, "Covering while I am away.", DEL), ("Approve", DEL, 3, "Approved.")),
              decide(("Delegate", MGR, 1, "Covering while I am away.", DEL), ("Approve", DEL, 3, "Approved."))])


def scenarios():
    return copy.deepcopy(S)
