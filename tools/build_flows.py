import json, os
from schema import *

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SP = {"host": {"connectionName": "shared_sharepointonline", "operationId": None, "apiId": "/providers/Microsoft.PowerApps/apis/shared_sharepointonline"}}
SITE = "@parameters('EELP Site URL (eelp_SiteUrl)')"


def sp_op(op, **params):
    if params.get("table") in [l["title"] for l in LISTS]:
        params["table"] = list_param(params["table"])
    return {"type": "OpenApiConnection", "inputs": {"retryPolicy": RETRY, "host": {"connectionName": "shared_sharepointonline", "operationId": op,
            "apiId": "/providers/Microsoft.PowerApps/apis/shared_sharepointonline"}, "parameters": params, "authentication": "@parameters('$authentication')"}}


def mail(to, subject, body, high=False):
    p = {"emailMessage/To": to, "emailMessage/Subject": subject, "emailMessage/Body": body, "emailMessage/Importance": "High" if high else "Normal"}
    return {"type": "OpenApiConnection", "inputs": {"retryPolicy": RETRY, "host": {"connectionName": "shared_office365", "operationId": "SendEmailV2",
            "apiId": "/providers/Microsoft.PowerApps/apis/shared_office365"}, "parameters": p, "authentication": "@parameters('$authentication')"}}


def patch(listname, id_expr, **fields):
    p = {"dataset": SITE, "table": listname, "id": id_expr}
    for k, v in fields.items():
        p["item/" + k] = v
    return sp_op("PatchItem", **p)


def ra(*names, status=("Succeeded",)):
    return {n: list(status) for n in names}


def with_runafter(action, prev, status=("Succeeded",)):
    action = dict(action)
    action["runAfter"] = ra(*prev, status=status) if prev else {}
    return action


def chain(actions):
    """actions: ordered list of (name, action). Sequential runAfter."""
    out, prev = {}, None
    for n, a in actions:
        out[n] = with_runafter(a, [prev] if prev else [])
        prev = n
    return out


ENV_VARS = {
    "EELP Site URL (eelp_SiteUrl)": ("String", "https://2s57pg.sharepoint.com/sites/EELP", "Target EELP site. Example value; set per environment."),
    "EELP Administrator Email (eelp_AdministratorEmail)": ("String", "eelp-administrators@example.com", "Mailbox that receives failure notifications."),
    "EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)": ("String", "human-resources@example.com", "Mailbox for onboarding and balance notifications."),
    "EELP Finance Mailbox (eelp_FinanceMailbox)": ("String", "finance-operations@example.com", "Mailbox for expense review and payment requests."),
    "EELP Application URL (eelp_ApplicationUrl)": ("String", "https://make.powerapps.com/", "Deep link to the published EELP canvas app."),
    "EELP Expense Review Threshold (eelp_ExpenseReviewThreshold)": ("Decimal", 1000, "Claim amount above which Finance receives a review notice."),
}
for _l in LISTS:
    ENV_VARS["EELP List %s (eelp_List%s)" % (_l["title"], _l["title"].replace(" ", ""))] = ("String", _l["title"], "Title of the SharePoint list %s." % _l["title"])


def list_param(title):
    return "@parameters('EELP List %s (eelp_List%s)')" % (title, title.replace(" ", ""))


RETRY = {"type": "exponential", "count": 4, "interval": "PT10S", "minimumInterval": "PT5S", "maximumInterval": "PT1H"}
PARAMS = {"$connections": {"defaultValue": {}, "type": "Object"}, "$authentication": {"defaultValue": {}, "type": "SecureObject"}}
for _k, (_t, _d, _m) in ENV_VARS.items():
    PARAMS[_k] = {"type": _t, "defaultValue": _d, "metadata": {"description": _m, "schemaName": _k.split("(")[1].rstrip(")")}}
CONNS = {
    "shared_sharepointonline": {"runtimeSource": "embedded", "connection": {"connectionReferenceLogicalName": "eelp_SharePointOnline"}, "api": {"name": "shared_sharepointonline"}},
    "shared_office365": {"runtimeSource": "embedded", "connection": {"connectionReferenceLogicalName": "eelp_Office365Outlook"}, "api": {"name": "shared_office365"}},
    "shared_approvals": {"runtimeSource": "embedded", "connection": {"connectionReferenceLogicalName": "eelp_Approvals"}, "api": {"name": "shared_approvals"}},
}


def catch_scope(list_name, status_field, err_value, extra_fields=None):
    acts = chain([
        ("Update_Item_Error_Status", patch(list_name, "@triggerOutputs()?['body/ID']", **{status_field + "/Value": err_value})),
        ("Send_Failure_Notification", mail("@parameters('EELP Administrator Email (eelp_AdministratorEmail)')",
            "EELP flow failure: " + list_name + " item @{triggerOutputs()?['body/ID']}",
            "<p>The automated processing of item @{triggerOutputs()?['body/ID']} in the list " + list_name + " failed.</p>"
            "<p>Run: @{workflow()?['run']?['name']}</p><p>Diagnostic detail: @{string(result('Scope_Main'))}</p>", high=True)),
    ])
    return {"type": "Scope", "actions": acts, "runAfter": {"Scope_Main": ["Failed", "TimedOut"]}}


def terminate(list_name):
    return {"type": "Terminate", "inputs": {"runStatus": "Failed", "runError": {"code": "EELP_PROCESSING_FAILED",
            "message": "EELP processing failed for " + list_name + " item @{triggerOutputs()?['body/ID']}. See Scope_Catch for diagnostics."}},
            "runAfter": {"Scope_Catch": ["Succeeded"]}}


def wrap(display, description, trigger, main_actions, list_name, status_field, err_value):
    actions = {"Scope_Main": {"type": "Scope", "actions": main_actions, "runAfter": {}},
               "Scope_Catch": catch_scope(list_name, status_field, err_value),
               "Terminate_Failed": terminate(list_name)}
    return {"name": display, "schemaVersion": "1.0.0.0", "properties": {"displayName": display, "state": "Stopped", "description": description,
            "connectionReferences": CONNS,
            "definition": {"$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
                           "contentVersion": "1.0.0.0", "parameters": PARAMS, "triggers": {"Trigger_Item": trigger}, "actions": actions}}}


def trigger(op, list_name, cond):
    t = sp_op(op, dataset=SITE, table=list_name)
    t["recurrence"] = {"frequency": "Minute", "interval": 1}
    t["runtimeConfiguration"] = {"concurrency": {"runs": 1}, "conditions": [{"expression": cond}]}
    t["metadata"] = {"operationMetadataId": gid("trigger-" + list_name)}
    return t


def build_onboarding():
    LN = "New Hire Requests"
    b = "triggerOutputs()?['body/%s']"
    cond = "@equals(triggerOutputs()?['body/EelpRequestStatus/Value'], 'Submitted')"
    approval = {"type": "OpenApiConnection", "inputs": {"retryPolicy": {"type": "none"}, "host": {"connectionName": "shared_approvals", "operationId": "StartAndWaitForAnApproval",
                "apiId": "/providers/Microsoft.PowerApps/apis/shared_approvals"},
                "parameters": {"approvalType": "Basic",
                               "ApprovalCreationInput/title": "Onboarding approval: @{triggerOutputs()?['body/EelpEmployeeName']} (@{triggerOutputs()?['body/EelpJobTitle']})",
                               "ApprovalCreationInput/assignedTo": "@triggerOutputs()?['body/EelpManagerEmail']",
                               "ApprovalCreationInput/details": "Request @{triggerOutputs()?['body/Title']}: onboarding of @{triggerOutputs()?['body/EelpEmployeeName']} into @{triggerOutputs()?['body/EelpDepartment/Value']}, start date @{triggerOutputs()?['body/EelpHireStartDate']}.",
                               "ApprovalCreationInput/enableNotifications": True, "ApprovalCreationInput/enableReassignment": True},
                "authentication": "@parameters('$authentication')"}}
    tasks = [("Identity and access provisioning", "IT", "@parameters('EELP Administrator Email (eelp_AdministratorEmail)')", 0),
             ("Workstation and equipment preparation", "IT", "@parameters('EELP Administrator Email (eelp_AdministratorEmail)')", 0),
             ("Employment contract and payroll registration", "HR", "@parameters('EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)')", 2),
             ("Workspace and building access", "Facilities", "@parameters('EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)')", 2),
             ("Role orientation plan", "Manager", "@triggerOutputs()?['body/EelpManagerEmail']", 5)]
    compose = {"type": "Compose", "inputs": [{"title": t, "category": c, "assignee": a, "offsetDays": o} for t, c, a, o in tasks]}
    foreach = {"type": "Foreach", "foreach": "@outputs('Compose_Task_Templates')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "runAfter": {}, "actions": {
        "Create_Onboarding_Task": sp_op("PostItem", **{"dataset": SITE, "table": "Onboarding Tasks",
            "item/Title": "@items('Apply_to_each_Task')?['title']",
            "item/EelpRequestRef": "@triggerOutputs()?['body/Title']",
            "item/EelpTaskCategory/Value": "@items('Apply_to_each_Task')?['category']",
            "item/EelpAssignedToEmail": "@items('Apply_to_each_Task')?['assignee']",
            "item/EelpTaskState/Value": "Not Started",
            "item/EelpDueDate": "@addDays(triggerOutputs()?['body/EelpHireStartDate'], int(items('Apply_to_each_Task')?['offsetDays']))"})}}
    create_tasks = {"Compose_Task_Templates": with_runafter(compose, []),
                    "Apply_to_each_Task": with_runafter(foreach, ["Compose_Task_Templates"])}
    approved = chain([
        ("Update_Request_Approved", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpRequestStatus/Value": "Approved", "EelpApprovalComment": "@{first(body('Start_Manager_Approval')?['responses'])?['comments']}"})),
        ("Get_Existing_Tasks", sp_op("GetItems", **{"dataset": SITE, "table": "Onboarding Tasks", "$filter": "EelpRequestRef eq '@{triggerOutputs()?['body/Title']}'", "$top": 1}))])
    approved["Condition_Tasks_Missing"] = with_runafter({"type": "If", "expression": {"equals": ["@length(outputs('Get_Existing_Tasks')?['body/value'])", 0]},
                                                          "actions": create_tasks, "else": {"actions": {}}}, ["Get_Existing_Tasks"])
    approved["Send_Approved_Notification"] = with_runafter(mail("@{triggerOutputs()?['body/EelpManagerEmail']};@{parameters('EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)')}",
        "Onboarding approved: @{triggerOutputs()?['body/EelpEmployeeName']}",
        "<p>The onboarding request @{triggerOutputs()?['body/Title']} has been approved.</p><p>Five onboarding tasks were created in the Onboarding Tasks list for the start date @{triggerOutputs()?['body/EelpHireStartDate']}.</p>"), ["Condition_Tasks_Missing"])
    rejected = chain([
        ("Update_Request_Rejected", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpRequestStatus/Value": "Rejected", "EelpApprovalComment": "@{first(body('Start_Manager_Approval')?['responses'])?['comments']}"})),
        ("Send_Rejected_Notification", mail("@parameters('EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)')", "Onboarding rejected: @{triggerOutputs()?['body/EelpEmployeeName']}",
            "<p>The onboarding request @{triggerOutputs()?['body/Title']} was rejected by the approving manager.</p><p>Comment: @{first(body('Start_Manager_Approval')?['responses'])?['comments']}</p>"))])
    main = {"Start_Manager_Approval": with_runafter(approval, []),
            "Condition_Approved": {"type": "If", "expression": {"equals": ["@body('Start_Manager_Approval')?['outcome']", "Approve"]},
                                   "actions": approved, "else": {"actions": rejected}, "runAfter": ra("Start_Manager_Approval")}}
    return wrap("EELP Onboarding Approval", "On submission of a New Hire Request: manager approval, status update, onboarding task creation and notifications.",
                trigger("GetOnNewItems", LN, cond), main, LN, "EelpRequestStatus", "Error")


def stage_cond(statusfield, pending, finals):
    s = "coalesce(triggerOutputs()?['body/%s/Value'], '')" % statusfield
    st = "coalesce(triggerOutputs()?['body/EelpFlowStage/Value'], 'None')"
    fin = ", ".join("equals(%s, '%s')" % (s, f) for f in finals)
    return "@or(and(equals(%s, '%s'), equals(%s, 'None')), and(or(%s), not(equals(%s, 'Finalized'))))" % (s, pending, st, fin, st)


def build_leave():
    LN = "Leave Requests"
    cond = stage_cond("EelpLeaveStatus", "Pending", ["Approved", "Rejected"])
    notify = chain([
        ("Send_Manager_Action_Notification", mail("@triggerOutputs()?['body/EelpManagerEmail']",
            "Leave request awaiting your decision: @{triggerOutputs()?['body/EelpEmployeeEmail']}",
            "<p>Request @{triggerOutputs()?['body/Title']}: @{triggerOutputs()?['body/EelpLeaveType/Value']} leave from @{triggerOutputs()?['body/EelpLeaveStart']} to @{triggerOutputs()?['body/EelpLeaveEnd']} (@{triggerOutputs()?['body/EelpDays']} working days).</p><p>Open the EELP application and select Manager Approvals: @{parameters('EELP Application URL (eelp_ApplicationUrl)')}</p>")),
        ("Mark_Manager_Notified", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "ManagerNotified"}))])
    bal_filter = "EelpEmployeeEmail eq '@{triggerOutputs()?['body/EelpEmployeeEmail']}' and EelpLeaveType eq '@{triggerOutputs()?['body/EelpLeaveType/Value']}' and EelpBalanceYear eq @{year(triggerOutputs()?['body/EelpLeaveStart'])}"
    bal_found = {"Update_Leave_Balance": patch("Leave Balances", "@first(outputs('Get_Leave_Balance')?['body/value'])?['ID']", **{
        "EelpUsedDays": "@add(float(first(outputs('Get_Leave_Balance')?['body/value'])?['EelpUsedDays']), float(triggerOutputs()?['body/EelpDays']))",
        "EelpRemainingDays": "@sub(float(first(outputs('Get_Leave_Balance')?['body/value'])?['EelpRemainingDays']), float(triggerOutputs()?['body/EelpDays']))"})}
    bal_missing = {"Send_Missing_Balance_Notification": mail("@parameters('EELP Human Resources Mailbox (eelp_HumanResourcesMailbox)')", "Leave balance record missing: @{triggerOutputs()?['body/EelpEmployeeEmail']}",
        "<p>The approved request @{triggerOutputs()?['body/Title']} could not be deducted because no Leave Balances record exists for this employee, leave type and year.</p>")}
    approved = chain([
        ("Get_Leave_Balance", sp_op("GetItems", **{"dataset": SITE, "table": "Leave Balances", "$filter": bal_filter, "$top": 1})),
        ("Condition_Deduct_Balance", {"type": "If", "expression": {"and": [{"not": {"equals": ["@triggerOutputs()?['body/EelpLeaveType/Value']", "Unpaid"]}},
                                                                            {"greater": ["@length(outputs('Get_Leave_Balance')?['body/value'])", 0]}]},
                                      "actions": bal_found, "else": {"actions": {}}})])
    approved["Condition_Deduct_Balance"]["else"] = {"actions": {"Condition_Report_Missing": {"type": "If", "expression": {"and": [
        {"not": {"equals": ["@triggerOutputs()?['body/EelpLeaveType/Value']", "Unpaid"]}}, {"equals": ["@length(outputs('Get_Leave_Balance')?['body/value'])", 0]}]},
        "actions": bal_missing, "else": {"actions": {}}}}}
    approved["Send_Approved_Email"] = with_runafter(mail("@triggerOutputs()?['body/EelpEmployeeEmail']", "Leave request approved: @{triggerOutputs()?['body/Title']}",
        "<p>Your @{triggerOutputs()?['body/EelpLeaveType/Value']} leave from @{triggerOutputs()?['body/EelpLeaveStart']} to @{triggerOutputs()?['body/EelpLeaveEnd']} has been approved.</p><p>Manager comment: @{triggerOutputs()?['body/EelpManagerComment']}</p>"), ["Condition_Deduct_Balance"])
    approved["Mark_Finalized_Approved"] = with_runafter(patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "Finalized"}), ["Send_Approved_Email"])
    rejected = chain([
        ("Send_Rejected_Email", mail("@triggerOutputs()?['body/EelpEmployeeEmail']", "Leave request rejected: @{triggerOutputs()?['body/Title']}",
            "<p>Your leave request @{triggerOutputs()?['body/Title']} was not approved.</p><p>Manager comment: @{triggerOutputs()?['body/EelpManagerComment']}</p>")),
        ("Mark_Finalized_Rejected", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "Finalized"}))])
    main = {"Condition_Is_Pending": {"type": "If", "expression": {"equals": ["@triggerOutputs()?['body/EelpLeaveStatus/Value']", "Pending"]}, "runAfter": {},
            "actions": notify, "else": {"actions": {"Condition_Is_Approved": {"type": "If", "expression": {"equals": ["@triggerOutputs()?['body/EelpLeaveStatus/Value']", "Approved"]},
                                                                               "actions": approved, "else": {"actions": rejected}}}}}}
    return wrap("EELP Leave Approval", "Notifies the manager of a pending leave request, then finalises the decision: balance deduction and employee notification.",
                trigger("GetOnChangedItems", LN, cond), main, LN, "EelpLeaveStatus", "Error")


def build_expense():
    LN = "Expense Claims"
    cond = stage_cond("EelpExpenseStatus", "Submitted", ["Approved", "Rejected"])
    notify = chain([
        ("Send_Manager_Action_Notification", mail("@triggerOutputs()?['body/EelpManagerEmail']",
            "Expense claim awaiting your decision: @{triggerOutputs()?['body/Title']}",
            "<p>Claim @{triggerOutputs()?['body/Title']} from @{triggerOutputs()?['body/EelpEmployeeEmail']}: @{triggerOutputs()?['body/EelpAmount']} @{triggerOutputs()?['body/EelpCurrencyCode/Value']}, category @{triggerOutputs()?['body/EelpExpenseCategory/Value']}.</p><p>Open the EELP application and select Manager Approvals: @{parameters('EELP Application URL (eelp_ApplicationUrl)')}</p>")),
        ("Condition_High_Value", {"type": "If", "expression": {"greater": ["@float(triggerOutputs()?['body/EelpAmount'])", "@parameters('EELP Expense Review Threshold (eelp_ExpenseReviewThreshold)')"]}, "runAfter": ra("Send_Manager_Action_Notification"),
            "actions": {"Send_Finance_Review_Notice": mail("@parameters('EELP Finance Mailbox (eelp_FinanceMailbox)')", "High-value expense claim submitted: @{triggerOutputs()?['body/Title']}",
                "<p>The claim exceeds the review threshold of @{parameters('EELP Expense Review Threshold (eelp_ExpenseReviewThreshold)')}. Amount: @{triggerOutputs()?['body/EelpAmount']} @{triggerOutputs()?['body/EelpCurrencyCode/Value']}.</p>")},
            "else": {"actions": {}}}),
    ])
    notify["Mark_Manager_Notified"] = with_runafter(patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "ManagerNotified"}), ["Condition_High_Value"])
    approved = chain([
        ("Send_Finance_Payment_Request", mail("@parameters('EELP Finance Mailbox (eelp_FinanceMailbox)')", "Approved expense claim for payment: @{triggerOutputs()?['body/Title']}",
            "<p>Claim @{triggerOutputs()?['body/Title']} for @{triggerOutputs()?['body/EelpEmployeeEmail']} is approved: @{triggerOutputs()?['body/EelpAmount']} @{triggerOutputs()?['body/EelpCurrencyCode/Value']}.</p>")),
        ("Send_Approved_Email", mail("@triggerOutputs()?['body/EelpEmployeeEmail']", "Expense claim approved: @{triggerOutputs()?['body/Title']}",
            "<p>Your expense claim @{triggerOutputs()?['body/Title']} has been approved and forwarded to Finance for payment.</p><p>Manager comment: @{triggerOutputs()?['body/EelpManagerComment']}</p>")),
        ("Mark_Finalized_Approved", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "Finalized"}))])
    rejected = chain([
        ("Send_Rejected_Email", mail("@triggerOutputs()?['body/EelpEmployeeEmail']", "Expense claim rejected: @{triggerOutputs()?['body/Title']}",
            "<p>Your expense claim @{triggerOutputs()?['body/Title']} was not approved.</p><p>Manager comment: @{triggerOutputs()?['body/EelpManagerComment']}</p>")),
        ("Mark_Finalized_Rejected", patch(LN, "@triggerOutputs()?['body/ID']", **{"EelpFlowStage/Value": "Finalized"}))])
    main = {"Condition_Is_Submitted": {"type": "If", "expression": {"equals": ["@triggerOutputs()?['body/EelpExpenseStatus/Value']", "Submitted"]}, "runAfter": {},
            "actions": notify, "else": {"actions": {"Condition_Is_Approved": {"type": "If", "expression": {"equals": ["@triggerOutputs()?['body/EelpExpenseStatus/Value']", "Approved"]},
                                                                               "actions": approved, "else": {"actions": rejected}}}}}}
    return wrap("EELP Expense Approval", "Notifies the manager of a submitted expense claim, then finalises the decision with Finance and employee notifications.",
                trigger("GetOnChangedItems", LN, cond), main, LN, "EelpExpenseStatus", "Error")


def build_flows():
    os.makedirs(os.path.join(ROOT, "flow"), exist_ok=True)
    build_env()
    for fn, d in [("onboarding-approval.json", build_onboarding()), ("leave-approval.json", build_leave()), ("expense-approval.json", build_expense())]:
        with open(os.path.join(ROOT, "flow", fn), "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2)
            fh.write("\n")


def build_env():
    doc = {"description": "Power Platform environment variable definitions for the EELP flows. Create these in the EELP solution; the flows read them through parameters.",
           "environmentVariables": [{"schemaName": k.split("(")[1].rstrip(")"), "displayName": k.split(" (")[0], "type": v[0], "defaultValue": v[1], "description": v[2]} for k, v in ENV_VARS.items()],
           "connectionReferences": [{"logicalName": c["connection"]["connectionReferenceLogicalName"], "connector": n} for n, c in CONNS.items()]}
    with open(os.path.join(ROOT, "flow", "environment-variables.json"), "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)
        fh.write("\n")
