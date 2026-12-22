"""Leave flows: EELP Leave Approval, EELP Leave Balance Posting (single writer of Leave Balances) and
EELP Leave Balance Access."""
from flow_blocks import *


def build_leave(A):
    T = "Leave Requests"
    ID, REF, EMP = A.tid(T), A.t("Title"), A.t("EelpEmployeeEmail")
    cancelled = lambda s, g: "and(%s, %s)" % (A.is_(s, "EelpLeaveStatus", "Cancelled"), A.is_(g, "EelpFlowStage", "Finalized"))
    trig = A.trigger_changed(T, stage_guard(A, "EelpLeaveStatus", "Submitted", extra=cancelled), runs=APPROVAL_RUNS)
    days, year = "float(%s)" % A.t("EelpDays"), "int(formatDateTime(%s, 'yyyy'))" % A.t("EelpLeaveStart")
    unpaid = A.is_(A.tc("EelpLeaveType"), "EelpLeaveType", "Unpaid")
    summary = "%s leave, %s to %s, %s working days" % (i(A.tc("EelpLeaveType") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_leavetype@OData.Community.Display.V1.FormattedValue']"),
                                                      i(A.t("EelpLeaveStart")), i(A.t("EelpLeaveEnd")), i(A.t("EelpDays")))
    details = ("Leave request %s from %s" % (i(REF), i(EMP)),
               "**Request:** %s  \n**Employee:** %s  \n**Period:** %s  \n**Reason:** %s  \n**Remaining balance before this request:** %s working days"
               % (i(REF), i(EMP), summary, i("coalesce(%s, 'Not stated')" % A.t("EelpReason")),
                  i("if(%s, 'not applicable', string(%s))" % (unpaid, A.o("Get_Balance_Precheck", "EelpRemainingDays", True)))))
    mc_first, no_mgr, mc_cond = manager_check(A, T, EMP, A.t("EelpManagerEmail"), "EelpLeaveStatus", "EelpFlowStage")
    key = "concat(%s, '|Deduction')" % REF
    rkey = "concat(%s, '|Reversal')" % REF
    deduct = chain([
        ("Get_Existing_Deduction", A.get_items("Leave Balance Transactions", [("EelpIdempotencyKey", "s", key)])),
        ("Condition_Deduction_Missing", cond({"equals": ["@length(%s)" % A.items("Get_Existing_Deduction"), 0]}, {
            "Create_Deduction_Entry": A.create("Leave Balance Transactions", [
                ("Title", "v", i(key)), ("EelpIdempotencyKey", "v", i(key)), ("EelpRequestRef", "v", i(REF)), ("EelpEmployeeEmail", "v", i("toLower(%s)" % EMP)),
                ("EelpLeaveType", "cx" if A.kind == "sharepoint" else "v", A.tc("EelpLeaveType") if A.kind == "sharepoint" else at(A.tc("EelpLeaveType"))),
                ("EelpBalanceYear", "v", at(year)), ("EelpTransactionType", "c", "Deduction"), ("EelpDaysDelta", "v", at("mul(-1, %s)" % days)),
                ("EelpTransactionStatus", "c", "Submitted"), ("EelpCorrelationId", "v", i(RUN))])})),
    ])
    decided = lambda status, extra=(): [(  "EelpLeaveStatus", "c", status), ("EelpFlowStage", "c", "Finalized"), ("EelpDecisionBy", "v", i("variables('varDecisionBy')")),
                                        ("EelpDecisionOn", "v", i("variables('varDecisionOn')")), ("EelpManagerComment", "v", i("variables('varDecisionComment')")),
                                        ("EelpAuditNote", "v", i("variables('varAuditNote')"))] + list(extra)
    still = A.is_(A.oc("Get_Current_Request", "EelpLeaveStatus"), "EelpLeaveStatus", "Submitted")
    approved = chain([
        ("Condition_Deduction_Required", cond("@not(%s)" % unpaid, deduct)),
        ("Update_Request_Approved", A.update(T, ID, decided("Approved"), src_action("Get_Current_Request"))),
        ("Send_Approved_Email", mail(i(EMP), "Leave request approved: %s" % i(REF),
            "<p>Your request %s (%s) has been approved by %s.</p><p>Decision comment: %s</p><p>Your leave balance is updated automatically; the new balance appears in EELP within a few minutes.</p>"
            % (i(REF), summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')")))),
    ])
    rejected = chain([
        ("Update_Request_Rejected", A.update(T, ID, decided("Rejected"), src_action("Get_Current_Request"))),
        ("Send_Rejected_Email", mail(i(EMP), "Leave request not approved: %s" % i(REF),
            "<p>Your request %s (%s) was not approved by %s.</p><p>Decision comment: %s</p>" % (i(REF), summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')")))),
    ])
    expired = chain([
        ("Update_Request_Expired", A.update(T, ID, [("EelpLeaveStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                     ("EelpAuditNote", "v", "%sNo decision was recorded within 14 days. Human Resources will contact the employee." % i("variables('varAuditNote')"))],
                                            src_action("Get_Current_Request"))),
        ("Notify_HR_Expired", mail(at(P("eelp_HumanResourcesMailbox")), "EELP: leave request %s has no decision" % i(REF),
            "<p>Neither the manager nor the escalation manager decided on %s within 14 days. The request has status Error.</p>" % i(REF))),
    ])
    withdrawn = chain([
        ("Close_Withdrawn_Request", A.update(T, ID, [("EelpFlowStage", "c", "Closed"),
                                                      ("EelpAuditNote", "v", "%sThe employee cancelled the request before the decision was applied; the decision was not applied." % i("variables('varAuditNote')"))],
                                            src_action("Get_Current_Request"))),
    ])
    outcome = chain([
        ("Get_Current_Request", A.get_item(T, ID)),
        ("Condition_Still_Submitted", cond("@" + still, {
            "Condition_Outcome_Approved": cond({"equals": ["@variables('varOutcome')", "Approve"]}, approved, {
                "Condition_Outcome_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]}, rejected, expired)})}, withdrawn)),
    ])
    submission = chain([
        ("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN))])),
    ] + duplicate_reference_check(A, T, REF, EMP, "EelpLeaveStatus", "EelpFlowStage", ID) + mc_first)
    submission["Handle_No_Manager"] = after(no_mgr, {"Get_Directory_Manager": ["Failed"]})
    submission["Condition_Manager_Matches"] = after(mc_cond, {"Get_Directory_Manager": ["Succeeded"]})
    submission["Get_Balance_Precheck"] = after(A.get_items("Leave Balances", [("EelpEmployeeEmail", "s", "toLower(%s)" % EMP),
                                                                               ("EelpLeaveType", "s", A.tc("EelpLeaveType")),
                                                                               ("EelpBalanceYear", "n", year)]), {"Condition_Manager_Matches": ["Succeeded"]})
    if A.kind == "dataverse":
        submission["Get_Balance_Precheck"] = after(A.op("ListRecords", entityName=A.eset("Leave Balances"), **{
            "$filter": "eelp_employeeemail eq '%s' and eelp_leavetype eq %s and eelp_balanceyear eq %s" % (i("toLower(%s)" % EMP), i(A.tc("EelpLeaveType")), i(year)), "$top": 1}),
            {"Condition_Manager_Matches": ["Succeeded"]})
    # WDL evaluates every argument of or(); coalesce keeps the expression valid when no balance row exists
    sufficient = "@or(%s, and(greater(length(%s), 0), greaterOrEquals(float(coalesce(%s, 0)), %s)))" % (unpaid, A.items("Get_Balance_Precheck"), A.o("Get_Balance_Precheck", "EelpRemainingDays", True), days)
    submission["Condition_Balance_Sufficient"] = after(cond(sufficient, {}, chain([
        ("Reject_Insufficient_Balance", A.update(T, ID, [("EelpLeaveStatus", "c", "Rejected"), ("EelpFlowStage", "c", "Finalized"),
                                                          ("EelpAuditNote", "v", "Rejected automatically: %s working days requested, %s available. Correlation ID %s." % (i(A.t("EelpDays")), i("coalesce(%s, 0)" % A.o("Get_Balance_Precheck", "EelpRemainingDays", True)), i(RUN)))])),
        ("Send_Insufficient_Email", mail(i(EMP), "Leave request not submitted: %s" % i(REF),
            "<p>Request %s asks for %s working days, but your available balance is %s working days. Adjust the dates or contact Human Resources.</p>" % (i(REF), i(A.t("EelpDays")), i("coalesce(%s, 0)" % A.o("Get_Balance_Precheck", "EelpRemainingDays", True))))),
        ("Stop_Insufficient_Balance", terminate("Succeeded")),
    ])), {"Get_Balance_Precheck": ["Succeeded"]})
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Leave", "Manager", details[0], details[1], REF, EMP, summary, app_link(REF)), {"Condition_Balance_Sufficient": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Leave", T, details, REF, EMP, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    submission["Apply_Outcome"] = after(scope(outcome), {"Condition_Escalate": ["Succeeded"]})
    reversal = chain([
        ("Get_Posted_Deduction", A.get_items("Leave Balance Transactions", [("EelpIdempotencyKey", "s", key)])),
        ("Get_Existing_Reversal", A.get_items("Leave Balance Transactions", [("EelpIdempotencyKey", "s", rkey)])),
        ("Condition_Reversal_Required", cond("@and(greater(length(%s), 0), equals(length(%s), 0), not(%s))" % (
            A.items("Get_Posted_Deduction"), A.items("Get_Existing_Reversal"),
            A.is_(A.oc("Get_Posted_Deduction", "EelpTransactionStatus", True), "EelpTransactionStatus", "Rejected")), chain([
            ("Create_Reversal_Entry", A.create("Leave Balance Transactions", [
                ("Title", "v", i(rkey)), ("EelpIdempotencyKey", "v", i(rkey)), ("EelpRequestRef", "v", i(REF)), ("EelpEmployeeEmail", "v", i("toLower(%s)" % EMP)),
                ("EelpLeaveType", "cx" if A.kind == "sharepoint" else "v", A.tc("EelpLeaveType") if A.kind == "sharepoint" else at(A.tc("EelpLeaveType"))),
                ("EelpBalanceYear", "v", at(year)), ("EelpTransactionType", "c", "Reversal"),
                ("EelpDaysDelta", "v", at("mul(-1, float(%s))" % A.o("Get_Posted_Deduction", "EelpDaysDelta", True))),
                ("EelpTransactionStatus", "c", "Submitted"), ("EelpCorrelationId", "v", i(RUN))])),
            ("Send_Cancellation_Email", mail(i(EMP), "Leave cancelled: %s" % i(REF),
                "<p>Your approved request %s has been cancelled. %s working days will be returned to your balance within a few minutes.</p>" % (i(REF), i("mul(-1, float(%s))" % A.o("Get_Posted_Deduction", "EelpDaysDelta", True))))),
        ]))),
        ("Mark_Closed", A.update(T, ID, [("EelpFlowStage", "c", "Closed"),
                                          ("EelpAuditNote", "v", "Cancelled after approval on %s. Balance reversal checked under key %s." % (i("utcNow()"), i(rkey)))])),
    ])
    main = {"Condition_Is_Submission": cond("@" + A.is_(A.tc("EelpLeaveStatus"), "EelpLeaveStatus", "Submitted"), submission, reversal)}
    main["Condition_Is_Submission"]["runAfter"] = {}
    return wrap(A, "EELP Leave Approval", "Routes a submitted leave request to the directory manager through Approvals (7 day timeout, 3 day reminder, escalation), "
                "writes the balance deduction to the ledger once, and writes a reversal when approved leave is cancelled.", trig, main,
                catch_scope(A, T, "EelpLeaveStatus", "Error", ID))


def build_posting(A):
    T, B = "Leave Balance Transactions", "Leave Balances"
    trig = A.trigger_changed(T, "@" + A.is_(A.tc("EelpTransactionStatus"), "EelpTransactionStatus", "Submitted"), created_only=True)
    ID = A.tid(T)
    E = "Get_Entry"
    key, ttype = A.o(E, "EelpIdempotencyKey"), A.oc(E, "EelpTransactionType")
    delta = "float(%s)" % A.o(E, "EelpDaysDelta")
    rem, used, ent = ("float(%s)" % A.o("Get_Balance", f, True) for f in ("EelpRemainingDays", "EelpUsedDays", "EelpEntitledDays"))
    applied = "coalesce(%s, '')" % A.o("Get_Balance", "EelpAppliedKeys", True)
    token = "concat('|', %s, '|')" % key
    is_adj = A.is_(ttype, "EelpTransactionType", "Adjustment")
    # every negative change is checked first (Condition_Sufficient); max(0, ...) is a last-line floor, never a silent correction
    new_rem = "max(0, add(%s, %s))" % (rem, delta)
    new_used = "if(%s, %s, max(0, sub(%s, %s)))" % (is_adj, used, used, delta)
    new_ent = "if(%s, add(%s, %s), %s)" % (is_adj, ent, delta, ent)
    insufficient = chain([
        ("Reject_Entry_Insufficient", A.update(T, ID, [("EelpTransactionStatus", "c", "Rejected"),
                                                        ("EelpAuditNote", "v", "Insufficient balance at posting: %s working days remaining, %s requested. No change was made." % (i(rem), i("mul(-1, %s)" % delta)))],
                                                src_action(E))),
        ("Get_Request_For_Entry", A.get_items("Leave Requests", [("Title", "s", A.o(E, "EelpRequestRef"))])),
        ("Condition_Request_Found", cond({"greater": ["@length(%s)" % A.items("Get_Request_For_Entry"), 0]}, {
            "Flag_Request_Insufficient": A.update("Leave Requests", A.oid("Get_Request_For_Entry", "Leave Requests", True), [
                ("EelpLeaveStatus", "c", "Error"), ("EelpAuditNote", "v", "Approved, but the balance was insufficient when the deduction was posted. Human Resources must review the request.")],
                src_action("Get_Request_For_Entry", True))})),
        ("Notify_HR_Insufficient", mail(at(P("eelp_HumanResourcesMailbox")), "EELP: insufficient balance for %s" % i(A.o(E, "EelpRequestRef")),
            "<p>The approved request %s needs %s working days, but only %s remain. The ledger entry was rejected and the balance is unchanged.</p>" % (i(A.o(E, "EelpRequestRef")), i("mul(-1, %s)" % delta), i(rem)))),
    ])
    post = chain([
        ("Update_Balance", A.update(B, A.oid("Get_Balance", B, True), [
            ("EelpRemainingDays", "v", at(new_rem)), ("EelpUsedDays", "v", at(new_used)), ("EelpEntitledDays", "v", at(new_ent)),
            ("EelpAppliedKeys", "v", at("concat(%s, %s)" % (applied, token)))], src_action("Get_Balance", True))),
        ("Mark_Entry_Posted", A.update(T, ID, [("EelpTransactionStatus", "c", "Posted"), ("EelpRemainingAfter", "v", at(new_rem)),
                                                ("EelpAuditNote", "v", "Posted on %s by run %s." % (i("utcNow()"), i(RUN)))], src_action(E))),
    ])
    apply_ = cond("@contains(%s, %s)" % (applied, token), {
        "Mark_Entry_Posted_Recovered": A.update(T, ID, [("EelpTransactionStatus", "c", "Posted"), ("EelpRemainingAfter", "v", at(rem)),
                                                         ("EelpAuditNote", "v", "The balance already contained this transaction; status completed after a retry on %s." % i("utcNow()"))],
                                                 src_action(E))},
        {"Condition_Sufficient": cond("@greaterOrEquals(add(%s, %s), 0)" % (rem, delta), post, insufficient)})
    missing = chain([
        ("Mark_Entry_No_Balance", A.update(T, ID, [("EelpTransactionStatus", "c", "Error"),
                                                    ("EelpAuditNote", "v", "No Leave Balances record exists for this employee, leave type and year.")], src_action(E))),
        ("Notify_HR_Missing_Balance", mail(at(P("eelp_HumanResourcesMailbox")), "EELP: leave balance record missing for %s" % i(A.o(E, "EelpEmployeeEmail")),
            "<p>Ledger entry %s could not be posted because no balance record exists. Create the balance record, then set the entry status back to Submitted and resubmit the run.</p>" % i(key))),
    ])
    bal = A.get_items(B, [("EelpEmployeeEmail", "s", A.o(E, "EelpEmployeeEmail")), ("EelpLeaveType", "s", A.oc(E, "EelpLeaveType")), ("EelpBalanceYear", "n", A.o(E, "EelpBalanceYear"))])
    pending = chain([
        ("Get_Balance", bal),
        ("Condition_Balance_Found", cond({"greater": ["@length(%s)" % A.items("Get_Balance"), 0]}, {"Condition_Already_Applied": apply_}, missing)),
    ])
    main = chain([
        (E, A.get_item(T, ID)),
        ("Condition_Entry_Submitted", cond("@" + A.is_(A.oc(E, "EelpTransactionStatus"), "EelpTransactionStatus", "Submitted"), pending)),
    ])
    return wrap(A, "EELP Leave Balance Posting", "Single writer for leave balances. Posts each ledger entry exactly once (applied-key check), re-reads the balance, "
                "never lets the remaining balance fall below zero and rejects insufficient deductions.", trig, main,
                catch_scope(A, T, "EelpTransactionStatus", "Error", ID))


def build_balance_access(A):
    T = "Leave Balances"
    ID = A.tid(T)
    trig = A.trigger_changed(T, "@not(empty(coalesce(%s, '')))" % A.t("EelpEmployeeEmail"), created_only=True)
    main = chain(A.grant("Employee", T, ID, "toLower(%s)" % A.t("EelpEmployeeEmail"), "Read"))
    return wrap(A, "EELP Leave Balance Access", "When Human Resources creates a Leave Balances row, gives the employee Read access to that row only.",
                trig, main)
