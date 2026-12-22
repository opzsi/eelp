"""Building blocks shared by the approval flows: run variables, approval stage with Approval Queue items,
manager and duplicate reference checks, escalation, failure handling and the flow envelope (wrap)."""
from flow_adapters import *


VARS = [("varOutcome", "string", ""), ("varDecisionBy", "string", ""), ("varDecisionComment", "string", ""), ("varDecisionOn", "string", ""),
        ("varApprover", "string", ""), ("varApproverLogin", "string", ""), ("varAuditNote", "string", ""), ("varQueueItems", "array", [])]


def init_vars():
    out, prev = {}, None
    for n, t, v in VARS:
        out["Initialize_" + n[3:]] = {"type": "InitializeVariable", "inputs": {"variables": [{"name": n, "type": t, "value": v}]},
                                      "runAfter": {prev: ["Succeeded"]} if prev else {}}
        prev = "Initialize_" + n[3:]
    return out, prev


RUN = "workflow()?['run']?['name']"


def queue_fields(key, module, stage, ref_raw, submitter_raw, approver_raw):
    """Required Approval Queue fields of a new queue item, from the approval context: source module and stage of this
    action, the request reference, the submitter (Administrator mailbox if empty) and one approver account."""
    admin = P("eelp_AdministratorEmail")
    return [("Title", "v", "%s-%s" % (i(ref_raw), key.upper())), ("EelpSourceModule", "c", module), ("EelpRequestRef", "v", i(ref_raw)),
            ("EelpSubmitterEmail", "v", i("toLower(coalesce(%s, %s))" % (submitter_raw, admin))),
            ("EelpApproverEmail", "v", i("toLower(coalesce(%s, variables('varApprover'), %s))" % (approver_raw, admin))),
            ("EelpApprovalStage", "c", stage), ("EelpQueueStatus", "c", "Submitted")]


def remembered_queue_fields(item, module, stage, status_kind, status):
    """Required Approval Queue fields when a queue item is closed: the values stored in varQueueItems from the created
    item (Title, reference, submitter, approver), the module and stage of this action, and the new status."""
    admin = P("eelp_AdministratorEmail")
    return [("Title", "v", at("%s?['title']" % item)), ("EelpSourceModule", "c", module), ("EelpRequestRef", "v", at("%s?['requestRef']" % item)),
            ("EelpSubmitterEmail", "v", at("toLower(coalesce(%s?['submitter'], %s))" % (item, admin))),
            ("EelpApproverEmail", "v", at("toLower(coalesce(%s?['approver'], variables('varApprover'), %s))" % (item, admin))),
            ("EelpApprovalStage", "c", stage), ("EelpQueueStatus", status_kind, status)]


def approval_stage(A, key, module, stage, title, details, ref_raw, submitter_raw, summary, link_raw):
    """One Approval Queue item and one Read grant per approver account, then StartAndWaitForAnApproval (7 day timeout).
    varApprover holds the approver addresses for the approval (semicolon-separated for Finance), varApproverLogin the
    sign-in names for the queue and the grant. varQueueItems remembers each queue item ID with its approver, so closing
    the items rewrites the same approver. The 3 day reminder is sent by EELP Operations Maintenance from the queue
    item, so a decision is applied as soon as it is made. Leaves varOutcome = Approve | Reject | TimedOut."""
    loop = "For_each_%s_Approver" % key
    who = "toLower(trim(items('%s')))" % loop
    created = "Create_%s_Queue_Item" % key
    qid = A.oid(created, "Approval Queue")
    remembered = {"id": at(qid), "title": at(A.o(created, "Title")), "requestRef": at(A.o(created, "EelpRequestRef")),
                  "submitter": at(A.o(created, "EelpSubmitterEmail")), "approver": at(A.o(created, "EelpApproverEmail"))}
    per = chain([
        (created, A.create("Approval Queue", queue_fields(key, module, stage, ref_raw, submitter_raw, who) + [
            ("EelpQueueSummary", "v", summary), ("EelpDueDate", "v", i("addDays(utcNow(), 7, 'yyyy-MM-dd')")), ("EelpCorrelationId", "v", i(RUN))])),
        ("Remember_%s_Queue_Item" % key, {"type": "AppendToArrayVariable", "inputs": {"name": "varQueueItems", "value": remembered}}),
    ] + A.grant(key + "_Approver", "Approval Queue", qid, who, "Read"))
    pre = chain([
        ("Reset_%s_Outcome" % key, setvar("varOutcome", "")),
        ("Reset_%s_Queue_Items" % key, setvar("varQueueItems", at(EMPTY_ARRAY))),
        (loop, {"type": "Foreach", "foreach": "@split(variables('varApproverLogin'), ';')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": per}),
    ])
    approval = start_approval({"title": title, "assignedTo": i("variables('varApprover')"), "details": details, "itemLink": i(link_raw),
                               "itemLinkDescription": "Open the request", "enableNotifications": True, "enableReassignment": False})
    approval["limit"] = {"timeout": APPROVAL_TIMEOUT}
    acts = dict(pre)
    acts["Start_%s_Approval" % key] = after(approval, {loop: ["Succeeded"]})
    resp = "first(body('Start_%s_Approval')?['responses'])" % key

    def close(name, status_kind, status):
        it = "items('%s')" % name
        upd = A.update("Approval Queue", "%s?['id']" % it, remembered_queue_fields(it, module, stage, status_kind, status), EXPLICIT)
        return {"type": "Foreach", "foreach": "@variables('varQueueItems')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}},
                "actions": {name.replace("_Items", "_Item"): dict(upd, runAfter={})}}
    acts.update(chain([
        ("Set_%s_Outcome" % key, setvar("varOutcome", at("body('Start_%s_Approval')?['outcome']" % key))),
        ("Set_%s_Decision_By" % key, setvar("varDecisionBy", at("toLower(coalesce(%s?['responder']?['email'], ''))" % resp))),
        ("Set_%s_Decision_Comment" % key, setvar("varDecisionComment", at("coalesce(%s?['comments'], '')" % resp))),
        ("Set_%s_Decision_On" % key, setvar("varDecisionOn", at("coalesce(%s?['responseDate'], utcNow())" % resp))),
        ("Close_%s_Queue_Items" % key, close("Close_%s_Queue_Items" % key, "cx", "if(equals(variables('varOutcome'), 'Approve'), 'Approved', 'Rejected')")),
        ("Log_%s_Decision" % key, appendvar("varAuditNote", "%s decision: %s by %s on %s. " % (stage, i("variables('varOutcome')"), i("variables('varDecisionBy')"), i("variables('varDecisionOn')")))),
    ], first_after={"Start_%s_Approval" % key: ["Succeeded"]}))
    acts["Handle_%s_Timeout" % key] = after(scope(chain([
        ("Expire_%s_Queue_Items" % key, close("Expire_%s_Queue_Items" % key, "c", "Expired")),
        ("Set_%s_Timed_Out" % key, setvar("varOutcome", "TimedOut")),
        ("Log_%s_Timeout" % key, appendvar("varAuditNote", "%s stage: no decision from %s within 7 days. " % (stage, i("variables('varApprover')")))),
    ])), {"Start_%s_Approval" % key: ["TimedOut"]})
    return scope(acts)


def manager_check(A, title, requester_raw, recorded_raw, status_field, stage_field, extra_ok=None, id_raw=None):
    """Re-derives the requester's manager from the directory and rejects a mismatch to Human Resources."""
    id_raw = id_raw or A.tid(title)
    hr = i(P("eelp_HumanResourcesMailbox"))
    no_mgr = scope(chain([
        ("Flag_No_Manager", A.update(title, id_raw, [(status_field, "c", "Error"), (stage_field, "c", "Finalized"),
                                                     ("EelpAuditNote", "v", "No manager is recorded in the directory for %s. Human Resources has been notified. Correlation ID %s." % (i(requester_raw), i(RUN)))])),
        ("Notify_HR_No_Manager", mail(hr, "EELP: manager not recorded for %s" % i(requester_raw),
                                      "<p>Request %s could not be routed because the directory has no manager for %s.</p><p>Record the manager in Microsoft Entra ID and ask the employee to submit the request again.</p>" % (i(A.t("Title")), i(requester_raw)), high=True)),
        ("Stop_No_Manager", terminate("Succeeded")),
    ]))
    directory = "toLower(coalesce(body('Get_Directory_Manager')?['mail'], body('Get_Directory_Manager')?['userPrincipalName'], ''))"
    ok = ["equals(%s, toLower(coalesce(%s, '')))" % (directory, recorded_raw), "not(equals(%s, toLower(coalesce(%s, ''))))" % (directory, requester_raw)]
    expr = "@and(%s)" % ", ".join(ok + ([extra_ok.lstrip("@")] if extra_ok else []))
    mismatch = chain([
        ("Flag_Manager_Mismatch", A.update(title, id_raw, [(status_field, "c", "Error"), (stage_field, "c", "Finalized"),
                                                           ("EelpAuditNote", "v", "Manager mismatch: the request records %s but the directory records %s for %s. Correlation ID %s." % (i(recorded_raw), i(directory), i(requester_raw), i(RUN)))])),
        ("Notify_HR_Manager_Mismatch", mail(hr, "EELP: manager mismatch on %s" % i(A.t("Title")),
                                            "<p>Request %s names %s as approver, but the directory records %s as the manager of %s. The request was stopped with status Error.</p>" % (i(A.t("Title")), i(recorded_raw), i(directory), i(requester_raw)), high=True)),
        ("Stop_Manager_Mismatch", terminate("Succeeded")),
    ])
    return [
        ("Get_Directory_Manager", manager_v2(requester_raw)),
    ], no_mgr, cond(expr, chain([("Set_Manager_Approver", setvar("varApprover", at(directory))),
                                 ("Set_Manager_Login", setvar("varApproverLogin", at("toLower(coalesce(body('Get_Directory_Manager')?['userPrincipalName'], body('Get_Directory_Manager')?['mail']))")))]), mismatch)


def duplicate_reference_check(A, title, ref_raw, requester_raw, status_field, stage_field, id_raw):
    """Personal (own-item) lists cannot enforce unique values in SharePoint, and the app only sees the requester's own items.
    The flow reads the whole list as the service account: when another item already carries the same reference, this item
    stops with Error before any approval, ledger entry or payment request is created (the ledger key is derived from it)."""
    found = "Get_Items_With_Same_Reference"
    stop = chain([
        ("Flag_Duplicate_Reference", A.update(title, id_raw, [(status_field, "c", "Error"), (stage_field, "c", "Finalized"),
            ("EelpAuditNote", "v", "Reference %s is already used by another item in %s. The request was stopped before approval. Correlation ID %s." % (i(ref_raw), title, i(RUN)))])),
        ("Notify_Duplicate_Reference", mail("%s;%s" % (i(requester_raw), i(P("eelp_AdministratorEmail"))), "EELP: duplicate reference %s" % i(ref_raw),
            "<p>Request %s in %s was stopped because another item already uses this reference. No approval was started.</p>"
            "<p>Create the request again in EELP; a new reference is generated. EELP Administrators have been informed.</p>" % (i(ref_raw), title), high=True)),
        ("Stop_Duplicate_Reference", terminate("Succeeded")),
    ])
    return [
        (found, A.get_items(title, [("Title", "s", ref_raw)], top=2)),
        ("Condition_Reference_Duplicate", cond({"greater": ["@length(%s)" % A.items(found), 1]}, stop)),
    ]


def escalation(A, module, title, details, ref_raw, submitter_raw, summary, link_raw, stage_field, id_raw):
    """When the first stage timed out: route to the approver's manager for a further 7 days."""
    acts = chain([
        ("Get_Escalation_Manager", manager_v2("variables('varApprover')")),
        ("Notify_Expired_Approver", mail(i("variables('varApprover')"), "Escalated: %s" % i(ref_raw),
            "<p>No decision on %s was recorded within 7 days, so the request has been escalated to your manager.</p>"
            "<p>The original approval request is closed for EELP: a response to it is no longer applied. No action is needed from you.</p>" % i(ref_raw))),
        ("Set_Escalation_Approver", setvar("varApprover", at("toLower(coalesce(body('Get_Escalation_Manager')?['mail'], body('Get_Escalation_Manager')?['userPrincipalName']))"))),
        ("Set_Escalation_Login", setvar("varApproverLogin", at("toLower(coalesce(body('Get_Escalation_Manager')?['userPrincipalName'], body('Get_Escalation_Manager')?['mail']))"))),
        # re-read after the 7 day wait: the required fields (status included) are copied from the current item, so a cancellation is never overwritten
        ("Get_Request_Before_Escalation", A.get_item(title, id_raw)),
        ("Mark_Escalated", A.update(title, id_raw, [(stage_field, "c", "Escalated")], src_action("Get_Request_Before_Escalation"))),
        ("Stage_Escalation", approval_stage(A, "Escalation", module, "Escalation", "Escalated: " + details[0], details[1], ref_raw, submitter_raw, summary, link_raw)),
    ])
    return cond({"equals": ["@variables('varOutcome')", "TimedOut"]}, acts)


def catch_scope(A, title, status_field, err_value, id_raw):
    acts = chain([
        ("Update_Item_Error_Status", A.update(title, id_raw, [(status_field, "c", err_value),
                                                            ("EelpAuditNote", "v", "Automated processing failed in run %s. The EELP Administrators group has been notified." % i(RUN))])),
        ("Send_Failure_Notification", mail(at(P("eelp_AdministratorEmail")), "EELP flow failure: %s item %s" % (title, i(id_raw)),
            "<p>The automated processing of item %s in %s failed.</p><p>Run: %s</p><p>Diagnostic detail: %s</p>" % (i(id_raw), title, i(RUN), i("string(result('Scope_Main'))")), high=True)),
    ])
    return {"type": "Scope", "actions": acts, "runAfter": {"Scope_Main": ["Failed", "TimedOut"]}}


def wrap(A, display, description, trigger, main, catch=None, response_failure=None, trigger_name="When_an_item_changes"):
    init, last = init_vars()
    actions = dict(init)
    actions["Scope_Main"] = {"type": "Scope", "actions": main, "runAfter": {last: ["Succeeded"]}}
    if catch:
        actions["Scope_Catch"] = catch
    else:
        actions["Scope_Catch"] = {"type": "Scope", "runAfter": {"Scope_Main": ["Failed", "TimedOut"]}, "actions": chain([
            ("Send_Failure_Notification", mail(at(P("eelp_AdministratorEmail")), "EELP flow failure: %s" % display,
                                               "<p>Run %s of %s failed.</p><p>Diagnostic detail: %s</p>" % (i(RUN), display, i("string(result('Scope_Main'))")), high=True))] +
            ([("Respond_Failure", response_failure)] if response_failure else []))}
    actions["Terminate_Failed"] = {"type": "Terminate", "inputs": {"runStatus": "Failed", "runError": {"code": "EELP_PROCESSING_FAILED",
                                   "message": "%s failed. See Scope_Catch for diagnostics." % display}}, "runAfter": {"Scope_Catch": ["Succeeded"]}}
    params = {"$connections": {"defaultValue": {}, "type": "Object"}, "$authentication": {"defaultValue": {}, "type": "SecureObject"}}
    for sn, disp, typ, default, desc, sc in ENV_VARS:
        if sc == "both" or sc == A.kind:
            params["%s (%s)" % (disp, sn)] = {"type": "String" if typ == "String" else "Float", "defaultValue": default, "metadata": {"description": desc, "schemaName": sn}}
    conns = {}
    for ln, c, disp, var in CONNECTION_REFERENCES:
        if var == "both" or var == A.kind:
            conns[c] = {"runtimeSource": "embedded", "connection": {"connectionReferenceLogicalName": ln}, "api": {"name": c}}
    name = display  # identical display name on both variants, so the app calls the same flow name
    if A.kind == "dataverse":
        description += " Dataverse variant."
    return {"name": name, "schemaVersion": "1.0.0.0", "properties": {"displayName": name, "state": "Stopped", "description": description,
            "connectionReferences": conns,
            "definition": {"$schema": "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#",
                           "contentVersion": "1.0.0.0", "parameters": params, "triggers": {trigger_name: trigger}, "actions": actions}}}


def stage_guard(A, status_field, status, stage_field="EelpFlowStage", stage="Not Started", extra=None):
    s = "coalesce(%s, %s)" % (A.tc(status_field), "''" if A.kind == "sharepoint" else "0")
    g = "coalesce(%s, %s)" % (A.tc(stage_field), "'Not Started'" if A.kind == "sharepoint" else str(option_value(stage_field, "Not Started")))
    base = "and(%s, %s)" % (A.is_(s, status_field, status), A.is_(g, stage_field, stage))
    if extra:
        return "@or(%s, %s)" % (base, extra(s, g))
    return "@" + base


def app_link(ref_raw):
    return "concat(%s, '?ref=', %s)" % (P("eelp_ApplicationUrl"), ref_raw)
