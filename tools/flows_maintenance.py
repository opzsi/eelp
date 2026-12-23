"""EELP Operations Maintenance: counters, reminders, integrity sweep, onboarding completion, visitor redaction, queue clean-up."""
from flow_blocks import *


# SINGLE SOURCE OF TRUTH for the operations counters. Every counter action in EELP Operations Maintenance
# (Count_<key>, Get_<key>_Counter, Condition_<key>_Counter_Exists, Update_<key>_Counter, Create_<key>_Counter)
# is generated from one row of this table, in both data source variants. Change a counter here, never in flow/;
# tests/validate.py (check_counters) fails when a generated counter action does not match its row.
COUNTERS = [  # action key, counter name (Title), list, field, choice value, module, audience
    ("Pending_Leave", "Leave requests awaiting decision", "Leave Requests", "EelpLeaveStatus", "Submitted", "Leave", "Human Resources"),
    ("Leave_Errors", "Leave requests needing attention", "Leave Requests", "EelpLeaveStatus", "Error", "Leave", "Human Resources"),
    ("Balance_Transaction_Errors", "Balance transactions needing attention", "Leave Balance Transactions", "EelpTransactionStatus", "Error", "Leave", "Human Resources"),
    ("Pending_Onboarding", "Onboarding requests awaiting decision", "New Hire Requests", "EelpRequestStatus", "Submitted", "Onboarding", "Human Resources"),
    ("Blocked_Onboarding_Tasks", "Onboarding tasks blocked", "Onboarding Tasks", "EelpTaskState", "Blocked", "Onboarding", "Human Resources"),
    ("Expected_Visitors", "Visitors expected", "Visitors", "EelpVisitorStatus", "Expected", "Visitor", "Human Resources"),
    ("Pending_Documents", "Documents awaiting decision", "Document Approvals", "EelpApprovalStatus", "Submitted", "Document", "Human Resources"),
    ("Pending_Expenses", "Expense claims awaiting decision", "Expense Claims", "EelpExpenseStatus", "Submitted", "Expense", "Finance"),
    ("Unpaid_Expenses", "Expense claims awaiting payment", "Expense Claims", "EelpExpenseStatus", "Approved", "Expense", "Finance"),
    ("Expense_Errors", "Expense claims needing attention", "Expense Claims", "EelpExpenseStatus", "Error", "Expense", "Finance"),
    ("Available_Assets", "Assets available", "Assets", "EelpAssetStatus", "Available", "Asset", "Administrators"),
    ("Expired_Approvals", "Approval tasks expired", "Approval Queue", "EelpQueueStatus", "Expired", "Approvals", "Administrators"),
]


def counter_actions(A, key, name, T, f, v, mod, aud):
    """Five actions per counter, generated from one COUNTERS row. Each counter keeps its own statically bound
    Get items action (list, filter) instead of one runtime loop over the table: a loop would need a dynamic list
    and filter per iteration, which the SharePoint and Dataverse connectors resolve only at run time."""
    counted, existing = "Count_%s" % key, "Get_%s_Counter" % key
    values = [("Title", "v", name), ("EelpSourceModule", "c", mod), ("EelpCounterAudience", "c", aud),
              ("EelpCounterValue", "v", at("length(%s)" % A.items(counted))), ("EelpRefreshedOn", "v", i("utcNow()"))]
    return [
        (counted, A.get_items(T, [(f, "c", v)], top=5000)),
        (existing, A.get_items("Operations Counters", [("Title", "s", "'%s'" % name)])),
        ("Condition_%s_Counter_Exists" % key, cond({"greater": ["@length(%s)" % A.items(existing), 0]},
            {"Update_%s_Counter" % key: A.update("Operations Counters", A.oid(existing, "Operations Counters", True), values, EXPLICIT)},
            {"Create_%s_Counter" % key: A.create("Operations Counters", values)})),
    ]


def build_maintenance(A):
    """Scheduled every 30 minutes: counters, onboarding completion, visitor redaction, queue clean-up."""
    acts = []
    for row in COUNTERS:
        acts += counter_actions(A, *row)
    # 3 day approval reminders, sent once per open queue item
    rem = "items('Apply_to_each_Reminder')"
    due = i("addDays(utcNow(), -%d)" % REMINDER_DAYS)
    acts += [
        ("Get_Reminders_Due", A.op("GetItems", dataset=A.site(), table=A.table("Approval Queue"), **{"$filter": "EelpQueueStatus eq 'Submitted' and EelpReminderSentOn eq null and EelpRequestedDecision eq null and Created lt '%s'" % due, "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Approval Queue"), **{"$filter": "eelp_queuestatus eq %d and eelp_remindersenton eq null and eelp_requesteddecision eq null and createdon lt %s" % (option_value("EelpQueueStatus", "Submitted"), due), "$top": 500})),
        ("Apply_to_each_Reminder", {"type": "Foreach", "foreach": "@" + A.items("Get_Reminders_Due"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": chain([
            ("Send_Approval_Reminder", mail(i("%s?['%s']" % (rem, A.f("EelpApproverEmail"))), "Reminder: decision outstanding on %s" % i("%s?['%s']" % (rem, A.f("EelpRequestRef"))),
                "<p>A decision on %s (%s) has been outstanding for %d days. If no decision is recorded by %s, the request is escalated automatically.</p>"
                "<p>Record your decision in EELP, screen Approvals: %s</p>"
                % (i("%s?['%s']" % (rem, A.f("EelpRequestRef"))), i("%s?['%s']" % (rem, A.f("EelpQueueSummary"))), REMINDER_DAYS, i("%s?['%s']" % (rem, A.f("EelpDueDate"))), i(P("eelp_ApplicationUrl"))))),
            ("Stamp_Reminder", A.update("Approval Queue", A.item_id("Approval Queue", rem), [("EelpReminderSentOn", "v", i("utcNow()"))], src_loop(rem))),
        ])}),
    ]
    # integrity sweep: an Approved status without a recorded decision was not set by an approval flow
    for T, st in (("Leave Requests", "EelpLeaveStatus"), ("Expense Claims", "EelpExpenseStatus"), ("New Hire Requests", "EelpRequestStatus"), ("Document Approvals", "EelpApprovalStatus")):
        k = T.replace(" ", "")
        it = "items('Apply_to_each_Unverified_%s')" % k
        acts += [
            ("Get_Unverified_%s" % k, A.op("GetItems", dataset=A.site(), table=A.table(T), **{"$filter": "%s eq 'Approved' and EelpDecisionBy eq null" % st, "$top": 500})
             if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset(T), **{"$filter": "%s eq %d and eelp_decisionby eq null" % (dv_logical(st), option_value(st, "Approved")), "$top": 500})),
            ("Apply_to_each_Unverified_%s" % k, {"type": "Foreach", "foreach": "@" + A.items("Get_Unverified_%s" % k), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": chain([
                ("Flag_Unverified_%s" % k, A.update(T, A.item_id(T, it), [
                    (st, "c", "Error"), ("EelpAuditNote", "v", "Status Approved was set outside the approval process on %s; no decision is recorded. EELP Administrators review the item." % i("utcNow()"))],
                    src_loop(it))),
                ("Notify_Unverified_%s" % k, mail(at(P("eelp_AdministratorEmail")), "EELP: unverified approval in %s" % T,
                    "<p>Item %s in %s had status Approved without a recorded decision. It was set to Error for review.</p>" % (i("%s?['%s']" % (it, A.f("Title"))), T), high=True)),
            ])}),
        ]
    nh = "items('Apply_to_each_Approved_Request')"
    acts += [
        ("Get_Approved_Requests", A.get_items("New Hire Requests", [("EelpRequestStatus", "c", "Approved")], top=500)),
        ("Apply_to_each_Approved_Request", {"type": "Foreach", "foreach": "@" + A.items("Get_Approved_Requests"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": chain([
            ("Get_Request_Tasks", A.get_items("Onboarding Tasks", [("EelpRequestRef", "s", "%s?['%s']" % (nh, A.f("Title")))], top=50)),
            ("Condition_All_Tasks_Done", cond("@true", {
                "Complete_Request": A.update("New Hire Requests", A.item_id("New Hire Requests", nh),
                                             [("EelpRequestStatus", "c", "Completed"), ("EelpAuditNote", "v", "Completed on %s: all onboarding tasks are completed or cancelled." % i("utcNow()"))],
                                             src_loop(nh))})),
        ])}),
    ]
    vis = "items('Apply_to_each_Expired_Visit')"
    acts += [
        ("Get_Expired_Visits", A.op("GetItems", dataset=A.site(), table=A.table("Visitors"), **{"$filter": "EelpRetentionDate lt '%s' and Title ne 'Redacted visitor'" % i("utcNow('yyyy-MM-dd')"), "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Visitors"), **{"$filter": "eelp_retentiondate lt %s and eelp_name ne 'Redacted visitor'" % i("utcNow('yyyy-MM-dd')"), "$top": 500})),
        ("Apply_to_each_Expired_Visit", {"type": "Foreach", "foreach": "@" + A.items("Get_Expired_Visits"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": {
            "Redact_Visitor": dict(A.update("Visitors", A.item_id("Visitors", vis), [
                ("Title", "v", "Redacted visitor"), ("EelpVisitorCompany", "v", ""), ("EelpVisitPurpose", "v", ""), ("EelpBadgeNumber", "v", ""),
                ("EelpAuditNote", "v", "Personal data redacted on %s under the visitor retention rule." % i("utcNow()"))], src_loop(vis)), runAfter={})}}),
    ]
    acts += [
        ("Get_Closed_Queue_Items", A.op("GetItems", dataset=A.site(), table=A.table("Approval Queue"), **{"$filter": "EelpQueueStatus ne 'Submitted' and Modified lt '%s'" % i("addDays(utcNow(), -180, 'yyyy-MM-dd')"), "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Approval Queue"), **{"$filter": "eelp_queuestatus ne %d and modifiedon lt %s" % (option_value("EelpQueueStatus", "Submitted"), i("addDays(utcNow(), -180, 'yyyy-MM-dd')")), "$top": 500})),
        ("Apply_to_each_Closed_Queue_Item", {"type": "Foreach", "foreach": "@" + A.items("Get_Closed_Queue_Items"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": {
            "Delete_Closed_Queue_Item": dict(A.delete("Approval Queue", A.item_id("Approval Queue", "items('Apply_to_each_Closed_Queue_Item')")), runAfter={})}}),
    ]
    main = chain(acts)
    # open-task test: an explicit Filter array (Query) action between the lookup and the condition
    loop = main["Apply_to_each_Approved_Request"]["actions"]
    q = {"type": "Query", "inputs": {"from": "@" + A.items("Get_Request_Tasks"),
                                     "where": "@not(or(%s, %s))" % (A.is_("item()?['%s']%s" % (A.f("EelpTaskState"), "?['Value']" if A.kind == "sharepoint" else ""), "EelpTaskState", "Completed"),
                                                                 A.is_("item()?['%s']%s" % (A.f("EelpTaskState"), "?['Value']" if A.kind == "sharepoint" else ""), "EelpTaskState", "Cancelled"))},
         "runAfter": {"Get_Request_Tasks": ["Succeeded"]}}
    loop["Filter_Open_Tasks"] = q
    c = loop["Condition_All_Tasks_Done"]
    c["runAfter"] = {"Filter_Open_Tasks": ["Succeeded"]}
    c["expression"] = "@and(greater(length(%s), 0), equals(length(body('Filter_Open_Tasks')), 0))" % A.items("Get_Request_Tasks")
    trig = {"type": "Recurrence", "recurrence": {"frequency": "Minute", "interval": 30}, "runtimeConfiguration": {"concurrency": {"runs": 1}}}
    return wrap(A, "EELP Operations Maintenance", "Every 30 minutes: sends 3 day approval reminders, flags approvals recorded outside the approval process, refreshes the Operations Counters list, completes onboarding requests whose tasks are all closed, "
                "redacts visitor personal data after the retention date and deletes closed approval tasks older than 180 days to bound unique permission scopes.", trig, main, trigger_name="Every_30_minutes")
