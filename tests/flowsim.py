"""Deterministic simulator for the generated Power Automate definitions (SharePoint variant).

It executes the workflow definition JSON itself: runAfter graphs, Scope, If, Switch, Foreach, Query,
variables, Wait, Terminate, Response and a subset of the Workflow Definition Language expression functions.
Connector actions run against in-memory mocks: SharePoint lists, Office 365 Users directory, Approvals
(scripted outcomes and response times), Outlook (recorded mails). Time is simulated, so the 3 day reminder
and the 7 day approval timeout are exercised without waiting.

What it does not prove: connector operation identifiers and parameter names against the live connectors,
OData beyond `eq`/`ne`/`lt` joined by `and`, polling latency, platform retry behaviour. Those remain live checks."""
import copy, datetime, json, re

BASE_TIME = datetime.datetime(2030, 3, 4, 8, 0, 0)
SERVICE = "service.account@example.com"  # connection account of the flows; the Editor of every item a flow writes


class FlowError(Exception):
    pass


class Terminated(Exception):
    def __init__(self, status):
        self.status = status


# ------------------------------------------------------------------ expression language
TOK = re.compile(r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<num>-?\d+(?:\.\d+)?)|(?P<id>[A-Za-z_][A-Za-z0-9_]*)|(?P<op>\?\[|[()\[\],.?]))")


def tokenize(s):
    pos, out = 0, []
    while pos < len(s):
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            if s[pos:].strip() == "":
                break
            raise FlowError("cannot tokenize expression at %r" % s[pos:pos + 30])
        pos = m.end()
        for k in ("str", "num", "id", "op"):
            if m.group(k) is not None:
                out.append((k, m.group(k)))
                break
    return out


class Parser:
    def __init__(self, s):
        self.t, self.i = tokenize(s), 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, v=None):
        tok = self.peek()
        if v is not None and tok[1] != v:
            raise FlowError("expected %r, found %r" % (v, tok[1]))
        self.i += 1
        return tok

    def parse(self):
        e = self.expr()
        if self.i != len(self.t):
            raise FlowError("trailing tokens in expression")
        return e

    def expr(self):
        k, v = self.take()
        if k == "str":
            node = ("lit", v[1:-1].replace("''", "'"))
        elif k == "num":
            node = ("lit", float(v) if "." in v else int(v))
        elif k == "id":
            if v in ("true", "false", "null") and self.peek()[1] != "(":
                node = ("lit", {"true": True, "false": False, "null": None}[v])
            else:
                self.take("(")
                args = []
                if self.peek()[1] != ")":
                    args.append(self.expr())
                    while self.peek()[1] == ",":
                        self.take(",")
                        args.append(self.expr())
                self.take(")")
                node = ("call", v, args)
        else:
            raise FlowError("unexpected token %r" % v)
        while True:
            k, v = self.peek()
            if v == "?[":
                self.take()
                idx = self.expr()
                self.take("]")
                node = ("idx", node, idx, True)
            elif v == "[":
                self.take()
                idx = self.expr()
                self.take("]")
                node = ("idx", node, idx, False)
            elif v == "?":
                self.take()
            elif v == ".":
                self.take()
                _, name = self.take()
                node = ("idx", node, ("lit", name), False)
            else:
                return node


def num(x):
    if isinstance(x, bool):
        raise FlowError("boolean used as number")
    return float(x) if not isinstance(x, (int, float)) else x


def to_str(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    if isinstance(v, (dict, list)):
        import json
        return json.dumps(v)
    return str(v)


def parse_ts(s):
    s = str(s).rstrip("Z")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise FlowError("unparseable timestamp %r" % s)


def fmt_ts(dt, fmt=None):
    if not fmt:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return dt.strftime(fmt.replace("yyyy", "%Y").replace("MM", "%m").replace("dd", "%d"))


class Ctx:
    """Evaluation context of one run."""
    def __init__(self, run, scope_items=None):
        self.run, self.items = run, scope_items or {}

    def call(self, name, a):
        r = self.run
        if name == "triggerOutputs":
            return r.trigger_outputs
        if name == "triggerBody":
            return r.trigger_outputs.get("body")
        if name in ("body", "outputs"):
            o = r.outputs.get(a[0])
            if o is None:
                raise FlowError("%s('%s') has no output" % (name, a[0]))
            return o.get("body") if name == "body" else (o.get("body") if "body" in o and len(o) == 1 else o.get("outputs", o.get("body")))
        if name == "items":
            if a[0] not in self.items:
                raise FlowError("items('%s') outside its loop" % a[0])
            return self.items[a[0]]
        if name == "item":
            return self.items["__item__"]
        if name == "variables":
            if a[0] not in r.vars:
                raise FlowError("variable %s not initialised" % a[0])
            return r.vars[a[0]]
        if name == "parameters":
            if a[0] not in r.params:
                raise FlowError("unknown parameter %s" % a[0])
            return r.params[a[0]]
        if name == "workflow":
            return {"run": {"name": r.run_name}}
        if name == "result":
            return [{"name": k, "status": v} for k, v in r.status.items()]
        if name == "first":
            x = a[0]
            return (x[0] if x else None) if isinstance(x, list) else (x[0] if x else None)
        if name == "last":
            return a[0][-1] if a[0] else None
        if name == "length":
            if a[0] is None:
                raise FlowError("length of null")
            return len(a[0])
        if name == "empty":
            return a[0] in (None, "", [], {})
        if name == "equals":
            x, y = a
            if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
                return float(x) == float(y)
            return x == y
        if name == "and":
            return all(bool(x) for x in a)
        if name == "or":
            return any(bool(x) for x in a)
        if name == "not":
            return not a[0]
        if name in ("greater", "greaterOrEquals", "less", "lessOrEquals"):
            if isinstance(a[0], str) and isinstance(a[1], str):  # WDL compares strings ordinally
                x, y = a[0], a[1]
            else:
                x, y = num(a[0]), num(a[1])
            return {"greater": x > y, "greaterOrEquals": x >= y, "less": x < y, "lessOrEquals": x <= y}[name]
        if name == "add":
            return num(a[0]) + num(a[1])
        if name == "sub":
            return num(a[0]) - num(a[1])
        if name == "mul":
            return num(a[0]) * num(a[1])
        if name == "div":
            return num(a[0]) / num(a[1])
        if name == "max":
            return max(num(x) for x in a)
        if name == "min":
            return min(num(x) for x in a)
        if name == "float":
            if a[0] is None or a[0] == "":
                raise FlowError("float() of empty value")
            return float(a[0])
        if name == "int":
            return int(float(a[0]))
        if name == "string":
            return to_str(a[0])
        if name == "concat":
            return "".join(to_str(x) for x in a)
        if name == "contains":
            return a[1] in a[0] if a[0] is not None else False
        if name == "coalesce":
            return next((x for x in a if x is not None), None)
        if name == "toLower":
            return None if a[0] is None else str(a[0]).lower()
        if name == "if":
            return a[1] if a[0] else a[2]
        if name == "ticks":
            return int((parse_ts(a[0]) - datetime.datetime(1, 1, 1)).total_seconds() * 10 ** 7)
        if name == "utcNow":
            return fmt_ts(r.now(), a[0] if a else None)
        if name == "addDays":
            return fmt_ts(parse_ts(a[0]) + datetime.timedelta(days=num(a[1])), a[2] if len(a) > 2 else None)
        if name == "formatDateTime":
            return fmt_ts(parse_ts(a[0]), a[1])
        if name == "formatNumber":
            dec = 2 if a[1].endswith(".00") else 0
            return ("{:,.%df}" % dec).format(num(a[0]))
        if name == "split":
            return str(a[0]).split(a[1])
        if name == "base64ToBinary":
            return a[0]
        if name == "createArray":
            return list(a)
        if name == "json":
            return json.loads(a[0]) if isinstance(a[0], str) else a[0]
        if name == "startsWith":
            return str(a[0]).startswith(str(a[1]))
        if name == "trim":
            return str(a[0]).strip()
        raise FlowError("function %s is not supported by the simulator" % name)

    def ev(self, node):
        k = node[0]
        if k == "lit":
            return node[1]
        if k == "call":
            return self.call(node[1], [self.ev(x) for x in node[2]])
        if k == "idx":
            base, idx, safe = self.ev(node[1]), self.ev(node[2]), node[3]
            if base is None:
                if safe:
                    return None
                raise FlowError("property access on null")
            if isinstance(base, list):
                return base[int(idx)] if int(idx) < len(base) else None
            if isinstance(base, dict):
                if isinstance(idx, str) and "/" in idx and idx not in base:
                    cur = base
                    for part in idx.split("/"):
                        cur = cur.get(part) if isinstance(cur, dict) else None
                    return cur
                return base.get(idx)
            raise FlowError("cannot index %r" % type(base))
        raise FlowError(k)

    def expr(self, s):
        return self.ev(Parser(s).parse())

    def value(self, v):
        if isinstance(v, str):
            if v.startswith("@@"):
                return v[1:]
            if v.startswith("@") and not v.startswith("@{"):
                return self.expr(v[1:])
            if "@{" in v:
                out, pos = [], 0
                while True:
                    j = v.find("@{", pos)
                    if j < 0:
                        out.append(v[pos:])
                        break
                    out.append(v[pos:j])
                    depth, k, inq = 0, j + 2, False
                    while k < len(v):
                        ch = v[k]
                        if ch == "'":
                            inq = not inq
                        elif not inq and ch == "{":
                            depth += 1
                        elif not inq and ch == "}":
                            if depth == 0:
                                break
                            depth -= 1
                        k += 1
                    out.append(to_str(self.expr(v[j + 2:k])))
                    pos = k + 1
                return "".join(out)
            return v
        if isinstance(v, dict):
            return {k: self.value(x) for k, x in v.items()}
        if isinstance(v, list):
            return [self.value(x) for x in v]
        return v

    def condition(self, c):
        if isinstance(c, str):
            return bool(self.value(c))
        if isinstance(c, bool):
            return c
        (op, args), = c.items()
        if op == "and":
            return all(self.condition(x) for x in args)
        if op == "or":
            return any(self.condition(x) for x in args)
        if op == "not":
            return not self.condition(args)
        vals = [self.value(x) for x in args]
        return bool(self.call(op, vals))


# ------------------------------------------------------------------ mocks
class World:
    """In-memory tenant: SharePoint lists, directory, groups, approvals script, mailbox."""
    def __init__(self, fields, store=None, directory=None, groups=None, approvals=None, failures=None, unique=None, required=None):
        self.fields = fields  # internal name -> type info
        self.required = required or {}  # list title -> fields PostItem and PatchItem must carry
        self.unique = unique or {}  # list title -> unique columns (EnforceUniqueValues)
        self.lists = {}
        for title, items in (store or {}).items():
            self.lists[title] = {"seq": 0, "items": {}}
            for it in items:
                self.add(title, dict(it))
        self.directory = {k.lower(): v for k, v in (directory or {}).items()}
        self.groups = groups or {}
        self.approval_script = list(approvals or [])
        self.failures = dict(failures or {})
        self.mails, self.approval_calls, self.grants, self.attachments, self.files, self.errors = [], [], [], {}, [], []
        self.decisions = []  # scheduled in-app decisions: dict(due, call, outcome, by, editor, comments, to, applied)
        self.clock = 0.0

    def check_required(self, action, op, title, vals):
        """SharePoint PostItem and PatchItem reject a request without Title or any required column (empty counts as missing)."""
        missing = [f for f in self.required.get(title, []) if vals.get(f) in (None, "")]
        if missing:
            raise FlowError("%s %s on %s lacks required field(s) %s" % (action, op, title, ", ".join(missing)))

    def lst(self, title):
        if title not in self.lists:
            self.lists[title] = {"seq": 0, "items": {}}
        return self.lists[title]

    def add(self, title, values, author=None):
        l = self.lst(title)
        if "ID" in values:
            l["seq"] = max(l["seq"], int(values["ID"]))
        else:
            l["seq"] += 1
            values["ID"] = l["seq"]
        values.setdefault("Author", author or values.get("Author") or SERVICE)
        values.setdefault("Editor", values["Author"])
        # unique indexed columns are enforced like SharePoint EnforceUniqueValues
        for f in self.unique.get(title, []):
            if values.get(f) and any(x.get(f) == values[f] for x in l["items"].values()):
                raise FlowError("duplicate value '%s' in unique column %s of %s" % (values[f], f, title))
        l["items"][values["ID"]] = values
        return values

    def render(self, title, it):
        out = {}
        for k, v in it.items():
            if k in ("Author", "Editor"):
                out[k] = {"Email": v}
            elif self.fields.get(k, {}).get("t") == "Choice":
                out[k] = None if v is None else {"Value": v}
            else:
                out[k] = v
        return out

    def odata(self, it, flt):
        if not flt:
            return True
        for clause in flt.split(" and "):
            m = re.match(r"^(\w+) (eq|ne|lt) (?:'((?:[^']|'')*)'|(-?\d+(?:\.\d+)?)|(null))$", clause.strip())
            if not m:
                raise FlowError("unsupported $filter clause %r" % clause)
            f, op, sv, nv, null = m.groups()
            val = it.get(f)
            if null:
                if (op == "eq") != (val in (None, "")):
                    return False
                continue
            if nv is not None:
                target = float(nv)
                if self.fields.get(f, {}).get("t") == "Boolean":
                    val = 1.0 if val else 0.0
                else:
                    val = None if val is None else float(val)
            else:
                target = sv.replace("''", "'")
                val = None if val is None else str(val)
            if op == "eq" and val != target:
                return False
            if op == "ne" and val == target:
                return False
            if op == "lt" and not (val is not None and val < target):
                return False
        return True

    def queue_created(self, it, t, run_name):
        """An approval flow created an Approval Queue item: the first item of a stage (same run, Title and time) is one decision
        request of the scenario script; its scripted decisions are scheduled as app writes on the queue items."""
        for c in self.approval_calls:
            if c["run"] == run_name and c["title"] == it.get("Title") and c["hours"] == t:
                c["items"].append(it["ID"])
                c["assignedTo"] = ";".join([c["assignedTo"], str(it.get("EelpApproverEmail"))])
                return
        call = dict(run=run_name, title=it.get("Title"), hours=t, items=[it["ID"]], assignedTo=str(it.get("EelpApproverEmail")))
        self.approval_calls.append(call)
        if not self.approval_script:
            raise FlowError("approval requested but the scenario scripts no response")
        s = self.approval_script.pop(0)
        if s.get("expectAssignedTo") and s["expectAssignedTo"].lower() != call["assignedTo"].lower():
            raise FlowError("approval assigned to %s, scenario expected %s" % (call["assignedTo"], s["expectAssignedTo"]))
        for eff in s.get("sideEffects", []):  # changes made while the decision is outstanding (applied when the request is created)
            if eff.get("removeAttachments"):
                self.attachments.pop(tuple(eff["removeAttachments"]), None)
            if eff.get("set"):
                lt, iid, vals = eff["set"]
                if iid not in self.lst(lt)["items"]:
                    raise FlowError("approval side effect sets %s/%s, which does not exist" % (lt, iid))
                self.lst(lt)["items"][iid].update(vals)
        for n, d in enumerate(s.get("decisions") or [s]):
            if d.get("outcome") == "None":
                continue
            self.decisions.append(dict(due=t + d.get("hours", 1), call=call, outcome=d["outcome"], by=(d.get("by") or call["assignedTo"]).lower(),
                                       editor=(d.get("editor") or d.get("by") or call["assignedTo"]).lower(), comments=d.get("comments", ""), to=d.get("to"),
                                       effects=d.get("sideEffects", []) if n > 0 else [], applied=False))

    def apply_decisions(self, t):
        """Writes every scripted decision that is due by time t onto its queue item, as the app does (Patch by the decider)."""
        q = self.lst("Approval Queue")["items"]
        for d in self.decisions:
            if d["applied"] or d["due"] > t:
                continue
            d["applied"] = True
            for eff in d["effects"]:
                if eff.get("removeAttachments"):
                    self.attachments.pop(tuple(eff["removeAttachments"]), None)
                if eff.get("set"):
                    lt, iid, vals = eff["set"]
                    if iid not in self.lst(lt)["items"]:
                        raise FlowError("approval side effect sets %s/%s, which does not exist" % (lt, iid))
                    self.lst(lt)["items"][iid].update(vals)
            ids = [i for i in d["call"]["items"] if i in q]
            target = next((q[i] for i in ids if str(q[i].get("EelpApproverEmail", "")).lower() == d["by"]), q[ids[0]] if ids else None)
            if target is None:
                continue
            target.update({"EelpRequestedDecision": {"Approve": "Approve", "Reject": "Reject", "Delegate": "Delegate"}[d["outcome"]],
                           "EelpManagerComment": d["comments"], "EelpDelegateEmail": d.get("to") or target.get("EelpDelegateEmail"), "Editor": d["editor"]})

    def find(self, title, **kv):
        return [it for it in self.lst(title)["items"].values() if all(it.get(k) == v for k, v in kv.items())]


def item_fields(params):
    vals = {}
    for k, v in params.items():
        m = re.match(r"^item/(\w+?)(/Value)?$", k)
        if m:
            vals[m.group(1)] = v
    return vals


class Run:
    def __init__(self, world, definition, trigger_outputs, run_name, start_hours):
        self.w, self.d = world, definition
        self.trigger_outputs = trigger_outputs
        self.params = {k: v.get("defaultValue") for k, v in definition.get("parameters", {}).items()}
        self.vars, self.outputs, self.status, self.response = {}, {}, {}, None
        self.run_name, self.start = run_name, start_hours
        self.t = start_hours
        self.log = []
        trig = list(definition.get("triggers", {}).values() or [{}])[0]
        m = re.match(r"^@parameters\('([^']+)'\)$", str(trig.get("inputs", {}).get("parameters", {}).get("table", "")))
        self.trigger_list = self.params.get(m.group(1)) if m else None  # None: Power Apps or recurrence trigger

    def check_title_kept(self, action, title, it, vals):
        """A list-triggered run that updates an item of another list keeps that item's Title. Changing it means the
        Title came from the wrong source, e.g. the trigger item (live defect 2026-12-22: asset AST-0003 renamed to the
        assignment reference ASG-SMOKE). Behaves like the live failure: the action fails and the run goes to Error."""
        if self.trigger_list and title != self.trigger_list and "Title" in vals and vals["Title"] != it.get("Title"):
            raise FlowError("%s PatchItem on %s overwrites Title %r with %r (Title must come from the target item, not the trigger item of %s)"
                            % (action, title, it.get("Title"), vals["Title"], self.trigger_list))

    def now(self):
        return BASE_TIME + datetime.timedelta(hours=self.t)

    # ---- connector mock
    def connector(self, name, a, t):
        inp = a["inputs"]
        op = inp["host"]["operationId"]
        ctx = Ctx(self, self.cur_items)
        p = ctx.value(inp.get("parameters", {}))
        w = self.w
        if w.failures.get(name, 0) > 0:
            w.failures[name] -= 1
            raise FlowError("injected failure of %s" % name)
        if op == "GetItems" and p["table"] == "Approval Queue":
            w.apply_decisions(t)
        if op == "GetItems" or op == "GetFileItems":
            items = [w.render(p["table"], it) for it in sorted(w.lst(p["table"])["items"].values(), key=lambda x: x["ID"]) if w.odata(it, p.get("$filter"))]
            return {"body": {"value": items[:int(p.get("$top", 100))]}}, t
        if op == "GetItem":
            if p["table"] == "Approval Queue":
                w.apply_decisions(t)
            it = w.lst(p["table"])["items"].get(int(p["id"]))
            if it is None:
                raise FlowError("item %s not found in %s" % (p["id"], p["table"]))
            return {"body": w.render(p["table"], it)}, t
        if op in ("PostItem", "PatchItem"):
            self.w.check_required(name, op, p["table"], item_fields(p))
        if op == "PostItem":
            vals = item_fields(p)
            vals.setdefault("Created", fmt_ts(self.now()))
            it = w.add(p["table"], vals)
            if p["table"] == "Approval Queue":
                w.queue_created(it, t, self.run_name)
            return {"body": w.render(p["table"], it)}, t
        if op in ("PatchItem", "PatchFileItem"):
            it = w.lst(p["table"])["items"].get(int(p["id"]))
            if it is None:
                raise FlowError("item %s not found in %s" % (p["id"], p["table"]))
            self.check_title_kept(name, p["table"], it, item_fields(p))
            it.update(item_fields(p))
            it["Editor"] = SERVICE
            return {"body": w.render(p["table"], it)}, t
        if op == "DeleteItem":
            w.lst(p["table"])["items"].pop(int(p["id"]), None)
            return {"body": {}}, t
        if op == "GetItemAttachments":
            return {"body": list(w.attachments.get((p["table"], int(p["itemId"])), []))}, t
        if op == "CreateAttachment":
            w.attachments.setdefault((p["table"], int(p["itemId"])), []).append({"DisplayName": p["displayName"]})
            return {"body": {"Id": p["displayName"]}}, t
        if op == "CreateFile":
            w.files.append(dict(path=p["folderPath"], name=p["name"]))
            it = w.add("Onboarding Documents", {"FileLeafRef": p["name"], "Folder": p["folderPath"]})
            return {"body": {"ItemId": it["ID"], "Path": p["folderPath"] + "/" + p["name"]}}, t
        if op == "HttpRequest":
            uri = p["parameters/uri"]
            m = re.search(r"sitegroups/getbyname\('([^']+)'\)/users\?\$filter=Email eq '([^']*)'", uri)
            if m:
                members = [x.lower() for x in w.groups.get(m.group(1), [])]
                return {"body": {"value": [{"Email": m.group(2)}] if m.group(2).lower() in members else []}}, t
            if "sitegroups/getbyname" in uri:
                return {"body": {"Id": 900}}, t
            if uri.endswith("ensureuser"):
                email = re.search(r"membership\|([^\"]+)\"", p.get("parameters/body", "")).group(1)
                return {"body": {"Id": 1000 + sum(map(ord, email)) % 997, "Email": email}}, t
            m = re.search(r"getbytitle\('([^']+)'\)/items\((\d+)\)/(?:roleassignments/)?(\w+)", uri)
            if m:
                w.grants.append(dict(list=m.group(1), id=int(m.group(2)), action=m.group(3), uri=uri))
                if m.group(3) == "validateUpdateListItem":
                    it = w.lst(m.group(1))["items"][int(m.group(2))]
                    it["EelpDocumentUrl"] = re.search(r'"FieldValue": "([^"]*)"', p["parameters/body"]).group(1)
                return {"body": {}}, t
            raise FlowError("unsupported SharePoint HTTP request %s" % uri)
        if op == "SendEmailV2":
            w.mails.append(dict(to=p["emailMessage/To"], subject=p["emailMessage/Subject"], body=p["emailMessage/Body"], hours=t))
            return {"body": {}}, t
        if op == "Manager_V2":
            mgr = w.directory.get(str(p["id"]).lower())
            if not mgr:
                raise FlowError("directory: no manager for %s" % p["id"])
            return {"body": {"mail": mgr, "userPrincipalName": mgr}}, t
        if op == "StartAndWaitForAnApproval":
            raise FlowError("%s: decisions are recorded in the Approval Queue; StartAndWaitForAnApproval is not used" % name)
        raise FlowError("operation %s is not mocked" % op)

    # ---- scheduler
    def run_actions(self, actions, t0):
        status, finish = {}, {}
        order = list(actions)
        pending = set(order)
        while pending:
            ready = []
            for n in order:
                if n not in pending:
                    continue
                ra = actions[n].get("runAfter", {})
                if all(p in status for p in ra):
                    ok = all(status[p] in allowed for p, allowed in ra.items())
                    rt = max([finish[p] for p in ra] or [t0])
                    ready.append((rt, order.index(n), n, ok))
            if not ready:
                raise FlowError("runAfter cycle or unknown predecessor among %s" % sorted(pending))
            rt, _, n, ok = min(ready)
            pending.discard(n)
            if not ok:
                status[n], finish[n] = "Skipped", rt
            else:
                status[n], finish[n] = self.execute(n, actions[n], rt)
            self.status[n] = status[n]
        handled = {(p, s) for a in actions.values() for p, ss in a.get("runAfter", {}).items() for s in ss}
        failed = any(st in ("Failed", "TimedOut") and (n, st) not in handled for n, st in status.items())
        return ("Failed" if failed else "Succeeded"), max(list(finish.values()) or [t0])

    def execute(self, name, a, t):
        self.t = t
        typ = a["type"]
        ctx = Ctx(self, self.cur_items)
        try:
            if typ == "Scope":
                st, end = self.run_actions(a["actions"], t)
                return st, end
            if typ == "If":
                branch = a["actions"] if ctx.condition(a["expression"]) else a.get("else", {}).get("actions", {})
                return self.run_actions(branch, t)
            if typ == "Switch":
                v = ctx.value(a["expression"])
                for c in a["cases"].values():
                    if c["case"] == v:
                        return self.run_actions(c["actions"], t)
                return self.run_actions(a.get("default", {}).get("actions", {}), t)
            if typ == "Foreach":
                seq = ctx.value(a["foreach"])
                end, st = t, "Succeeded"
                for x in seq or []:
                    saved = dict(self.cur_items)
                    self.cur_items[name] = x
                    s2, end = self.run_actions(a["actions"], end)
                    self.cur_items = saved
                    if s2 == "Failed":
                        st = "Failed"
                return st, end
            if typ == "Query":
                src = ctx.value(a["inputs"]["from"])
                out = []
                for x in src:
                    c2 = Ctx(self, dict(self.cur_items, __item__=x))
                    if c2.value(a["inputs"]["where"]):
                        out.append(x)
                self.outputs[name] = {"body": out}
                return "Succeeded", t
            if typ == "InitializeVariable":
                v = a["inputs"]["variables"][0]
                self.vars[v["name"]] = ctx.value(v["value"])
                return "Succeeded", t
            if typ == "SetVariable":
                self.vars[a["inputs"]["name"]] = ctx.value(a["inputs"]["value"])
                return "Succeeded", t
            if typ == "AppendToArrayVariable":
                self.vars[a["inputs"]["name"]] = list(self.vars[a["inputs"]["name"]]) + [ctx.value(a["inputs"]["value"])]
                return "Succeeded", t
            if typ == "AppendToStringVariable":
                self.vars[a["inputs"]["name"]] = to_str(self.vars[a["inputs"]["name"]]) + to_str(ctx.value(a["inputs"]["value"]))
                return "Succeeded", t
            if typ == "Compose":
                self.outputs[name] = {"outputs": ctx.value(a["inputs"]), "body": ctx.value(a["inputs"])}
                return "Succeeded", t
            if typ == "Wait":
                iv = a["inputs"]["interval"]
                return "Succeeded", t + {"Day": iv["count"] * 24, "Hour": iv["count"], "Minute": iv["count"] / 60}[iv["unit"]]
            if typ == "Until":
                lim = a.get("limit", {})
                count, end, st = int(lim.get("count", 60)), t, "Succeeded"
                stop_at = t + iso_hours(lim.get("timeout", "PT1H"))
                for _ in range(count):
                    st, end = self.run_actions(a["actions"], end)
                    self.t = end
                    if st == "Failed" or Ctx(self, self.cur_items).condition(a["expression"]) or end >= stop_at:
                        break
                return st, end
            if typ == "Terminate":
                raise Terminated(a["inputs"]["runStatus"])
            if typ == "Response":
                self.response = ctx.value(a["inputs"]["body"])
                return "Succeeded", t
            if typ in ("OpenApiConnection", "OpenApiConnectionWebhook"):
                res = self.connector(name, a, t)
                if res[0] == "TIMEOUT":
                    self.log.append((name, "TimedOut"))
                    return "TimedOut", res[1]
                out, end = res
                self.outputs[name] = out
                self.log.append((name, "Succeeded"))
                return "Succeeded", end
            raise FlowError("action type %s is not supported" % typ)
        except Terminated:
            raise
        except FlowError as e:
            msg = str(e)
            self.log.append((name, "Failed: " + msg))
            if not msg.startswith("injected failure") and not msg.startswith("directory: no manager"):
                self.w.errors.append("%s/%s: %s" % (self.run_name, name, msg))
            return "Failed", t

    def go(self):
        self.cur_items = {}
        try:
            st, end = self.run_actions(self.d["actions"], self.start)
            top = {k: v for k, v in self.status.items() if k in self.d["actions"]}
            return ("Failed" if top.get("Terminate_Failed") == "Succeeded" else st), end
        except Terminated as tm:
            return tm.status, self.t


def iso_hours(d):
    m = re.match(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?)?$", d)
    return int(m.group(1) or 0) * 24 + int(m.group(2) or 0)


class Simulator:
    def __init__(self, definitions, fields, scenario):
        self.defs = definitions
        self.w = World(fields, scenario.get("store"), scenario.get("directory"), scenario.get("groups"), scenario.get("approvals"), scenario.get("failures"),
                       unique=scenario.get("unique"), required=scenario.get("required"))
        self.hours = 0.0
        self.runs = []
        self.seen = {}
        self.snapshots = {}
        self.n = 0

    def trigger_fires(self, d, outputs):
        trig = list(d["triggers"].values())[0]
        ctx = Ctx(Run(self.w, d, outputs, "condition-check", self.hours))
        return all(bool(ctx.value(c["expression"])) for c in trig.get("conditions", []))

    def run(self, flow, item_ref=None, inputs=None, caller=None, resubmit=False):
        """resubmit=True replays the trigger payload of the first run, as Power Automate's Resubmit does."""
        d = self.defs[flow]
        key = (flow, tuple(item_ref) if item_ref else None)
        if resubmit:
            if key not in self.snapshots:
                raise FlowError("nothing to resubmit for %s" % (key,))
            outputs = copy.deepcopy(self.snapshots[key])
        elif item_ref:
            title, iid = item_ref
            it = self.w.lst(title)["items"][iid]
            outputs = {"body": self.w.render(title, it), "headers": {}}
        else:
            outputs = {"body": inputs or {}, "headers": {"x-ms-user-email": caller or ""}}
        if not resubmit and not self.trigger_fires(d, outputs):
            self.runs.append(dict(flow=flow, fired=False, status=None))
            return None
        self.n += 1
        self.snapshots.setdefault(key, copy.deepcopy(outputs))
        r = Run(self.w, d, copy.deepcopy(outputs), "run-%03d" % self.n, self.hours)
        st, end = r.go()
        self.hours = max(self.hours, end) + 0.01
        self.runs.append(dict(flow=flow, fired=True, status=st, log=r.log, response=r.response))
        return r

    def poll(self, flow, title):
        """New-item trigger: runs the flow once for every item created since the last poll."""
        last = self.seen.get((flow, title), 0)
        ids = sorted(i for i in self.w.lst(title)["items"] if i > last)
        for iid in ids:
            self.run(flow, (title, iid))
        if ids:
            self.seen[(flow, title)] = ids[-1]


# ------------------------------------------------------------------ scenario runner
def _eq(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return abs(float(a) - float(b)) < 1e-9
    if isinstance(b, str) and isinstance(a, (int, float)) and not isinstance(a, bool):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except ValueError:
            return False
    if isinstance(a, str) and isinstance(b, (int, float)) and not isinstance(b, bool):
        try:
            return abs(float(a) - float(b)) < 1e-9
        except ValueError:
            return False
    return a == b


def check(sim, expectations):
    """Evaluates expectations against the current state. Used for the final expectations and for assert steps."""
    w = sim.w
    errs = []
    fired = [r for r in sim.runs if r["fired"]]
    for ex in expectations:
        if "item" in ex:
            lst, iid = ex["item"]
            it = w.lst(lst)["items"].get(iid)
            if it is None:
                errs.append("expected item %s/%s does not exist" % (lst, iid))
                continue
            for k, v in ex["fields"].items():
                if not _eq(it.get(k), v):
                    errs.append("%s/%s %s is %r, expected %r" % (lst, iid, k, it.get(k), v))
        elif "count" in ex:
            lst, where = ex["count"]
            n = len([it for it in w.lst(lst)["items"].values() if all(_eq(it.get(k), v) for k, v in where.items())])
            if n != ex["equals"]:
                errs.append("%s rows matching %s: %d, expected %d" % (lst, where, n, ex["equals"]))
        elif "mail" in ex:
            m = ex["mail"]
            n = len([x for x in w.mails if m["to"].lower() in str(x["to"]).lower() and m["subjectContains"].lower() in str(x["subject"]).lower()])
            if n != ex["equals"]:
                errs.append("mails to %s containing '%s': %d, expected %d" % (m["to"], m["subjectContains"], n, ex["equals"]))
        elif "noteContains" in ex:
            lst, iid, text = ex["noteContains"]
            note = str(w.lst(lst)["items"].get(iid, {}).get("EelpAuditNote") or "")
            if text.lower() not in note.lower():
                errs.append("%s/%s audit note lacks '%s' (note: %s)" % (lst, iid, text, note[:160]))
        elif "grants" in ex:
            lst, iid, n = ex["grants"]
            got = len([g for g in w.grants if g["list"] == lst and g["id"] == iid and g["action"].startswith("addroleassignment")])
            if got != n:
                errs.append("%s/%s received %d permission grants, expected %d" % (lst, iid, got, n))
        elif "runEndsBefore" in ex:
            if sim.hours > ex["runEndsBefore"]:
                errs.append("the last run ended at hour %.1f, expected before %s" % (sim.hours, ex["runEndsBefore"]))
        elif "approvalAt" in ex:
            for idx, lo, hi in ex["approvalAt"]:
                if idx >= len(w.approval_calls) or not (lo <= w.approval_calls[idx]["hours"] <= hi):
                    got = w.approval_calls[idx]["hours"] if idx < len(w.approval_calls) else None
                    errs.append("approval %d started at hour %s, expected between %s and %s" % (idx, got, lo, hi))
        elif "mailAt" in ex:
            to, contains, lo, hi = ex["mailAt"]
            hits = [x["hours"] for x in w.mails if to.lower() in str(x["to"]).lower() and contains.lower() in str(x["subject"]).lower()]
            if not hits or not all(lo <= h <= hi for h in hits):
                errs.append("mail to %s '%s' sent at hours %s, expected between %s and %s" % (to, contains, hits, lo, hi))
        elif "approvals" in ex:
            got = [str(c["assignedTo"]).lower() for c in w.approval_calls]
            if got != [x.lower() for x in ex["approvals"]]:
                errs.append("approvals assigned to %s, expected %s" % (got, ex["approvals"]))
        elif "grant" in ex:
            lst, action = ex["grant"]
            n = len([g for g in w.grants if g["list"] == lst and g["action"] == action])
            if n < ex["min"]:
                errs.append("grants %s on %s: %d, expected at least %d" % (action, lst, n, ex["min"]))
        elif "runs" in ex:
            got = [r["status"] for r in fired]
            if got != ex["runs"]:
                errs.append("run statuses %s, expected %s" % (got, ex["runs"]))
        elif "fired" in ex:
            got = [r["fired"] for r in sim.runs]
            if got != ex["fired"]:
                errs.append("trigger results %s, expected %s" % (got, ex["fired"]))
        elif "response" in ex:
            resp = (fired[-1].get("response") if fired else None) or {}
            for k, v in ex["response"].items():
                if str(resp.get(k)) != str(v):
                    errs.append("response %s is %r, expected %r" % (k, resp.get(k), v))
        elif "attachments" in ex:
            n = len(w.attachments.get(tuple(ex["attachments"]), []))
            if n != ex["equals"]:
                errs.append("attachments on %s: %d, expected %d" % (ex["attachments"], n, ex["equals"]))
        elif "file" in ex:
            if not any(ex["file"] in f["path"] for f in w.files):
                errs.append("no file stored under %s" % ex["file"])
        else:
            errs.append("unknown expectation %s" % ex)
    return errs


def run_scenario(definitions, fields, sc):
    """Executes one scenario from flow/test-cases.json. Returns (errors, simulator).
    Steps: run (list trigger), poll (new-item trigger), schedule (recurrence), inputs + caller (Power Apps call),
    set (direct change), create (item created by the app, checked for required columns), advance (hours),
    assert (expectations evaluated at that point; a failed assert is reported with its step number)."""
    sc = copy.deepcopy(sc)
    store = dict(sc.get("store") or {})
    atts = store.pop("attachments", [])
    sc["store"] = store
    sim = Simulator(definitions, fields, sc)
    for lst, iid, name in atts:
        sim.w.attachments.setdefault((lst, iid), []).append({"DisplayName": name})
    errs = []
    try:
        for n, st in enumerate(sc["steps"], 1):
            if "advance" in st:
                sim.hours += st["advance"]
            elif "assert" in st:
                errs += ["step %d (%s): %s" % (n, st.get("label", "assert"), e) for e in check(sim, st["assert"])]
            elif "create" in st:
                lst, vals = st["create"]
                sim.w.check_required("app", "create", lst, vals)
                sim.w.add(lst, dict(vals))
            elif "set" in st:
                lst, iid, vals = st["set"]
                if iid not in sim.w.lst(lst)["items"]:
                    raise FlowError("step sets %s/%s, which does not exist (an earlier run did not create it)" % (lst, iid))
                sim.w.lst(lst)["items"][iid].update(vals)
            elif "poll" in st:
                sim.poll(st["poll"], st["list"])
            elif st.get("schedule"):
                sim.run(st["run"], inputs={})
            elif "inputs" in st:
                sim.run(st["run"], inputs=st["inputs"], caller=st["caller"])
            else:
                sim.run(st["run"], tuple(st["item"]), resubmit=st.get("resubmit", False))
    except FlowError as e:
        errs.append("simulation aborted: %s" % e)
        return errs, sim
    w = sim.w
    w.apply_decisions(float("inf"))  # app writes scheduled after the last run (for example a second decision on a closed item)
    errs += check(sim, sc["expect"])
    if w.approval_script:
        errs.append("%d scripted approval response(s) were not consumed" % len(w.approval_script))
    errs += ["unexpected expression or connector error: " + e for e in w.errors]
    return errs, sim
