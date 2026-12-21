#!/usr/bin/env python3
"""EELP consistency validator. Checks template, flows, Dataverse definitions, app spec, scripts and docs.
Run: python3 tests/validate.py   (exit code 0 = pass)"""
import csv, hashlib, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PNP = "{http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema}"
errors, notes = [], []


def err(msg):
    errors.append(msg)


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


def exists(*p):
    return os.path.exists(os.path.join(ROOT, *p))


REQUIRED_LISTS = ["New Hire Requests", "Onboarding Tasks", "Leave Requests", "Leave Balances", "Assets", "Asset Assignments",
                  "Visitors", "Expense Claims", "Document Approvals"]
LIBRARY = "Onboarding Documents"
MODULES = {"Employee Onboarding", "Leave Management", "Asset Management", "Visitor Management", "Expense Claim", "Document Approval"}
BUILTIN_CLASH = {"JobTitle", "Department", "StartDate", "TaskStatus", "Status", "Company", "Description", "Manager", "DueDate", "Priority"}
BUILTIN_VIEW_FIELDS = {"LinkTitle", "Modified", "Created", "DocIcon", "LinkFilename", "Title", "Editor", "Author"}

# ------------------------------------------------------------------ 0. generated artefacts are current
def hashes():
    out = {}
    for rel in ["template/eelp.pnp.xml", "dataverse/tables.json", "dataverse/mapping.csv", "app/app-spec.md",
                "flow/onboarding-approval.json", "flow/leave-approval.json", "flow/expense-approval.json"]:
        out[rel] = hashlib.sha256(open(os.path.join(ROOT, rel), "rb").read()).hexdigest() if exists(rel) else None
    return out


before = hashes()
r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py")], capture_output=True, text=True)
if r.returncode != 0:
    err("tools/build.py failed: " + r.stderr[-400:])
elif before != hashes():
    err("Generated artefacts were out of date with tools/schema.py (they have been regenerated; review and commit).")

# ------------------------------------------------------------------ 1. template
tpl_fields = {}   # internal name -> (id, type, choices)
list_fields = {}  # list title -> set of field names (incl Title)
list_choices = {}  # field -> choices
try:
    root = ET.parse(os.path.join(ROOT, "template", "eelp.pnp.xml")).getroot()
except Exception as e:  # noqa
    err("template/eelp.pnp.xml is not well-formed XML: %s" % e)
    root = None
if root is not None:
    for f in root.iter(PNP + "SiteFields"):
        for fld in f:
            n = fld.get("Name")
            ch = [c.text for c in fld.iter("CHOICE")]
            tpl_fields[n] = (fld.get("ID", "").strip("{}").lower(), fld.get("Type"), ch)
            if not n.startswith("Eelp"):
                err("Custom field '%s' lacks the Eelp prefix." % n)
            if n in BUILTIN_CLASH:
                err("Custom field '%s' clashes with a built-in column." % n)
            if not fld.get("DisplayName"):
                err("Site field %s has no DisplayName." % n)
            d = fld.find("Default")
            if ch and d is not None and d.text not in ch:
                err("Default of %s is not one of its choices." % n)
    for ct in root.iter(PNP + "ContentType"):
        for fr in ct.iter(PNP + "FieldRef"):
            if fr.get("DisplayName") is not None:
                err("ContentType %s: FieldRef %s must not carry DisplayName." % (ct.get("Name"), fr.get("Name")))
            n = fr.get("Name")
            if n not in tpl_fields:
                err("ContentType %s references unknown field %s." % (ct.get("Name"), n))
            elif fr.get("ID", "").lower() != tpl_fields[n][0]:
                err("ContentType %s: FieldRef %s ID does not match the site field." % (ct.get("Name"), n))
    titles = []
    for li in root.iter(PNP + "ListInstance"):
        t = li.get("Title")
        titles.append(t)
        names = {"Title"}
        refs = li.find(PNP + "FieldRefs")
        if refs is None:
            err("List %s has no FieldRefs." % t)
            continue
        for fr in refs:
            n = fr.get("Name")
            names.add(n)
            if not fr.get("DisplayName"):
                err("List %s: FieldRef %s lacks DisplayName." % (t, n))
            if n != "Title" and n not in tpl_fields:
                err("List %s: FieldRef %s is not a defined site field." % (t, n))
        list_fields[t] = names
        views = li.find(PNP + "Views")
        if views is None or len(list(views)) < 1:
            err("List %s has no views." % t)
        else:
            if not any(v.get("DefaultView") == "TRUE" for v in views):
                err("List %s has no default view." % t)
            for v in views:
                for vf in v.iter("FieldRef"):
                    n = vf.get("Name")
                    if n not in names and n not in BUILTIN_VIEW_FIELDS:
                        err("List %s view %s references unknown field %s." % (t, v.get("DisplayName"), n))
        if t == LIBRARY:
            fo = [f.get("Name") for f in li.iter(PNP + "Folder")]
            if len(fo) < 3:
                err("Library %s must define department folders." % LIBRARY)
    for need in REQUIRED_LISTS + [LIBRARY]:
        if need not in titles:
            err("Template lacks list/library '%s'." % need)
    for fname, (_, _, ch) in tpl_fields.items():
        list_choices[fname] = ch

TPL_LISTS = set(REQUIRED_LISTS)
# Status values (choices) per field for later checks

# ------------------------------------------------------------------ 2. flows
FLOWS = ["onboarding-approval.json", "leave-approval.json", "expense-approval.json"]
EELP = re.compile(r"\bEelp[A-Za-z0-9]+\b")
for fn in FLOWS:
    try:
        d = json.load(open(os.path.join(ROOT, "flow", fn), encoding="utf-8"))
    except Exception as e:  # noqa
        err("flow/%s invalid JSON: %s" % (fn, e))
        continue
    p = d.get("properties", {})
    definition = p.get("definition", {})
    if "$schema" not in definition or "triggers" not in definition or "actions" not in definition:
        err("flow/%s is not in workflow definition format." % fn)
        continue
    trig = list(definition["triggers"].values())[0]
    conds = trig.get("runtimeConfiguration", {}).get("conditions", [])
    if not conds:
        err("flow/%s has no trigger condition." % fn)
    acts = definition["actions"]
    for need in ("Scope_Main", "Scope_Catch", "Terminate_Failed"):
        if need not in acts:
            err("flow/%s lacks %s." % (fn, need))
    if "Scope_Catch" in acts and set(acts["Scope_Catch"].get("runAfter", {}).get("Scope_Main", [])) != {"Failed", "TimedOut"}:
        err("flow/%s: Scope_Catch must run after Scope_Main Failed and TimedOut." % fn)
    t = acts.get("Terminate_Failed", {})
    if t.get("type") != "Terminate" or t.get("inputs", {}).get("runStatus") != "Failed":
        err("flow/%s: Terminate_Failed must terminate with status Failed." % fn)
    text = json.dumps(d)
    ops = re.findall(r'"operationId": "(\w+)"', text)
    for need in ("SendEmailV2", "PatchItem"):
        if need not in ops:
            err("flow/%s lacks a %s action." % (fn, need))
    if fn.startswith("onboarding") and "PostItem" not in ops:
        err("flow/onboarding-approval.json must create onboarding tasks (PostItem).")
    catch_text = json.dumps(acts.get("Scope_Catch", {}))
    if "SendEmailV2" not in catch_text or "PatchItem" not in catch_text:
        err("flow/%s: Scope_Catch must set an error status and send an email." % fn)
    for tok in set(EELP.findall(text)):
        if tok not in tpl_fields:
            err("flow/%s references unknown column %s." % (fn, tok))

    def walk(o):
        if isinstance(o, dict):
            params = o.get("parameters")
            if isinstance(params, dict) and "table" in params:
                tv = params["table"]
                m_ = re.match(r"@parameters\('([^']+)'\)$", tv)
                if m_:
                    tv = definition["parameters"].get(m_.group(1), {}).get("defaultValue")
                if tv not in TPL_LISTS:
                    err("flow/%s references unknown list '%s'." % (fn, params["table"]))
                if "retryPolicy" not in (o.get("inputs") or {}) and False:
                    pass
                for k, v in params.items():
                    m = re.match(r"item/(Eelp\w+)/Value$", k)
                    if m and isinstance(v, str) and not v.startswith("@"):
                        if v not in list_choices.get(m.group(1), []):
                            err("flow/%s writes '%s' which is not a choice of %s." % (fn, v, m.group(1)))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(definition)
    for m in re.finditer(r"equals\([^,]*?(Eelp\w+)/Value'\], '([^']+)'\)", text):
        if m.group(2) not in list_choices.get(m.group(1), []):
            err("flow/%s compares %s with unknown choice '%s'." % (fn, m.group(1), m.group(2)))


# ---- flow extras: retry, environment variables, idempotency, simulated trigger tests
def all_actions(defn):
    out = {}
    def rec(a):
        for k, v in a.items():
            out[k] = v
            for key in ("actions",):
                if isinstance(v.get(key), dict):
                    rec(v[key])
            if isinstance(v.get("else"), dict) and isinstance(v["else"].get("actions"), dict):
                rec(v["else"]["actions"])
    rec(defn["actions"])
    return out


flow_defs = {}
for fn in FLOWS:
    try:
        flow_defs[fn] = json.load(open(os.path.join(ROOT, "flow", fn), encoding="utf-8"))["properties"]["definition"]
    except Exception:
        continue
for fn, defn in flow_defs.items():
    for name, a in all_actions(defn).items():
        if a.get("type") == "OpenApiConnection":
            rp = a["inputs"].get("retryPolicy", {})
            if rp.get("type") not in ("exponential", "fixed", "none"):
                err("flow/%s action %s lacks a retry policy." % (fn, name))
            if name != "Start_Manager_Approval" and rp.get("type") != "exponential":
                err("flow/%s action %s must use an exponential retry policy." % (fn, name))
    for k in defn["parameters"]:
        if k.startswith("EELP ") and not re.search(r"\(eelp_\w+\)$", k):
            err("flow/%s parameter %s is not an environment variable name." % (fn, k))
if "onboarding-approval.json" in flow_defs:
    aa = all_actions(flow_defs["onboarding-approval.json"])
    if "Get_Existing_Tasks" not in aa or "Condition_Tasks_Missing" not in aa:
        err("Onboarding flow lacks the idempotency check for task creation.")
if exists("flow", "environment-variables.json"):
    ev = json.load(open(os.path.join(ROOT, "flow", "environment-variables.json"), encoding="utf-8"))
    schema_names = {e["schemaName"] for e in ev["environmentVariables"]}
    for need in ["eelp_SiteUrl"] + ["eelp_List" + t.replace(" ", "") for t in REQUIRED_LISTS]:
        if need not in schema_names:
            err("Environment variable %s is not defined." % need)
    for e in ev["environmentVariables"]:
        if e["schemaName"].startswith("eelp_List") and e["defaultValue"] not in TPL_LISTS:
            err("Environment variable %s does not point to a template list." % e["schemaName"])
else:
    err("flow/environment-variables.json is missing.")


def eval_condition(expr, item):
    def T(path):
        return item.get(path[len("body/"):])
    e = expr.lstrip("@")
    e = re.sub(r"triggerOutputs\(\)\?\['(body/[^']+)'\]", lambda m: "T(%r)" % m.group(1), e)
    e = re.sub(r"\b(or|and|not)\(", lambda m: m.group(1) + "_(", e)
    env = dict(T=T, or_=lambda *a: any(a), and_=lambda *a: all(a), not_=lambda x: not x, equals=lambda a, b: a == b,
               coalesce=lambda *a: next((x for x in a if x is not None), None))
    return bool(eval(e, {"__builtins__": {}}, env))


if exists("flow", "test-cases.json"):
    tc = json.load(open(os.path.join(ROOT, "flow", "test-cases.json"), encoding="utf-8"))["cases"]
    per = {}
    for c in tc:
        per.setdefault(c["flow"], []).append(c)
        defn = flow_defs.get(c["flow"])
        if not defn:
            err("Test case %s references unknown flow." % c["id"])
            continue
        cond = list(defn["triggers"].values())[0]["runtimeConfiguration"]["conditions"][0]["expression"]
        for k, v in c["triggerItem"].items():
            m_ = re.match(r"(Eelp\w+)/Value$", k)
            if m_:
                if v not in list_choices.get(m_.group(1), []):
                    err("Test %s uses invalid choice %s for %s." % (c["id"], v, m_.group(1)))
            elif k.startswith("Eelp") and k not in tpl_fields:
                err("Test %s uses unknown column %s." % (c["id"], k))
        try:
            fires = eval_condition(cond, c["triggerItem"])
        except Exception as ex_:
            err("Test %s: trigger condition could not be evaluated: %s" % (c["id"], ex_))
            continue
        if fires != c["triggerFires"]:
            err("Test %s: trigger condition returns %s, expected %s." % (c["id"], fires, c["triggerFires"]))
        names = all_actions(defn)
        for a in c["actionsExecuted"] + c["actionsNotExecuted"]:
            if a not in names:
                err("Test %s references unknown action %s." % (c["id"], a))
        if c["triggerFires"] and not c["expectedOutcome"]:
            err("Test %s lacks an expected outcome." % c["id"])
    for fn in FLOWS:
        cs = per.get(fn, [])
        if len(cs) < 5:
            err("flow/%s has fewer than 5 test cases." % fn)
        if not any(not c["triggerFires"] for c in cs):
            err("flow/%s has no non-firing (loop guard or filter) test case." % fn)
        if not any(c["simulatedFailure"] for c in cs):
            err("flow/%s has no failure-path test case." % fn)
else:
    err("flow/test-cases.json is missing.")
if not exists("docs", "flow-deployment-guide.md"):
    err("docs/flow-deployment-guide.md is missing.")
else:
    g = read("docs", "flow-deployment-guide.md")
    for need in ("Connection references", "Environment variables", "Approvals", "Retry", "Concurrency", "Idempotency", "Test cases"):
        if need.lower() not in g.lower():
            err("Flow deployment guide lacks '%s'." % need)

# ------------------------------------------------------------------ 3. dataverse parity
try:
    dv = json.load(open(os.path.join(ROOT, "dataverse", "tables.json"), encoding="utf-8"))
except Exception as e:  # noqa
    dv = None
    err("dataverse/tables.json invalid: %s" % e)
dv_names = set()   # quoted display names allowed in formulas
dv_logical = set()
dv_plural = set()
dv_singular = set()
if dv:
    dvlists = {t["sharePointList"]: t for t in dv["tables"]}
    if set(dvlists) != TPL_LISTS:
        err("Dataverse tables and SharePoint lists differ: %s" % sorted(set(dvlists) ^ TPL_LISTS))
    if {t["module"] for t in dv["tables"]} != MODULES:
        err("Dataverse modules differ from the six data modules.")
    for lt, t in dvlists.items():
        dv_plural.add(t["pluralDisplayName"])
        dv_singular.add(t["displayName"])
        dv_logical.add(t["logicalName"])
        dv_names.add(t["primaryColumn"]["displayName"])
        cols = {c["sharePointColumn"]: c for c in t["columns"]}
        sp_cols = list_fields.get(lt, set()) - {"Title"}
        if set(cols) != sp_cols:
            err("Dataverse table %s columns differ from SharePoint list: %s" % (lt, sorted(set(cols) ^ sp_cols)))
        seen = set()
        for c in t["columns"]:
            dv_logical.add(c["logicalName"])
            dv_names.add(c["displayName"])
            if not c["logicalName"].startswith("eelp_"):
                err("Dataverse column %s lacks eelp_ prefix." % c["logicalName"])
            if c["displayName"] in seen:
                err("Duplicate Dataverse display name %s in %s." % (c["displayName"], lt))
            seen.add(c["displayName"])
            if c["type"] == "Choice" and c.get("choices") != list_choices.get(c["sharePointColumn"]):
                err("Choice values of %s differ between SharePoint and Dataverse." % c["sharePointColumn"])
        for rel in t.get("relationships", []):
            dv_logical.add(rel["lookupColumn"]["logicalName"])
            dv_names.add(rel["lookupColumn"]["displayName"])
            if rel["referencedTable"] not in {x["logicalName"] for x in dv["tables"]}:
                err("Relationship %s references an unknown table." % rel["name"])
    rel_total = sum(len(t.get("relationships", [])) for t in dv["tables"])
    if rel_total < 2:
        err("Dataverse model must define relationships.")
    rows = list(csv.DictReader(open(os.path.join(ROOT, "dataverse", "mapping.csv"), encoding="utf-8")))
    expected = sum(len(t["columns"]) + 1 + len(t["relationships"]) for t in dv["tables"])
    if len(rows) != expected:
        err("dataverse/mapping.csv has %d rows, expected %d." % (len(rows), expected))
    if not exists("dataverse", "migration-guide.md"):
        err("dataverse/migration-guide.md is missing.")
    else:
        g = read("dataverse", "migration-guide.md")
        for h in ("Why SharePoint is the default", "Data migration", "Flows"):
            if h not in g:
                err("migration-guide.md lacks section '%s'." % h)

# ------------------------------------------------------------------ 4. app spec
spec = read("app", "app-spec.md")
blocks = re.findall(r"```powerfx\n(.*?)\n```", spec, re.S)
SYSTEM_QUOTED = {"Modified On"}
allowed_quoted = set(TPL_LISTS) | dv_plural | dv_singular | dv_names | SYSTEM_QUOTED
connector_names = set(TPL_LISTS) | dv_plural
CONTROL_RE = re.compile(r"\b((?:con|gal|lbl|txt|dd|dp|rdo|btn|ico|rec)[A-Z][A-Za-z0-9]*_[A-Z][a-z])\b")
SCREEN_RE = re.compile(r"\bscr[A-Z][A-Za-z]+\b")


def strip(b):
    b = re.sub(r"//[^\n]*", "", b)
    return re.sub(r'"(?:[^"]|"")*"', '""', b)


# declared controls and screens
screens = re.findall(r"^### 8\.\d+ (.+?) \(`(scr\w+)`\)", spec, re.M)
screen_names = {s for _, s in screens}
for need in ("scrDashboard", "scrHome", "scrNewLeave", "scrMyRequests", "scrExpense", "scrManagerApprovals"):
    if need not in screen_names:
        err("App spec lacks screen %s." % need)
controls = re.findall(r"^\| \d+ \| `(\w+)` \| ([^|]+) \| `(\w+)` \|", spec, re.M)
control_names = [c[0] for c in controls]
if len(control_names) != len(set(control_names)):
    err("Duplicate control names in app spec: %s" % sorted({n for n in control_names if control_names.count(n) > 1}))
for n, typ, parent in controls:
    if not re.match(r"^(con|gal|lbl|txt|dd|dp|rdo|btn|ico|rec)[A-Z][A-Za-z0-9]*_[A-Z][a-z]$", n):
        err("Control '%s' violates the naming convention." % n)
    if not typ.strip():
        err("Control %s has no type." % n)
cset = set(control_names)
for _, typ, parent in controls:
    pass
for n, typ, parent in controls:
    if parent != "Screen" and parent not in cset:
        err("Control %s has unknown parent %s." % (n, parent))

REQUIRED_COLLECTIONS = ["colLeaveRequests", "colLeaveBalances", "colExpenseClaims", "colAssets", "colVisitors", "colApprovals"]
declared_cols = set(re.findall(r"^\| `(col\w+)`", spec, re.M)) | {"colChartExpense"}
if not blocks:
    err("App spec has no Power Fx blocks.")
onstart = next((b for b in blocks if 'Set(varDataSource, "SharePoint");' in b), None)
if onstart is None:
    err('App.OnStart must contain Set(varDataSource, "SharePoint");')
else:
    if not onstart.lstrip().startswith("// 1.") or onstart.index('Set(varDataSource, "SharePoint");') > 200:
        err("varDataSource must be the first statement in App.OnStart.")
    for c in REQUIRED_COLLECTIONS:
        if "ClearCollect(%s," % c in onstart or ("Collect(%s," % c) in onstart:
            pass
        else:
            err("App.OnStart does not load %s." % c)
    m = re.search(r"// 6\.[^\n]*\n(.*)$", onstart, re.S)
    loader = m.group(1).strip() if m else ""
    if not loader:
        err("Loader block not found in App.OnStart.")
    else:
        reloaders = [b for b in blocks if "Set(varLoadError" in b and b is not onstart]
        if len(reloaders) < 2:
            err("Reload actions (Home and Dashboard) must reuse the loader.")
        for b in reloaders:
            if loader not in b:
                err("A Reload action differs from the App.OnStart loader.")

def balanced(b):
    b = re.sub(r"//[^\n]*", "", b)
    stack, i, inq = [], 0, False
    pairs = {")": "(", "}": "{", "]": "["}
    while i < len(b):
        ch = b[i]
        if inq:
            if ch == '"':
                if i + 1 < len(b) and b[i + 1] == '"':
                    i += 1
                else:
                    inq = False
        elif ch == '"':
            inq = True
        elif ch == "'":
            j = b.find("'", i + 1)
            if j < 0:
                return False
            i = j
        elif ch in "({[":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
        i += 1
    return not stack and not inq


for b in blocks:
    if not balanced(b):
        err("Unbalanced brackets or quotes in formula starting: %s" % b.strip()[:70].replace("\n", " "))

used_collections, quoted_seen, sp_seen, dv_seen = set(), set(), False, False
for b in blocks:
    s = strip(b)
    for tok in set(EELP.findall(s)):
        if tok not in tpl_fields:
            err("App spec formula references unknown column %s." % tok)
    for q in re.findall(r"'([^']+)'", s):
        quoted_seen.add(q)
        if q not in allowed_quoted:
            err("App spec formula references unknown quoted name '%s'." % q)
    for tok in re.findall(r"\beelp_\w+", s):
        if tok not in dv_logical:
            err("App spec formula references unknown logical name %s." % tok)
    for tok in re.findall(r"\bcol[A-Z]\w+", s):
        if tok not in declared_cols:
            err("App spec formula references undeclared collection %s." % tok)
        used_collections.add(tok)
    touches = [q for q in re.findall(r"'([^']+)'", s) if q in connector_names]
    if touches and "varDataSource" not in s:
        err("A formula binds directly to a connector table without the varDataSource switch: %s" % touches[:2])
    if "Patch(" in s:
        if "varDataSource" not in s:
            err("A Patch is not wrapped in the varDataSource switch.")
        sp_hit = any(("Patch('%s'" % t) in s for t in TPL_LISTS)
        dv_hit = any(("Patch('%s'" % t) in s for t in dv_plural)
        if not (sp_hit and dv_hit):
            err("A Patch block lacks the SharePoint or the Dataverse branch.")
    for m in CONTROL_RE.findall(s):
        if m not in cset:
            err("Formula references unknown control %s." % m)
    for m in SCREEN_RE.findall(s):
        if m not in screen_names:
            err("Formula navigates to unknown screen %s." % m)
    for m in re.findall(r"\bic_\w+_24_regular\b", s):
        if ("`%s`" % m) not in spec.split("### 3.1")[1].split("## 4.")[0]:
            err("Media %s is not in the icon registry." % m)
        if m in ("",):
            pass
    sp_seen |= "Patch('" in s
for c in REQUIRED_COLLECTIONS:
    screen_use = [b for b in blocks if c in b and b is not onstart and "ClearCollect(" + c not in b]
    if not screen_use:
        err("Collection %s is never used by a screen formula." % c)
# screens bind to collections: screen sections must reference collections
for need_prop in ("**Items**",):
    if need_prop not in spec:
        err("No Items property blocks found.")
if re.search(r"^\*\*(X|Y)\*\*$", spec, re.M):
    err("Main layout must not use absolute X/Y positioning.")
low = spec.lower()
for kw in ("horizontal container", "vertical container", "breakpoint", "phone", "tablet", "desktop", "varbpphone", "varbptablet", "creator kit",
           "segoe ui", "4 px", "fluent system icons", "layoutwrap", "wrapcount", "dropshadow", "ic_home_24_regular"):
    if kw not in low:
        err("App spec lacks '%s'." % kw)
for title, name in screens:
    sec = re.search(r"### 8\.\d+ %s \(`%s`\)(.*?)(?=\n### 8\.|\n## 9\.)" % (re.escape(title), name), spec, re.S)
    if not sec:
        err("Screen section %s not found." % name)
        continue
    t = sec.group(1)
    for need in ("Phone", "Tablet", "Desktop", "Fluent icon", "_24_regular", "Horizontal container", "Vertical container", "OnVisible"):
        if need not in t:
            err("Screen %s section lacks '%s'." % (name, need))
    if not re.search(r"\| `ico\w+_\w\w` \| Image", t):
        err("Screen %s lacks Fluent icon image controls." % name)

# ---- Fluent design and accessibility evidence
def _lum(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b_ = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b_


def _ratio(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


pairs = re.findall(r"^\| ([^|]+) \| `(#[0-9A-F]{6})` \| `(#[0-9A-F]{6})` \| ([0-9.]+):1 \| ([0-9.]+):1 \|$", spec, re.M)
if len(pairs) < 12:
    err("Contrast table incomplete (%d pairs)." % len(pairs))
for n_, f_, b_, shown, need in pairs:
    real = _ratio(f_, b_)
    if abs(real - float(shown)) > 0.01:
        err("Contrast ratio for '%s' is stated %s but computes %.2f." % (n_.strip(), shown, real))
    if real < float(need):
        err("Contrast '%s' is %.2f, below the required %s:1." % (n_.strip(), real, need))
for kw in ("Typography scale", "Subtitle 2", "Body 1", "Caption 1", "Title 2", "Corner radius", "Elevation", "Stroke width", "StrokeAccessible",
           "Accessibility requirements", "44 x 44", "AccessibleLabel", "TabIndex", "Creator Kit component", "Property mapping", "Fluent component mapping"):
    if kw not in spec:
        err("App spec lacks Fluent/accessibility item '%s'." % kw)
for title, name in screens:
    sec = re.search(r"### 8\.\d+ %s \(`%s`\)(.*?)(?=\n### 8\.|\n## 9\.)" % (re.escape(title), name), spec, re.S)
    if not sec:
        continue
    t = sec.group(1)
    if "**Accessibility**" not in t or "**Fluent component mapping**" not in t:
        err("Screen %s lacks accessibility or Fluent component mapping tables." % name)
        continue
    acc = t.split("**Accessibility**")[1].split("**Properties**")[0]
    mapped = set(re.findall(r"^\| `(\w+)` \| (?!Creator)", t.split("**Fluent component mapping**")[1].split("**Accessibility**")[0], re.M))
    ctl_rows = re.findall(r"^\| \d+ \| `((?:btn|dd|dp|txt|rdo|gal)\w+)` \|", acc, re.M)
    expected = [cn for cn, ty, par in controls if re.search(r"\| `%s` \|" % cn, t) and re.match(r"(btn|dd|dp|txt|rdo|gal)", cn)
                and not cn.startswith("btnLeaveRecalc")]
    if set(ctl_rows) != set(expected):
        err("Screen %s accessibility table differs from interactive controls: %s" % (name, sorted(set(ctl_rows) ^ set(expected))))
    for cn in expected:
        if cn not in mapped:
            err("Screen %s control %s lacks a Creator Kit mapping row." % (name, cn))
    if len(re.findall(r"\| (?:btn|dd|dp|txt|rdo|gal)\w+` \| \"", acc)) and re.search(r"\| 0 \| 3[0-9] x", acc):
        err("Touch target below minimum in %s." % name)
for hdr in ("Naming conventions", "Data source switch", "Notification catalogue", "Acceptance tests", "Collections", "Responsive design system"):
    if hdr.lower() not in low:
        err("App spec lacks section %s." % hdr)
if "Notify(" not in spec or spec.count("IfError(") < 5:
    err("App spec must use IfError and Notify for error handling.")
if "RemoveIf(" not in spec or "UpdateIf(" not in spec or "DateDiff(" not in spec:
    err("App spec must include the decision and balance/overlap logic.")
if "varLeaveOverlap" not in spec or "varLeaveAvailable" not in spec:
    err("App spec lacks balance and overlap checks.")
# both data sources used in the spec
if not any(q in quoted_seen for q in TPL_LISTS):
    err("App spec never uses SharePoint lists.")
if not any(q in quoted_seen for q in dv_plural):
    err("App spec never uses Dataverse tables.")

# ------------------------------------------------------------------ 5. scripts
for fn in ("Deploy-EELP.ps1", "Import-SampleData.ps1"):
    if not exists("scripts", fn):
        err("scripts/%s missing." % fn)
        continue
    s = read("scripts", fn)
    for need in ("$SiteUrl", "$ClientId", "[switch]$DryRun", "Connect-PnPOnline"):
        if need not in s:
            err("scripts/%s lacks %s." % (fn, need))
    if fn.startswith("Deploy") and "Invoke-PnPSiteTemplate" not in s:
        err("Deploy-EELP.ps1 must apply the template with Invoke-PnPSiteTemplate.")
    for tok in set(EELP.findall(s)):
        if tok not in tpl_fields:
            err("scripts/%s references unknown column %s." % (fn, tok))
    if re.search(r"-ClientSecret|-Credentials|ConvertTo-SecureString|-Password", s):
        err("scripts/%s must not use secrets or credentials." % fn)
s = read("scripts", "Import-SampleData.ps1") if exists("scripts", "Import-SampleData.ps1") else ""
imp_lists = re.findall(r"^    '([^']+)' = @\($", s, re.M)
if set(imp_lists) != TPL_LISTS - set() and not set(imp_lists) <= TPL_LISTS:
    err("Import-SampleData.ps1 lists are not all in the template.")
for lt in imp_lists:
    if lt not in TPL_LISTS:
        err("Import-SampleData.ps1 targets unknown list %s." % lt)
for lt in REQUIRED_LISTS:
    if lt not in imp_lists:
        err("Import-SampleData.ps1 has no sample data for %s." % lt)
for m in re.finditer(r"^        @\{(.*)\}[,]?$", s, re.M):
    pass

# ------------------------------------------------------------------ 6. repository hygiene
CRED = [r"(?i)(client_?secret|password|passwd|api_?key|account_?key|sharedaccesssignature)\s*[:=]\s*['\"]?[A-Za-z0-9+/_~.\-]{8,}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY", r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}", r"AKIA[0-9A-Z]{16}",
        r"[?&]sig=[A-Za-z0-9%]{20,}", r"\b[A-Za-z0-9_-]{3}8Q~[A-Za-z0-9~._-]{20,}", r"\bgh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{20,}"]
BANNED = [r"\blorem\b", r"\bipsum\b", r"\bTODO\b", r"\bTBD\b", r"\bFIXME\b", r"\bplaceholder\b", r"\basdf\b", r"\bfoo\b", r"\bdummy\b"]
for dp, dn, fns in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in (".git", "node_modules", "__pycache__")]
    for f in fns:
        path = os.path.join(dp, f)
        rel = os.path.relpath(path, ROOT)
        if rel == os.path.join("tests", "validate.py"):
            continue
        try:
            text = open(path, encoding="utf-8").read()
        except Exception:
            continue
        for pat in CRED:
            if re.search(pat, text):
                err("Credential-like pattern in %s (%s)." % (rel, pat[:30]))
        if rel.endswith((".md", ".ps1", ".xml", ".json")) and not rel.startswith("tools"):
            for pat in BANNED:
                if re.search(pat, text, re.I):
                    err("Unprofessional or placeholder wording '%s' in %s." % (pat, rel))
if exists("spfx"):
    err("spfx/ must not exist: SPFx is out of scope.")

# ------------------------------------------------------------------ 7. documentation
for fn in ("README.md", "MANUAL.md", "docs/qa-report.md", "docs/naming-conventions.md"):
    if not exists(*fn.split("/")):
        err("%s is missing." % fn)
if exists("README.md"):
    rd = read("README.md")
    for need in ("Architecture", "Module", "Data source", "SharePoint", "Dataverse", "Power Apps", "Power Automate", "Deploy", "Limits", "AI assistance", "Dashboard"):
        if need.lower() not in rd.lower():
            err("README lacks '%s'." % need)
    if re.search(r"spfx|spfx web part", rd, re.I) and "no spfx" not in rd.lower() and "not include" not in rd.lower():
        err("README must not present SPFx as part of the solution.")
if exists("MANUAL.md"):
    mn = read("MANUAL.md")
    for need in ("Bahasa", "Penerapan", "Sumber Data", "Dasbor"):
        if need.lower() not in mn.lower():
            err("MANUAL.md lacks '%s'." % need)
CATS = ["Architecture", "Data model", "App UX", "Fluent design", "Responsive behavior", "Flow logic", "Documentation"]
if exists("docs", "qa-report.md"):
    q = read("docs", "qa-report.md")
    for c in CATS:
        m = re.search(r"^\|\s*%s\s*\|\s*([0-9.]+)\s*\|(.*)$" % re.escape(c), q, re.M)
        if not m:
            err("QA report lacks category '%s'." % c)
            continue
        score = float(m.group(1))
        cols = [x.strip() for x in m.group(2).split("|")]
        gap = cols[1] if len(cols) > 1 else ""
        if score < 8.5 and (not gap or gap == "None"):
            err("QA category %s scores %.1f (< 8.5) without a stated gap." % (c, score))
        if score < 8.5:
            notes.append("QA category %s is below gate (%.1f); gap documented." % (c, score))
    if "8.5" not in q:
        err("QA report must state the 8.5 gate.")

print("EELP validation")
print("  template fields: %d, lists: %d, flows: %d, formula blocks: %d, controls: %d, screens: %d" %
      (len(tpl_fields), len(list_fields), len(FLOWS), len(blocks), len(control_names), len(screens)))
for n in notes:
    print("  note:", n)
if errors:
    print("FAILED with %d error(s):" % len(errors))
    for e in errors[:80]:
        print("  - " + e)
    sys.exit(1)
print("PASSED")
