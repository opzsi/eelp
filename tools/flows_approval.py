"""Approval flows for expense claims, document approvals, new hire requests and visitors."""
from flow_blocks import *


def build_expense(A):
    T = "Expense Claims"
    ID, REF, EMP = A.tid(T), A.t("Title"), A.t("EelpEmployeeEmail")
    trig = A.trigger_changed(T, stage_guard(A, "EelpExpenseStatus", "Submitted"), runs=APPROVAL_RUNS)
    amount = "float(%s)" % A.t("EelpAmount")
    cur = A.tc("EelpCurrencyCode") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_currencycode@OData.Community.Display.V1.FormattedValue']"
    money = "%s %s" % (i("formatNumber(%s, if(equals(%s, 'IDR'), '#,##0', '#,##0.00'), 'en-US')" % (amount, cur)), i(cur))
    summary = "Expense claim of %s" % money
    details = ("Expense claim %s from %s, %s" % (i(REF), i(EMP), money),
               "**Claim:** %s  \n**Employee:** %s  \n**Amount:** %s  \n**Expense date:** %s  \n**Business justification:** %s  \n**Receipt:** attached to the claim in EELP"
               % (i(REF), i(EMP), money, i(A.t("EelpExpenseDate")), i(A.t("EelpExpenseNotes"))))
    mc_first, no_mgr, mc_cond = manager_check(A, T, EMP, A.t("EelpManagerEmail"), "EelpExpenseStatus", "EelpFlowStage")
    rule = "split(first(body('Select_Currency_Thresholds')), ':')"
    receipt_th, fin_th = "float(%s[1])" % rule, "float(%s[2])" % rule
    decided = lambda status: [("EelpExpenseStatus", "c", status), ("EelpFlowStage", "c", "Finalized"), ("EelpDecisionBy", "v", i("variables('varDecisionBy')")),
                              ("EelpDecisionOn", "v", i("variables('varDecisionOn')")), ("EelpManagerComment", "v", i("variables('varDecisionComment')")),
                              ("EelpAuditNote", "v", i("variables('varAuditNote')"))]
    submission = chain([
        ("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN))])),
    ] + duplicate_reference_check(A, T, REF, EMP, "EelpExpenseStatus", "EelpFlowStage", ID) + mc_first)
    submission["Handle_No_Manager"] = after(no_mgr, {"Get_Directory_Manager": ["Failed"]})
    submission["Condition_Manager_Matches"] = after(mc_cond, {"Get_Directory_Manager": ["Succeeded"]})
    submission["Select_Currency_Thresholds"] = after({"type": "Query", "inputs": {"from": "@split(%s, ';')" % P("eelp_ExpenseThresholds"),
                                                                                  "where": "@startsWith(item(), concat(%s, ':'))" % cur}}, {"Condition_Manager_Matches": ["Succeeded"]})
    submission["Get_Receipts"] = after(A.attachments(T, ID), {"Select_Currency_Thresholds": ["Succeeded"]})
    submission["Condition_Receipt_Present"] = after(cond("@or(lessOrEquals(%s, %s), greater(%s, 0))" % (amount, receipt_th, A.attachment_count("Get_Receipts")), {}, chain([
        ("Return_Missing_Receipt", A.update(T, ID, [("EelpExpenseStatus", "c", "Draft"), ("EelpFlowStage", "c", "Not Started"),
                                                     ("EelpAuditNote", "v", "Returned to draft on %s: claims above %s %s require a receipt. Attach the receipt and submit again." % (i("utcNow()"), i(receipt_th), i(cur)))])),
        ("Notify_Missing_Receipt", mail(i(EMP), "Receipt required: %s" % i(REF),
            "<p>Claim %s (%s) was returned to draft because no receipt is attached. Claims above %s %s require a PDF, JPG or PNG receipt. Attach it in EELP and submit the claim again.</p>" % (i(REF), money, i(receipt_th), i(cur)))),
        ("Stop_Missing_Receipt", terminate("Succeeded")),
    ])), {"Get_Receipts": ["Succeeded"]})
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Expense", "Manager", details[0], details[1], REF, EMP, summary, app_link(REF)), {"Condition_Receipt_Present": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Expense", T, details, REF, EMP, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    finance = chain([
        ("Get_Receipts_Before_Finance", A.attachments(T, ID)),
        ("Condition_Receipt_For_Finance", cond({"greater": ["@" + A.attachment_count("Get_Receipts_Before_Finance"), 0]}, chain([
            ("Get_Claim_Before_Finance_Review", A.get_item(T, ID)),
            ("Mark_Finance_Review", A.update(T, ID, [("EelpFlowStage", "c", "Finance Review")], src_action("Get_Claim_Before_Finance_Review"))),
            ("Set_Finance_Approver", setvar("varApprover", at("toLower(%s)" % P("eelp_FinanceApprovers")))),
            ("Set_Finance_Login", setvar("varApproverLogin", at("toLower(%s)" % P("eelp_FinanceApprovers")))),
            ("Stage_Finance", approval_stage(A, "Finance", "Expense", "Finance", "Finance review: " + details[0], details[1], REF, EMP, summary, app_link(REF))),
        ]), chain([
            ("Set_Receipt_Removed", setvar("varOutcome", "ReceiptMissing")),
            ("Log_Receipt_Removed", appendvar("varAuditNote", "Finance stage blocked: the receipt was removed after manager approval. ")),
        ]))),
    ])
    submission["Condition_Finance_Required"] = after(cond({"and": [{"equals": ["@variables('varOutcome')", "Approve"]}, {"greater": ["@" + amount, "@" + fin_th]}]}, finance),
                                                     {"Condition_Escalate": ["Succeeded"]})
    approved = chain([
        ("Update_Claim_Approved", A.update(T, ID, decided("Approved"), src_action("Get_Current_Claim"))),
        ("Send_Finance_Payment_Request", mail(at(P("eelp_FinanceMailbox")), "Approved expense claim for payment: %s" % i(REF),
            "<p>Claim %s for %s is approved for payment: %s.</p><p>Approval trail: %s</p>" % (i(REF), i(EMP), money, i("variables('varAuditNote')")))),
        ("Send_Approved_Email", mail(i(EMP), "Expense claim approved: %s" % i(REF),
            "<p>Your claim %s (%s) is approved and has been sent to Finance for payment.</p><p>Decision comment: %s</p>" % (i(REF), money, i("variables('varDecisionComment')")))),
    ])
    rejected = chain([
        ("Update_Claim_Rejected", A.update(T, ID, decided("Rejected"), src_action("Get_Current_Claim"))),
        ("Send_Rejected_Email", mail(i(EMP), "Expense claim not approved: %s" % i(REF),
            "<p>Your claim %s (%s) was not approved by %s.</p><p>Decision comment: %s</p>" % (i(REF), money, i("variables('varDecisionBy')"), i("variables('varDecisionComment')")))),
    ])
    expired = chain([
        ("Update_Claim_Error", A.update(T, ID, [("EelpExpenseStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                 ("EelpAuditNote", "v", "%sThe claim stopped without a final decision. The EELP Administrators group resolves it with Finance." % i("variables('varAuditNote')"))],
                                         src_action("Get_Current_Claim"))),
        ("Notify_Finance_Error", mail(at(P("eelp_FinanceMailbox")), "EELP: expense claim %s needs attention" % i(REF),
            "<p>Claim %s stopped without a final decision. Audit trail: %s</p>" % (i(REF), i("variables('varAuditNote')")))),
    ])
    still = A.is_(A.oc("Get_Current_Claim", "EelpExpenseStatus"), "EelpExpenseStatus", "Submitted")
    submission["Apply_Outcome"] = after(scope(chain([
        ("Get_Current_Claim", A.get_item(T, ID)),
        ("Condition_Still_Submitted", cond("@" + still, {
            "Condition_Outcome_Approved": cond({"equals": ["@variables('varOutcome')", "Approve"]}, approved, {
                "Condition_Outcome_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]}, rejected, expired)})},
            {"Close_Withdrawn_Claim": A.update(T, ID, [("EelpFlowStage", "c", "Closed"), ("EelpAuditNote", "v", "%sThe employee cancelled the claim before the decision was applied." % i("variables('varAuditNote')"))],
                                                         src_action("Get_Current_Claim"))})),
    ])), {"Condition_Finance_Required": ["Succeeded"]})
    main = {"Process_Submission": dict(scope(submission), runAfter={})}
    return wrap(A, "EELP Expense Approval", "Checks the directory manager and the receipt, runs the manager approval (7 day timeout, 3 day reminder, escalation) and, "
                "above the Finance threshold, a second Finance approval stage before the claim is released for payment.", trig, main,
                catch_scope(A, T, "EelpExpenseStatus", "Error", ID))


def build_document(A):
    T = "Document Approvals"
    ID, REF, SUB = A.tid(T), A.t("EelpRequestRef"), A.t("EelpSubmitterEmail")
    trig = A.trigger_changed(T, stage_guard(A, "EelpApprovalStatus", "Submitted"), runs=APPROVAL_RUNS)
    dtype = A.tc("EelpDocumentType") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_documenttype@OData.Community.Display.V1.FormattedValue']"
    dept = A.tc("EelpDepartment") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_department@OData.Community.Display.V1.FormattedValue']"
    summary = "%s %s, version %s, %s department" % (i(dtype), i(A.t("Title")), i(A.t("EelpDocumentVersion")), i(dept))
    details = ("Document approval %s: %s" % (i(REF), i(A.t("Title"))),
               "**Document:** %s  \n**Type:** %s  \n**Department:** %s  \n**Version:** %s  \n**Expiry date:** %s  \n**Submitted by:** %s"
               % (i(A.t("Title")), i(dtype), i(dept), i(A.t("EelpDocumentVersion")), i("coalesce(%s, 'None')" % A.t("EelpExpiryDate")), i(SUB)))
    matrix = A.get_items("Approval Matrix", [("EelpDocumentType", "s", A.tc("EelpDocumentType")), ("EelpDepartment", "s", A.tc("EelpDepartment")), ("EelpMatrixActive", "b", True)])
    if A.kind == "dataverse":
        matrix = A.op("ListRecords", entityName=A.eset("Approval Matrix"), **{"$filter": "eelp_documenttype eq %s and eelp_department eq %s and eelp_matrixactive eq true" % (i(A.tc("EelpDocumentType")), i(A.tc("EelpDepartment"))), "$top": 1})
    expected = "toLower(coalesce(%s, ''))" % A.o("Get_Matrix_Rule", "EelpApproverEmail", True)
    recorded = "toLower(coalesce(%s, ''))" % A.t("EelpApproverEmail")
    ok = {"and": [{"greater": ["@length(%s)" % A.items("Get_Matrix_Rule"), 0]}, {"equals": ["@" + expected, "@" + recorded]},
                  {"not": {"equals": ["@" + recorded, "@toLower(%s)" % SUB]}}]}
    hr = at(P("eelp_HumanResourcesMailbox"))
    mismatch = chain([
        ("Flag_Matrix_Mismatch", A.update(T, ID, [("EelpApprovalStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                   ("EelpAuditNote", "v", "Approver check failed: the approval matrix names %s for this document type and department, the request records %s. Self-approval is not permitted." % (i("if(empty(%s), 'no active rule', %s)" % (expected, expected)), i(recorded)))])),
        ("Notify_HR_Matrix_Mismatch", mail(hr, "EELP: approver check failed for %s" % i(REF),
            "<p>Document %s could not be routed. Expected approver: %s. Recorded approver: %s.</p><p>Maintain the Approval Matrix list, then ask the submitter to submit again.</p>" % (i(A.t("Title")), i(expected), i(recorded)), high=True)),
        ("Stop_Matrix_Mismatch", terminate("Succeeded")),
    ])
    decided = lambda status: [("EelpApprovalStatus", "c", status), ("EelpFlowStage", "c", "Finalized"), ("EelpDecisionBy", "v", i("variables('varDecisionBy')")),
                              ("EelpDecisionOn", "v", i("variables('varDecisionOn')")), ("EelpApprovalComment", "v", i("variables('varDecisionComment')")),
                              ("EelpAuditNote", "v", i("variables('varAuditNote')"))]
    lib = []
    if A.kind == "sharepoint":
        lib = [("Get_Library_File", A.op("GetFileItems", dataset=A.site(), table=at(P("eelp_LibraryOnboardingDocuments")), **{"$filter": "EelpRequestRef eq '%s'" % i(REF), "$top": 1})),
               ("Condition_File_Found", cond({"greater": ["@length(body('Get_Library_File')?['value'])", 0]}, {
                   "Update_File_Status": A.op("PatchFileItem", dataset=A.site(), table=at(P("eelp_LibraryOnboardingDocuments")), id=at("first(body('Get_Library_File')?['value'])?['ID']"),
                                              **{"item/EelpApprovalStatus/Value": i("if(equals(variables('varOutcome'), 'Approve'), 'Approved', 'Rejected')")})}))]
    else:
        lib = [("Get_Library_File", A.op("ListRecords", entityName="eelp_onboardingdocuments", **{"$filter": "eelp_requestref eq '%s'" % i(REF), "$top": 1})),
               ("Condition_File_Found", cond({"greater": ["@length(body('Get_Library_File')?['value'])", 0]}, {
                   "Update_File_Status": A.op("UpdateRecord", entityName="eelp_onboardingdocuments", recordId=at("first(body('Get_Library_File')?['value'])?['eelp_onboardingdocumentid']"),
                                              **{"item/eelp_approvalstatus": at(A.label_to_value("EelpApprovalStatus", "if(equals(variables('varOutcome'), 'Approve'), 'Approved', 'Rejected')"))})}))]
    approved = chain([("Update_Document_Approved", A.update(T, ID, decided("Approved")))] + lib + [
        ("Send_Approved_Email", mail(i(SUB), "Document approved: %s" % i(A.t("Title")), "<p>%s was approved by %s.</p><p>Decision comment: %s</p>" % (summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')"))))])
    rejected = chain([("Update_Document_Rejected", A.update(T, ID, decided("Rejected")))] + [
        ("Send_Rejected_Email", mail(i(SUB), "Document not approved: %s" % i(A.t("Title")), "<p>%s was not approved by %s.</p><p>Decision comment: %s</p>" % (summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')"))))])
    expired = chain([("Update_Document_Error", A.update(T, ID, [("EelpApprovalStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                               ("EelpAuditNote", "v", "%sNo decision within 14 days." % i("variables('varAuditNote')"))])),
                     ("Notify_HR_Document_Expired", mail(hr, "EELP: document %s has no decision" % i(REF), "<p>No decision was recorded for %s within 14 days.</p>" % summary))])
    submission = chain([
        ("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN)), ("EelpSubmittedDate", "v", i("utcNow('yyyy-MM-dd')"))])),
        ("Get_Matrix_Rule", matrix),
        ("Condition_Approver_Matches", cond(ok, chain([("Set_Matrix_Approver", setvar("varApprover", at(expected))),
                                                       ("Set_Matrix_Login", setvar("varApproverLogin", at(expected)))]), mismatch)),
        ("Find_File_For_Approver", A.op("GetFileItems", dataset=A.site(), table=at(P("eelp_LibraryOnboardingDocuments")), **{"$filter": "EelpRequestRef eq '%s'" % i(REF), "$top": 1})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName="eelp_onboardingdocuments", **{"$filter": "eelp_requestref eq '%s'" % i(REF), "$top": 1})),
        ("Condition_File_For_Approver", cond({"greater": ["@length(body('Find_File_For_Approver')?['value'])", 0]}, chain(file_grant(A)))),
        ("Stage_Approver", approval_stage(A, "Approver", "Document", "Document Approver", details[0], details[1], REF, SUB, summary,
                                          "coalesce(first(body('Find_File_For_Approver')?['value'])?['{Link}'], %s)" % app_link(REF))),
        ("Condition_Escalate", escalation(A, "Document", T, details, REF, SUB, summary, app_link(REF), "EelpFlowStage", ID)),
        ("Condition_Outcome_Approved", cond({"equals": ["@variables('varOutcome')", "Approve"]}, approved, {
            "Condition_Outcome_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]}, rejected, expired)})),
    ])
    main = {"Process_Submission": dict(scope(submission), runAfter={})}
    return wrap(A, "EELP Document Approval", "Resolves the approver from the Approval Matrix, rejects a mismatch or self-approval, runs the approval with reminder and escalation, "
                "and records the decision on the request and on the library file.", trig, main, catch_scope(A, T, "EelpApprovalStatus", "Error", ID))


def file_grant(A):
    """Read access for the document approver on the file under review."""
    who = "variables('varApproverLogin')"
    if A.kind == "sharepoint":
        lib = "_api/web/lists/getbytitle('%s')" % i(P("eelp_LibraryOnboardingDocuments"))
        fid = i("first(body('Find_File_For_Approver')?['value'])?['ID']")
        return [("Ensure_File_Approver_User", A.http("POST", "_api/web/ensureuser", '{"logonName": "i:0#.f|membership|%s"}' % i(who))),
                ("Break_File_Approver_Inheritance", A.http("POST", "%s/items(%s)/breakroleinheritance(copyRoleAssignments=true,clearSubscopes=true)" % (lib, fid))),
                ("Grant_File_Approver_Access", A.http("POST", "%s/items(%s)/roleassignments/addroleassignment(principalid=%s,roledefid=1073741826)" % (lib, fid, i("body('Ensure_File_Approver_User')?['Id']"))))]
    return [("Ensure_File_Approver_User", A.op("ListRecords", entityName="systemusers", **{"$filter": "internalemailaddress eq '%s'" % i(who), "$top": 1})),
            ("Break_File_Approver_Inheritance", compose("Dataverse rows have no inherited permissions; read access is shared with the approver instead.")),
            ("Grant_File_Approver_Access", A.op("PerformUnboundAction", actionName="GrantAccess", **{
                "item/Target": {"@odata.type": "Microsoft.Dynamics.CRM.eelp_onboardingdocument", "eelp_onboardingdocumentid": i("first(body('Find_File_For_Approver')?['value'])?['eelp_onboardingdocumentid']")},
                "item/PrincipalAccess": {"Principal": {"@odata.type": "Microsoft.Dynamics.CRM.systemuser", "systemuserid": i("first(body('Ensure_File_Approver_User')?['value'])?['systemuserid']")}, "AccessMask": "ReadAccess"}}))]


def build_onboarding(A):
    T = "New Hire Requests"
    ID, REF, HM = A.tid(T), A.t("Title"), A.t("EelpManagerEmail")
    trig = A.trigger_changed(T, stage_guard(A, "EelpRequestStatus", "Submitted"), runs=APPROVAL_RUNS)
    dept = A.tc("EelpDepartment") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_department@OData.Community.Display.V1.FormattedValue']"
    summary = "Onboarding of %s, %s, %s department, starting %s" % (i(A.t("EelpEmployeeName")), i(A.t("EelpJobTitle")), i(dept), i(A.t("EelpHireStartDate")))
    details = ("Onboarding approval %s: %s" % (i(REF), i(A.t("EelpEmployeeName"))),
               "**Request:** %s  \n**New employee:** %s  \n**Job title:** %s  \n**Department:** %s  \n**Start date:** %s  \n**Hiring manager:** %s"
               % (i(REF), i(A.t("EelpEmployeeName")), i(A.t("EelpJobTitle")), i(dept), i(A.t("EelpHireStartDate")), i(HM)))
    author_ok = "@equals(toLower(coalesce(%s, '')), toLower(coalesce(%s, '')))" % (A.author_email(T), HM)
    mc_first, no_mgr, mc_cond = manager_check(A, T, HM, A.t("EelpApproverEmail"), "EelpRequestStatus", "EelpFlowStage", extra_ok=author_ok)
    tasks = [("Identity and access provisioning", "IT", P("eelp_ItServiceMailbox"), 0),
             ("Workstation and equipment preparation", "IT", P("eelp_ItServiceMailbox"), 0),
             ("Employment contract and payroll registration", "HR", P("eelp_HumanResourcesMailbox"), -2),
             ("Workspace and building access", "Facilities", P("eelp_FacilitiesMailbox"), -2),
             ("Role orientation plan", "Manager", HM, 5)]
    comp = compose([{"title": t, "category": c, "assignee": "@{toLower(%s)}" % a, "offsetDays": o} for t, c, a, o in tasks])
    item = "items('Apply_to_each_Task')"
    created = "Create_Onboarding_Task"
    per_task = chain([
        (created, A.create("Onboarding Tasks", [("Title", "v", i(item + "?['title']")), ("EelpRequestRef", "v", i(REF)),
                                                ("EelpTaskCategory", "cx", item + "?['category']"), ("EelpAssignedToEmail", "v", i(item + "?['assignee']")),
                                                ("EelpTaskState", "c", "Not Started"),
                                                ("EelpDueDate", "v", i("addDays(%s, int(%s?['offsetDays']), 'yyyy-MM-dd')" % (A.t("EelpHireStartDate"), item)))])),
        ("Condition_Manager_Task", cond({"equals": ["@%s?['category']" % item, "Manager"]}, chain(A.grant("Manager_Task", "Onboarding Tasks", A.oid(created, "Onboarding Tasks"), HM, "Contribute")))),
    ])
    foreach = {"type": "Foreach", "foreach": "@outputs('Compose_Task_Templates')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": per_task}
    decided = lambda status: [("EelpRequestStatus", "c", status), ("EelpFlowStage", "c", "Finalized"), ("EelpDecisionBy", "v", i("variables('varDecisionBy')")),
                              ("EelpDecisionOn", "v", i("variables('varDecisionOn')")), ("EelpApprovalComment", "v", i("variables('varDecisionComment')")),
                              ("EelpAuditNote", "v", i("variables('varAuditNote')"))]
    approved = chain([
        ("Update_Request_Approved", A.update(T, ID, decided("Approved"), src_action("Get_Current_Request"))),
        ("Get_Existing_Tasks", A.get_items("Onboarding Tasks", [("EelpRequestRef", "s", REF)])),
        ("Condition_Tasks_Missing", cond({"equals": ["@length(%s)" % A.items("Get_Existing_Tasks"), 0]}, chain([
            ("Compose_Task_Templates", comp), ("Apply_to_each_Task", foreach)]))),
        ("Send_Approved_Notification", mail("%s;%s" % (i(HM), i(P("eelp_HumanResourcesMailbox"))), "Onboarding approved: %s" % i(A.t("EelpEmployeeName")),
            "<p>%s is approved by %s.</p><p>Five onboarding tasks are assigned to IT, Human Resources, Facilities and the hiring manager.</p>" % (summary, i("variables('varDecisionBy')")))),
    ])
    rejected = chain([
        ("Update_Request_Rejected", A.update(T, ID, decided("Rejected"), src_action("Get_Current_Request"))),
        ("Send_Rejected_Notification", mail("%s;%s" % (i(HM), i(P("eelp_HumanResourcesMailbox"))), "Onboarding not approved: %s" % i(A.t("EelpEmployeeName")),
            "<p>%s was not approved by %s.</p><p>Decision comment: %s</p>" % (summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')")))),
    ])
    expired = chain([
        ("Update_Request_Error", A.update(T, ID, [("EelpRequestStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                   ("EelpAuditNote", "v", "%sNo decision within 14 days." % i("variables('varAuditNote')"))], src_action("Get_Current_Request"))),
        ("Notify_HR_Expired", mail(at(P("eelp_HumanResourcesMailbox")), "EELP: onboarding request %s has no decision" % i(REF), "<p>%s received no decision within 14 days.</p>" % summary)),
    ])
    submission = chain([("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN))]))]
                       + duplicate_reference_check(A, T, REF, HM, "EelpRequestStatus", "EelpFlowStage", ID) + A.author_actions(T) + mc_first)
    submission["Handle_No_Manager"] = after(no_mgr, {"Get_Directory_Manager": ["Failed"]})
    submission["Condition_Manager_Matches"] = after(mc_cond, {"Get_Directory_Manager": ["Succeeded"]})
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Onboarding", "Manager", details[0], details[1], REF, HM, summary, app_link(REF)), {"Condition_Manager_Matches": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Onboarding", T, details, REF, HM, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    # re-read after the wait: a request the hiring manager cancelled meanwhile (EELP Request Action) keeps its status and gets no tasks
    still = A.is_(A.oc("Get_Current_Request", "EelpRequestStatus"), "EelpRequestStatus", "Submitted")
    withdrawn = {"Close_Withdrawn_Request": A.update(T, ID, [("EelpFlowStage", "c", "Closed"),
                                                              ("EelpAuditNote", "v", "%sThe hiring manager cancelled the request before the decision was applied; the decision was not applied." % i("variables('varAuditNote')"))],
                                                     src_action("Get_Current_Request"))}
    submission["Apply_Outcome"] = after(scope(chain([
        ("Get_Current_Request", A.get_item(T, ID)),
        ("Condition_Still_Submitted", cond("@" + still, {
            "Condition_Outcome_Approved": cond({"equals": ["@variables('varOutcome')", "Approve"]}, approved, {
                "Condition_Outcome_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]}, rejected, expired)})}, withdrawn)),
    ])), {"Condition_Escalate": ["Succeeded"]})
    main = {"Process_Submission": dict(scope(submission), runAfter={})}
    return wrap(A, "EELP Onboarding Approval", "Approval of a new hire request by the hiring manager's directory manager (7 day timeout, 3 day reminder, escalation), "
                "then idempotent creation of onboarding tasks assigned to the IT, Human Resources and Facilities mailboxes and to the hiring manager.",
                trig, main, catch_scope(A, T, "EelpRequestStatus", "Error", ID))


def build_visitor(A):
    T = "Visitors"
    ID, HOST = A.tid(T), A.t("EelpHostEmail")
    trig = A.trigger_changed(T, stage_guard(A, "EelpVisitorStatus", "Submitted"), runs=APPROVAL_RUNS)
    summary = "Visit by %s (%s) on %s: %s" % (i(A.t("Title")), i("coalesce(%s, 'no company stated')" % A.t("EelpVisitorCompany")), i(A.t("EelpVisitDate")), i(A.t("EelpVisitPurpose")))
    ref = "concat('VS-', %s)" % A.tid(T)
    details = ("Visitor registration: %s on %s" % (i(A.t("Title")), i(A.t("EelpVisitDate"))),
               "**Visitor:** %s  \n**Company:** %s  \n**Visit date:** %s  \n**Purpose:** %s  \n**Registered by:** %s"
               % (i(A.t("Title")), i(A.t("EelpVisitorCompany")), i(A.t("EelpVisitDate")), i(A.t("EelpVisitPurpose")), i(A.author_email(T))))
    decided = lambda status, note: [("EelpVisitorStatus", "c", status), ("EelpFlowStage", "c", "Finalized"), ("EelpDecisionBy", "v", i("variables('varDecisionBy')")),
                                    ("EelpDecisionOn", "v", i("variables('varDecisionOn')")), ("EelpAuditNote", "v", note)]
    host_flow = chain([
        ("Set_Host_Approver", setvar("varApprover", at("toLower(%s)" % HOST))),
        ("Set_Host_Login", setvar("varApproverLogin", at("toLower(%s)" % HOST))),
        ("Stage_Host", approval_stage(A, "Host", "Visitor", "Host", details[0], details[1], ref, A.author_email(T), summary, app_link(ref))),
        # re-read after the wait: a visit the registrant cancelled meanwhile (EELP Request Action) keeps its status
        ("Get_Current_Visit", A.get_item(T, ID)),
        ("Condition_Visit_Still_Submitted", cond("@" + A.is_(A.oc("Get_Current_Visit", "EelpVisitorStatus"), "EelpVisitorStatus", "Submitted"), chain([
            ("Condition_Host_Approved", cond({"equals": ["@variables('varOutcome')", "Approve"]},
                {"Update_Visit_Expected": A.update(T, ID, decided("Expected", i("variables('varAuditNote')")), src_action("Get_Current_Visit"))},
                {"Condition_Host_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]},
                    {"Update_Visit_Rejected": A.update(T, ID, decided("Rejected", i("variables('varAuditNote')")), src_action("Get_Current_Visit"))},
                    {"Update_Visit_Cancelled": A.update(T, ID, [("EelpVisitorStatus", "c", "Cancelled"), ("EelpFlowStage", "c", "Finalized"),
                                                                ("EelpAuditNote", "v", "%sThe host did not confirm the visit within 7 days." % i("variables('varAuditNote')"))],
                                                        src_action("Get_Current_Visit"))})})),
            ("Notify_Registrant", mail(i(A.author_email(T)), "Visitor registration %s: %s" % (i(A.t("Title")), i("variables('varOutcome')")),
                "<p>The host decision on the visit by %s on %s is recorded in EELP.</p>" % (i(A.t("Title")), i(A.t("EelpVisitDate"))))),
        ]), {"Close_Withdrawn_Visit": A.update(T, ID, [("EelpFlowStage", "c", "Closed"),
                                                        ("EelpAuditNote", "v", "%sThe registrant cancelled the visit before the host decision was applied." % i("variables('varAuditNote')"))],
                                               src_action("Get_Current_Visit"))})),
    ])
    self_reg = chain([
        ("Set_Self_Decision_By", setvar("varDecisionBy", at("toLower(%s)" % HOST))),
        ("Set_Self_Decision_On", setvar("varDecisionOn", at("utcNow()"))),
        ("Update_Visit_Self_Registered", A.update(T, ID, decided("Expected", "Registered by the host on %s; no separate host confirmation is required." % i("utcNow()")))),
    ])
    privacy_ok = "@equals(%s, true)" % A.t("EelpPrivacyConsent")
    submission = chain([
        ("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN)), ("EelpRequestRef", "v", i(ref)),
                                            ("EelpRetentionDate", "v", i("addDays(%s, int(%s), 'yyyy-MM-dd')" % (A.t("EelpVisitDate"), P("eelp_VisitorRetentionDays"))))])),
    ] + A.author_actions(T) + [
        ("Condition_Privacy_Acknowledged", cond(privacy_ok, {}, chain([
            ("Flag_Privacy_Missing", A.update(T, ID, [("EelpVisitorStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                       ("EelpAuditNote", "v", "The privacy notice acknowledgement is missing. The visit cannot be confirmed.")])),
            ("Stop_Privacy_Missing", terminate("Succeeded"))]))),
        ("Condition_Registered_By_Host", cond("@equals(toLower(coalesce(%s, '')), toLower(%s))" % (A.author_email(T), HOST), self_reg, host_flow)),
    ])
    main = {"Process_Submission": dict(scope(submission), runAfter={})}
    return wrap(A, "EELP Visitor Host Approval", "Sets the personal data retention date, confirms the privacy acknowledgement and asks the host to confirm a visit "
                "registered on their behalf (7 day timeout, 3 day reminder).", trig, main, catch_scope(A, T, "EelpVisitorStatus", "Error", ID))
