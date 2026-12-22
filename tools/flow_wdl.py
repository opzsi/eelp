"""Workflow Definition Language primitives shared by every EELP flow builder: expression helpers,
connector actions, control actions and the update() sources used for SharePoint required fields."""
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
