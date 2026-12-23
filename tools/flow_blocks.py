"""Building blocks shared by the approval flows: run variables, approval stage with Approval Queue items,
manager and duplicate reference checks, escalation, failure handling and the flow envelope (wrap)."""
from flow_adapters import *


VARS = [("varOutcome", "string", ""), ("varDecisionBy", "string", ""), ("varDecisionComment", "string", ""), ("varDecisionOn", "string", ""),
        ("varApprover", "string", ""), ("varApproverLogin", "string", ""), ("varAuditNote", "string", ""), ("varQueueItems", "array", []),
        ("varDeadline", "string", ""), ("varRequestedBy", "string", "")]
DECISION_POLL_MINUTES = 15  # the approval run reads its Approval Queue items every 15 minutes until a decision is applied or the deadline passes
DECISION_LOOP_LIMIT = 1000  # iterations; 7 days at 15 minutes are 672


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


def member_check(A, name, group, email_raw):
    """One action that reads whether email_raw is a direct member of an EELP group (SharePoint group or Dataverse role)."""
    if A.kind == "sharepoint":
        return (name, A.http("GET", "_api/web/sitegroups/getbyname('%s')/users?$filter=Email eq '%s'&$select=Email" % (group, i(email_raw))))
    role = {G_HR: "EELP HR", G_ADM: "EELP Administrator"}[group]
    return (name, A.op("ListRecords", entityName="systemusers", **{"$filter": "internalemailaddress eq '%s'" % i(email_raw),
                                                                   "$expand": "systemuserroles_association($select=name;$filter=name eq '%s')" % role, "$top": 1}))


def member_true(A, name):
    if A.kind == "sharepoint":
        return "greater(length(body('%s')?['value']), 0)" % name
    return "greater(length(coalesce(first(body('%s')?['value'])?['systemuserroles_association'], %s)), 0)" % (name, EMPTY_ARRAY)


def approval_stage(A, key, module, stage, title, details, ref_raw, submitter_raw, summary, link_raw):
    """Decision stage recorded in the Approval Queue (no Microsoft Approvals wait).
    1. One Approval Queue item per approver account, a Contribute grant on it (the approver records the decision in EELP) and a
       Decision requested email with the details and the app link. varQueueItems remembers each item.
    2. Wait_For_<key>_Decision (Until) reads the items every DECISION_POLL_MINUTES until a decision is applied or 7 days pass.
       A request on an item (Requested Decision Approve, Reject or Delegate, written by the app) is applied only when the person
       who last changed the item (Editor; Dataverse: modified by) is its approver or delegate, or a direct member of EELP HR or
       EELP Administrators. Reject needs a reason (Decision Comment). Delegate moves the item to the delegate (not the submitter,
       not the requester), grants Contribute and notifies the delegate. Every other request is set to Refused with an audit note,
       and the EELP Administrators mailbox is told. The first valid decision wins (varOutcome guard); later requests are ignored.
    3. All items of the stage are closed with the outcome (Approved or Rejected) or Expired after the deadline; the approver and the
       other required fields are read from the current item, so a delegation is kept.
    The 3 day reminder is sent by EELP Operations Maintenance from the queue item. Leaves varOutcome = Approve | Reject | TimedOut."""
    loop = "For_each_%s_Approver" % key
    who = "toLower(trim(items('%s')))" % loop
    created = "Create_%s_Queue_Item" % key
    qid = A.oid(created, "Approval Queue")
    remembered = {"id": at(qid), "title": at(A.o(created, "Title")), "requestRef": at(A.o(created, "EelpRequestRef")),
                  "submitter": at(A.o(created, "EelpSubmitterEmail")), "approver": at(A.o(created, "EelpApproverEmail"))}
    link = i(link_raw)
    per = chain([
        (created, A.create("Approval Queue", queue_fields(key, module, stage, ref_raw, submitter_raw, who) + [
            ("EelpQueueSummary", "v", summary), ("EelpDueDate", "v", i("addDays(utcNow(), 7, 'yyyy-MM-dd')")), ("EelpCorrelationId", "v", i(RUN))])),
        ("Remember_%s_Queue_Item" % key, {"type": "AppendToArrayVariable", "inputs": {"name": "varQueueItems", "value": remembered}}),
    ] + A.grant(key + "_Approver", "Approval Queue", qid, who, "Contribute") + [
        ("Notify_%s_Approver_Request" % key, mail(i(who), "EELP decision requested: %s" % title,
            "<p>%s</p><p>Record your decision in EELP, screen Approvals: approve, reject with a reason, or delegate to a colleague: %s</p>"
            "<p>Without a decision within 7 days the request is escalated.</p>" % (details, link))),
    ])
    pre = chain([
        ("Reset_%s_Outcome" % key, setvar("varOutcome", "")),
        ("Reset_%s_Queue_Items" % key, setvar("varQueueItems", at(EMPTY_ARRAY))),
        (loop, {"type": "Foreach", "foreach": "@split(variables('varApproverLogin'), ';')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": per}),
        ("Set_%s_Deadline" % key, setvar("varDeadline", at("addDays(utcNow(), 7)"))),
    ])
    # ---- one poll: read every queue item of the stage and apply the first valid request
    q = "items('Check_%s_Queue_Items')" % key
    got = "Get_%s_Queue_Item" % key
    src = src_action(got)
    req_raw = ("coalesce(%s, '')" if A.kind == "sharepoint" else "coalesce(%s, 0)") % A.oc(got, "EelpRequestedDecision")
    if A.kind == "sharepoint":
        editor_acts = [("Get_%s_Decision_Editor" % key, compose(at("body('%s')?['Editor']?['Email']" % got)))]
        editor = "toLower(coalesce(outputs('Get_%s_Decision_Editor'), ''))" % key
    else:
        editor_acts = [("Get_%s_Decision_Editor" % key, A.op("GetItem", entityName="systemusers", recordId=at("body('%s')?['_modifiedby_value']" % got)))]
        editor = "toLower(coalesce(body('Get_%s_Decision_Editor')?['internalemailaddress'], ''))" % key
    approver_now = "toLower(coalesce(%s, ''))" % A.o(got, "EelpApproverEmail")
    comment = "coalesce(%s, '')" % A.o(got, "EelpManagerComment")
    delegate = "toLower(trim(coalesce(%s, '')))" % A.o(got, "EelpDelegateEmail")
    submitter = "toLower(coalesce(%s, ''))" % A.o(got, "EelpSubmitterEmail")
    qitem = "%s?['id']" % q
    pending = "or(%s, %s, %s)" % (A.is_(req_raw, "EelpRequestedDecision", "Approve"), A.is_(req_raw, "EelpRequestedDecision", "Reject"), A.is_(req_raw, "EelpRequestedDecision", "Delegate"))
    note = lambda txt: ("EelpAuditNote", "v", "%s%s " % (i("coalesce(%s, '')" % A.o(got, "EelpAuditNote")), txt))
    refuse = lambda k, why: chain([
        ("Refuse_%s_%s" % (key, k), A.update("Approval Queue", qitem, [("EelpRequestedDecision", "c", "Refused"),
                                                                     note("Refused on %s: %s request by %s. %s" % (i("utcNow()"), i(req_raw if A.kind == "sharepoint" else "string(%s)" % req_raw), i("variables('varRequestedBy')"), why))], src)),
        ("Notify_%s_%s_Refused" % (key, k), mail("%s;%s" % (i("variables('varRequestedBy')"), i(P("eelp_AdministratorEmail"))), "EELP: decision request refused on %s" % i(ref_raw),
            "<p>The decision request on %s by %s was not applied. %s</p><p>The approval task stays open in EELP, screen Approvals.</p>" % (i(ref_raw), i("variables('varRequestedBy')"), why))),
        ("Log_%s_%s_Refused" % (key, k), appendvar("varAuditNote", "%s stage: request by %s refused (%s). " % (stage, i("variables('varRequestedBy')"), why))),
    ])
    decide = lambda outcome: chain([
        ("Record_%s_%s" % (key, outcome), A.update("Approval Queue", qitem, [("EelpRequestedDecision", "c", "Processed"), ("EelpDecisionBy", "v", i("variables('varRequestedBy')")),
                                                                           ("EelpDecisionOn", "v", i("utcNow()")), note("%s by %s on %s." % (outcome, i("variables('varRequestedBy')"), i("utcNow()")))], src)),
        ("Set_%s_%s_Decision_By" % (key, outcome), setvar("varDecisionBy", at("variables('varRequestedBy')"))),
        ("Set_%s_%s_Decision_Comment" % (key, outcome), setvar("varDecisionComment", at(comment))),
        ("Set_%s_%s_Decision_On" % (key, outcome), setvar("varDecisionOn", at("utcNow()"))),
        ("Set_%s_%s_Outcome" % (key, outcome), setvar("varOutcome", outcome)),
    ])
    delegation = chain([
        ("Apply_%s_Delegation" % key, A.update("Approval Queue", qitem, [("EelpApproverEmail", "v", i(delegate)), ("EelpRequestedDecision", "c", "Processed"),
                                                                        note("Delegated by %s to %s on %s." % (i("variables('varRequestedBy')"), i(delegate), i("utcNow()")))], src)),
    ] + A.grant(key + "_Delegate", "Approval Queue", qitem, delegate, "Contribute") + [
        ("Notify_%s_Delegate" % key, mail(i(delegate), "EELP decision delegated to you: %s" % title,
            "<p>%s delegated this decision to you.</p><p>%s</p><p>Record your decision in EELP, screen Approvals: %s</p>" % (i("variables('varRequestedBy')"), details, link))),
        ("Log_%s_Delegation" % key, appendvar("varAuditNote", "%s stage delegated by %s to %s. " % (stage, i("variables('varRequestedBy')"), i(delegate)))),
    ])
    authorized = "or(equals(variables('varRequestedBy'), %s), %s, %s)" % (approver_now, member_true(A, "Check_%s_Requester_HR" % key), member_true(A, "Check_%s_Requester_Admin" % key))
    process = chain([
        ("Set_%s_Requested_By" % key, setvar("varRequestedBy", at(editor))),
        member_check(A, "Check_%s_Requester_HR" % key, G_HR, "variables('varRequestedBy')"),
        member_check(A, "Check_%s_Requester_Admin" % key, G_ADM, "variables('varRequestedBy')"),
        ("Condition_%s_Authorized" % key, cond("@" + authorized, {
            "Condition_%s_Approve" % key: cond("@" + A.is_(req_raw, "EelpRequestedDecision", "Approve"), decide("Approve"), {
                "Condition_%s_Reject" % key: cond("@" + A.is_(req_raw, "EelpRequestedDecision", "Reject"), {
                    "Condition_%s_Reason_Given" % key: cond("@greater(length(trim(%s)), 0)" % comment, decide("Reject"),
                                                            refuse("Reason", "A rejection needs a reason in Decision Comment."))}, {
                    "Condition_%s_Delegate_Valid" % key: cond("@and(greater(length(%s), 0), not(equals(%s, %s)), not(equals(%s, variables('varRequestedBy'))))" % (delegate, delegate, submitter, delegate),
                                                              delegation, refuse("Delegate", "The delegate must be named and must be neither the submitter nor the person delegating."))})}),
        }, refuse("Unauthorized", "Only the assigned approver or delegate, EELP HR or EELP Administrators may decide."))),
    ])
    poll = chain([
        ("Delay_%s_Poll" % key, {"type": "Wait", "inputs": {"interval": {"count": DECISION_POLL_MINUTES, "unit": "Minute"}}}),
        ("Check_%s_Queue_Items" % key, {"type": "Foreach", "foreach": "@variables('varQueueItems')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}},
                                        "actions": chain([(got, A.get_item("Approval Queue", qitem))] + editor_acts + [
                                            ("Condition_%s_Decision_Requested" % key, cond("@and(equals(variables('varOutcome'), ''), %s)" % pending, process))])}),
    ])
    wait = {"type": "Until", "expression": "@or(not(equals(variables('varOutcome'), '')), greaterOrEquals(ticks(utcNow()), ticks(variables('varDeadline'))))",
            "limit": {"count": DECISION_LOOP_LIMIT, "timeout": "P8D"}, "actions": poll}
    acts = dict(pre)
    acts["Wait_For_%s_Decision" % key] = after(wait, {"Set_%s_Deadline" % key: ["Succeeded"]})

    def close(name, status_kind, status):
        it = "items('%s')" % name
        g = name.replace("_Items", "_Current")
        upd = A.update("Approval Queue", "%s?['id']" % it, [("EelpSourceModule", "c", module), ("EelpApprovalStage", "c", stage), ("EelpQueueStatus", status_kind, status)], src_action(g))
        return {"type": "Foreach", "foreach": "@variables('varQueueItems')", "runtimeConfiguration": {"concurrency": {"repetitions": 1}},
                "actions": chain([(g, A.get_item("Approval Queue", "%s?['id']" % it)), (name.replace("_Items", "_Item"), upd)])}
    acts["Condition_%s_Decided" % key] = after(cond("@not(equals(variables('varOutcome'), ''))", chain([
        ("Close_%s_Queue_Items" % key, close("Close_%s_Queue_Items" % key, "cx", "if(equals(variables('varOutcome'), 'Approve'), 'Approved', 'Rejected')")),
        ("Log_%s_Decision" % key, appendvar("varAuditNote", "%s decision: %s by %s on %s. " % (stage, i("variables('varOutcome')"), i("variables('varDecisionBy')"), i("variables('varDecisionOn')")))),
    ]), chain([
        ("Expire_%s_Queue_Items" % key, close("Expire_%s_Queue_Items" % key, "c", "Expired")),
        ("Set_%s_Timed_Out" % key, setvar("varOutcome", "TimedOut")),
        ("Log_%s_Timeout" % key, appendvar("varAuditNote", "%s stage: no decision from %s within 7 days. " % (stage, i("variables('varApprover')")))),
    ])), {"Wait_For_%s_Decision" % key: ["Succeeded"]})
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
            "<p>Your approval task in EELP is closed with status Expired: a decision recorded on it is no longer applied. No action is needed from you.</p>" % i(ref_raw))),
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
