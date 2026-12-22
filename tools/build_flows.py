"""Generates the Power Automate cloud flow definitions for both data sources.

flow/*.json            SharePoint variant (default)
flow/dataverse/*.json  Dataverse variant (same action names, same approvals, Dataverse connector)
One builder writes both through an adapter, so the business logic cannot drift between variants."""
import json, os
from schema import *

RETRY = {"type": "exponential", "count": 4, "interval": "PT10S", "minimumInterval": "PT5S", "maximumInterval": "PT1H"}
APPROVAL_RUNS = 25  # approval flows wait up to 21 days per run; serialising them would queue every other request behind one decision
NO_RETRY = {"type": "none"}
APPROVAL_TIMEOUT, REMINDER_DAYS = "P7D", 3


def env_display(sn):
    return [e for e in ENV_VARS if e[0] == sn][0][1]


def P(sn):  # raw parameter expression
    return "parameters('%s (%s)')" % (env_display(sn), sn)


def at(x):  # whole-value expression
    return "@" + x


def i(x):  # string interpolation
    return "@{" + x + "}"


def conn(c, op, params, retry=RETRY, kind="OpenApiConnection"):
    return {"type": kind, "inputs": {"retryPolicy": retry, "host": {"connectionName": c, "operationId": op,
            "apiId": "/providers/Microsoft.PowerApps/apis/" + c}, "parameters": params, "authentication": "@parameters('$authentication')"}}


APPROVAL_PREFIX = "WebhookApprovalCreationInput/"  # parameter prefix of StartAndWaitForAnApproval as exported by Power Automate


def start_approval(fields):
    """Start and wait for an approval: a webhook action (the run waits for the callback), never retried."""
    params = {"approvalType": "Basic"}
    params.update({APPROVAL_PREFIX + k: v for k, v in fields.items()})
    return conn("shared_approvals", "StartAndWaitForAnApproval", params, retry=NO_RETRY, kind="OpenApiConnectionWebhook")


EMPTY_ARRAY = "json('[]')"  # empty array literal; createArray() with no argument is not used
COPY_EXCLUDED = {"EelpAppliedKeys"}  # multiline ledger history: written only by Update_Balance, never copied into another write


def required_fields(title):
    """Fields the SharePoint PatchItem and PostItem operations require for list `title`: Title and every required column."""
    return [f for f in required_columns(title) if f not in COPY_EXCLUDED]


TRIGGER = None  # update() source: the trigger item (only valid when the target list is the trigger list)


def src_action(action, first=False):
    """update() source: the item returned by a Get item / Get items action on the target list."""
    return ("action", action, first)


def src_loop(expr):
    """update() source: the current loop item, e.g. items('Apply_to_each_Reminder')."""
    return ("loop", expr)


EXPLICIT = ("explicit",)  # update() source: the caller writes every required field itself


def mail(to, subject, body, high=False):
    return conn("shared_office365", "SendEmailV2", {"emailMessage/To": to, "emailMessage/Subject": subject, "emailMessage/Body": body,
                                                     "emailMessage/Importance": "High" if high else "Normal"})


def manager_v2(email_raw):
    return conn("shared_office365users", "Manager_V2", {"id": i(email_raw)})


def setvar(name, value):
    return {"type": "SetVariable", "inputs": {"name": name, "value": value}}


def appendvar(name, value):
    return {"type": "AppendToStringVariable", "inputs": {"name": name, "value": value}}


def compose(v):
    return {"type": "Compose", "inputs": v}


def terminate(status, msg=None):
    t = {"type": "Terminate", "inputs": {"runStatus": status}}
    if msg and status == "Failed":
        t["inputs"]["runError"] = {"code": "EELP_PROCESSING_FAILED", "message": msg}
    return t


def cond(expr, yes, no=None):
    return {"type": "If", "expression": expr, "actions": yes, "else": {"actions": no or {}}}


def scope(actions):
    return {"type": "Scope", "actions": actions}


def chain(pairs, first_after=None):
    """Ordered (name, action) pairs -> dict with sequential runAfter (Succeeded)."""
    out, prev = {}, None
    for n, a in pairs:
        a = dict(a)
        if prev is None:
            a["runAfter"] = first_after or {}
        else:
            a["runAfter"] = {prev: ["Succeeded"]}
        out[n] = a
        prev = n
    return out


def after(a, deps):
    a = dict(a)
    a["runAfter"] = deps
    return a


# ================================================================== adapters
class SP:
    kind = "sharepoint"

    def site(self):
        return at(P("eelp_SiteUrl"))

    def table(self, title):
        return at(P("eelp_List" + title.replace(" ", "")))

    def op(self, op, **params):
        return conn("shared_sharepointonline", op, params)

    # ---- reading
    def f(self, field):
        return field

    def t(self, field):
        return "triggerOutputs()?['body/%s']" % field

    def tc(self, field):
        return "triggerOutputs()?['body/%s/Value']" % field

    def tid(self, title):
        return "triggerOutputs()?['body/ID']"

    def o(self, action, field, first=False):
        base = "first(body('%s')?['value'])" % action if first else "body('%s')" % action
        return "%s?['%s']" % (base, field)

    def oc(self, action, field, first=False):
        return self.o(action, field, first) + "?['Value']"

    def oid(self, action, title, first=False):
        return self.o(action, "ID", first)

    def items(self, action):
        return "body('%s')?['value']" % action

    def lit(self, field, label):
        return "'%s'" % label

    def is_(self, raw, field, label):
        return "equals(%s, '%s')" % (raw, label)

    def author_actions(self, title):
        return []

    def author_email(self, title):
        return "triggerOutputs()?['body/Author/Email']"

    # ---- writing
    def pairs(self, title, pairs):
        p = {}
        for fld, kind, val in pairs:
            if kind == "c":
                p["item/%s/Value" % fld] = val
            elif kind == "cx":
                p["item/%s/Value" % fld] = i(val)
            else:
                p["item/%s" % fld] = val
        return p

    def odata(self, title, parts):
        out = []
        for fld, kind, val in parts:
            if kind == "s":
                out.append("%s eq '%s'" % (fld, i(val)))
            elif kind == "n":
                out.append("%s eq %s" % (fld, i(val)))
            elif kind == "c":
                out.append("%s eq '%s'" % (fld, val))
            elif kind == "b":
                out.append("%s eq %d" % (fld, 1 if val else 0))
        return " and ".join(out)

    def get_items(self, title, parts, top=1):
        return self.op("GetItems", dataset=self.site(), table=self.table(title), **{"$filter": self.odata(title, parts), "$top": top})

    def get_item(self, title, id_raw):
        return self.op("GetItem", dataset=self.site(), table=self.table(title), id=at(id_raw))

    def create(self, title, pairs):
        return self.op("PostItem", dataset=self.site(), table=self.table(title), **self.pairs(title, self.complete(title, pairs, EXPLICIT)))

    trigger_list = None  # set by each list-triggered builder; TRIGGER sources are only valid for this list

    def current(self, title, field, src):
        """Raw expression for the current value of `field` on the target item, read from `src`."""
        choice = FIELDS.get(field, {}).get("t") == "Choice"
        if src is TRIGGER:
            if title != self.trigger_list:
                raise ValueError("%s: a trigger source is only valid for the trigger list %s" % (title, self.trigger_list))
            return self.tc(field) if choice else self.t(field)
        if src[0] == "action":
            return self.oc(src[1], field, src[2]) if choice else self.o(src[1], field, src[2])
        if src[0] == "loop":
            return "%s?['%s']%s" % (src[1], field, "?['Value']" if choice else "")
        raise ValueError("%s: required field %s is neither written nor available from the source" % (title, field))

    def complete(self, title, pairs, src):
        """Adds Title and every required field that `pairs` does not write, with the value read from `src`."""
        written = {f for f, _, _ in pairs}
        extra = []
        for f in required_fields(title):
            if f in written:
                continue
            raw = self.current(title, f, src)
            extra.append((f, "cx", raw) if FIELDS.get(f, {}).get("t") == "Choice" else (f, "v", at(raw)))
        return list(pairs) + extra

    def update(self, title, id_raw, pairs, src=TRIGGER):
        return self.op("PatchItem", dataset=self.site(), table=self.table(title), id=at(id_raw), **self.pairs(title, self.complete(title, pairs, src)))

    def delete(self, title, id_raw):
        return self.op("DeleteItem", dataset=self.site(), table=self.table(title), id=at(id_raw))

    def attachments(self, title, id_raw):
        return self.op("GetItemAttachments", dataset=self.site(), table=self.table(title), itemId=at(id_raw))

    def attachment_count(self, action):
        return "length(body('%s'))" % action

    def http(self, method, uri, body=None):
        p = {"dataset": self.site(), "parameters/method": method, "parameters/uri": uri,
             "parameters/headers": {"Accept": "application/json;odata=nometadata", "Content-Type": "application/json;odata=nometadata"}}
        if body is not None:
            p["parameters/body"] = body
        return self.op("HttpRequest", **p)

    def grant(self, prefix, title, id_raw, email_raw, role):
        """Unique item permission: copy list permissions, then add the principal with the role."""
        roledef = {"Read": 1073741826, "Contribute": 1073741827}[role]
        lst = "_api/web/lists/getbytitle('%s')" % i(P("eelp_List" + title.replace(" ", "")))
        return [
            ("Ensure_%s_User" % prefix, self.http("POST", "_api/web/ensureuser", '{"logonName": "i:0#.f|membership|%s"}' % i(email_raw))),
            ("Break_%s_Inheritance" % prefix, self.http("POST", "%s/items(%s)/breakroleinheritance(copyRoleAssignments=true,clearSubscopes=true)" % (lst, i(id_raw)))),
            ("Grant_%s_Access" % prefix, self.http("POST", "%s/items(%s)/roleassignments/addroleassignment(principalid=%s,roledefid=%d)" % (lst, i(id_raw), i("body('Ensure_%s_User')?['Id']" % prefix), roledef))),
        ]

    def trigger_changed(self, title, condition, created_only=False, runs=1):
        self.trigger_list = title
        t = self.op("GetOnNewItems" if created_only else "GetOnChangedItems", dataset=self.site(), table=self.table(title))
        t["recurrence"] = {"frequency": "Minute", "interval": 1}
        t["splitOn"] = "@triggerOutputs()?['body/value']"
        t["runtimeConfiguration"] = {"concurrency": {"runs": runs}}
        t["conditions"] = [{"expression": condition}]
        return t

    def set_document_url(self, title, id_raw, url_raw, desc_raw):
        lst = "_api/web/lists/getbytitle('%s')" % i(P("eelp_List" + title.replace(" ", "")))
        return self.http("POST", "%s/items(%s)/validateUpdateListItem" % (lst, i(id_raw)),
                         '{"formValues": [{"FieldName": "EelpDocumentUrl", "FieldValue": "%s, %s"}]}' % (i(url_raw), i(desc_raw)))


class DV(SP):
    kind = "dataverse"

    def ent(self, title):
        return dv_entity(title)

    def eset(self, title):
        e = dv_entity(title)
        return e[:-1] + "ies" if e.endswith("y") else e + "s"

    def op(self, op, **params):
        return conn("shared_commondataserviceforapps", op, params)

    def f(self, field):
        return "eelp_name" if field == "Title" else dv_logical(field)

    def t(self, field):
        return "triggerOutputs()?['body/%s']" % self.f(field)

    def tc(self, field):
        return self.t(field)

    def tid(self, title):
        return "triggerOutputs()?['body/%sid']" % self.ent(title)

    def o(self, action, field, first=False):
        base = "first(body('%s')?['value'])" % action if first else "body('%s')" % action
        return "%s?['%s']" % (base, self.f(field) if field != "ID" else field)

    def oc(self, action, field, first=False):
        return self.o(action, field, first)

    def oid(self, action, title, first=False):
        base = "first(body('%s')?['value'])" % action if first else "body('%s')" % action
        return "%s?['%sid']" % (base, self.ent(title))

    def lit(self, field, label):
        return str(option_value(field, label))

    def is_(self, raw, field, label):
        return "equals(%s, %d)" % (raw, option_value(field, label))

    def author_actions(self, title):
        return [("Get_Creator", self.op("GetItem", entityName="systemusers", recordId=at("triggerOutputs()?['body/_createdby_value']")))]

    def author_email(self, title):
        return "body('Get_Creator')?['internalemailaddress']"

    def label_to_value(self, field, raw):
        expr = "0"
        for lab in reversed(FIELDS[field]["c"]):
            expr = "if(equals(%s, '%s'), %d, %s)" % (raw, lab, option_value(field, lab), expr)
        return expr

    def pairs(self, title, pairs):
        p = {}
        for fld, kind, val in pairs:
            key = "item/" + self.f(fld)
            if kind == "c":
                p[key] = option_value(fld, val)
            elif kind == "cx":
                p[key] = at(self.label_to_value(fld, val))
            else:
                p[key] = val
        return p

    def odata(self, title, parts):
        out = []
        for fld, kind, val in parts:
            f = self.f(fld)
            if kind == "s":
                out.append("%s eq '%s'" % (f, i(val)))
            elif kind == "n":
                out.append("%s eq %s" % (f, i(val)))
            elif kind == "c":
                out.append("%s eq %d" % (f, option_value(fld, val)))
            elif kind == "b":
                out.append("%s eq %s" % (f, "true" if val else "false"))
        return " and ".join(out)

    def get_items(self, title, parts, top=1):
        return self.op("ListRecords", entityName=self.eset(title), **{"$filter": self.odata(title, parts), "$top": top})

    def get_item(self, title, id_raw):
        return self.op("GetItem", entityName=self.eset(title), recordId=at(id_raw))

    def create(self, title, pairs):
        return self.op("CreateRecord", entityName=self.eset(title), **self.pairs(title, pairs))

    def update(self, title, id_raw, pairs, src=TRIGGER):
        # UpdateRecord changes only the columns it names; Dataverse has no required-parameter rule, so src is not used
        return self.op("UpdateRecord", entityName=self.eset(title), recordId=at(id_raw), **self.pairs(title, pairs))

    def delete(self, title, id_raw):
        return self.op("DeleteRecord", entityName=self.eset(title), recordId=at(id_raw))

    def attachments(self, title, id_raw):
        col = "eelp_" + DV_FILE_COLUMNS[title][0]
        return self.op("GetItem", entityName=self.eset(title), recordId=at(id_raw), **{"$select": col + "_name"})

    def attachment_count(self, action):
        return "if(empty(body('%s')?['%s']), 0, 1)" % (action, "eelp_receipt_name")

    def grant(self, prefix, title, id_raw, email_raw, role):
        """Dataverse: the row is assigned to the user; role privileges at Basic level then grant access."""
        return [
            ("Ensure_%s_User" % prefix, self.op("ListRecords", entityName="systemusers", **{"$filter": "internalemailaddress eq '%s'" % i(email_raw), "$top": 1})),
            ("Break_%s_Inheritance" % prefix, compose("Dataverse rows have no inherited permissions; ownership is assigned instead.")),
            ("Grant_%s_Access" % prefix, self.op("UpdateRecord", entityName=self.eset(title), recordId=at(id_raw),
                                                 **{"item/ownerid": "systemusers(%s)" % i("first(body('Ensure_%s_User')?['value'])?['systemuserid']" % prefix)})),
        ]

    def trigger_changed(self, title, condition, created_only=False, runs=1):
        self.trigger_list = title
        t = conn("shared_commondataserviceforapps", "SubscribeWebhookTrigger", {
            "subscriptionRequest/message": 1 if created_only else 4, "subscriptionRequest/entityname": self.ent(title), "subscriptionRequest/scope": 4,
            "subscriptionRequest/runas": 3})
        t["runtimeConfiguration"] = {"concurrency": {"runs": runs}}
        t["conditions"] = [{"expression": condition}]
        return t

    def set_document_url(self, title, id_raw, url_raw, desc_raw):
        return self.update(title, id_raw, [("EelpDocumentUrl", "v", i(url_raw))], EXPLICIT)


# ================================================================== shared blocks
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


def approval_stage(A, key, module, stage, title, details, ref_raw, submitter_raw, summary, link_raw, reminder_subject):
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
    ok = ["@equals(%s, toLower(coalesce(%s, '')))" % (directory, recorded_raw), "@not(equals(%s, toLower(coalesce(%s, ''))))" % (directory, requester_raw)]
    expr = {"and": [{"equals": [ok[0], True]}, {"equals": [ok[1], True]}] + ([{"equals": [extra_ok, True]}] if extra_ok else [])}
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
            "<p>Create the request again in EELP Workplace; a new reference is generated. EELP Administrators have been informed.</p>" % (i(ref_raw), title), high=True)),
        ("Stop_Duplicate_Reference", terminate("Succeeded")),
    ])
    return [
        (found, A.get_items(title, [("Title", "s", ref_raw)], top=2)),
        ("Condition_Reference_Duplicate", cond({"greater": ["@length(%s)" % A.items(found), 1]}, stop)),
    ]


def escalation(A, key_from, module, title, details, ref_raw, submitter_raw, summary, link_raw, stage_field, id_raw):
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
        ("Stage_Escalation", approval_stage(A, "Escalation", module, "Escalation", "Escalated: " + details[0], details[1], ref_raw, submitter_raw, summary, link_raw,
                                            "Reminder: escalated decision outstanding on %s" % i(ref_raw))),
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


# ================================================================== flows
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
        ("Condition_Deduction_Required", cond({"equals": ["@%s" % unpaid, False]}, deduct)),
        ("Update_Request_Approved", A.update(T, ID, decided("Approved"), src_action("Get_Current_Request"))),
        ("Send_Approved_Email", mail(i(EMP), "Leave request approved: %s" % i(REF),
            "<p>Your request %s (%s) has been approved by %s.</p><p>Decision comment: %s</p><p>Your leave balance is updated automatically; the new balance appears in EELP Workplace within a few minutes.</p>"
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
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Leave", "Manager", details[0], details[1], REF, EMP, summary, app_link(REF),
                                                       "Reminder: leave request %s awaits your decision" % i(REF)), {"Condition_Balance_Sufficient": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Manager", "Leave", T, details, REF, EMP, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    submission["Apply_Outcome"] = after(scope(outcome), {"Condition_Escalate": ["Succeeded"]})
    reversal = chain([
        ("Get_Posted_Deduction", A.get_items("Leave Balance Transactions", [("EelpIdempotencyKey", "s", key)])),
        ("Get_Existing_Reversal", A.get_items("Leave Balance Transactions", [("EelpIdempotencyKey", "s", rkey)])),
        ("Condition_Reversal_Required", cond({"and": [
            {"greater": ["@length(%s)" % A.items("Get_Posted_Deduction"), 0]}, {"equals": ["@length(%s)" % A.items("Get_Existing_Reversal"), 0]},
            {"equals": ["@" + A.is_(A.oc("Get_Posted_Deduction", "EelpTransactionStatus", True), "EelpTransactionStatus", "Rejected"), False]}]}, chain([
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


def build_expense(A):
    T = "Expense Claims"
    ID, REF, EMP = A.tid(T), A.t("Title"), A.t("EelpEmployeeEmail")
    trig = A.trigger_changed(T, stage_guard(A, "EelpExpenseStatus", "Submitted"), runs=APPROVAL_RUNS)
    amount = "float(%s)" % A.t("EelpAmount")
    cur = A.tc("EelpCurrencyCode") if A.kind == "sharepoint" else "triggerOutputs()?['body/eelp_currencycode@OData.Community.Display.V1.FormattedValue']"
    money = "%s %s" % (i("formatNumber(%s, if(equals(%s, 'IDR'), '#,##0', '#,##0.00'), 'en-US')" % (amount, cur)), i(cur))
    summary = "Expense claim of %s" % money
    details = ("Expense claim %s from %s, %s" % (i(REF), i(EMP), money),
               "**Claim:** %s  \n**Employee:** %s  \n**Amount:** %s  \n**Expense date:** %s  \n**Business justification:** %s  \n**Receipt:** attached to the claim in EELP Workplace"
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
            "<p>Claim %s (%s) was returned to draft because no receipt is attached. Claims above %s %s require a PDF, JPG or PNG receipt. Attach it in EELP Workplace and submit the claim again.</p>" % (i(REF), money, i(receipt_th), i(cur)))),
        ("Stop_Missing_Receipt", terminate("Succeeded")),
    ])), {"Get_Receipts": ["Succeeded"]})
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Expense", "Manager", details[0], details[1], REF, EMP, summary, app_link(REF),
                                                       "Reminder: expense claim %s awaits your decision" % i(REF)), {"Condition_Receipt_Present": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Manager", "Expense", T, details, REF, EMP, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    finance = chain([
        ("Get_Receipts_Before_Finance", A.attachments(T, ID)),
        ("Condition_Receipt_For_Finance", cond({"greater": ["@" + A.attachment_count("Get_Receipts_Before_Finance"), 0]}, chain([
            ("Get_Claim_Before_Finance_Review", A.get_item(T, ID)),
            ("Mark_Finance_Review", A.update(T, ID, [("EelpFlowStage", "c", "Finance Review")], src_action("Get_Claim_Before_Finance_Review"))),
            ("Set_Finance_Approver", setvar("varApprover", at("toLower(%s)" % P("eelp_FinanceApprovers")))),
            ("Set_Finance_Login", setvar("varApproverLogin", at("toLower(%s)" % P("eelp_FinanceApprovers")))),
            ("Stage_Finance", approval_stage(A, "Finance", "Expense", "Finance", "Finance review: " + details[0], details[1], REF, EMP, summary, app_link(REF),
                                             "Reminder: Finance review outstanding on %s" % i(REF))),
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
                                          "coalesce(first(body('Find_File_For_Approver')?['value'])?['{Link}'], %s)" % app_link(REF),
                                          "Reminder: document %s awaits your decision" % i(REF))),
        ("Condition_Escalate", escalation(A, "Approver", "Document", T, details, REF, SUB, summary, app_link(REF), "EelpFlowStage", ID)),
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
        ("Update_Request_Approved", A.update(T, ID, decided("Approved"))),
        ("Get_Existing_Tasks", A.get_items("Onboarding Tasks", [("EelpRequestRef", "s", REF)])),
        ("Condition_Tasks_Missing", cond({"equals": ["@length(%s)" % A.items("Get_Existing_Tasks"), 0]}, chain([
            ("Compose_Task_Templates", comp), ("Apply_to_each_Task", foreach)]))),
        ("Send_Approved_Notification", mail("%s;%s" % (i(HM), i(P("eelp_HumanResourcesMailbox"))), "Onboarding approved: %s" % i(A.t("EelpEmployeeName")),
            "<p>%s is approved by %s.</p><p>Five onboarding tasks are assigned to IT, Human Resources, Facilities and the hiring manager.</p>" % (summary, i("variables('varDecisionBy')")))),
    ])
    rejected = chain([
        ("Update_Request_Rejected", A.update(T, ID, decided("Rejected"))),
        ("Send_Rejected_Notification", mail("%s;%s" % (i(HM), i(P("eelp_HumanResourcesMailbox"))), "Onboarding not approved: %s" % i(A.t("EelpEmployeeName")),
            "<p>%s was not approved by %s.</p><p>Decision comment: %s</p>" % (summary, i("variables('varDecisionBy')"), i("variables('varDecisionComment')")))),
    ])
    expired = chain([
        ("Update_Request_Error", A.update(T, ID, [("EelpRequestStatus", "c", "Error"), ("EelpFlowStage", "c", "Finalized"),
                                                   ("EelpAuditNote", "v", "%sNo decision within 14 days." % i("variables('varAuditNote')"))])),
        ("Notify_HR_Expired", mail(at(P("eelp_HumanResourcesMailbox")), "EELP: onboarding request %s has no decision" % i(REF), "<p>%s received no decision within 14 days.</p>" % summary)),
    ])
    submission = chain([("Mark_In_Review", A.update(T, ID, [("EelpFlowStage", "c", "In Review"), ("EelpCorrelationId", "v", i(RUN))]))]
                       + duplicate_reference_check(A, T, REF, HM, "EelpRequestStatus", "EelpFlowStage", ID) + A.author_actions(T) + mc_first)
    submission["Handle_No_Manager"] = after(no_mgr, {"Get_Directory_Manager": ["Failed"]})
    submission["Condition_Manager_Matches"] = after(mc_cond, {"Get_Directory_Manager": ["Succeeded"]})
    submission["Stage_Manager"] = after(approval_stage(A, "Manager", "Onboarding", "Manager", details[0], details[1], REF, HM, summary, app_link(REF),
                                                       "Reminder: onboarding request %s awaits your decision" % i(REF)), {"Condition_Manager_Matches": ["Succeeded"]})
    submission["Condition_Escalate"] = after(escalation(A, "Manager", "Onboarding", T, details, REF, HM, summary, app_link(REF), "EelpFlowStage", ID), {"Stage_Manager": ["Succeeded"]})
    submission["Condition_Outcome_Approved"] = after(cond({"equals": ["@variables('varOutcome')", "Approve"]}, approved, {
        "Condition_Outcome_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]}, rejected, expired)}), {"Condition_Escalate": ["Succeeded"]})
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
        ("Stage_Host", approval_stage(A, "Host", "Visitor", "Host", details[0], details[1], ref, A.author_email(T), summary, app_link(ref),
                                      "Reminder: visitor %s awaits your confirmation" % i(A.t("Title")))),
        ("Condition_Host_Approved", cond({"equals": ["@variables('varOutcome')", "Approve"]},
            {"Update_Visit_Expected": A.update(T, ID, decided("Expected", i("variables('varAuditNote')")))},
            {"Condition_Host_Rejected": cond({"equals": ["@variables('varOutcome')", "Reject"]},
                {"Update_Visit_Rejected": A.update(T, ID, decided("Rejected", i("variables('varAuditNote')")))},
                {"Update_Visit_Cancelled": A.update(T, ID, [("EelpVisitorStatus", "c", "Cancelled"), ("EelpFlowStage", "c", "Finalized"),
                                                            ("EelpAuditNote", "v", "%sThe host did not confirm the visit within 7 days." % i("variables('varAuditNote')"))])})})),
        ("Notify_Registrant", mail(i(A.author_email(T)), "Visitor registration %s: %s" % (i(A.t("Title")), i("variables('varOutcome')")),
            "<p>The host decision on the visit by %s on %s is recorded in EELP Workplace.</p>" % (i(A.t("Title")), i(A.t("EelpVisitDate"))))),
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


def build_asset(A):
    T, AS = "Asset Assignments", "Assets"
    ID = A.tid(T)
    st = A.tc("EelpAssignmentStatus")
    corr_empty = "empty(coalesce(%s, ''))" % A.t("EelpCorrelationId")
    trig = A.trigger_changed(T, "@and(not(%s), or(%s, not(%s)))" % (A.is_(st, "EelpAssignmentStatus", "Error"), corr_empty, A.is_(st, "EelpAssignmentStatus", "Active")))
    target = "if(%s, 'Assigned', if(%s, 'Available', 'Retired'))" % (A.is_(st, "EelpAssignmentStatus", "Active"), A.is_(st, "EelpAssignmentStatus", "Returned"))
    asset_status = A.oc("Get_Asset", "EelpAssetStatus", True)
    asset_id = A.oid("Get_Asset", AS, True)
    conflict = {"and": [{"equals": ["@" + A.is_(st, "EelpAssignmentStatus", "Active"), True]},
                        {"greater": ["@length(%s)" % A.items("Get_Active_Assignments"), 1]}]}
    flag = lambda note: [("EelpAssignmentStatus", "c", "Error"), ("EelpAuditNote", "v", note), ("EelpCorrelationId", "v", i(RUN))]
    sync = chain([
        ("Get_Active_Assignments", A.get_items(T, [("EelpAssetTag", "s", A.t("EelpAssetTag")), ("EelpAssignmentStatus", "c", "Active")], top=5)),
        ("Condition_Already_Assigned", cond(conflict, {"Flag_Double_Assignment": A.update(T, ID, flag("Asset %s already has an active assignment. Return it before assigning it again." % i(A.t("EelpAssetTag"))))}, chain([
            ("Compose_Target_Status", compose(at(target))),
            ("Condition_Status_Differs", cond({"not": {"equals": ["@" + ("coalesce(%s, '')" % asset_status if A.kind == "sharepoint" else asset_status),
                                                                  "@" + ("outputs('Compose_Target_Status')" if A.kind == "sharepoint" else A.label_to_value("EelpAssetStatus", "outputs('Compose_Target_Status')"))]}},
                {"Update_Asset_Status": A.update(AS, asset_id, [("EelpAssetStatus", "cx", "outputs('Compose_Target_Status')")], src_action("Get_Asset", True))})),
            ("Condition_First_Processing", cond("@" + corr_empty, chain(A.grant("Assignee", T, ID, A.t("EelpAssigneeEmail"), "Read") + [
                ("Stamp_Assignment", A.update(T, ID, [("EelpCorrelationId", "v", i(RUN))])),
                ("Send_Assignment_Email", mail(i(A.t("EelpAssigneeEmail")), "Asset assigned to you: %s" % i(A.t("EelpAssetTag")),
                    "<p>Asset %s is recorded as assigned to you from %s. Review it under My assets in EELP Workplace.</p>" % (i(A.t("EelpAssetTag")), i(A.t("EelpAssignedDate"))))),
            ]))),
        ]))),
    ])
    main = chain([
        ("Get_Asset", A.get_items(AS, [("Title", "s", A.t("EelpAssetTag"))])),
        ("Condition_Asset_Found", cond({"greater": ["@length(%s)" % A.items("Get_Asset"), 0]}, sync,
            {"Flag_Unknown_Asset": A.update(T, ID, flag("Asset tag %s does not exist in the asset register." % i(A.t("EelpAssetTag"))))})),
    ])
    return wrap(A, "EELP Asset Status Sync", "Keeps the asset register status aligned with assignments (Active to Assigned, Returned to Available, Lost to Retired), "
                "blocks double assignment and grants the assignee read access to their assignment.", trig, main, catch_scope(A, T, "EelpAssignmentStatus", "Error", ID))


def pa_trigger(props, required):
    sch = {"type": "object", "properties": {}, "required": required}
    for name, kind, desc in props:
        if kind == "file":
            sch["properties"][name] = {"title": name, "type": "object", "x-ms-dynamically-added": True, "description": desc, "x-ms-content-hint": "FILE",
                                       "properties": {"name": {"type": "string"}, "contentBytes": {"type": "string", "format": "byte"}}}
        else:
            sch["properties"][name] = {"title": name, "type": "string", "x-ms-dynamically-added": True, "description": desc, "x-ms-content-hint": "TEXT"}
    return {"type": "Request", "kind": "PowerAppV2", "inputs": {"schema": sch}}


def respond(body):
    sch = {"type": "object", "properties": {k: {"title": k, "x-ms-dynamically-added": True, "type": "string"} for k in body}}
    return {"type": "Response", "kind": "PowerApp", "inputs": {"statusCode": 200, "body": body, "schema": sch}}


CALLER = "toLower(triggerOutputs()?['headers']?['x-ms-user-email'])"


def build_context(A):
    groups = [("Is_HR", G_HR), ("Is_Finance", G_FIN), ("Is_Administrator", G_ADM), ("Is_Manager", G_MGR)]
    acts = []
    for n, g in groups:
        if A.kind == "sharepoint":
            acts.append(("Check_" + n, A.http("GET", "_api/web/sitegroups/getbyname('%s')/users?$filter=Email eq '%s' or LoginName eq 'i:0#.f|membership|%s'&$select=Email" % (g, i(CALLER), i(CALLER)))))
        else:
            acts.append(("Check_" + n, A.op("ListRecords", entityName="systemusers", **{"$filter": "internalemailaddress eq '%s'" % i(CALLER),
                                                                                         "$expand": "systemuserroles_association($select=name;$filter=name eq '%s')" % ROLE_NAME[g], "$top": 1})))
    def member(n):
        if A.kind == "sharepoint":
            return "if(greater(length(body('Check_%s')?['value']), 0), 'true', 'false')" % n
        return "if(greater(length(coalesce(first(body('Check_%s')?['value'])?['systemuserroles_association'], %s)), 0), 'true', 'false')" % (n, EMPTY_ARRAY)
    body = {"hrmailbox": at(P("eelp_HumanResourcesMailbox")), "approvalscenterurl": at(P("eelp_ApprovalsCenterUrl")),
            "expensethresholds": at(P("eelp_ExpenseThresholds")),
            "maxattachmentmegabytes": at("string(%s)" % P("eelp_MaxAttachmentMegabytes")),
            "ishr": at(member("Is_HR")), "isfinance": at(member("Is_Finance")), "isadministrator": at(member("Is_Administrator")), "ismanager": at(member("Is_Manager"))}
    main = chain(acts + [("Respond_Context", respond(body))])
    fail = respond({"hrmailbox": at(P("eelp_HumanResourcesMailbox")), "approvalscenterurl": at(P("eelp_ApprovalsCenterUrl")), "expensethresholds": at(P("eelp_ExpenseThresholds")),
                    "maxattachmentmegabytes": at("string(%s)" % P("eelp_MaxAttachmentMegabytes")),
                    "ishr": "false", "isfinance": "false", "isadministrator": "false", "ismanager": "false"})
    return wrap(A, "EELP Get User Context", "Called by EELP Workplace at start. Returns configuration from environment variables and the caller's EELP group membership. "
                "The app uses the result only to show or hide screens; data access is enforced by list permissions and security roles.",
                pa_trigger([], []), main, response_failure=fail, trigger_name="manual")


ROLE_NAME = {G_EMP: "EELP Employee", G_MGR: "EELP Manager", G_HR: "EELP HR", G_FIN: "EELP Finance", G_ADM: "EELP Administrator"}
ATTACH_TARGETS = {"Leave Requests": ("EelpEmployeeEmail", "EelpLeaveStatus"), "Expense Claims": ("EelpEmployeeEmail", "EelpExpenseStatus")}


def build_attach(A):
    """Power Apps flow: validates and stores one file on a Draft request owned by the caller."""
    tb = "triggerBody()"
    name, content, target, rid = "%s?['file']?['name']" % tb, "%s?['file']?['contentBytes']" % tb, "%s?['text']" % tb, "%s?['text_1']" % tb
    ext = "toLower(last(split(%s, '.')))" % name
    size_mb = "div(mul(float(length(%s)), 3), 4194304.0)" % content
    ok_type = "or(%s)" % ", ".join("equals(%s, '%s')" % (ext, x) for x in RECEIPT_TYPES)
    branches = {}
    prev = None
    for T, (owner, status) in ATTACH_TARGETS.items():
        key = T.replace(" ", "")
        owner_ok = "and(equals(toLower(coalesce(%s, '')), %s), %s)" % (A.o("Get_%s_Item" % key, owner), CALLER, A.is_(A.oc("Get_%s_Item" % key, status), status, "Draft"))
        if A.kind == "sharepoint":
            store = A.op("CreateAttachment", dataset=A.site(), table=A.table(T), itemId=at(rid), displayName=i(name), body=at("base64ToBinary(%s)" % content))
        else:
            store = A.op("UpdateEntityFileImageFieldContent", entityName=A.eset(T), recordId=at(rid), fileImageFieldName="eelp_" + DV_FILE_COLUMNS[T][0],
                         item=at("base64ToBinary(%s)" % content), **{"x-ms-file-name": i(name)})
        branches[T] = chain([
            ("Get_%s_Item" % key, A.get_item(T, rid)),
            ("Condition_%s_Owner" % key, cond("@" + owner_ok, chain([("Store_%s_File" % key, store), ("Respond_%s_Stored" % key, respond({"status": "Stored", "message": "The file was attached."}))]),
                                              {"Respond_%s_Denied" % key: respond({"status": "Denied", "message": "Files can be added only to your own draft requests."})})),
        ])
    sw = {"type": "Switch", "expression": "@" + target, "cases": {T.replace(" ", ""): {"case": T, "actions": acts} for T, acts in branches.items()},
          "default": {"actions": {"Respond_Unknown_Target": respond({"status": "Denied", "message": "The request type is not supported."})}}}
    main = {"Condition_File_Valid": {"type": "If", "runAfter": {}, "expression": "@and(%s, lessOrEquals(%s, float(%s)))" % (ok_type, size_mb, P("eelp_MaxAttachmentMegabytes")),
                                     "actions": {"Switch_Target": sw},
                                     "else": {"actions": {"Respond_Invalid_File": respond({"status": "Rejected", "message": "Only PDF, JPG and PNG files up to %s MB are accepted." % i(P("eelp_MaxAttachmentMegabytes"))})}}}}
    return wrap(A, "EELP Attach File", "Called by EELP Workplace. Accepts one PDF, JPG or PNG file within the size limit and stores it on a draft request owned by the caller.",
                pa_trigger([("text", "text", "Target list: Leave Requests or Expense Claims"), ("text_1", "text", "Item identifier"), ("file", "file", "File to attach")], ["text", "text_1", "file"]),
                main, response_failure=respond({"status": "Error", "message": "The file could not be stored. Try again or contact the EELP Administrators group."}), trigger_name="manual")


def build_submit_document(A):
    """Power Apps flow: stores the document in the department folder (or file column), links it and submits the approval."""
    T = "Document Approvals"
    tb = "triggerBody()"
    rid, name, content = "%s?['text']" % tb, "%s?['file']?['name']" % tb, "%s?['file']?['contentBytes']" % tb
    ext = "toLower(last(split(%s, '.')))" % name
    ok_type = "or(%s)" % ", ".join("equals(%s, '%s')" % (ext, x) for x in ["pdf", "docx", "xlsx", "pptx"])
    item = "Get_Request"
    dept = A.oc(item, "EelpDepartment") if A.kind == "sharepoint" else "body('Get_Request')?['eelp_department@OData.Community.Display.V1.FormattedValue']"
    ref = A.o(item, "EelpRequestRef")
    fname = "concat(%s, '-', %s)" % (ref, name)
    owner_ok = "and(equals(toLower(coalesce(%s, '')), %s), %s)" % (A.o(item, "EelpSubmitterEmail"), CALLER, A.is_(A.oc(item, "EelpApprovalStatus"), "EelpApprovalStatus", "Draft"))
    if A.kind == "sharepoint":
        store = [
            ("Create_Department_File", A.op("CreateFile", dataset=A.site(), folderPath=i("concat('/', '%s', '/', %s)" % (LIBRARY["url"], dept)), name=i(fname), body=at("base64ToBinary(%s)" % content))),
            ("Update_File_Properties", A.op("PatchFileItem", dataset=A.site(), table=at(P("eelp_LibraryOnboardingDocuments")), id=at("body('Create_Department_File')?['ItemId']"),
                                            **{"item/EelpDepartment/Value": i(dept), "item/EelpDocumentCategory/Value": "Other", "item/EelpDocumentVersion": i(A.o(item, "EelpDocumentVersion")),
                                               "item/EelpExpiryDate": i(A.o(item, "EelpExpiryDate")), "item/EelpApprovalStatus/Value": "Submitted", "item/EelpRequestRef": i(ref)})),
            ("Condition_Contract_File", cond("@" + A.is_(A.oc(item, "EelpDocumentType"), "EelpDocumentType", "Contract"), {
                "Restrict_Contract_File": A.http("POST", "_api/web/lists/getbytitle('%s')/items(%s)/breakroleinheritance(copyRoleAssignments=false,clearSubscopes=true)" % (i(P("eelp_LibraryOnboardingDocuments")), i("body('Create_Department_File')?['ItemId']"))),
                "Grant_Contract_HR": after(A.http("POST", "_api/web/lists/getbytitle('%s')/items(%s)/roleassignments/addroleassignment(principalid=%s,roledefid=1073741827)" % (i(P("eelp_LibraryOnboardingDocuments")), i("body('Create_Department_File')?['ItemId']"), i("body('Get_HR_Group')?['Id']"))), {"Get_HR_Group": ["Succeeded"]}),
                "Get_HR_Group": after(A.http("GET", "_api/web/sitegroups/getbyname('%s')?$select=Id" % G_HR), {"Restrict_Contract_File": ["Succeeded"]}),
                "Get_Admin_Group": after(A.http("GET", "_api/web/sitegroups/getbyname('%s')?$select=Id" % G_ADM), {"Grant_Contract_HR": ["Succeeded"]}),
                "Grant_Contract_Admin": after(A.http("POST", "_api/web/lists/getbytitle('%s')/items(%s)/roleassignments/addroleassignment(principalid=%s,roledefid=1073741829)" % (i(P("eelp_LibraryOnboardingDocuments")), i("body('Create_Department_File')?['ItemId']"), i("body('Get_Admin_Group')?['Id']"))), {"Get_Admin_Group": ["Succeeded"]})})),
            ("Link_Document", A.set_document_url(T, rid, "concat(%s, '%s/', %s, '/', %s)" % (P("eelp_SiteUrl"), "/" + LIBRARY["url"], dept, fname), fname)),
        ]
    else:
        store = [
            ("Create_Department_File", A.op("CreateRecord", entityName="eelp_onboardingdocuments", **{"item/eelp_name": i(fname), "item/eelp_requestref": i(ref),
                                                                                                        "item/eelp_department": at(A.o(item, "EelpDepartment")),
                                                                                                        "item/eelp_approvalstatus": option_value("EelpApprovalStatus", "Submitted")})),
            ("Update_File_Properties", A.op("UpdateEntityFileImageFieldContent", entityName="eelp_onboardingdocuments", recordId=at("body('Create_Department_File')?['eelp_onboardingdocumentid']"),
                                            fileImageFieldName="eelp_documentfile", item=at("base64ToBinary(%s)" % content), **{"x-ms-file-name": i(fname)})),
            ("Condition_Contract_File", cond("@" + A.is_(A.oc(item, "EelpDocumentType"), "EelpDocumentType", "Contract"), {
                "Restrict_Contract_File": compose("Contract rows are owned by the EELP HR team; EELP Manager has no read privilege on the onboarding document table rows it does not own.")})),
            ("Link_Document", A.set_document_url(T, rid, "concat('eelp_onboardingdocuments(', body('Create_Department_File')?['eelp_onboardingdocumentid'], ')')", fname)),
        ]
    main = {"Condition_File_Valid": {"type": "If", "runAfter": {}, "expression": "@%s" % ok_type, "actions": chain([
        (item, A.get_item(T, rid)),
        ("Condition_Caller_Owns_Draft", cond("@" + owner_ok, chain(store + [
            ("Submit_Request", A.update(T, rid, [("EelpApprovalStatus", "c", "Submitted"), ("EelpFlowStage", "c", "Not Started")], src_action(item))),
            ("Respond_Submitted", respond({"status": "Submitted", "message": "The document was stored and sent for approval."}))]),
            {"Respond_Not_Owner": respond({"status": "Denied", "message": "Only the submitter can send a draft document for approval."})})),
    ]), "else": {"actions": {"Respond_Invalid_File": respond({"status": "Rejected", "message": "Only PDF, DOCX, XLSX and PPTX documents are accepted."})}}}}
    return wrap(A, "EELP Submit Document", "Called by EELP Workplace. Stores the document in the department folder, restricts contract files to Human Resources, "
                "links the file to the Document Approvals item and submits it for approval.",
                pa_trigger([("text", "text", "Document Approvals item identifier"), ("file", "file", "Document file")], ["text", "file"]), main,
                response_failure=respond({"status": "Error", "message": "The document could not be stored. Try again or contact the EELP Administrators group."}), trigger_name="manual")


REQUEST_ACTIONS = {  # list -> (owner column, status column, allowed transitions action -> [(from, to)])
    "Leave Requests": ("EelpEmployeeEmail", "EelpLeaveStatus", {"Submit": [("Draft", "Submitted")], "Cancel": [("Submitted", "Cancelled"), ("Approved", "Cancelled")]}),
    "Expense Claims": ("EelpEmployeeEmail", "EelpExpenseStatus", {"Submit": [("Draft", "Submitted")], "Cancel": [("Draft", "Cancelled"), ("Submitted", "Cancelled")]}),
    "New Hire Requests": ("EelpManagerEmail", "EelpRequestStatus", {"Submit": [("Draft", "Submitted")], "Cancel": [("Draft", "Cancelled"), ("Submitted", "Cancelled")]}),
    "Visitors": ("Author", "EelpVisitorStatus", {"Submit": [], "Cancel": [("Submitted", "Cancelled"), ("Expected", "Cancelled")]}),
}


def build_request_action(A):
    """Power Apps flow: the only way a requester changes the status of their own request.
    Requesters can create items but not edit them; this flow checks ownership and the allowed transition, then writes as the service account."""
    tb = "triggerBody()"
    target, rid, action = "%s?['text']" % tb, "%s?['text_1']" % tb, "%s?['text_2']" % tb
    cases = {}
    for T, (owner, status, trans) in REQUEST_ACTIONS.items():
        key = T.replace(" ", "")
        it = "Get_%s_Request" % key
        cur = A.oc(it, status)
        owner_val = ("%s?['Author']?['Email']" % ("body('%s')" % it)) if owner == "Author" and A.kind == "sharepoint" else \
                    ("body('Get_%s_Creator')?['internalemailaddress']" % key if owner == "Author" else A.o(it, owner))
        branches = {}
        for act, pairs in trans.items():
            for frm, to in pairs:
                cond_parts = ["equals('%s', %s)" % (act, action), A.is_(cur, status, frm)]
                if T == "Leave Requests" and frm == "Approved":
                    cond_parts.append("greater(%s, utcNow('yyyy-MM-dd'))" % A.o(it, "EelpLeaveStart"))
                writes = [(status, "c", to), ("EelpAuditNote", "v", "%s by %s on %s through EELP Workplace." % ({"Submit": "Submitted", "Cancel": "Cancelled"}[act], i(CALLER), i("utcNow()")))]
                if act == "Submit":
                    writes.append(("EelpFlowStage", "c", "Not Started"))
                branches["%s_%s_From_%s" % (act, key, frm.replace(" ", ""))] = ("and(%s)" % ", ".join(cond_parts), writes)
        acts = []
        if owner == "Author" and A.kind == "dataverse":
            acts.append(("Get_%s_Creator" % key, A.op("GetItem", entityName="systemusers", recordId=at("body('%s')?['_createdby_value']" % it))))
        tail = {"Respond_%s_Not_Allowed" % key: respond({"status": "Denied", "message": "This change is not allowed for the request in its current status."})}
        for name, (c_expr, writes) in reversed(list(branches.items())):
            tail = {"Condition_" + name: cond("@" + c_expr, chain([("Write_" + name, A.update(T, rid, writes, src_action(it))),
                                                                   ("Respond_" + name, respond({"status": "Completed", "message": "The request was updated."}))]), tail)}
        owner_ok = "equals(toLower(coalesce(%s, '')), %s)" % (owner_val, CALLER)
        cases[key] = {"case": T, "actions": chain([(it, A.get_item(T, rid))] + acts + [
            ("Condition_%s_Owner" % key, cond("@" + owner_ok, tail, {"Respond_%s_Not_Owner" % key: respond({"status": "Denied", "message": "Only the requester can change this request."})}))])}
    sw = {"type": "Switch", "runAfter": {}, "expression": "@" + target, "cases": cases,
          "default": {"actions": {"Respond_Unknown_Request_Type": respond({"status": "Denied", "message": "The request type is not supported."})}}}
    return wrap(A, "EELP Request Action", "Called by EELP Workplace. Submits or cancels the caller's own request after checking ownership and the allowed status transition. "
                "Requesters have no edit permission on their items, so a status can only change through this flow or the approval flows.",
                pa_trigger([("text", "text", "Request list"), ("text_1", "text", "Item identifier"), ("text_2", "text", "Action: Submit or Cancel")], ["text", "text_1", "text_2"]),
                {"Switch_Request_Type": sw}, response_failure=respond({"status": "Error", "message": "The request could not be updated. Try again. If the problem continues, contact the EELP Administrators group."}),
                trigger_name="manual")


def build_balance_access(A):
    T = "Leave Balances"
    ID = A.tid(T)
    trig = A.trigger_changed(T, "@not(empty(coalesce(%s, '')))" % A.t("EelpEmployeeEmail"), created_only=True)
    main = chain(A.grant("Employee", T, ID, "toLower(%s)" % A.t("EelpEmployeeEmail"), "Read"))
    return wrap(A, "EELP Leave Balance Access", "When Human Resources creates a Leave Balances row, gives the employee Read access to that row only.",
                trig, main)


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
        ("Get_Reminders_Due", A.op("GetItems", dataset=A.site(), table=A.table("Approval Queue"), **{"$filter": "EelpQueueStatus eq 'Submitted' and EelpReminderSentOn eq null and Created lt '%s'" % due, "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Approval Queue"), **{"$filter": "eelp_queuestatus eq %d and eelp_remindersenton eq null and createdon lt %s" % (option_value("EelpQueueStatus", "Submitted"), due), "$top": 500})),
        ("Apply_to_each_Reminder", {"type": "Foreach", "foreach": "@" + A.items("Get_Reminders_Due"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": chain([
            ("Send_Approval_Reminder", mail(i("%s?['%s']" % (rem, A.f("EelpApproverEmail"))), "Reminder: decision outstanding on %s" % i("%s?['%s']" % (rem, A.f("EelpRequestRef"))),
                "<p>A decision on %s (%s) has been outstanding for %d days. If no decision is recorded by %s, the request is escalated automatically.</p>"
                "<p>Respond in Outlook, in the Approvals app in Microsoft Teams, or in Power Automate: %s</p>"
                % (i("%s?['%s']" % (rem, A.f("EelpRequestRef"))), i("%s?['%s']" % (rem, A.f("EelpQueueSummary"))), REMINDER_DAYS, i("%s?['%s']" % (rem, A.f("EelpDueDate"))), i(P("eelp_ApprovalsCenterUrl"))))),
            ("Stamp_Reminder", A.update("Approval Queue", "%s?['%s']" % (rem, "ID" if A.kind == "sharepoint" else "eelp_approvaltaskid"), [("EelpReminderSentOn", "v", i("utcNow()"))], src_loop(rem))),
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
                ("Flag_Unverified_%s" % k, A.update(T, "%s?['%s']" % (it, "ID" if A.kind == "sharepoint" else dv_entity(T) + "id"), [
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
                "Complete_Request": A.update("New Hire Requests", "%s?['%s']" % (nh, "ID" if A.kind == "sharepoint" else "eelp_newhirerequestid"),
                                             [("EelpRequestStatus", "c", "Completed"), ("EelpAuditNote", "v", "Completed on %s: all onboarding tasks are completed or cancelled." % i("utcNow()"))],
                                             src_loop(nh))})),
        ])}),
    ]
    vis = "items('Apply_to_each_Expired_Visit')"
    acts += [
        ("Get_Expired_Visits", A.op("GetItems", dataset=A.site(), table=A.table("Visitors"), **{"$filter": "EelpRetentionDate lt '%s' and Title ne 'Redacted visitor'" % i("utcNow('yyyy-MM-dd')"), "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Visitors"), **{"$filter": "eelp_retentiondate lt %s and eelp_name ne 'Redacted visitor'" % i("utcNow('yyyy-MM-dd')"), "$top": 500})),
        ("Apply_to_each_Expired_Visit", {"type": "Foreach", "foreach": "@" + A.items("Get_Expired_Visits"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": {
            "Redact_Visitor": dict(A.update("Visitors", "%s?['%s']" % (vis, "ID" if A.kind == "sharepoint" else "eelp_visitorid"), [
                ("Title", "v", "Redacted visitor"), ("EelpVisitorCompany", "v", ""), ("EelpVisitPurpose", "v", ""), ("EelpBadgeNumber", "v", ""),
                ("EelpAuditNote", "v", "Personal data redacted on %s under the visitor retention rule." % i("utcNow()"))], src_loop(vis)), runAfter={})}}),
    ]
    acts += [
        ("Get_Closed_Queue_Items", A.op("GetItems", dataset=A.site(), table=A.table("Approval Queue"), **{"$filter": "EelpQueueStatus ne 'Submitted' and Modified lt '%s'" % i("addDays(utcNow(), -180, 'yyyy-MM-dd')"), "$top": 500})
         if A.kind == "sharepoint" else A.op("ListRecords", entityName=A.eset("Approval Queue"), **{"$filter": "eelp_queuestatus ne %d and modifiedon lt %s" % (option_value("EelpQueueStatus", "Submitted"), i("addDays(utcNow(), -180, 'yyyy-MM-dd')")), "$top": 500})),
        ("Apply_to_each_Closed_Queue_Item", {"type": "Foreach", "foreach": "@" + A.items("Get_Closed_Queue_Items"), "runtimeConfiguration": {"concurrency": {"repetitions": 1}}, "actions": {
            "Delete_Closed_Queue_Item": dict(A.delete("Approval Queue", "items('Apply_to_each_Closed_Queue_Item')?['%s']" % ("ID" if A.kind == "sharepoint" else "eelp_approvaltaskid")), runAfter={})}}),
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


FLOWS = [("onboarding-approval.json", build_onboarding), ("leave-approval.json", build_leave), ("leave-balance-posting.json", build_posting),
         ("expense-approval.json", build_expense), ("document-approval.json", build_document), ("visitor-host-approval.json", build_visitor),
         ("asset-status-sync.json", build_asset), ("get-user-context.json", build_context), ("attach-file.json", build_attach),
         ("submit-document.json", build_submit_document), ("request-action.json", build_request_action), ("leave-balance-access.json", build_balance_access),
         ("operations-maintenance.json", build_maintenance)]


def dump(path, d):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(d, fh, indent=2)
        fh.write("\n")


def build_flows(out):
    base = os.path.join(out, "flow")
    os.makedirs(os.path.join(base, "dataverse"), exist_ok=True)
    dv_files = []
    for fn, b in FLOWS:
        dump(os.path.join(base, fn), b(SP()))
        d = b(DV())
        dump(os.path.join(base, "dataverse", fn), d)
        dv_files.append((d["name"], os.path.join(base, "dataverse", fn)))
    build_env(out)
    return dv_files


def build_env(out):
    doc = {"description": "GENERATED by tools/build.py. Environment variables and connection references used by the EELP flows. Scope: both, sharepoint or dataverse.",
           "environmentVariables": [{"schemaName": sn, "displayName": d, "type": t, "defaultValue": v, "description": desc, "scope": sc} for sn, d, t, v, desc, sc in ENV_VARS],
           "connectionReferences": [{"logicalName": ln, "connector": c, "displayName": d, "scope": sc} for ln, c, d, sc in CONNECTION_REFERENCES]}
    dump(os.path.join(out, "flow", "environment-variables.json"), doc)
