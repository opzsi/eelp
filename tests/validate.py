#!/usr/bin/env python3
"""EELP validator. Run: python3 tests/validate.py   (exit code 0 = pass)

The validator never writes into the repository: it regenerates every artefact into a temporary directory and
compares it with the committed files, then checks structure, security, flows (by simulation), data source
separation, app specification rules, scripts and documentation. It verifies at the end that `git status` is
unchanged by its own run."""
import csv, filecmp, glob, json, os, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import schema as S  # noqa: E402
import flowsim  # noqa: E402

PNP = "{http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema}"
errors, notes, stats = [], [], {}


def err(msg):
    errors.append(msg)


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


def exists(*p):
    return os.path.exists(os.path.join(ROOT, *p))


def git_status():
    try:
        return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout
    except Exception:
        return None


STATUS_BEFORE = git_status()
ALL_LISTS = [l["title"] for l in S.LISTS]
LIBRARY = S.LIBRARY["title"]
GROUPS = [g for g, _ in S.GROUPS]

# ================================================================== 0. regeneration drift (temp directory, no repo writes)
import build  # noqa: E402
tmp = tempfile.mkdtemp(prefix="eelp-validate-")
try:
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build.py"), "--out", tmp], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        err("tools/build.py --out failed: " + r.stderr[-600:])
    else:
        def walk_files(base, rel):
            p = os.path.join(base, rel)
            if os.path.isfile(p):
                return {rel}
            out = set()
            for dp, dn, fns in os.walk(p):
                for f in fns:
                    out.add(os.path.relpath(os.path.join(dp, f), base))
            return out
        compared = 0
        for rel in build.GENERATED:
            gen, repo = walk_files(tmp, rel), walk_files(ROOT, rel)
            for f in sorted(gen - repo):
                err("Generated file %s is missing from the repository (run python3 tools/build.py)." % f)
            for f in sorted(repo - gen):
                err("%s is in a generated folder but is not produced by tools/build.py (stale or hand-made file)." % f)
            for f in sorted(gen & repo):
                compared += 1
                if not filecmp.cmp(os.path.join(tmp, f), os.path.join(ROOT, f), shallow=False):
                    err("%s differs from tools/schema.py output (hand edit or stale build; run python3 tools/build.py)." % f)
        stats["generated files compared"] = compared
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# ================================================================== 1. template
CT_ID_ITEM = re.compile(r"^0x0100[0-9A-F]{32}$")
CT_ID_DOC = re.compile(r"^0x010100[0-9A-F]{32}$")
BUILTIN_CT = {"0x01": "Item", "0x0101": "Document", "0x0120": "Folder"}


def check_content_type_ids(ids):
    """ids: list of (name, id). Returns error strings. Each ID = parent ID + '00' + 32 hex digits; parent must resolve."""
    out, seen = [], {}
    known = dict(BUILTIN_CT)
    known.update({i: n for n, i in ids})
    for name, cid in ids:
        if cid in seen:
            out.append("Duplicate content type ID %s (%s and %s)." % (cid, seen[cid], name))
        seen[cid] = name
        if not re.match(r"^0x[0-9A-Fa-f]+$", cid):
            out.append("Content type %s: ID %s is not hexadecimal." % (name, cid))
            continue
        parents = [p for p in known if cid.upper().startswith(p.upper()) and p.upper() != cid.upper()]
        parent = max(parents, key=len) if parents else None
        rest = cid[len(parent):] if parent else None
        if parent is None or not re.match(r"^00[0-9A-F]{32}$", rest or ""):
            out.append("Content type %s: ID %s is not <parent>00<32 hex digits>; the parent does not resolve or the GUID part has %d digits."
                       % (name, cid, len(rest or cid) - 2))
        if not (CT_ID_ITEM.match(cid) or CT_ID_DOC.match(cid)):
            out.append("Content type %s: ID %s is neither an item child (0x0100 + 32 hex) nor a document child (0x010100 + 32 hex)." % (name, cid))
    return out


def check_security_elements(text, tree):
    """pnp:Security takes pnp:Permissions (XSD type SiteSecurityPermissions). The type name used as an element is invalid."""
    out = []
    if "SiteSecurityPermissions" in text:
        out.append("Template contains SiteSecurityPermissions; PnP rejects it as not valid. pnp:Security must contain pnp:Permissions.")
    if tree is not None:
        pt_ = next(tree.iter(PNP + "ProvisioningTemplate"), None)
        sec_ = pt_.find(PNP + "Security") if pt_ is not None else None
        kids = [c.tag.replace(PNP, "") for c in sec_] if sec_ is not None else []
        if kids.count("Permissions") != 1:
            out.append("Template pnp:Security must contain exactly one pnp:Permissions element (found %d)." % kids.count("Permissions"))
        elif "SiteGroups" in kids and kids.index("SiteGroups") > kids.index("Permissions"):
            out.append("Template pnp:Security: pnp:SiteGroups must precede pnp:Permissions (XSD sequence).")
        unknown = [k for k in kids if k not in ("AdditionalAdministrators", "AdditionalOwners", "AdditionalMembers", "AdditionalVisitors", "SiteGroups", "Permissions")]
        if unknown:
            out.append("Template pnp:Security contains elements outside the PnP schema: %s." % ", ".join(unknown))
    return out


tpl_fields, list_fields, list_choices, tpl_lists = {}, {}, {}, {}
try:
    tpl_text = read("template", "eelp.pnp.xml")
    root = ET.fromstring(tpl_text.encode("utf-8"))
except Exception as e:  # noqa
    err("template/eelp.pnp.xml is not well-formed XML: %s" % e)
    root, tpl_text = None, ""
if root is not None:
    pt = next(root.iter(PNP + "ProvisioningTemplate"))
    if pt.get("BaseSiteTemplate") != "SITEPAGEPUBLISHING#0":
        err("Template BaseSiteTemplate must be SITEPAGEPUBLISHING#0 (the reference site is a communication site).")
    if "SITEPAGEPUBLISHING#0" not in tpl_text.split("<pnp:Provisioning")[0]:
        err("Template header must declare SITEPAGEPUBLISHING#0 support.")
    for fld in next(root.iter(PNP + "SiteFields")):
        n = fld.get("Name")
        ch = [c.text for c in fld.iter("CHOICE")]
        tpl_fields[n] = dict(id=fld.get("ID", "").strip("{}").lower(), type=fld.get("Type"), choices=ch, display=fld.get("DisplayName"), el=fld)
        list_choices[n] = ch
        if not n.startswith("Eelp"):
            err("Custom field '%s' lacks the Eelp prefix." % n)
        if n in S.BUILTIN_CLASH:
            err("Custom field '%s' clashes with a built-in column." % n)
        d = fld.find("Default")
        if ch and d is not None and d.text not in ch:
            err("Default of %s is not one of its choices." % n)
    if "EelpBalanceYear" in tpl_fields and tpl_fields["EelpBalanceYear"]["el"].get("Decimals") != "0":
        err("Balance Year must be a whole number (Decimals=\"0\").")
    du = tpl_fields.get("EelpDocumentUrl", {})
    if du.get("type") != "URL" or du.get("display") != "Document URL":
        err("EelpDocumentUrl must be a URL (hyperlink) column displayed as 'Document URL'.")
    if tpl_fields.get("EelpTaskState", {}).get("display") != "Task Status":
        err("EelpTaskState must be displayed as 'Task Status' (internal name unchanged).")
    if tpl_fields.get("EelpDepartment", {}).get("el") is not None and tpl_fields["EelpDepartment"]["el"].find("Default") is not None:
        err("Department must not have a default value (no silent HR default).")
    for n_, f_ in tpl_fields.items():
        if f_["el"].get("EnforceUniqueValues") or f_["el"].get("Indexed"):
            err("Site column %s sets Indexed or EnforceUniqueValues; uniqueness is a list setting applied by Deploy-EELP.ps1." % n_)
    cts = []
    for ct in root.iter(PNP + "ContentType"):
        cts.append((ct.get("Name"), ct.get("ID")))
        for fr in ct.iter(PNP + "FieldRef"):
            if fr.get("DisplayName") is not None:
                err("ContentType %s: FieldRef %s must not carry DisplayName." % (ct.get("Name"), fr.get("Name")))
            if fr.get("Name") not in tpl_fields:
                err("ContentType %s references unknown field %s." % (ct.get("Name"), fr.get("Name")))
            elif fr.get("ID", "").lower() != tpl_fields[fr.get("Name")]["id"]:
                err("ContentType %s: FieldRef %s ID does not match the site field." % (ct.get("Name"), fr.get("Name")))
    for e in check_content_type_ids(cts):
        err(e)
    if len({n for n, _ in cts}) != len(cts):
        err("Duplicate content type names.")
    stats["content types"] = len(cts)
    # site groups and role definitions
    site_groups = [g.get("Title") for g in root.iter(PNP + "SiteGroup")]
    for g in GROUPS:
        if g not in site_groups:
            err("Template lacks SharePoint group %s." % g)
    role_defs = {r.get("Name") for r in root.iter(PNP + "RoleDefinition")} | {"Read", "Contribute", "Edit", "Full Control"}
    ct_by_id = {i: n for n, i in cts}
    for li in root.iter(PNP + "ListInstance"):
        t = li.get("Title")
        tpl_lists[t] = li
        names = {"Title"} if li.get("TemplateType") == "100" else {"FileLeafRef"}
        refs = li.find(PNP + "FieldRefs")
        for fr in refs if refs is not None else []:
            names.add(fr.get("Name"))
            if not fr.get("DisplayName"):
                err("List %s: FieldRef %s lacks DisplayName." % (t, fr.get("Name")))
            if fr.get("Name") not in ("Title",) and fr.get("Name") not in tpl_fields:
                err("List %s: FieldRef %s is not a site field." % (t, fr.get("Name")))
        list_fields[t] = names
        for b in li.iter(PNP + "ContentTypeBinding"):
            if b.get("ContentTypeID") not in ct_by_id:
                err("List %s binds unknown content type %s." % (t, b.get("ContentTypeID")))
        att = li.get("EnableAttachments")
        if t in ("Leave Requests", "Expense Claims") and att != "true":
            err("Attachments must be enabled on %s." % t)
        if li.get("TemplateType") == "100" and t not in ("Leave Requests", "Expense Claims") and att != "false":
            err("Attachments must be disabled on %s." % t)
        views = li.find(PNP + "Views")
        vlist = list(views) if views is not None else []
        if not any(v.get("DefaultView") == "TRUE" for v in vlist):
            err("List %s has no default view." % t)
        disp_names = {tpl_fields[n]["display"] for n in names if n in tpl_fields}
        for v in vlist:
            vn = v.get("DisplayName")
            q = ET.tostring(v.find("Query"), encoding="unicode") if v.find("Query") is not None else ""
            if re.search(r">\s*(19|20)\d{2}\s*<", q):
                err("List %s view %s filters on a literal year." % (t, vn))
            if re.search(r"\d", vn) or vn in ("All Items", "Current Year") or re.match(r"^Open .*(Status|State)$", vn) or vn in disp_names \
                    or any(vn == "Open " + d for d in disp_names):
                err("List %s view name '%s' is technical; use business language such as 'Awaiting Decision'." % (t, vn))
            for vf in v.iter("FieldRef"):
                if vf.get("Name") not in names | {"LinkTitle", "Modified", "Created", "DocIcon", "LinkFilename", "Title", "Editor", "Author"}:
                    err("List %s view %s references unknown field %s." % (t, vn, vf.get("Name")))
        sec = li.find(PNP + "Security")
        if sec is None or sec.find(PNP + "BreakRoleInheritance") is None:
            err("List %s has no list-level security (BreakRoleInheritance)." % t)
        else:
            for ra in sec.iter(PNP + "RoleAssignment"):
                if ra.get("Principal") not in GROUPS + ["{associatedownergroup}"]:
                    err("List %s assigns permissions to unknown principal %s." % (t, ra.get("Principal")))
                if ra.get("RoleDefinition") not in role_defs:
                    err("List %s uses unknown permission level %s." % (t, ra.get("RoleDefinition")))
        if t == LIBRARY:
            folders = list(li.iter(PNP + "Folder"))
            if len(folders) < 5:
                err("Library must define the five department folders.")
            for fo in folders:
                if fo.find(PNP + "Security") is None:
                    err("Department folder %s has no unique permissions." % fo.get("Name"))
    for need in ALL_LISTS + [LIBRARY]:
        if need not in tpl_lists:
            err("Template lacks list or library '%s'." % need)
    for need in S.ORIGINAL_LISTS:
        if tpl_lists.get(need) is not None and tpl_lists[need].get("Url") != [l["url"] for l in S.LISTS if l["title"] == need][0]:
            err("List URL of %s changed; deployed list URLs must not change." % need)
    for need in ("ContentType ID=\"0x010000",):
        if need in tpl_text:
            err("Template contains an invalid 0x010000-form content type ID.")
    stats["template lists"] = len(tpl_lists)
    # PnP schema element names (defect found live on 2026-12-22: PnP rejected pnp:SiteSecurityPermissions as not valid)
    for e in check_security_elements(tpl_text, root):
        err(e)

# self-test: a reverted ID must be detected
_bad = check_content_type_ids([("Probe", "0x010000" + "0" * 32)])
if not _bad:
    err("Validator self-test failed: the 0x010000 content type ID form was not detected.")
if tpl_text and not check_security_elements(tpl_text.replace("pnp:Permissions>\n      </pnp:Security>", "pnp:SiteSecurityPermissions>\n      </pnp:Security>"), None):
    err("Validator self-test failed: a pnp:SiteSecurityPermissions element was not detected.")

# ================================================================== 2. plan and security matrix
plan = None
try:
    plan = json.loads(read("template", "eelp-plan.json"))
except Exception as e:  # noqa
    err("template/eelp-plan.json invalid: %s" % e)
if plan:
    if {l["title"] for l in plan["lists"]} != set(ALL_LISTS):
        err("Plan lists differ from the template.")
    if {g["name"] for g in plan["groups"]} != set(GROUPS):
        err("Plan groups differ from the five EELP groups.")
    led = [l for l in plan["lists"] if l["title"] == "Leave Balance Transactions"]
    if not led or "EelpIdempotencyKey" not in led[0]["uniqueColumns"]:
        err("The ledger list must enforce a unique Idempotency Key (plan uniqueColumns).")
    own = [l["title"] for l in plan["lists"] if l["itemSecurity"] == "own"]
    # SharePoint: "A list for which users can only view their own items cannot have fields that enforce unique values."
    for l in plan["lists"]:
        if l["itemSecurity"] == "own" and l["uniqueColumns"]:
            err("Plan: %s uses own-item security but declares unique columns %s; SharePoint forbids this combination." % (l["title"], l["uniqueColumns"]))
        if l["itemSecurity"] not in ("own", "grant", "none"):
            err("Plan: %s has unknown itemSecurity %s." % (l["title"], l["itemSecurity"]))
    for l in S.LISTS:
        if l["item"] == "own" and (l["unique_title"] or any(S.FIELDS[f].get("unique") for f, _ in l["fields"])):
            err("tools/schema.py: own-item list %s declares a unique column." % l["title"])
    for need in ("Leave Requests", "Expense Claims"):
        if need not in own:
            err("%s must use own-item security." % need)
if exists("docs", "security-model.md"):
    sm = read("docs", "security-model.md")
    sm_matrix = sm.split("## 4. Permission matrix")[1].split("\n## ")[0] if "## 4. Permission matrix" in sm else ""
    rows = {m.group(1).strip(): [c.strip() for c in m.group(2).split("|")] for m in re.finditer(r"^\| ([^|]+) \| [^|]+ \| (.+) \|$", sm_matrix, re.M)}
    for l in S.LISTS:
        row = rows.get(l["title"])
        if not row:
            err("Security matrix lacks list %s." % l["title"])
            continue
        for g, cell in zip(GROUPS, row):
            want = l["security"].get(g, "No access")
            if cell != want:
                err("Security matrix %s/%s says %s, template grants %s." % (l["title"], g, cell, want))
        li = tpl_lists.get(l["title"])
        if li is not None:
            granted = {ra.get("Principal"): ra.get("RoleDefinition") for ra in li.iter(PNP + "RoleAssignment") if ra.get("Principal") != "{associatedownergroup}"}
            if granted != l["security"]:
                err("Template security of %s differs from the schema." % l["title"])
    if LIBRARY + " (library)" not in rows:
        err("Security matrix lacks the %s library." % LIBRARY)
    for need in ("Manager item grants", "Department folder permissions", "Scale limits", "50,000", "5,000", "Override List Behaviors"):
        if need not in sm:
            err("docs/security-model.md lacks '%s'." % need)
else:
    err("docs/security-model.md is missing.")

# ================================================================== 3. Dataverse model and solution
dv = None
try:
    dv = json.loads(read("dataverse", "tables.json"))
except Exception as e:  # noqa
    err("dataverse/tables.json invalid: %s" % e)
dv_names, dv_logical, dv_plural, dv_singular, dv_sets = set(), set(), set(), set(), set()
if dv:
    by_list = {t["sharePointList"]: t for t in dv["tables"] if t["sharePointList"]}
    if set(by_list) != set(ALL_LISTS):
        err("Dataverse tables and SharePoint lists differ: %s" % sorted(set(by_list) ^ set(ALL_LISTS)))
    if not any(t.get("sharePointLibrary") == LIBRARY for t in dv["tables"]):
        err("Dataverse model lacks the onboarding document table (library equivalent).")
    for t in dv["tables"]:
        dv_plural.add(t["pluralDisplayName"]); dv_singular.add(t["displayName"]); dv_logical.add(t["logicalName"]); dv_sets.add(t["entitySetName"])
        dv_names.add(t["primaryColumn"]["displayName"])
        dv_logical.add(t["primaryColumn"]["logicalName"])
        for c in t["columns"]:
            dv_logical.add(c["logicalName"]); dv_names.add(c["displayName"])
            if c["type"] == "Choice":
                labels = [x["label"] for x in c["choices"]]
                if labels != list_choices.get(c["sharePointColumn"]):
                    err("Choice values of %s differ between SharePoint and Dataverse." % c["sharePointColumn"])
                if any(x["value"] != S.option_value(c["sharePointColumn"], x["label"]) for x in c["choices"]):
                    err("Option values of %s do not follow the publisher prefix." % c["logicalName"])
        for r_ in t["relationships"]:
            dv_logical.add(r_["lookupColumn"]["logicalName"])
            if r_["referencedTable"] not in {x["logicalName"] for x in dv["tables"]}:
                err("Relationship %s references an unknown table." % r_["name"])
        if t["sharePointList"]:
            cols = {c["sharePointColumn"] for c in t["columns"] if c["type"] != "File"}
            if cols != list_fields.get(t["sharePointList"], set()) - {"Title"}:
                err("Dataverse table %s columns differ from the list: %s" % (t["logicalName"], sorted(cols ^ (list_fields.get(t["sharePointList"], set()) - {"Title"}))))
    led = by_list.get("Leave Balance Transactions")
    if not led or not any(k["columns"] == ["eelp_idempotencykey"] for k in led["alternateKeys"]):
        err("The ledger table must have an alternate key on eelp_idempotencykey.")
    for t_ in ("Leave Requests", "Expense Claims"):
        if t_ in by_list and not any(c["type"] == "File" for c in by_list[t_]["columns"]):
            err("Dataverse table for %s lacks a file column." % t_)
    if sum(len(t["relationships"]) for t in dv["tables"]) < 3:
        err("Dataverse model must define at least three relationships.")
    if len(dv.get("businessRules", [])) < 5:
        err("Dataverse model must define the business rules.")
    rows_csv = list(csv.DictReader(open(os.path.join(ROOT, "dataverse", "mapping.csv"), encoding="utf-8")))
    if len(rows_csv) != sum(len(t["columns"]) + 1 + len(t["relationships"]) for t in dv["tables"]):
        err("dataverse/mapping.csv row count does not match tables.json.")
SOL = os.path.join(ROOT, "dataverse", "solution")
if os.path.isdir(SOL):
    xml_ok = 0
    for f in glob.glob(os.path.join(SOL, "**", "*.xml"), recursive=True):
        try:
            ET.parse(f)
            xml_ok += 1
        except Exception as e:  # noqa
            err("%s is not well-formed XML: %s" % (os.path.relpath(f, ROOT), e))
    stats["solution XML files"] = xml_ok
    try:
        sx = ET.parse(os.path.join(SOL, "Other", "Solution.xml")).getroot()
        man = sx.find("SolutionManifest")
        if man.findtext("UniqueName") != S.SOLUTION_UNIQUE_NAME or man.find("Publisher").findtext("CustomizationPrefix") != "eelp" or man.find("Publisher").findtext("UniqueName") != "eelp":
            err("Solution.xml must declare unique name EELPCore and publisher eelp.")
        rc = [(x.get("type"), x.get("schemaName") or x.get("id")) for x in man.iter("RootComponent")]
        if dv:
            for t in dv["tables"]:
                if ("1", t["logicalName"]) not in rc:
                    err("Solution.xml lacks root component for table %s." % t["logicalName"])
        if len([x for x in rc if x[0] == "20"]) != 5:
            err("Solution.xml must include the five security roles.")
        if len([x for x in rc if x[0] == "29"]) != len(glob.glob(os.path.join(SOL, "Workflows", "*.json"))):
            err("Solution.xml workflow components differ from Workflows/.")
        if len([x for x in rc if x[0] == "380"]) != len(os.listdir(os.path.join(SOL, "environmentvariabledefinitions"))):
            err("Solution.xml environment variable components differ from environmentvariabledefinitions/.")
    except Exception as e:  # noqa
        err("dataverse/solution/Other/Solution.xml cannot be read: %s" % e)
    cust = read("dataverse", "solution", "Other", "Customizations.xml")
    for ln, c, d, sc in S.CONNECTION_REFERENCES:
        if sc in ("both", "dataverse") and ln not in cust:
            err("Customizations.xml lacks connection reference %s." % ln)
    if dv:
        for t in dv["tables"]:
            p = os.path.join(SOL, "Entities", t["logicalName"], "Entity.xml")
            if not os.path.exists(p):
                err("Solution lacks Entities/%s/Entity.xml." % t["logicalName"])
                continue
            ex = open(p, encoding="utf-8").read()
            for c in t["columns"]:
                if "<LogicalName>%s</LogicalName>" % c["logicalName"] not in ex:
                    err("Entity.xml of %s lacks column %s." % (t["logicalName"], c["logicalName"]))
            for k in t["alternateKeys"]:
                if k["logicalName"] not in ex:
                    err("Entity.xml of %s lacks alternate key %s." % (t["logicalName"], k["name"]))
    roles = json.loads(read("dataverse", "security-roles.json"))["roles"]
    if sorted(roles) != sorted(S.DV_ROLE_NAMES):
        err("Security roles must be %s." % S.DV_ROLE_NAMES)
    for role in S.DV_ROLE_NAMES:
        p = os.path.join(SOL, "Roles", role + ".xml")
        if not os.path.exists(p):
            err("Solution lacks Roles/%s.xml." % role)
            continue
        rx = ET.parse(p).getroot()
        privs = {(x.get("name"), x.get("level")) for x in rx.iter("RolePrivilege")}
        for ent, pr in roles[role].items():
            for k, lvl in pr.items():
                if ("prv%s%s" % (k, ent), lvl) not in privs:
                    err("Role %s XML lacks %s on %s at %s." % (role, k, ent, lvl))
    if roles["EELP Employee"].get("eelp_leavebalancetransaction"):
        err("EELP Employee must have no privilege on the ledger table.")
    if roles["EELP Employee"].get("eelp_leaverequest", {}).get("Read") != "Basic":
        err("EELP Employee must read only own leave requests (Basic).")
    for f in glob.glob(os.path.join(SOL, "Workflows", "*.json")):
        try:
            json.load(open(f, encoding="utf-8"))
        except Exception as e:  # noqa
            err("%s invalid JSON: %s" % (os.path.relpath(f, ROOT), e))
else:
    err("dataverse/solution/ is missing.")
if exists("dataverse", "migration-guide.md"):
    g = read("dataverse", "migration-guide.md")
    for need in ("pac solution pack", "pac solution import", "Why SharePoint is the default", "Data migration", "Flows", "Licensing"):
        if need not in g:
            err("dataverse/migration-guide.md lacks '%s'." % need)
else:
    err("dataverse/migration-guide.md is missing.")

# ================================================================== 4. flows
import build_flows  # noqa: E402
import flow_blocks as build_flows_blocks  # noqa: E402
FLOW_FILES = [fn for fn, _ in build_flows.FLOWS]
APPROVAL_FLOWS = ["leave-approval.json", "expense-approval.json", "document-approval.json", "onboarding-approval.json", "visitor-host-approval.json"]
ESCALATING = ["leave-approval.json", "expense-approval.json", "document-approval.json", "onboarding-approval.json"]
MANAGER_CHECKED = ["leave-approval.json", "expense-approval.json", "onboarding-approval.json"]
REFERENCE_CHECKED = {"leave-approval.json": "Leave Requests", "expense-approval.json": "Expense Claims", "onboarding-approval.json": "New Hire Requests"}
SERIAL_FLOWS = ["leave-balance-posting.json", "asset-status-sync.json", "leave-balance-access.json", "operations-maintenance.json"]
env_names = {e[0] for e in S.ENV_VARS}


def all_actions(acts, out=None):
    out = {} if out is None else out
    for k, v in acts.items():
        out[k] = v
        for sub in ("actions",):
            if isinstance(v.get(sub), dict):
                all_actions(v[sub], out)
        if isinstance(v.get("else"), dict):
            all_actions(v["else"].get("actions", {}), out)
        if isinstance(v.get("cases"), dict):
            for c in v["cases"].values():
                all_actions(c.get("actions", {}), out)
        if isinstance(v.get("default"), dict):
            all_actions(v["default"].get("actions", {}), out)
    return out


EELP = re.compile(r"\bEelp[A-Za-z0-9]+\b")
EMAIL = re.compile(r"(?<=[A-Za-z0-9._%+-])@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+)")  # the domain of every literal address


def action_name_counts(definition):
    """Every trigger and action name in the definition, nested scopes included. Power Automate requires unique names
    across the whole definition; all_actions() keeps one entry per name and would hide a duplicate."""
    counts = {}

    def walk(acts):
        for k, v in acts.items():
            counts[k] = counts.get(k, 0) + 1
            if isinstance(v.get("actions"), dict):
                walk(v["actions"])
            if isinstance(v.get("else"), dict):
                walk(v["else"].get("actions", {}))
            for c in (v.get("cases") or {}).values():
                walk(c.get("actions", {}))
            if isinstance(v.get("default"), dict):
                walk(v["default"].get("actions", {}))
    for k in definition.get("triggers", {}):
        counts[k] = counts.get(k, 0) + 1
    walk(definition.get("actions", {}))
    return counts


def check_duplicate_actions(rel, definition):
    return ["%s: action name %s is used %d times; names must be unique in a flow." % (rel, n, c)
            for n, c in sorted(action_name_counts(definition).items()) if c > 1]


def check_approval_actions(rel, aa):
    """Decisions are recorded in the Approval Queue: no flow waits on Microsoft Approvals."""
    return ["%s %s: StartAndWaitForAnApproval is not used; decisions are recorded on the Approval Queue and applied by the approval flow." % (rel, name)
            for name, a in aa.items() if isinstance(a.get("inputs"), dict) and a["inputs"].get("host", {}).get("operationId") == "StartAndWaitForAnApproval"]


QUEUE_DECISION_ACTIONS = ["Wait_For_{k}_Decision", "Delay_{k}_Poll", "Check_{k}_Queue_Items", "Get_{k}_Queue_Item", "Get_{k}_Decision_Editor", "Condition_{k}_Decision_Requested", "Set_{k}_Requested_By",
                          "Check_{k}_Requester_HR", "Check_{k}_Requester_Admin", "Condition_{k}_Authorized", "Condition_{k}_Approve", "Condition_{k}_Reject",
                          "Condition_{k}_Reason_Given", "Condition_{k}_Delegate_Valid", "Apply_{k}_Delegation", "Grant_{k}_Delegate_Access", "Notify_{k}_Delegate",
                          "Record_{k}_Approve", "Record_{k}_Reject", "Refuse_{k}_Unauthorized", "Notify_{k}_Unauthorized_Refused", "Refuse_{k}_Reason",
                          "Notify_{k}_Approver_Request", "Grant_{k}_Approver_Access", "Close_{k}_Queue_Items", "Expire_{k}_Queue_Items", "Set_{k}_Deadline"]


def check_queue_decisions(rel, aa, variant):
    """Queue-decision handling of every approval stage: the app writes the request on the Approval Queue item; the flow polls the item,
    checks the editor against the approver, the delegate, EELP HR and EELP Administrators, requires a reason for a rejection, validates
    the delegate, applies only the first valid decision (varOutcome guard) and closes or expires every item of the stage."""
    out = []
    stages = sorted({m.group(1) for n in aa for m in [re.match(r"^Wait_For_(\w+)_Decision$", n)] if m})
    if not stages:
        return ["%s: no decision stage polls the Approval Queue (Wait_For_<stage>_Decision)." % rel]
    for k in stages:
        for need in QUEUE_DECISION_ACTIONS:
            if need.format(k=k) not in aa:
                out.append("%s: decision stage %s lacks %s." % (rel, k, need.format(k=k)))
        w_ = aa.get("Wait_For_%s_Decision" % k, {})
        ex = json.dumps(w_.get("expression"))
        if w_.get("type") != "Until" or "varOutcome" not in ex or "varDeadline" not in ex or not w_.get("limit", {}).get("count"):
            out.append("%s: Wait_For_%s_Decision must be an Until loop that stops on a decision or at the deadline, with a count limit." % (rel, k))
        dl = aa.get("Delay_%s_Poll" % k, {})
        if dl.get("type") != "Wait" or dl.get("inputs", {}).get("interval", {}).get("count") != build_flows_blocks.DECISION_POLL_MINUTES:
            out.append("%s: Delay_%s_Poll must wait %d minutes." % (rel, k, build_flows_blocks.DECISION_POLL_MINUTES))
        rq = json.dumps(aa.get("Condition_%s_Decision_Requested" % k, {}).get("expression"))
        if "equals(variables('varOutcome'), '')" not in rq:
            out.append("%s: Condition_%s_Decision_Requested must apply a request only while no decision is applied (already-decided guard)." % (rel, k))
        au = json.dumps(aa.get("Condition_%s_Authorized" % k, {}).get("expression"))
        if "varRequestedBy" not in au or "Check_%s_Requester_HR" % k not in au or "Check_%s_Requester_Admin" % k not in au or ("EelpApproverEmail" not in au and "eelp_approveremail" not in au):
            out.append("%s: Condition_%s_Authorized must compare the editor with the approver and check EELP HR and EELP Administrators." % (rel, k))
        rb = json.dumps(aa.get("Set_%s_Requested_By" % k, {})) + json.dumps(aa.get("Get_%s_Decision_Editor" % k, {}))
        if "Decision_Editor" not in rb or ("['Editor']" not in rb if variant == "sharepoint" else "systemusers" not in rb):
            out.append("%s: Set_%s_Requested_By must read the person who changed the queue item (Editor or modified by)." % (rel, k))
        if "length(trim(" not in json.dumps(aa.get("Condition_%s_Reason_Given" % k, {}).get("expression")):
            out.append("%s: a rejection on stage %s must require a reason." % (rel, k))
        if variant == "sharepoint" and "roledefid=1073741827" not in json.dumps(aa.get("Grant_%s_Approver_Access" % k, {})):
            out.append("%s: Grant_%s_Approver_Access must grant Contribute, so the approver can record the decision." % (rel, k))
    return out


def check_condition_wrappers(rel, aa):
    """A condition never compares a boolean expression with true or false ({"equals": ["@equals(...)", true]});
    the expression itself is the condition."""
    out = []

    def walk(name, c):
        if isinstance(c, dict):
            for op, args in c.items():
                if isinstance(args, list) and any(isinstance(x, bool) for x in args):
                    out.append("%s %s: condition wraps a boolean expression in %s(..., %s); use the expression directly." % (rel, name, op, json.dumps([x for x in args if isinstance(x, bool)][0])))
                for x in (args if isinstance(args, list) else [args]):
                    walk(name, x)
    for name, a in aa.items():
        if a.get("type") == "If":
            walk(name, a.get("expression"))
    return out


def check_banned_functions(rel, text):
    return ["%s uses createArray() without arguments; write the empty array as json('[]')." % rel] if re.search(r"createArray\(\s*\)", text) else []


def check_mailbox_literals(rel, text):
    """Mailboxes come from environment variables; the only literal addresses allowed are the example.com defaults."""
    out = []
    for m in EMAIL.finditer(text):
        dom = m.group(1).lower()
        if dom.startswith("odata."):  # Dataverse annotation such as eelp_leavetype@OData.Community.Display.V1.FormattedValue
            continue
        if dom == "opzsi.com" or dom.endswith(".opzsi.com"):
            out.append("%s contains a personal mailbox literal (%s); use the eelp_AdministratorEmail environment variable." % (rel, m.group(0)))
        elif dom != "example.com":
            out.append("%s contains a mailbox literal outside example.com (%s); mailboxes come from environment variables." % (rel, m.group(0)))
    return sorted(set(out))


def target_list(definition, table):
    m = re.match(r"^@parameters\('([^']+)'\)$", table or "")
    return definition["parameters"].get(m.group(1), {}).get("defaultValue") if m else table


def check_required_writes(rel, definition, aa):
    """SharePoint PostItem and PatchItem: Title and every required column of the target list are written; a write to
    another list never copies a column blindly from the trigger item; Applied Transaction Keys only by Update_Balance."""
    out = []
    trig = list(definition["triggers"].values())[0]
    trig_list = target_list(definition, trig.get("inputs", {}).get("parameters", {}).get("table")) if trig.get("type") == "OpenApiConnection" else None
    for name, a in aa.items():
        if not isinstance(a.get("inputs"), dict) or a["inputs"].get("host", {}).get("operationId") not in ("PostItem", "PatchItem"):
            continue
        op, p = a["inputs"]["host"]["operationId"], a["inputs"]["parameters"]
        title = target_list(definition, p.get("table"))
        if title not in ALL_LISTS:
            continue  # reported by the unknown list check
        written = {}
        for k, v in p.items():
            m = re.match(r"^item/(\w+?)(/Value)?$", k)
            if m:
                written[m.group(1)] = v
        for f in S.required_columns(title):
            if f not in written or written[f] in (None, ""):
                out.append("%s %s: %s on %s lacks required field %s." % (rel, name, op, title, f))
        if op == "PatchItem" and title != trig_list:  # blind copy: the current value of an existing item taken from another list's trigger item
            for f, v in written.items():
                if isinstance(v, str) and re.match(r"^@\{?triggerOutputs\(\)\?\['body/%s(/Value)?'\]\}?$" % f, v):
                    out.append("%s %s: %s on %s copies %s from the trigger item of %s; read it from the target item or the flow context." % (rel, name, op, title, f, trig_list))
        if "EelpAppliedKeys" in written and not (rel.endswith("leave-balance-posting.json") and name == "Update_Balance"):
            out.append("%s %s: Applied Transaction Keys is written only by Update_Balance." % (rel, name))
    return out + check_target_titles(rel, definition, aa)


TRIGGER_TITLE = re.compile(r"triggerOutputs\(\)\s*\?\s*\[\s*'body/(?:Title|eelp_name)'\s*\]|triggerBody\(\)\s*\?\s*\[\s*'(?:Title|eelp_name)'\s*\]")


def check_target_titles(rel, definition, aa):
    """An update of another list than the trigger list takes Title from the target item or from explicit context for
    that item, never from the trigger Title, in any form (plain, interpolated, inside coalesce/concat). SharePoint
    PatchItem/PatchFileItem (item/Title) and Dataverse UpdateRecord (item/eelp_name). Live defect 2026-12-22: asset
    AST-0003 was renamed to the assignment reference ASG-SMOKE by Update_Asset_Status."""
    out = []
    trig = list(definition["triggers"].values())[0]
    tp = trig.get("inputs", {}).get("parameters", {}) if isinstance(trig.get("inputs"), dict) else {}
    if "table" in tp:
        trig_list, sp = target_list(definition, tp["table"]), True
    elif "subscriptionRequest/entityname" in tp:
        trig_list, sp = tp["subscriptionRequest/entityname"], False
    else:
        return out  # Power Apps or recurrence trigger: no trigger item
    for name, a in aa.items():
        if not isinstance(a.get("inputs"), dict):
            continue
        op, p = a["inputs"].get("host", {}).get("operationId"), a["inputs"].get("parameters", {})
        if sp and op in ("PatchItem", "PatchFileItem"):
            title, same = target_list(definition, p.get("table")), target_list(definition, p.get("table")) == trig_list
            val = p.get("item/Title")
        elif not sp and op in ("UpdateRecord", "UpdateOnlyRecord"):
            title = p.get("entityName")
            same = title in (S.dv_entityset(t) for t in ALL_LISTS if S.dv_entity(t) == trig_list)
            val = p.get("item/eelp_name")
        else:
            continue
        if not same and isinstance(val, str) and TRIGGER_TITLE.search(val):
            out.append("%s %s: %s on %s takes Title from the trigger item of %s (%s); Title must come from the target item or explicit context for %s."
                       % (rel, name, op, title, trig_list, val, title))
    return out


COUNTER_ACTIONS = ("Count_%s", "Get_%s_Counter", "Condition_%s_Counter_Exists", "Update_%s_Counter", "Create_%s_Counter")


def check_counters(rel, definition, aa, variant):
    """COUNTERS in tools/flows_maintenance.py is the single source of truth: every row has its five actions, every counter
    action belongs to a row, and each action counts and writes exactly what its row defines (list, column, value, name,
    module, audience)."""
    out = []
    rows = {r[0]: r for r in build_flows.COUNTERS}
    if len(rows) != len(build_flows.COUNTERS):
        out.append("%s: COUNTERS has duplicate action keys." % rel)
    groups = {n[len("Count_"):] for n in aa if n.startswith("Count_")} | {m.group(1) or m.group(2) for m in (re.match(r"^(?:Get|Update|Create)_(\w+)_Counter$|^Condition_(\w+)_Counter_Exists$", n) for n in aa) if m}
    for g in sorted(groups - set(rows)):
        out.append("%s: counter actions for '%s' have no row in COUNTERS." % (rel, g))
    for key in rows:
        for pat in COUNTER_ACTIONS:
            if pat % key not in aa:
                out.append("%s: COUNTERS row %s has no action %s." % (rel, key, pat % key))
    found = {n[len("Count_"):] for n in aa if n.startswith("Count_")}
    if found != set(rows):
        out.append("%s: counter actions %s differ from build_flows.COUNTERS %s." % (rel, sorted(found), sorted(rows)))
    for n in aa:
        if re.search(r"(^|_)C\d{2}(_|$)", n):
            out.append("%s: action %s uses a numbered counter name; use the business key from COUNTERS." % (rel, n))
    for key, (k, name, lst, field, value, mod, aud) in rows.items():
        a = aa.get("Count_" + key)
        if a is None:
            continue
        p = a["inputs"]["parameters"]
        flt = p.get("$filter", "")
        if variant == "sharepoint":
            ok = target_list(definition, p.get("table")) == lst and flt == "%s eq '%s'" % (field, value)
        else:
            ok = p.get("entityName") == S.dv_entityset(lst) and flt == "%s eq %d" % (S.dv_logical(field), S.option_value(field, value))
        if not ok:
            out.append("%s Count_%s does not count %s = %s on %s as COUNTERS defines." % (rel, key, field, value, lst))
        for wn in ("Create_%s_Counter" % key, "Update_%s_Counter" % key):
            w = aa.get(wn, {}).get("inputs", {}).get("parameters", {})
            if w.get("item/Title", w.get("item/eelp_name")) != name:
                out.append("%s %s must write the counter name '%s'." % (rel, wn, name))
            for f, v in (("EelpSourceModule", mod), ("EelpCounterAudience", aud)):
                got = w.get("item/%s/Value" % f) if variant == "sharepoint" else w.get("item/" + S.dv_logical(f))
                want = v if variant == "sharepoint" else S.option_value(f, v)
                if got != want:
                    out.append("%s %s writes %s %r; COUNTERS defines %r." % (rel, wn, f, got, v))
    return out


def seed_row_errors(source, rows):
    """rows: (list title, row label, {column: value}) for every seed row of one source. Returns one message per bad field,
    naming the source, the list, the row and the field. Blank means missing, None, empty or whitespace only (S.is_blank)."""
    out = []
    for title, label, row in rows:
        if title not in ALL_LISTS and title != LIBRARY:
            out.append("%s: %s targets unknown list '%s'." % (source, label, title))
            continue
        for _, msg in S.seed_row_problems(title, row):
            out.append("%s: list '%s' %s: %s." % (source, title, label, msg))
    return out


PS_UNSET = object()  # a PowerShell expression that evaluates to nothing ($null or an undefined variable)


def ps_value(expr, known_vars):
    """Static value of a sample-data expression in Import-SampleData.ps1, enough to tell blank from filled."""
    e = expr.strip()
    if len(e) >= 2 and e[0] == e[-1] == "'":
        return e[1:-1].replace("''", "'")
    if len(e) >= 2 and e[0] == e[-1] == '"':
        body = e[1:-1]
        for v in re.findall(r"\$(\w+)", body):
            if v.lower() not in known_vars:
                return PS_UNSET  # under StrictMode the import throws; here it would expand to nothing
        return body
    m = re.match(r"^\$(\w+)", e)
    if m:
        v = m.group(1).lower()
        if v == "null" or v not in known_vars:
            return PS_UNSET
        return True if v == "true" else False if v == "false" else e
    return e


def ps_sample_rows(text):
    """(list title, row label, {column: value}) for every @{ } row in the $data table of Import-SampleData.ps1, plus a list
    of rows the parser cannot read (so no row escapes the required-field check)."""
    known = {m.lower() for m in re.findall(r"^\$(\w+)\s*=", text, re.M)} | {"true", "false"}
    known |= {m.lower() for m in re.findall(r"\[string\]\$(\w+)", text)}
    rows, unreadable, cur, n = [], [], None, 0
    pair = re.compile(r"(\w+)\s*=\s*('(?:[^']|'')*'|\"[^\"]*\"|[^;}]+?)\s*(?=;|\}\s*,?\s*$)")
    for ln, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^    '([^']+)' = @\($", line)
        if m:
            cur, n = m.group(1), 0
            continue
        st = line.strip()
        if cur and st.startswith("@{"):
            n += 1
            if not re.match(r"^@\{.*\}\s*,?$", st):
                unreadable.append("scripts/Import-SampleData.ps1 line %d: list '%s' row %d is not a single-line @{ ... } row; the required-field check cannot read it." % (ln, cur, n))
                continue
            body = st[2:st.rstrip(",").rstrip().rfind("}")]
            vals = {k: ps_value(v, known) for k, v in pair.findall(body + "}")}
            vals = {k: (None if v is PS_UNSET else v) for k, v in vals.items()}
            label = "row %d (line %d, Title %r)" % (n, ln, vals.get("Title"))
            rows.append((cur, label, vals))
        elif st == ")":
            cur = None
    return rows, unreadable
flow_defs, flow_names = {"sharepoint": {}, "dataverse": {}}, {}
for variant, folder in (("sharepoint", "flow"), ("dataverse", os.path.join("flow", "dataverse"))):
    for fn in FLOW_FILES:
        rel = os.path.join(folder, fn)
        try:
            d = json.loads(read(rel))
        except Exception as e:  # noqa
            err("%s invalid JSON: %s" % (rel, e))
            continue
        definition = d["properties"]["definition"]
        flow_defs[variant][fn] = definition
        flow_names.setdefault(fn, set()).add(d["properties"]["displayName"])
        acts = definition["actions"]
        for need in ("Scope_Main", "Scope_Catch", "Terminate_Failed"):
            if need not in acts:
                err("%s lacks %s." % (rel, need))
        if set(acts.get("Scope_Catch", {}).get("runAfter", {}).get("Scope_Main", [])) != {"Failed", "TimedOut"}:
            err("%s: Scope_Catch must run after Scope_Main Failed and TimedOut." % rel)
        trig = list(definition["triggers"].values())[0]
        runs = trig.get("runtimeConfiguration", {}).get("concurrency", {}).get("runs")
        if fn in APPROVAL_FLOWS and runs != build_flows.APPROVAL_RUNS:
            err("%s: approval flows wait for days per run and must allow %d parallel runs, found %s." % (rel, build_flows.APPROVAL_RUNS, runs))
        if fn in SERIAL_FLOWS and runs != 1:
            err("%s: trigger concurrency must be 1 (single writer)." % rel)
        if trig.get("type") == "OpenApiConnection" and not trig.get("conditions"):
            err("%s: list trigger has no trigger condition." % rel)
        aa = all_actions(acts)
        text = json.dumps(d)
        for e in check_duplicate_actions(rel, definition) + check_condition_wrappers(rel, aa) + check_approval_actions(rel, aa) + check_banned_functions(rel, text) + check_mailbox_literals(rel, text) + \
                (check_queue_decisions(rel, aa, variant) if fn in APPROVAL_FLOWS else []):
            err(e)
        if variant == "sharepoint":
            for e in check_required_writes(rel, definition, aa):
                err(e)
        else:
            for e in check_target_titles(rel, definition, aa):
                err(e)
        if fn == "operations-maintenance.json":
            for e in check_counters(rel, definition, aa, variant):
                err(e)
        for name, a in aa.items():
            if a.get("type") in ("OpenApiConnection", "OpenApiConnectionWebhook"):
                op = a["inputs"]["host"]["operationId"]
                rp = a["inputs"].get("retryPolicy", {}).get("type")
                if rp != "exponential":
                    err("%s %s: connector actions must use exponential retry." % (rel, name))
            if a.get("type") == "Foreach" and a.get("runtimeConfiguration", {}).get("concurrency", {}).get("repetitions") != 1:
                err("%s %s: loops must run one repetition at a time." % (rel, name))
        for m in re.finditer(r"parameters\('([^']+) \((eelp_\w+)\)'\)", text):
            if m.group(2) not in env_names:
                err("%s uses unknown environment variable %s." % (rel, m.group(2)))
            elif "%s (%s)" % (m.group(1), m.group(2)) not in definition["parameters"]:
                err("%s references parameter %s that it does not declare." % (rel, m.group(1)))
        if variant == "sharepoint":
            for tok in set(EELP.findall(text)):
                if tok not in tpl_fields:
                    err("%s references unknown column %s." % (rel, tok))
            for name, a in aa.items():
                p = a.get("inputs", {}).get("parameters", {}) if isinstance(a.get("inputs"), dict) else {}
                tv = p.get("table") if isinstance(p, dict) else None
                if isinstance(tv, str):
                    m = re.match(r"@parameters\('([^']+)'\)$", tv)
                    val = definition["parameters"].get(m.group(1), {}).get("defaultValue") if m else tv
                    if val not in ALL_LISTS + [LIBRARY]:
                        err("%s %s targets unknown list %s." % (rel, name, tv))
                for k, v in (p.items() if isinstance(p, dict) else []):
                    m = re.match(r"item/(Eelp\w+)/Value$", k)
                    if m and isinstance(v, str) and not v.startswith("@"):
                        if v not in list_choices.get(m.group(1), []):
                            err("%s %s writes '%s', not a choice of %s." % (rel, name, v, m.group(1)))
            for m in re.finditer(r"equals\([^,()]*?(Eelp\w+)/Value'\], '([^']+)'\)", text):
                if m.group(2) not in list_choices.get(m.group(1), []):
                    err("%s compares %s with unknown choice '%s'." % (rel, m.group(1), m.group(2)))
        else:
            for tok in set(re.findall(r"\beelp_[a-z0-9]+\b", text)):
                if tok not in dv_logical and tok not in dv_sets and tok + "id" not in {x + "id" for x in dv_logical} and not tok.endswith("_key") \
                        and tok not in {e[0].lower() for e in S.ENV_VARS} and not any(tok == t_["logicalName"] + "id" for t_ in (dv or {}).get("tables", [])):
                    err("%s references unknown Dataverse name %s." % (rel, tok))
            if "shared_sharepointonline" in text:
                err("%s (Dataverse variant) uses the SharePoint connector." % rel)
        # functional structure
        if fn in APPROVAL_FLOWS:
            if any(a.get("type") == "Wait" and not re.match(r"^Delay_\w+_Poll$", n) for n, a in aa.items()):
                err("%s may wait only for the decision poll; reminders are sent by the maintenance flow." % rel)
            if not any(n.startswith("Create_") and n.endswith("_Queue_Item") for n in aa) or not any(n.startswith("Grant_") and "Approver" in n for n in aa):
                err("%s must create an Approval Queue item and grant the approver access." % rel)
            for f_ in ("EelpDecisionBy", "EelpDecisionOn", "EelpCorrelationId", "EelpAuditNote") if variant == "sharepoint" else ("eelp_decisionby", "eelp_decisionon", "eelp_correlationid", "eelp_auditnote"):
                if f_ not in text:
                    err("%s does not write the audit field %s." % (rel, f_))
        if fn in ESCALATING and "Get_Escalation_Manager" not in aa:
            err("%s lacks escalation to the manager's manager." % rel)
        if fn in MANAGER_CHECKED:
            if aa.get("Get_Directory_Manager", {}).get("inputs", {}).get("host", {}).get("operationId") != "Manager_V2":
                err("%s must re-derive the manager server-side with Get manager (V2)." % rel)
            if "Flag_Manager_Mismatch" not in aa or "Notify_HR_Manager_Mismatch" not in aa or "Flag_No_Manager" not in aa:
                err("%s must reject a manager mismatch or a missing manager to Human Resources." % rel)
            elif "Error" not in json.dumps(aa["Flag_Manager_Mismatch"]) and str(S.option_value("EelpLeaveStatus", "Error"))[:4] not in json.dumps(aa["Flag_Manager_Mismatch"]):
                err("%s: a manager mismatch must set status Error." % rel)
        if fn in REFERENCE_CHECKED:
            dup = aa.get("Get_Items_With_Same_Reference")
            if dup is None or "Flag_Duplicate_Reference" not in aa or "Stop_Duplicate_Reference" not in aa:
                err("%s must stop a second item with the same reference (%s is an own-item list without a unique column)." % (rel, REFERENCE_CHECKED[fn]))
            elif list(dup.get("runAfter", {})) != ["Mark_In_Review"] or list(aa["Condition_Reference_Duplicate"].get("runAfter", {})) != ["Get_Items_With_Same_Reference"]:
                err("%s: the duplicate reference check must run directly after Mark_In_Review, before the manager check and the approval." % rel)
        if fn == "document-approval.json" and "Get_Matrix_Rule" not in aa:
            err("%s must resolve the approver from the Approval Matrix." % rel)
        if fn == "expense-approval.json":
            for need in ("Get_Receipts", "Condition_Receipt_Present", "Stage_Finance", "Get_Receipts_Before_Finance"):
                if need not in aa:
                    err("%s lacks %s." % (rel, need))
        if fn == "leave-approval.json":
            for need in ("Get_Existing_Deduction", "Condition_Deduction_Missing", "Create_Deduction_Entry", "Create_Reversal_Entry", "Get_Existing_Reversal", "Get_Balance_Precheck"):
                if need not in aa:
                    err("%s lacks %s." % (rel, need))
        if fn == "operations-maintenance.json":
            for need in ("Get_Reminders_Due", "Send_Approval_Reminder", "Stamp_Reminder", "Get_Unverified_LeaveRequests", "Flag_Unverified_ExpenseClaims"):
                if need not in aa:
                    err("%s lacks %s." % (rel, need))
        if fn == "request-action.json" and "Condition_LeaveRequests_Owner" not in aa:
            err("%s must check that the caller owns the request." % rel)
        if fn == "leave-balance-posting.json":
            if "Condition_Already_Applied" not in aa or "max(0, add(" not in text or "Get_Entry" not in aa:
                err("%s must check applied keys, re-read the entry and floor the balance at zero." % rel)
    stats["%s flows" % variant] = len(flow_defs[variant])
for fn in FLOW_FILES:
    if len(flow_names.get(fn, set())) != 1:
        err("%s: SharePoint and Dataverse variants must share one display name (the app calls it by name)." % fn)
    sp_a = set(all_actions(flow_defs["sharepoint"].get(fn, {}).get("actions", {})))
    dv_a = set(all_actions(flow_defs["dataverse"].get(fn, {}).get("actions", {})))
    adapter_only = {"Get_Creator", "Get_HR_Group", "Grant_Contract_HR", "Get_Admin_Group", "Grant_Contract_Admin"}
    if sp_a ^ dv_a:
        diff = sorted(x for x in (sp_a ^ dv_a) - adapter_only if not x.endswith("_Creator"))
        if diff:
            err("%s: SharePoint and Dataverse variants differ in actions %s." % (fn, diff[:6]))
ev = json.loads(read("flow", "environment-variables.json"))
if {e["schemaName"] for e in ev["environmentVariables"]} != env_names:
    err("flow/environment-variables.json differs from the schema.")

# ---- simulation of every scenario
cases = json.loads(read("flow", "test-cases.json"))["cases"]
seed_rows_checked = 0
for c in cases:  # scenario data is seed data: every stored row carries Title and every required column, non-blank and valid
    rows_ = [(lst, "row %d (ID %s, Title %r)" % (n, it.get("ID"), it.get("Title")), it)
             for lst, its in c["store"].items() if lst != "attachments" for n, it in enumerate(its, 1)]
    seed_rows_checked += len(rows_)
    stats["seed rows checked for required fields (flow/test-cases.json)"] = seed_rows_checked
    for e in seed_row_errors("flow/test-cases.json %s" % c["id"], rows_):
        err(e)
    if c.get("required") != {l["title"]: S.required_columns(l["title"]) for l in S.LISTS}:
        err("flow/test-cases.json %s: the simulator's required columns differ from the schema." % c["id"])
# mailbox literals: flow definitions, the solution copies and the environment variable defaults
for dp, dn, fns in list(os.walk(os.path.join(ROOT, "flow"))) + list(os.walk(os.path.join(ROOT, "dataverse", "solution"))):
    for f in fns:
        rel_ = os.path.relpath(os.path.join(dp, f), ROOT)
        for e in check_mailbox_literals(rel_, read(rel_)) + check_banned_functions(rel_, read(rel_)):
            err(e)
sp_defs = flow_defs["sharepoint"]
fails = 0
for c in cases:
    errs, _sim = flowsim.run_scenario(sp_defs, S.FIELDS, c)
    if errs:
        fails += 1
        for e in errs[:4]:
            err("Flow scenario %s (%s): %s" % (c["id"], c["title"], e))
stats["flow scenarios executed"] = len(cases)
stats["flow scenarios passed"] = len(cases) - fails
REQUIRED_SCENARIOS = {"double run": "LV-03", "failure after ledger": "LV-04", "failure after balance update": "LV-05", "insufficient balance": "LV-06", "reversal": "LV-08",
                      "approve": "LV-01", "reject": "LV-02", "timeout and escalation": "LV-15", "finance stage": "EX-04", "missing receipt": "EX-02",
                      "manager mismatch": "LV-11", "no manager": "LV-12", "matrix mismatch": "DA-02", "host approval": "VS-02", "asset sync": "AS-01",
                      "asset keeps its Title on assignment": "AS-06", "asset found by its tag after assignment": "AS-07",
                      "requester cannot act on another request": "RA-02", "reminder after 3 days": "MT-05", "approval set outside the flow": "MT-06",
                      "per-currency threshold": "EX-12", "balance read grant": "BA-01",
                      "onboarding full approval": "E2E-OB-01", "operations maintenance success": "E2E-OPS-01", "leave cancel through Request Action end to end": "E2E-LV-01",
                      "Get User Context failure": "UC-03", "Request Action failure": "RA-10", "Attach File failure": "AT-06", "Submit Document failure": "SD-05",
                      "leave draft cancel": "RA-09", "new hire cancel": "RA-08", "visit cancelled only by its registrant": "RA-11",
                      "in-app approve": "QD-01", "in-app reject needs a reason": "QD-02", "in-app delegate": "QD-03", "bulk approve": "QD-04",
                      "unauthorized decision refused": "QD-05", "double decision ignored": "QD-06", "HR decides for an absent approver": "QD-07",
                      "delegation to the submitter refused": "QD-08", "decision written by a non-person refused": "QD-09", "two-stage decision in the app": "QD-10",
                      "bulk delegate": "QD-11"}
ids = {c["id"] for c in cases}
for what, cid in REQUIRED_SCENARIOS.items():
    if cid not in ids:
        err("Flow scenario %s (%s) is missing." % (cid, what))
for fn in FLOW_FILES:
    if not any(c["flow"] == fn for c in cases):
        err("No scenario exercises %s." % fn)
# ---- sensitivity self-test: the simulator must catch a broken idempotency guard and a broken approval timeout
import copy as _copy  # noqa: E402
by_id = {c["id"]: c for c in cases}
mut = _copy.deepcopy(sp_defs)
try:
    pa = all_actions(mut["leave-balance-posting.json"]["actions"])
    pa["Condition_Already_Applied"]["expression"] = "@false"
    if not flowsim.run_scenario(mut, S.FIELDS, by_id["LV-05"])[0]:
        err("Simulator self-test: removing the applied-key check was not detected.")
    mut = _copy.deepcopy(sp_defs)
    la = all_actions(mut["leave-approval.json"]["actions"])
    la["Set_Manager_Deadline"]["inputs"]["value"] = "@addDays(utcNow(), 30)"
    if not flowsim.run_scenario(mut, S.FIELDS, by_id["LV-15"])[0]:
        err("Simulator self-test: changing the 7 day decision deadline was not detected.")
    for cid_, act_ in (("QD-05", "Condition_Manager_Authorized"), ("QD-02", "Condition_Manager_Reason_Given"), ("QD-08", "Condition_Manager_Delegate_Valid")):
        mut = _copy.deepcopy(sp_defs)  # queue decisions: removing a guard must make its scenario fail
        all_actions(mut["leave-approval.json"]["actions"])[act_]["expression"] = "@true"
        if not flowsim.run_scenario(mut, S.FIELDS, by_id[cid_])[0]:
            err("Simulator self-test: replacing %s with true was not detected by %s." % (act_, cid_))
    mut = _copy.deepcopy(sp_defs)
    del all_actions(mut["leave-approval.json"]["actions"])["Wait_For_Manager_Decision"]["actions"]["Check_Manager_Queue_Items"]["actions"]["Condition_Manager_Decision_Requested"]
    if not check_queue_decisions("self-test leave-approval.json", all_actions(mut["leave-approval.json"]["actions"]), "sharepoint"):
        err("Validator self-test: an approval flow without queue-decision handling was not detected.")
    mut = _copy.deepcopy(sp_defs)
    ea = all_actions(mut["expense-approval.json"]["actions"])
    ea["Condition_Receipt_Present"]["expression"] = "@true"
    if not flowsim.run_scenario(mut, S.FIELDS, by_id["EX-02"])[0]:
        err("Simulator self-test: removing the receipt check was not detected.")
    mut = _copy.deepcopy(sp_defs)  # live defect 2026-12-22: asset Title taken from the trigger (assignment) item
    aa_ = all_actions(mut["asset-status-sync.json"]["actions"])
    aa_["Update_Asset_Status"]["inputs"]["parameters"]["item/Title"] = "@triggerOutputs()?['body/Title']"
    if not flowsim.run_scenario(mut, S.FIELDS, by_id["AS-06"])[0]:
        err("Simulator self-test: an asset Title taken from the trigger item was not detected.")
    if not check_target_titles("self-test asset-status-sync.json", mut["asset-status-sync.json"], aa_):
        err("Validator self-test: an asset Title taken from the trigger item was not detected.")
    dv_mut = _copy.deepcopy(flow_defs["dataverse"]["asset-status-sync.json"])
    dva = all_actions(dv_mut["actions"])
    dva["Update_Asset_Status"]["inputs"]["parameters"]["item/eelp_name"] = "@{triggerOutputs()?['body/eelp_name']}"
    if not check_target_titles("self-test dataverse asset-status-sync.json", dv_mut, dva):
        err("Validator self-test: a Dataverse asset name taken from the trigger row was not detected.")
    stats["simulator self-tests"] = 8
except KeyError as e:
    err("Simulator self-test could not run: %s" % e)

# ================================================================== 5. app specifications
SPECS = {"ALL": "app-spec.md", "SP": "app-spec-sharepoint.md", "DV": "app-spec-dataverse.md"}
CONTROL_RE = re.compile(r"\b((?:con|gal|lbl|txt|dd|dp|rdo|btn|ico|cmb|chk|att)[A-Z][A-Za-z0-9]*_[A-Z][a-z])\b")
REQUIRED_SCREENS = ["scrHome", "scrMyWork", "scrManagerApprovals", "scrDashboard", "scrLeave", "scrNewLeave", "scrExpenses", "scrExpense", "scrOnboarding", "scrNewHire", "scrJourney",
                    "scrAssets", "scrAssetForm", "scrVisitors", "scrVisitorForm", "scrDocuments", "scrDocumentForm", "scrRecord", "scrAdminDiagnostics"]
SYSTEM_QUOTED = {"Modified On", "Created On", "Created By", "Primary Email"}  # system columns: modified and created date, item author, author mailbox (Dataverse user)
enum_re = re.compile(r"^[A-Z][A-Za-z ]+ \(EELP [A-Za-z ]+\)$")


def strip(b):
    b = re.sub(r"(?m)^\s*//[^\n]*", "", b)
    return re.sub(r'"(?:[^"]|"")*"', '""', b)


def balanced(b):
    b = re.sub(r"(?m)^\s*//[^\n]*", "", b)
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


specs = {}
for mode, fn in SPECS.items():
    if not exists("app", fn):
        err("app/%s is missing." % fn)
        continue
    spec = read("app", fn)
    specs[mode] = spec
    tag = "app/" + fn
    if not spec.startswith("# %s canvas app specification" % S.APP_NAME):
        err("%s must be titled with the app name %s." % (tag, S.APP_NAME))
    if re.search(r"EELP Employee\b(?!s)", spec):
        err("%s still uses the old app name." % tag)
    if mode == "SP" and re.search(r"dataverse", spec, re.I):
        err("%s mentions Dataverse %d time(s); the SharePoint build must have none." % (tag, len(re.findall(r"dataverse", spec, re.I))))
    if mode == "DV" and re.search(r"sharepoint", spec, re.I):
        err("%s mentions SharePoint %d time(s); the Dataverse build must have none." % (tag, len(re.findall(r"sharepoint", spec, re.I))))
    blocks = re.findall(r"```powerfx\n(.*?)\n```", spec, re.S)
    screens = re.findall(r"^### 9\.\d+ (.+?) \(`(scr\w+)`\)", spec, re.M)
    sn = {s for _, s in screens}
    for need in REQUIRED_SCREENS:
        if need not in sn:
            err("%s lacks screen %s." % (tag, need))
    controls = re.findall(r"^\| \d+ \| `(\w+)` \| ([^|]+) \| `(\w+)` \|", spec, re.M)
    cnames = [c[0] for c in controls]
    if len(cnames) != len(set(cnames)):
        err("%s: duplicate control names %s." % (tag, sorted({n for n in cnames if cnames.count(n) > 1})[:5]))
    cset = set(cnames)
    ctype = {n: t.strip() for n, t, _ in controls}
    for n, t, parent in controls:
        if not re.match(r"^(con|gal|lbl|txt|dd|dp|rdo|btn|ico|cmb|chk|att)[A-Z][A-Za-z0-9]*_[A-Z][a-z]$", n):
            err("%s: control %s violates the naming convention." % (tag, n))
        if parent != "Screen" and parent not in cset:
            err("%s: control %s has unknown parent %s." % (tag, n, parent))
    declared = set(re.findall(r"^\| `(col\w+)`", spec, re.M))
    tables = set(ALL_LISTS) if mode in ("ALL", "SP") else set()
    tables |= dv_plural if mode in ("ALL", "DV") else set()
    allowed_q = tables | dv_singular | dv_names | SYSTEM_QUOTED
    onstart = next((b for b in blocks if "Set(varUserEmail" in b), None)
    if onstart is None:
        err("%s: App.OnStart not found." % tag)
        continue
    if mode == "ALL" and not onstart.startswith('// 1. Data source switch') or (mode == "ALL" and onstart.index('Set(varDataSource, "SharePoint");') > 200):
        err("%s: varDataSource must be the first statement of App.OnStart." % tag)
    if mode != "ALL" and "varDataSource" in spec:
        err("%s: a single-source build must not contain the varDataSource switch." % tag)
    loader = onstart.split("// 7.")[1] if "// 7." in onstart else ""
    for b in blocks:
        s = strip(b)
        if not balanced(b):
            err("%s: unbalanced brackets or quotes in formula starting: %s" % (tag, b.strip()[:80].replace("\n", " ")))
        for tok in set(EELP.findall(s)):
            if tok not in tpl_fields:
                err("%s: unknown column %s." % (tag, tok))
        for q in re.findall(r"'([^']+)'", s):
            if q not in allowed_q and not enum_re.match(q):
                err("%s: unknown quoted name '%s'." % (tag, q))
        for tok in re.findall(r"\bcol[A-Z]\w+", s):
            if tok not in declared:
                err("%s: undeclared collection %s." % (tag, tok))
        for m in CONTROL_RE.findall(s):
            if m not in cset:
                err("%s: formula references unknown control %s." % (tag, m))
        for m in re.findall(r"\bscr[A-Z]\w+", s):
            if m not in sn:
                err("%s: formula navigates to unknown screen %s." % (tag, m))
        for m in re.findall(r"\bic_\w+_24_regular\b", s):
            if not exists("app", "media", m + ".svg"):
                err("%s: media %s has no file in app/media." % (tag, m))
        touches = [q for q in re.findall(r"'([^']+)'", s) if q in tables]
        if mode == "ALL" and touches and "varDataSource" not in s:
            err("%s: a formula uses a data source without the varDataSource switch: %s" % (tag, touches[:2]))
        if "Patch(" in s and mode == "ALL":
            sp_hit = any(("Patch('%s'" % t) in s for t in ALL_LISTS)
            dv_hit = any(("Patch('%s'" % t) in s for t in dv_plural)
            if not (sp_hit and dv_hit):
                err("%s: a Patch block lacks the SharePoint or the Dataverse branch." % tag)
    # screens bind collections: Items never name a data source
    for sec_ in spec.split("\n#### `")[1:]:
        cname = sec_.split("`", 1)[0]
        im = re.search(r"\*\*Items\*\*\n```powerfx\n(.*?)\n```", sec_.split("\n### ")[0], re.S)
        if im and not cname.startswith(("cmb",)) and any(("'%s'" % t) in im.group(1) for t in tables):
            err("%s: %s binds Items directly to a data source; screens must bind collections." % (tag, cname))
        if im and not cname.startswith("cmb") and not re.search(r"\bcol[A-Z]|^\[", im.group(1).strip()):
            err("%s: %s Items must be a collection or a fixed option list." % (tag, cname))
    # approver rule: no editable approver or manager input anywhere
    for n, t in ctype.items():
        if t in ("Text input", "Text input (multiline)", "Combo box", "Dropdown") and re.search(r"Manager|Approver", n):
            err("%s: control %s is an editable approver or manager input." % (tag, n))
    for cap in re.findall(r'lblCap\w+` \(Label\)\n\n\*\*Text\*\*\n```powerfx\n"([^\n]*)"', spec):
        if re.search(r"(manager|approver)", cap, re.I) and "read-only" not in cap.lower() and "company directory" not in cap.lower() and "approval matrix" not in cap.lower():
            err("%s: field caption '%s' suggests an editable approver." % (tag, cap))
    for m in re.finditer(r"(EelpManagerEmail|EelpApproverEmail|'Manager Email'|'Approver Email'): ([^,}]+)", "\n".join(blocks)):
        if m.group(2).strip() not in ("varManagerEmail", "varDocApprover", "varUserEmail"):
            err("%s: %s is written from '%s'; approvers come only from the directory or the approval matrix." % (tag, m.group(1), m.group(2).strip()))
    if "Office365Users.ManagerV2(varUserEmail)" not in onstart:
        err("%s: the manager must be resolved with Office365Users.ManagerV2 in App.OnStart." % tag)
    for key in ("btnLeaveSubmit_Lv", "btnExpenseSubmit_Ex", "btnNewHireSubmit_Nh"):
        blk = re.search(r"#### `%s` \(Button\)(.*?)(?=\n#### )" % key, spec, re.S)
        if not blk or "!varHasManager" not in blk.group(1) or "varHrMailbox" not in blk.group(1):
            err("%s: %s must block submission without a directory manager and name the Human Resources mailbox." % (tag, key))
    if "varContext.hrmailbox" not in onstart:
        err("%s: the Human Resources mailbox must come from the eelp_HumanResourcesMailbox environment variable through EELPGetUserContext." % tag)
    # attachments
    for att in ("attLeave_Lv", "attReceipt_Ex", "attDocument_Df"):
        if ctype.get(att) != "Attachments (modern)":
            err("%s: %s must be an Attachments (modern) control." % (tag, att))
    if spec.count('["pdf", "jpg", "jpeg", "png"]') < 2 or "LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Receipt && CountRows(attReceipt_Ex.Attachments) = 0" not in spec:
        err("%s: attachment type validation or the per-currency receipt rule is missing." % tag)
    for nd in ('EELPRequestAction.Run("Leave Requests", varSavedId, "Submit")', 'EELPRequestAction.Run("Expense Claims", varSavedId, "Submit")', 'EELPRequestAction.Run("Leave Requests", ThisItem.ItemId, "Cancel")'):
        if nd not in spec:
            err("%s: requesters must submit and cancel through EELPRequestAction (%s)." % (tag, nd))
    for m in re.finditer(r"(EelpLeaveStatus|EelpExpenseStatus|'Leave Status'|'Expense Status'): (\{Value: )?(LookUp\(Choices\([^)]*\), Value = )?\"(Submitted|Cancelled|Approved)\"", "\n".join(blocks)):
        err("%s: the app writes status %s directly; status changes after creation go through flows." % (tag, m.group(4)))
    # create and decision paths per module
    paths = {
        "Leave": ["Defaults(%s)" % ("'Leave Requests'" if mode != "DV" else "'EELP Leave Requests'"), "EELPAttachFile.Run(\"Leave Requests\""],
        "Expense": ["Defaults(%s)" % ("'Expense Claims'" if mode != "DV" else "'EELP Expense Claims'"), "attReceipt_Ex"],
        "Onboarding": ["Defaults(%s)" % ("'New Hire Requests'" if mode != "DV" else "'EELP New Hire Requests'"), "btnSaveTask_Ob"],
        "Asset": ["Defaults(%s)" % ("'Asset Assignments'" if mode != "DV" else "'EELP Asset Assignments'"), "btnReturnAsset_As", "btnLostAsset_As"],
        "Visitor": ["Defaults(%s)" % ("'Visitors'" if mode != "DV" else "'EELP Visitors'"), "btnArrive_Vs", "btnDepart_Vs", "chkPrivacy_Vf"],
        "Acknowledgement": ["Defaults(%s)" % ("'Document Acknowledgements'" if mode != "DV" else "'EELP Document Acknowledgements'"), "btnAcknowledge_Dc"],
        "Document": ["Defaults(%s)" % ("'Document Approvals'" if mode != "DV" else "'EELP Document Approvals'"), "EELPSubmitDocument.Run("],
    }
    for mod, needles in paths.items():
        for nd in needles:
            if nd not in spec:
                err("%s: module %s lacks its create or decision path (%s)." % (tag, mod, nd))
    # dashboard and home
    dbm = re.search(r"\*\*scrDashboard\.OnVisible\*\*\n```powerfx\n(.*?)\n```", spec, re.S)
    if not dbm or "!varCanViewOperations" not in dbm.group(1):
        err("%s: Operations overview must be gated in OnVisible." % tag)
    if "Set(varCanViewOperations, varIsHr || varIsFinance || varIsAdministrator)" not in onstart:
        err("%s: the operations gate must be computed in App.OnStart from EELP HR, Finance and Administrators." % tag)
    if '"Operations overview"' not in spec or "### 9.1 Home (`scrHome`)" not in spec or "My workload" not in spec:
        err("%s: Home (My workload) and Operations overview must be separate, labelled screens." % tag)
    if "Common tasks" not in spec or re.search(r"quick actions", spec, re.I):
        err("%s: use 'Common tasks', not 'quick actions'." % tag)
    for m in re.finditer(r'"Data source: "', spec):
        before = spec[:m.start()]
        if before.rfind("### 9.") != before.rfind("### 9.%d Administration (`scrAdminDiagnostics`)" % (REQUIRED_SCREENS.index("scrAdminDiagnostics") + 1)):
            err("%s: the data source label belongs on Administration diagnostics only." % tag)
            break
    if spec.count('If(ThisItem.CurrencyCode = "IDR", "#,##0", "#,##0.00")') < 1:
        err("%s: amounts must follow the currency formatting rule." % tag)
    # Fluent and accessibility evidence
    pairs = re.findall(r"^\| ([^|]+) \| `(#[0-9A-F]{6})` \| `(#[0-9A-F]{6})` \| ([0-9.]+):1 \| ([0-9.]+):1 \|$", spec, re.M)
    if len(pairs) < 14:
        err("%s: contrast table incomplete." % tag)
    import build_app_spec as _bas  # noqa: E402
    for n_, f_, b_, shown, need in pairs:
        real = _bas.contrast(f_, b_)
        if abs(real - float(shown)) > 0.01 or real < float(need):
            err("%s: contrast '%s' stated %s, computes %.2f, needs %s." % (tag, n_.strip(), shown, real, need))
    for kw in ("Segoe UI", "Title 2", "Caption 1", "Corner radius", "Elevation", "StrokeAccessible", "44 x 44", "AccessibleLabel", "TabIndex",
               "horizontal container", "vertical container", "LayoutWrap", "WrapCount", "varBreakpointPhone", "varBreakpointTablet"):
        if kw.lower() not in spec.lower():
            err("%s lacks '%s'." % (tag, kw))
    if re.search(r"Property mapping", spec) or "could not be confirmed" not in spec:
        err("%s: Creator Kit property mappings must be removed unless confirmed from Microsoft documentation." % tag)
    for title, name in screens:
        sec = re.search(r"### 9\.\d+ %s \(`%s`\)(.*?)(?=\n### 9\.|\n## 10\.)" % (re.escape(title), name), spec, re.S)
        if not sec:
            continue
        t = sec.group(1)
        for need in ("Phone", "Tablet", "Desktop", "OnVisible", "**Accessibility**", "**Component choice**"):
            if need not in t:
                err("%s: screen %s lacks '%s'." % (tag, name, need))
        acc = t.split("**Accessibility**")[1].split("**Properties**")[0]
        rows_ = set(re.findall(r"^\| \d+ \| `((?:btn|dd|dp|txt|rdo|gal|cmb|chk|att)\w+)` \|", acc, re.M))
        expected = {cn for cn, ty, par in controls if re.search(r"\| `%s` \|" % cn, t) and re.match(r"(btn|dd|dp|txt|rdo|gal|cmb|chk|att)", cn)
                    and not cn.startswith(("btnLeaveRecalc", "btnReload_Hm"))}
        if rows_ != expected:
            err("%s: screen %s accessibility table differs from its interactive controls: %s" % (tag, name, sorted(rows_ ^ expected)[:6]))
    stats["%s formula blocks" % fn] = len(blocks)
    stats["%s controls" % fn] = len(cnames)

# ================================================================== 5a. enterprise structure (module map, shell, grids, drill-down, tokens, record detail)
# Independent of the generator: the specifications are parsed as text; COUNTERS is the source of the operations figures.
from flows_maintenance import COUNTERS as _COUNTERS  # noqa: E402

ENTERPRISE_MODULES = {"Leave", "Expense", "Onboarding", "Asset", "Visitor", "Document", "Approvals"}
NO_FORM_MODULES = {"Approvals"}  # decisions are recorded in Microsoft Approvals
ICON_FREE_BUTTONS = re.compile(r"^btn(Chip\w*|Persona|CounterOpen|Phase)_[A-Z][a-z]$")  # template chips and tile-like gallery buttons


def table_rows(spec, heading):
    m = re.search(r"^### %s\n(.*?)(?=^### |^## )" % re.escape(heading), spec, re.S | re.M)
    if not m:
        return None
    rows = []
    for line in m.group(1).splitlines():
        if line.startswith("| ") and not line.startswith("|---"):
            rows.append([x.strip() for x in line.strip().strip("|").split(" | ")])
    return rows[1:]


def screen_sections(spec):
    return {m.group(1): m.group(2) for m in re.finditer(r"^### 9\.\d+ .+? \(`(scr\w+)`\)\n(.*?)(?=^### 9\.|^## 10\.)", spec, re.S | re.M)}


def props_of(section):
    out = {}
    for blk in section.split("\n#### `")[1:]:
        name = blk.split("`", 1)[0]
        out[name] = {p: f for p, f in re.findall(r"\*\*(\w+)\*\*\n```powerfx\n(.*?)\n```", blk, re.S)}
    return out


def check_enterprise(tag, spec):
    e = []
    secs = screen_sections(spec)
    sn = set(secs)
    allprops = {}
    owner = {}
    for scr, sec in secs.items():
        for c, ps in props_of(sec).items():
            allprops[c] = ps
            owner[c] = scr
    ctl_rows = re.findall(r"^\| \d+ \| `(\w+)` \| ([^|]+) \| `(\w+)` \|", spec, re.M)
    ctype = {n: t.strip() for n, t, _ in ctl_rows}
    parent = {n: p for n, _, p in ctl_rows}
    suffix = {scr: (re.search(r"`conRoot_([A-Z][a-z])`", sec) or re.search("x(x)", "x")).group(1) if re.search(r"`conRoot_([A-Z][a-z])`", sec) else None for scr, sec in secs.items()}
    # --- shell on every screen
    for scr, s_ in suffix.items():
        if not s_:
            e.append("%s: %s has no application shell root conRoot_<suffix>." % (tag, scr))
            continue
        for need in ("conHeader", "conCommand", "btnCrumbHome", "lblCrumb", "btnTheme", "btnRefresh", "galSideNav", "conContent", "galBottomNav"):
            if "%s_%s" % (need, s_) not in ctype:
                e.append("%s: %s lacks the shell control %s_%s (header, breadcrumb, command bar, day and night switch, refresh, navigation)." % (tag, scr, need, s_))
        th = allprops.get("btnTheme_" + s_, {}).get("OnSelect", "")
        if "Set(varDark, !varDark)" not in th or "varThemeDark" not in th:
            e.append("%s: btnTheme_%s must switch between the day and night themes." % (tag, s_))
    # --- icons everywhere, day and night drawings
    for c, t in ctype.items():
        if t == "Image":
            im = allprops.get(c, {}).get("Image", "")
            m = re.fullmatch(r"If\(varDark, ic_dark_(\w+)_24_regular, ic_(\w+)_24_regular\)", im.strip())
            if not (m and m.group(1) == m.group(2)) and im.strip() != "If(varDark, ThisItem.IconDark, ThisItem.Icon)" and \
                    im.strip() != "If(varDark, ic_dark_weather_sunny_24_regular, ic_weather_moon_24_regular)":
                e.append("%s: image %s must show the night drawing in night mode (If(varDark, ic_dark_<name>_24_regular, ic_<name>_24_regular)), found %s." % (tag, c, im[:80]))
        if t == "Button" and allprops.get(c, {}).get("Visible", "true").strip() != "false" and not ICON_FREE_BUTTONS.match(c):
            if "ico" + c[3:] not in ctype:
                e.append("%s: button %s has no Fluent icon ico%s." % (tag, c, c[3:]))
    # --- module map: list, detail and form per module
    mm = table_rows(spec, "8.1 Module map")
    if not mm:
        e.append("%s: section 8.1 Module map is missing." % tag)
        mm = []
    seen = set()
    for r in mm:
        if len(r) != 6:
            continue
        mod, ls, ds, fs, oc, fc = r[0], r[1].strip("`"), r[2].strip("`"), r[3], r[4].strip("`"), r[5].strip("`")
        seen.add(mod)
        for what, scr in (("list", ls), ("detail", ds)):
            if scr not in sn:
                e.append("%s: module %s names %s screen %s, which does not exist." % (tag, mod, what, scr))
        fsn = fs.strip("`") if fs.startswith("`") else None
        if mod not in NO_FORM_MODULES and (not fsn or fsn not in sn):
            e.append("%s: module %s has no form screen." % (tag, mod))
        if ls not in sn:
            continue
        lsec = secs[ls]
        lp = {c: ps for c, ps in props_of(lsec).items()}
        if oc not in lp or ("Navigate(%s" % ds) not in "\n".join(lp[oc].values()):
            e.append("%s: module %s: the open control %s on %s does not open the detail screen %s." % (tag, mod, oc, ls, ds))
        if fsn and (fc not in lp or ("Navigate(%s" % fsn) not in lp[fc].get("OnSelect", "")):
            e.append("%s: module %s: the form command %s on %s does not open the form screen %s." % (tag, mod, fc, ls, fsn))
        if ds == "scrRecord" and ("Set(varRecord, {Module: " not in lsec or "ClearCollect(colTimeline, " not in lsec):
            e.append("%s: module %s: %s does not build the record detail and its audit timeline." % (tag, mod, ls))
    for mod in ENTERPRISE_MODULES - seen:
        e.append("%s: module %s is missing from the module map." % (tag, mod))
    # --- operable grids on every list screen
    lists = {r[1].strip("`") for r in mm if len(r) == 6} | {"scrMyWork"}
    for scr in sorted(lists & sn):
        s_ = suffix[scr]
        names = [c for c in ctype if c.endswith("_" + s_)]
        grids = [c for c in names if re.match(r"galGrid\w*_", c)]
        if not grids:
            e.append("%s: list screen %s has no operable grid galGrid*_%s." % (tag, scr, s_))
        if "ddView_%s" % s_ not in ctype:
            e.append("%s: list screen %s has no saved-view selector ddView_%s." % (tag, scr, s_))
        for g in grids:
            k = g[len("galGrid"):-3]
            for need in ("txtSearch", "galChips", "btnChip", "ddSort", "lblPill", "conEmpty", "lblLoading", "lblGridError", "btnClearFilters", "lblCount"):
                if "%s%s_%s" % (need, k, s_) not in ctype:
                    e.append("%s: grid %s lacks %s%s_%s (search, filter chips, sort, status pill, empty, loading and error states)." % (tag, g, need, k, s_))
            it = allprops.get(g, {}).get("Items", "")
            if "Filter(" not in it or "SortByColumns(" not in it or ("txtSearch%s_%s.Text" % (k, s_)) not in it or ("varChip%s_%s" % (k, s_)) not in it:
                e.append("%s: grid %s Items must filter by search and chip and sort." % (tag, g))
            if "!varLoading" not in allprops.get("conEmpty%s_%s" % (k, s_), {}).get("Visible", ""):
                e.append("%s: the empty state of %s must not show while loading." % (tag, g))
        if scr != "scrMyWork" and "conPanel_%s" % s_ not in ctype:
            e.append("%s: list screen %s has no right detail panel conPanel_%s." % (tag, scr, s_))
    # --- saved views and chips (sections 8.4, 8.5)
    views = {}
    for r in table_rows(spec, "8.4 Saved views") or []:
        if len(r) == 3:
            views.setdefault(r[0].strip("`"), {})[r[1]] = r[2]
    chips = {}
    for r in table_rows(spec, "8.5 Grids") or []:
        if len(r) == 7:
            chips.setdefault(r[0].strip("`"), set()).update(x.strip() for x in r[4].split(","))
    onstart = next((b for b in re.findall(r"```powerfx\n(.*?)\n```", spec, re.S) if "Set(varUserEmail" in b), "")
    for scr, vs in views.items():
        for v in vs:
            if '{Screen: "%s", Label: "%s", Show: ' % (suffix.get(scr), v) not in onstart:
                e.append("%s: saved view %s / %s is not in colViews of App.OnStart." % (tag, scr, v))
    aud_need = {"Human Resources": "EELP HR", "Finance": "EELP Finance", "Administrators": "EELP Administrators"}

    def target_ok(where, scr, view, chip, audience=None):
        if scr not in sn:
            e.append("%s: %s opens %s, which does not exist." % (tag, where, scr))
            return
        if view not in views.get(scr, {}):
            e.append("%s: %s opens view %s on %s, which is not a saved view of the screen." % (tag, where, view, scr))
        elif audience and views[scr][view] != "everyone" and aud_need[audience] not in views[scr][view]:
            e.append("%s: %s is shown to %s but its view %s on %s is shown to %s only." % (tag, where, audience, view, scr, views[scr][view]))
        if chip not in chips.get(scr, set()):
            e.append("%s: %s selects chip %s, which no grid on %s offers." % (tag, where, chip, scr))
    # --- KPI drill-down: every operations figure opens a filtered list
    dr = {r[0]: r for r in (table_rows(spec, "8.3 KPI drill-down") or []) if len(r) == 5}
    dash = allprops.get("galCounters_Db", {}).get("OnSelect", "")
    for row in _COUNTERS:
        name, aud = row[1], row[6]
        if name not in dr:
            e.append("%s: operations figure '%s' has no drill-down target in section 8.3." % (tag, name))
            continue
        _, a_, scr, view, chip = dr[name]
        scr = scr.strip("`")
        target_ok("figure '%s'" % name, scr, view, chip, aud)
        sfx = suffix.get(scr)
        want = '"%s", Set(varDrill, {Screen: "%s", View: "%s", Chip: "%s"' % (name, sfx, view, chip)
        if want not in dash or ("Navigate(%s, ScreenTransition.None)" % scr) not in dash:
            e.append("%s: galCounters_Db.OnSelect does not drill '%s' down to %s (%s, %s)." % (tag, name, scr, view, chip))
    for name in set(dr) - {r[1] for r in _COUNTERS}:
        e.append("%s: section 8.3 lists '%s', which is not an operations figure." % (tag, name))
    # --- Home tiles: role-based home, every tile drills down
    tiles = [r for r in (table_rows(spec, "8.2 Navigation and role matrix") or []) if len(r) == 5 and r[0] in ("Employee", "Manager", "Human Resources")]
    if {r[0] for r in tiles} != {"Employee", "Manager", "Human Resources"}:
        e.append("%s: Home must define tiles for the Employee, Manager and Human Resources roles." % tag)
    home = secs.get("scrHome", "")
    for persona, cap, scr, view, chip in tiles:
        scr = scr.strip("`")
        target_ok("Home tile '%s'" % cap, scr, view, chip)
        if 'Set(varDrill, {Screen: "%s", View: "%s", Chip: "%s"' % (suffix.get(scr), view, chip) not in home:
            e.append("%s: Home tile '%s' does not drill down to %s (%s, %s)." % (tag, cap, scr, view, chip))
    for persona in ("Employee", "Manager", "Human Resources"):
        if 'varPersona = "%s"' % persona not in home:
            e.append("%s: Home has no section for the %s role." % (tag, persona))
    if "EELPGetUserContext.Run()" not in onstart or 'Set(varPersona, If(varIsHr, "Human Resources", varIsManager, "Manager", "Employee"))' not in onstart:
        e.append("%s: the home role must come from EELP Get User Context (varIsHr, varIsManager) in App.OnStart." % tag)
    # --- record detail with audit timeline
    rd = props_of(secs.get("scrRecord", ""))
    tabs = rd.get("galTabs_Rd", {}).get("Items", "")
    for t in ("Overview", "Details", "Timeline", "Related"):
        if '"%s"' % t not in tabs:
            e.append("%s: the record detail lacks the tab %s." % (tag, t))
    if "colTimeline" not in rd.get("galTimeline_Rd", {}).get("Items", ""):
        e.append("%s: the record detail timeline must list colTimeline." % tag)
    # --- approvals inbox: Approval Queue, service level, bulk
    ap = allprops.get("galGrid_Ap", {}).get("Items", "")
    if "colApprovals" not in ap or "colQueueAll" not in ap:
        e.append("%s: the approvals inbox must list the Approval Queue for the approver and for EELP HR and EELP Administrators." % tag)
    if '"Overdue"' not in allprops.get("lblPill_Ap", {}).get("Text", "") or "chkSelect_Ap" not in ctype:
        e.append("%s: the approvals inbox needs service-level pills and row selection for bulk actions." % tag)
    # --- in-app decisions: approve, reject with reason, delegate, bulk approve and reject, written to the Approval Queue with guards
    wr_ = lambda v: (r'(EelpRequestedDecision: \{Value: "%s"\}|\'Requested Decision\': LookUp\(Choices\([^)]*\), Value = "%s"\))' % (v, v))
    queue_tables = ("Patch('Approval Queue'", "Patch('EELP Approval Queue'")
    for ctl_, v_, extra_ in (("btnApprove_Ap", "Approve", []), ("btnApproveRow_Ap", "Approve", []), ("btnReject_Ap", "Reject", ["Len(Trim(txtReason_Ap.Text)) < 5"]),
                             ("btnDelegate_Ap", "Delegate", ["cmbDelegate_Ap.Selected.Mail", "Lower(cmbDelegate_Ap.Selected.Mail) = varUserEmail"]),
                             ("btnBulkApprove_Ap", "Approve", ["ForAll(Filter(colSelected, Screen = \"Ap\")", "colBulkSkipped", "colBulkFailed"]),
                             ("btnBulkReject_Ap", "Reject", ["ForAll(Filter(colSelected, Screen = \"Ap\")", "Len(Trim(txtBulkReason_Ap.Text)) < 5", "colBulkSkipped"]),
                             ("btnBulkDelegate_Ap", "Delegate", ["ForAll(Filter(colSelected, Screen = \"Ap\")", "IsBlank(cmbBulkDelegate_Ap.Selected.Mail)", "Lower(cmbBulkDelegate_Ap.Selected.Mail) = varUserEmail", "colBulkSkipped"])):
        f_ = allprops.get(ctl_, {}).get("OnSelect", "")
        if not f_:
            e.append("%s: the approvals inbox lacks %s (%s)." % (tag, ctl_, v_))
            continue
        if not any(q_ in f_ for q_ in queue_tables) or not re.search(wr_(v_), f_):
            e.append("%s: %s must write Requested Decision %s on the Approval Queue item." % (tag, ctl_, v_))
        for need_ in ["LookUp(", "varIsHr || varIsAdministrator", "<> \"Submitted\"", 'in ["Approve", "Reject", "Delegate"]'] + extra_:
            if need_ not in f_:
                e.append("%s: %s lacks the guard or input %s (fresh read, authorisation, already decided, pending decision, reason or delegate)." % (tag, ctl_, need_))
        if "Delegate" == v_ and not re.search(r"(EelpDelegateEmail|'Delegate Email'): Lower\(cmb(Bulk)?Delegate_Ap\.Selected\.Mail\)", f_):
            e.append("%s: %s must write the delegate from the directory into Delegate Email." % (tag, ctl_))
    for scr_ in ("scrLeave", "scrExpenses", "scrAssets", "scrVisitors", "scrDocuments", "scrMyWork", "scrManagerApprovals"):
        s_ = suffix.get(scr_)
        if not any(re.match(r"chkSelect\w*_%s$" % s_, c_) for c_ in ctype) or not any(re.match(r"conBulk\w*_%s$" % s_, c_) for c_ in ctype):
            e.append("%s: %s needs row selection (chkSelect) with a bulk bar." % (tag, scr_))
    for c_ in ("txtReason_Ap", "cmbDelegate_Ap", "txtBulkReason_Ap", "cmbBulkDelegate_Ap"):
        if c_ not in ctype:
            e.append("%s: the approvals inbox lacks %s." % (tag, c_))
    if '"Decision pending"' not in allprops.get("lblPill_Ap", {}).get("Text", ""):
        e.append("%s: the approval service-level pill must show Decision pending." % tag)
    if "Launch(varApprovalsUrl)" in "\n".join(allprops.get(c_, {}).get("OnSelect", "") for c_ in allprops if c_.endswith("_Ap")):
        e.append("%s: decisions are recorded in EELP; the approvals inbox must not send approvers to Microsoft Approvals." % tag)
    # --- Fluent tokens in the repository, day and night
    if not exists("app", "theme", "fluent-tokens.json"):
        e.append("app/theme/fluent-tokens.json is missing.")
    else:
        tok = json.loads(read("app", "theme", "fluent-tokens.json"))
        lt = re.search(r"Set\(varThemeLight, \{(.*?)\}\);", onstart)
        dk = re.search(r"Set\(varThemeDark, \{(.*?)\}\);", onstart)
        for n, v in tok.get("color", {}).items():
            if not lt or ('%s: ColorValue("%s")' % (n, v["day"])) not in lt.group(1):
                e.append("%s: varThemeLight.%s differs from app/theme/fluent-tokens.json (%s)." % (tag, n, v["day"]))
            if not dk or ('%s: ColorValue("%s")' % (n, v["night"])) not in dk.group(1):
                e.append("%s: varThemeDark.%s differs from app/theme/fluent-tokens.json (%s)." % (tag, n, v["night"]))
        for k, v in tok.get("spacing", {}).items():
            if "%s: %d" % (k, v) not in (re.search(r"Set\(varSpacing, \{(.*?)\}\)", onstart) or re.search("()", "")).group(1):
                e.append("%s: varSpacing.%s differs from app/theme/fluent-tokens.json." % (tag, k))
    for mode_ in ("Day", "Night"):
        if len(re.findall(r"^\| %s: " % mode_, spec, re.M)) < 20:
            e.append("%s: the contrast table must cover the %s theme (at least 20 pairs)." % (tag, mode_.lower()))
    return e


for mode, spec in specs.items():
    for x in check_enterprise("app/" + SPECS[mode], spec):
        err(x)
if "SP" in specs:  # self-tests: a removed drill-down, a removed search box and a missing form are reported
    ENT_MUTATIONS = [("drill-down removed", '"Assets available", Set(varDrill, {Screen: "As"', '"Assets available", Set(varDrillX, {Screen: "As"', "does not drill 'Assets available'"),
                     ("search box removed from the Leave grid", "| `txtSearch_Le` | Text input |", "| `txtSearchOld_Le` | Text input |", "lacks txtSearch_Le"),
                     ("form command no longer opens the form", "Navigate(scrNewLeave, ScreenTransition.None)\n```\n\n#### `icoRefresh_Le`", "Back()\n```\n\n#### `icoRefresh_Le`", "does not open the form screen scrNewLeave"),
                     ("night drawing missing on an icon", "If(varDark, ic_dark_search_24_regular, ic_search_24_regular)", "ic_search_24_regular", "must show the night drawing"),
                     ("reject without the reason check", "    Len(Trim(txtReason_Ap.Text)) < 5,\n", "", "lacks the guard or input Len(Trim(txtReason_Ap.Text)) < 5"),
                     ("approve without the already-decided guard", "    fresh.EelpQueueStatus.Value <> \"Submitted\",\n", "    false,\n", "lacks the guard or input <> \"Submitted\"")]
    for what, a_, b_, expect_ in ENT_MUTATIONS:
        if a_ not in specs["SP"]:
            err("Enterprise self-test '%s' could not be applied (the specification text changed)." % what)
            continue
        got_ = check_enterprise("self-test", specs["SP"].replace(a_, b_, 1))
        if not any(expect_ in g for g in got_):
            err("Enterprise self-test: %s was not detected (expected '%s', got %s)." % (what, expect_, got_[:2]))
    stats["enterprise structure self-tests"] = len(ENT_MUTATIONS)
    stats["modules with list, detail and form"] = len([r for r in (table_rows(specs["SP"], "8.1 Module map") or []) if len(r) == 6])
    stats["operations figures with drill-down"] = len(_COUNTERS)


# persona scenarios of the app (tests/app_scenarios.py): roles, navigation, views, drill-down reachability, screen guards
import app_scenarios as _apps  # noqa: E402
_app_cases = json.load(open(os.path.join(ROOT, "tests", "app_scenarios.json"), encoding="utf-8"))["personas"]
_app_checks = 0
for _fn in _apps.SPECS:
    if not exists(*_fn.split("/")):
        continue
    _m = _apps.model(read(*_fn.split("/")))
    for _p in _app_cases:
        _c, _f = _apps.run_persona(_fn, _m, _p)
        _app_checks += _c
        for _x in _f:
            err("App scenario failed: " + _x)
stats["app persona scenarios"] = len(_app_cases)
stats["app scenario checks"] = _app_checks

# ================================================================== 5c. canvas source (Power Apps YAML) of the SharePoint build
if "SP" in specs:
    SRC = os.path.join(ROOT, "app", "src")
    if not os.path.isdir(SRC) or not exists("app", "src", "App.pa.yaml") or not exists("app", "src", "README.md"):
        err("app/src must hold App.pa.yaml, README.md and one .pa.yaml file per screen.")
    else:
        sp_secs = {m.group(1): m.group(2) for m in re.finditer(r"^### 9\.\d+ .+? \(`(scr\w+)`\)\n(.*?)(?=^### 9\.|^## 10\.)", specs["SP"], re.S | re.M)}
        files_ = {f[:-len(".pa.yaml")] for f in os.listdir(SRC) if f.endswith(".pa.yaml")} - {"App"}
        if files_ != set(sp_secs):
            err("app/src screen files differ from the screens of the specification: %s" % sorted(files_ ^ set(sp_secs)))
        n_ctl = 0
        for scr_, sec_ in sp_secs.items():
            if scr_ not in files_:
                continue
            y_ = read("app", "src", scr_ + ".pa.yaml")
            want = [m_[0] for m_ in re.findall(r"^\| \d+ \| `(\w+)` \| ([^|]+) \| `(\w+)` \|", sec_, re.M)]
            got = re.findall(r"^\s*- (\w+):$", y_, re.M)
            n_ctl += len(got)
            if sorted(want) != sorted(got) or len(re.findall(r"^\s+Control: \S+$", y_, re.M)) != len(got):
                err("app/src/%s.pa.yaml control tree differs from the specification (%s)." % (scr_, sorted(set(want) ^ set(got))[:5]))
            if re.search(r"^\s+\w+: \|-\n(?!\s+=)", y_, re.M):
                err("app/src/%s.pa.yaml has a property whose formula does not start with '='." % scr_)
            for c_, ps_ in props_of(sec_).items():
                blk_ = y_.split("- %s:\n" % c_, 1)[-1]
                for p_ in ps_:
                    if not re.search(r"^\s+%s: \|-$" % p_, blk_, re.M):
                        err("app/src/%s.pa.yaml: %s lacks property %s." % (scr_, c_, p_))
                        break
        onstart_ = next((b for b in re.findall(r"```powerfx\n(.*?)\n```", specs["SP"], re.S) if "Set(varUserEmail" in b), "")
        app_y = read("app", "src", "App.pa.yaml")
        if "\n".join("      " + l if l else "" for l in ("=" + onstart_).split("\n")) not in app_y:
            err("app/src/App.pa.yaml OnStart differs from App.OnStart of app/app-spec-sharepoint.md.")
        stats["canvas source controls (app/src)"] = n_ctl
        JSY = os.environ.get("EELP_JS_YAML", "/opt/kiro-agent/node_modules/js-yaml/dist/js-yaml.mjs")
        if os.path.exists(JSY) and shutil.which("node"):
            r_ = subprocess.run(["node", os.path.join(ROOT, "tests", "pa_yaml.mjs"), SRC], capture_output=True, text=True, timeout=120, env=dict(os.environ, EELP_JS_YAML=JSY))
            res_ = [l for l in r_.stdout.splitlines() if l.startswith(("OK ", "ERR "))]
            for l in res_:
                if l.startswith("ERR "):
                    err("Power Apps YAML parse error: %s" % l[4:])
            stats["canvas source files parsed as YAML (js-yaml)"] = len([l for l in res_ if l.startswith("OK ")])
        else:
            notes.append("Power Apps YAML parse check skipped: js-yaml not available (set EELP_JS_YAML).")

# ================================================================== 5d. paste-ready canvas source (app/src/paste)
PASTE_CONTROLS = {"GroupContainer@1.3.0", "Label@2.5.1", "Classic/Button@2.2.0", "Classic/TextInput@2.3.2", "Classic/DropDown@2.3.1", "Classic/ComboBox@2.4.0",
                  "Classic/DatePicker@2.6.0", "Classic/CheckBox@2.1.0", "Classic/Radio@2.3.0", "Gallery@2.15.0"}
PASTE_MODERN_OK = {"Attachments@2.3.0": {"scrNewLeave", "scrExpense", "scrDocumentForm"}}  # no classic stand-alone attachments control exists
PASTE_REQUIRED = {  # screen -> controls the paste-ready variant must keep
    "scrRecord": ["galTabs_Rd", "galTimeline_Rd", "galFields_Rd", "galRelated_Rd", "lblRecStatus_Rd"],
    "scrHome": ["conTilesEmployee_Hm", "conTilesManager_Hm", "conTilesHumanResources_Hm", "galPersona_Hm"],
    "scrManagerApprovals": ["btnApprove_Ap", "btnReject_Ap", "btnDelegate_Ap", "btnBulkApprove_Ap", "btnBulkReject_Ap", "btnBulkDelegate_Ap", "cmbBulkDelegate_Ap", "lblPill_Ap", "lblDecisionSla_Ap", "conPanel_Ap"],
}
for scr_, s_ in (("scrLeave", "Le"), ("scrExpenses", "Ec"), ("scrAssets", "As"), ("scrVisitors", "Vs"), ("scrDocuments", "Dc"), ("scrMyWork", "Mw")):
    PASTE_REQUIRED[scr_] = ["galChips_%s" % s_, "btnChip_%s" % s_, "chkSelect_%s" % s_, "conBulk_%s" % s_, "lblPill_%s" % s_]


def check_paste(texts, screens_):
    """texts: screen -> paste-ready YAML. No media, theme or App.OnStart dependency; classic controls; command bar from 900 px with a phone row;
    the named controls kept; every referenced control exists."""
    out = []
    if set(texts) != set(screens_):
        out.append("app/src/paste screen files differ from the specification: %s" % sorted(set(texts) ^ set(screens_)))
    allnames = set()
    for t_ in texts.values():
        allnames |= set(re.findall(r"^\s*- (\w+):$", t_, re.M))
    for scr_, t_ in texts.items():
        tag_ = "app/src/paste/%s.pa.yaml" % scr_
        body_ = "\n".join(l for l in t_.split("\n") if not l.startswith("#"))
        for pat_, what_ in ((r"\bic_\w+_24_regular\b", "a media icon"), (r"\bvarTheme", "varTheme"), (r"\bvarSpacing\b", "varSpacing"), (r"\bvarDark\b", "varDark"),
                            (r"\bvarBreakpoint", "a breakpoint variable"), (r"Control: Image@", "an Image control"), (r"\bThisItem\.Icon", "a navigation icon")):
            if re.search(pat_, body_):
                out.append("%s contains %s; the paste-ready variant needs no media and no theme variables." % (tag_, what_))
        for ctl_ in re.findall(r"^\s+Control: (\S+)$", body_, re.M):
            if ctl_ not in PASTE_CONTROLS and scr_ not in PASTE_MODERN_OK.get(ctl_, set()):
                out.append("%s uses %s, which is not a classic control of the paste-ready set." % (tag_, ctl_))
        names_ = set(re.findall(r"^\s*- (\w+):$", body_, re.M))
        sfx_ = (re.search(r"- conRoot_([A-Z][a-z]):", body_) or re.search("()", "")).group(1)
        for need_ in ["conRoot_", "conHeader_", "conCommand_", "conCommandPhone_", "btnRefresh_", "btnRefreshPh_", "galSideNav_", "lblNavItem_", "conContent_", "galBottomNav_", "lblBottomItem_"]:
            if need_ + sfx_ not in names_:
                out.append("%s lacks %s%s (navigation shell)." % (tag_, need_, sfx_))
        cb_ = body_.split("- conCommand_%s:" % sfx_, 1)[-1].split("Children:", 1)[0]
        if "=App.Width >= 900" not in cb_:
            out.append("%s: the command bar must be visible only from 900 px (App.Width >= 900)." % tag_)
        cp_ = body_.split("- conCommandPhone_%s:" % sfx_, 1)[-1].split("Children:", 1)[0]
        if "=App.Width < 900" not in cp_:
            out.append("%s: the phone command row must be visible below 900 px only." % tag_)
        for need_ in PASTE_REQUIRED.get(scr_, []):
            if need_ not in names_:
                out.append("%s lacks %s." % (tag_, need_))
        ov_ = body_.split("OnVisible: |-", 1)[-1].split("    Children:", 1)[0]
        if scr_ == "scrHome":
            if "!varEelpReady" not in ov_ or "EELPGetUserContext.Run()" not in ov_ or "Set(varEelpReady, true)" not in ov_ or "ClearCollect(colNavItems" not in ov_:
                out.append("%s: OnVisible must run the start-up once (varEelpReady, EELP Get User Context, navigation)." % tag_)
        elif "Navigate(scrHome, ScreenTransition.None)," not in ov_ or "!varEelpReady" not in ov_:
            out.append("%s: OnVisible must send the user to scrHome until the start-up has run." % tag_)
        for ref_ in set(re.findall(r"\b((?:con|gal|lbl|txt|dd|dp|rdo|btn|ico|cmb|chk|att)[A-Z][A-Za-z0-9]*_[A-Z][a-z])\b", body_)):
            if ref_ not in allnames:
                out.append("%s references %s, which no paste-ready screen defines." % (tag_, ref_))
    return out


if "SP" in specs:
    PDIR = os.path.join(ROOT, "app", "src", "paste")
    if not os.path.isdir(PDIR) or not exists("app", "src", "paste", "README.md"):
        err("app/src/paste must hold README.md and one paste-ready .pa.yaml file per screen.")
    else:
        sp_names = re.findall(r"^### 9\.\d+ .+? \(`(scr\w+)`\)", specs["SP"], re.M)
        ptexts = {f[:-len(".pa.yaml")]: read("app", "src", "paste", f) for f in os.listdir(PDIR) if f.endswith(".pa.yaml")}
        for x in check_paste(ptexts, sp_names):
            err(x)
        PASTE_MUT = [("scrLeave", "=App.Width >= 900", "=App.Width >= 640", "visible only from 900 px"),
                     ("scrHome", 'ColorValue("#0F6CBD")', "varTheme.Accent", "contains varTheme"),
                     ("scrManagerApprovals", "- btnBulkDelegate_Ap:", "- btnBulkHandOver_Ap:", "lacks btnBulkDelegate_Ap"),
                     ("scrAssets", "Control: Classic/Button@2.2.0", "Control: Button@0.0.45", "not a classic control")]
        for scr_, a_, b_, expect_ in PASTE_MUT:
            m_ = dict(ptexts)
            if a_ not in m_.get(scr_, ""):
                err("Paste self-test could not be applied to %s." % scr_)
                continue
            m_[scr_] = m_[scr_].replace(a_, b_, 1)
            if not any(expect_ in g for g in check_paste(m_, sp_names)):
                err("Paste self-test: '%s' in %s was not detected." % (expect_, scr_))
        stats["paste-ready screens (app/src/paste)"] = len(ptexts)
        stats["paste-ready controls"] = sum(len(re.findall(r"^\s+Control: ", t_, re.M)) for t_ in ptexts.values())
        stats["paste self-tests"] = len(PASTE_MUT)
        JSY = os.environ.get("EELP_JS_YAML", "/opt/kiro-agent/node_modules/js-yaml/dist/js-yaml.mjs")
        if os.path.exists(JSY) and shutil.which("node"):
            r_ = subprocess.run(["node", os.path.join(ROOT, "tests", "pa_yaml.mjs"), PDIR], capture_output=True, text=True, timeout=120, env=dict(os.environ, EELP_JS_YAML=JSY))
            res_ = [l for l in r_.stdout.splitlines() if l.startswith(("OK ", "ERR "))]
            for l in res_:
                if l.startswith("ERR "):
                    err("Paste-ready YAML parse error: %s" % l[4:])
            stats["paste-ready files parsed as YAML (js-yaml)"] = len([l for l in res_ if l.startswith("OK ")])

# ================================================================== 5e. downloadable packages (dist/)
import zipfile as _zip  # noqa: E402
if exists("dist", "README.md"):
    for f_ in os.listdir(os.path.join(ROOT, "dist")):
        if f_.lower().endswith(".msapp"):
            err("dist/%s: no .msapp is shipped (no supported builder; see dist/README.md)." % f_)
    zips_ = [f_ for f_ in os.listdir(os.path.join(ROOT, "dist")) if f_.endswith(".zip")]
    if len(zips_) != 1:
        err("dist must hold exactly one solution zip, found %s." % zips_)
    else:
        try:
            z_ = _zip.ZipFile(os.path.join(ROOT, "dist", zips_[0]))
            names_ = z_.namelist()
            for need_ in ("[Content_Types].xml", "solution.xml", "customizations.xml"):
                if need_ not in names_:
                    err("dist/%s lacks %s." % (zips_[0], need_))
            sol_ = ET.fromstring(z_.read("solution.xml"))
            cus_ = ET.fromstring(z_.read("customizations.xml"))
            roots_ = [(r.get("type"), r.get("id") or r.get("schemaName")) for r in sol_.iter("RootComponent")]
            wfs_ = {w.get("WorkflowId"): w.findtext("JsonFileName") for w in cus_.iter("Workflow")}
            refs_ = {c.get("connectionreferencelogicalname") for c in cus_.iter("connectionreference")}
            envs_ = {n.split("/")[1] for n in names_ if n.startswith("environmentvariabledefinitions/")}
            if len(wfs_) != len(FLOW_FILES) or {i for t_, i in roots_ if t_ == "29"} != set(wfs_):
                err("dist/%s: %d workflows in customizations.xml, %d flow files, root components differ." % (zips_[0], len(wfs_), len(FLOW_FILES)))
            want_env = {e[0] for e in S.ENV_VARS if e[5] in ("both", "sharepoint")}
            if envs_ != want_env or {i for t_, i in roots_ if t_ == "380"} != want_env:
                err("dist/%s: environment variables differ from the SharePoint scope of ENV_VARS: %s" % (zips_[0], sorted(envs_ ^ want_env)[:5]))
            by_name_ = {}
            for fn_ in FLOW_FILES:
                d_ = json.loads(read("flow", fn_))
                by_name_[d_["properties"]["displayName"]] = d_["properties"]["definition"]
            for w in cus_.iter("Workflow"):
                jf_ = w.findtext("JsonFileName").lstrip("/")
                if jf_ not in names_:
                    err("dist/%s: workflow %s points to missing %s." % (zips_[0], w.get("Name"), jf_))
                    continue
                j_ = json.loads(z_.read(jf_))
                if w.findtext("StateCode") != "0":
                    err("dist/%s: flow %s must import turned off (StateCode 0)." % (zips_[0], w.get("Name")))
                if j_["properties"]["definition"] != by_name_.get(w.get("Name")):
                    err("dist/%s: flow %s differs from flow/." % (zips_[0], w.get("Name")))
                used_ = {v["connection"]["connectionReferenceLogicalName"] for v in j_["properties"]["connectionReferences"].values()}
                if used_ - refs_:
                    err("dist/%s: flow %s uses undeclared connection references %s." % (zips_[0], w.get("Name"), sorted(used_ - refs_)))
                for m_ in re.finditer(r"parameters\('[^']+ \((eelp_\w+)\)'\)", json.dumps(j_)):
                    if m_.group(1) not in envs_:
                        err("dist/%s: flow %s uses environment variable %s, which the solution does not contain." % (zips_[0], w.get("Name"), m_.group(1)))
                        break
            stats["solution package (dist)"] = "%s, %d bytes, %d flows, %d connection references, %d environment variables" % (zips_[0], os.path.getsize(os.path.join(ROOT, "dist", zips_[0])), len(wfs_), len(refs_), len(envs_))
        except Exception as e_:  # noqa
            err("dist/%s cannot be read: %s" % (zips_[0], e_))
    rd_ = read("dist", "README.md")
    for need_ in ("No .msapp in this repository", "Never imported into a tenant", "What can break", "Nothing in this repository updates the live app"):
        if need_ not in rd_:
            err("dist/README.md must state: %s" % need_)
else:
    err("dist/README.md is missing.")

# ================================================================== 5b. child flow wiring (app <-> Power Apps flows <-> docs/app-flow-wiring.md)
# Independent of the generator: the specifications are parsed as text and compared with the flow definitions.
APP_FLOW_FILES = {"EELPGetUserContext": "get-user-context.json", "EELPRequestAction": "request-action.json",
                  "EELPAttachFile": "attach-file.json", "EELPSubmitDocument": "submit-document.json"}
APP_FLOW_SUCCESS = {"EELPGetUserContext": "Loaded", "EELPRequestAction": "Completed", "EELPAttachFile": "Stored", "EELPSubmitDocument": "Submitted"}
REQUEST_LISTS = {"Leave Requests", "Expense Claims", "New Hire Requests", "Visitors", "Document Approvals"}
NAV_ONLY = re.compile(r"^Navigate\(scr\w+, ScreenTransition\.None\)$")
FILE_ARG = re.compile(r"^\{file: \{contentBytes: First\((att\w+)\.Attachments\)\.Value, name: First\((att\w+)\.Attachments\)\.Name\}\}$")


def spec_formulas(spec):
    """Every formula of a specification: (screen, control, control type, property, formula). App.OnStart is screen 'App'."""
    out = []
    m = re.search(r"\*\*App\.OnStart\*\*:\n```powerfx\n(.*?)\n```", spec, re.S)
    if m:
        out.append(("App", "App", "App", "OnStart", m.group(1)))
    for sm in re.finditer(r"^### 9\.\d+ .+? \(`(scr\w+)`\)\n(.*?)(?=^### 9\.|^## 10\.)", spec, re.S | re.M):
        scr, body = sm.group(1), sm.group(2)
        ov = re.search(r"\*\*%s\.OnVisible\*\*\n```powerfx\n(.*?)\n```" % scr, body, re.S)
        if ov:
            out.append((scr, scr, "Screen", "OnVisible", ov.group(1)))
        for cm in re.finditer(r"^#### `(\w+)` \(([^\n]+)\)\n(.*?)(?=^#### |\Z)", body, re.S | re.M):
            for pm in re.finditer(r"^\*\*(\w+)\*\*\n```powerfx\n(.*?)\n```", cm.group(3), re.S | re.M):
                out.append((scr, cm.group(1), cm.group(2), pm.group(1), pm.group(2)))
    return out


def no_comments(f):
    return re.sub(r"(?m)^\s*//[^\n]*", "", f)


def call_args(text, pos):
    """Top-level arguments of the call whose '(' is at text[pos - 1]; returns (args, index of the closing bracket)."""
    depth, i, cur, args, inq = 0, pos, "", [], False
    while i < len(text):
        ch = text[i]
        if inq:
            inq = ch != '"'
            cur += ch
        elif ch == '"':
            inq, cur = True, cur + ch
        elif ch in "({[":
            depth, cur = depth + 1, cur + ch
        elif ch in ")}]":
            if depth == 0:
                return ([a.strip() for a in args + [cur]] if (args or cur.strip()) else []), i
            depth, cur = depth - 1, cur + ch
        elif ch == "," and depth == 0:
            args.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    return None, len(text)


def app_flow_calls(formula):
    f = no_comments(formula)
    out = []
    for m in re.finditer(r"\b(EELP[A-Za-z]+)\.Run\(", f):
        args, end = call_args(f, m.end())
        out.append(dict(flow=m.group(1), args=args, start=m.start(), end=end, text=f))
    return out


def flow_facts(defs):
    """What the four Power Apps flows accept and return, read from the generated SharePoint definitions."""
    facts = {}
    for key, fn in APP_FLOW_FILES.items():
        d = defs.get(fn)
        if not d:
            continue
        aa = all_actions(d["actions"])
        trig = list(d["triggers"].values())[0]
        props = trig.get("inputs", {}).get("schema", {}).get("properties", {})
        resp = [a["inputs"]["body"] for a in aa.values() if a.get("type") == "Response"]
        cases = set()
        for a in aa.values():
            if a.get("type") == "Switch":
                cases |= {c["case"] for c in a["cases"].values()}
        facts[key] = dict(kind=trig.get("kind"), params=[("file" if v.get("type") == "object" else "text") for v in props.values()], keyset=set(resp[0]) if resp else set(),
                          required=trig.get("inputs", {}).get("schema", {}).get("required", []), statuses={r.get("status") for r in resp},
                          keys=[sorted(r) for r in resp], cases=cases, actions=set(aa))
    return facts


def list_of_table(name):
    for l in S.LISTS:
        if name in ("'%s'" % l["title"], "'%s'" % S.dv_table(l["title"]).strip("'")):
            return l["title"]
    return None


def record_keys(rec):
    """Top-level field names of a Power Fx record literal {a: ..., b: ...}."""
    args, _ = call_args(rec.strip(), 1) if rec.strip().startswith("{") else (None, 0)
    return {a.split(":", 1)[0].strip() for a in (args or [])}


def if_branches(text, var):
    """(failure branch, success branch) of every If whose condition is <var>.status = or <> "<status>"."""
    out = []
    for m in re.finditer(r"\bIf\(", text):
        args, _ = call_args(text, m.end())
        if not args or len(args) < 2:
            continue
        cm = re.match(r"^%s\.status (=|<>) \"\w+\"$" % var, args[0].strip())
        if cm:
            ok_, bad_ = (args[1], args[2] if len(args) > 2 else "") if cm.group(1) == "=" else (args[2] if len(args) > 2 else "", args[1])
            out.append((bad_, ok_))
    return out


def check_wiring(tag, spec, defs):
    """Child flow wiring rules for one specification. Returns (errors, calls)."""
    e = []
    facts = flow_facts(defs)
    forms = spec_formulas(spec)
    parent = {n: p for n, _, p in re.findall(r"^\| \d+ \| `(\w+)` \| ([^|]+) \| `(\w+)` \|", spec, re.M)}
    onstart_text = next((f for s_, c_, _, p_, f in forms if c_ == "App" and p_ == "OnStart"), "")
    coll_list = {}  # collection -> list it is loaded from (App.OnStart loader)
    for cm_ in re.finditer(r"ClearCollect\((col\w+), ForAll\(Filter\(('[^']+')", onstart_text):
        coll_list.setdefault(cm_.group(1), list_of_table(cm_.group(2)))
    ctypes = {c: t for _, c, t, _, _ in forms}
    by_ctl = {}
    for scr, c, t, p, f in forms:
        by_ctl.setdefault(c, {})[p] = f
    screen_of = {c: scr for scr, c, _, _, _ in forms}
    calls = []
    for key, fx in facts.items():  # flow contracts
        if fx["kind"] != "PowerAppV2":
            e.append("%s: %s must use the Power Apps (V2) trigger." % (tag, APP_FLOW_FILES[key]))
        if len({tuple(k) for k in fx["keys"]}) != 1:
            e.append("%s: %s returns different response keys in different branches %s; the app reads one schema." % (tag, APP_FLOW_FILES[key], sorted({tuple(k) for k in fx["keys"]})))
        if APP_FLOW_SUCCESS[key] not in fx["statuses"]:
            e.append("%s: %s never returns its success status %s." % (tag, APP_FLOW_FILES[key], APP_FLOW_SUCCESS[key]))
    for scr, ctl, ctype, prop, f in forms:
        for c in app_flow_calls(f):
            c.update(screen=scr, control=ctl, prop=prop, formula=f)
            calls.append(c)
            where = "%s %s.%s" % (tag, ctl, prop)
            key, args, text = c["flow"], c["args"], c["text"]
            if key not in facts:
                e.append("%s calls unknown flow %s." % (where, key))
                continue
            fx = facts[key]
            if args is None or len(args) != len(fx["params"]):
                e.append("%s: %s takes %d parameter(s) (%s), the call passes %s." % (where, key, len(fx["params"]), ", ".join(fx["params"]) or "none", "an unbalanced list" if args is None else len(args)))
                continue
            for a, kind in zip(args, fx["params"]):
                if kind == "file":
                    fm = FILE_ARG.match(a)
                    if not fm or fm.group(1) != fm.group(2):
                        e.append("%s: the file parameter of %s must be {file: {contentBytes: First(<att>.Attachments).Value, name: First(<att>.Attachments).Name}} for one control, found %s." % (where, key, a[:90]))
                    elif ctypes.get(fm.group(1)) != "Attachments (modern)" or screen_of.get(fm.group(1)) != scr:
                        e.append("%s: %s passes %s, which is not an attachments control on %s." % (where, key, fm.group(1), scr))
                elif a.startswith("{"):
                    e.append("%s: %s expects a text parameter, found a record." % (where, key))
            lit = lambda a: a[1:-1] if len(a) > 1 and a[0] == a[-1] == '"' else None
            if key == "EELPRequestAction":
                lst, act = lit(args[0]), lit(args[2])
                if lst not in fx["cases"]:
                    e.append("%s: EELP Request Action does not handle the request list %s." % (where, args[0]))
                elif act not in ("Submit", "Cancel") or not any(n.startswith("Condition_%s_%s_From_" % (act, lst.replace(" ", ""))) for n in fx["actions"]):
                    e.append("%s: EELP Request Action has no %s transition for %s." % (where, args[2], lst))
                if args[1] not in ("varSavedId", "ThisItem.ItemId"):
                    e.append("%s: the item identifier must be varSavedId or ThisItem.ItemId, found %s." % (where, args[1]))
                elif args[1] == "varSavedId":
                    created = {list_of_table(t) for t in re.findall(r"Defaults\(('[^']+')\)", text)}
                    if lst not in created:
                        e.append("%s: EELP Request Action targets %s, but the formula creates %s." % (where, args[0], sorted(x for x in created if x) or "nothing"))
                else:
                    gal, hops = parent.get(ctl), 0
                    while gal and not gal.startswith("gal") and hops < 5:
                        gal, hops = parent.get(gal), hops + 1
                    items_ = by_ctl.get(gal or "", {}).get("Items", "")
                    colls = [x for x in re.findall(r"\bcol\w+", items_) if x in coll_list]
                    behind = coll_list.get(colls[0]) if colls else None
                    if behind != lst:
                        e.append("%s: EELP Request Action targets %s, but the button sits in %s, which lists %s." % (where, args[0], gal, behind))
                    for um in re.findall(r"UpdateIf\((col\w+),", text):
                        if coll_list.get(um) != lst:
                            e.append("%s: the result is written to %s, which holds %s, not %s." % (where, um, coll_list.get(um), lst))
            if key == "EELPAttachFile":
                lst = lit(args[0])
                if lst not in fx["cases"]:
                    e.append("%s: EELP Attach File does not accept the list %s." % (where, args[0]))
                created = {list_of_table(t) for t in re.findall(r"Defaults\(('[^']+')\)", text)}
                if lst not in created:
                    e.append("%s: EELP Attach File targets %s, but the formula creates %s." % (where, args[0], sorted(x for x in created if x) or "nothing"))
                fm = FILE_ARG.match(args[2])
                if fm and "CountRows(%s.Attachments) > 0" % fm.group(1) not in text:
                    e.append("%s: EELP Attach File must run only when %s holds a file." % (where, fm.group(1)))
                if fm and ('First(%s.Attachments).Name, "."' % fm.group(1)) not in text:
                    e.append("%s: the file type of %s must be checked before the call." % (where, fm.group(1)))
            if key in ("EELPAttachFile", "EELPSubmitDocument") and args[1 if key == "EELPAttachFile" else 0] != "varSavedId":
                e.append("%s: %s must receive the identifier of the item the formula saved (varSavedId)." % (where, key))
            # error handling and result check
            before, after = text[:c["start"]], text[c["end"] + 1:]
            vm = re.search(r"Set\((var\w+), IfError\($", before)
            if not vm:
                e.append("%s: %s must be called as Set(<result>, IfError(%s.Run(...), ...))." % (where, key, key))
                continue
            var = vm.group(1)
            fallback = "Blank()" if key == "EELPGetUserContext" else '{status: "Error", message: FirstError.Message'
            if not after.lstrip().startswith(", " + fallback) and not after.startswith(", " + fallback):
                e.append("%s: the IfError fallback of %s must be %s." % (where, key, fallback + ("" if key == "EELPGetUserContext" else ", ...}")))
            elif key != "EELPGetUserContext":
                fb_args, _ = call_args(text, c["end"] + 1 + after.index("{") + 1)
                fb = {a.split(":", 1)[0].strip() for a in (fb_args or [])}
                if fb != fx["keyset"]:
                    e.append("%s: the IfError fallback of %s has the keys %s; the flow returns %s." % (where, key, sorted(fb), sorted(fx["keyset"])))
            for rec in re.findall(r"Set\(%s, (\{[^{}]*\})\)" % var, text):
                if key != "EELPGetUserContext" and record_keys(rec) != fx["keyset"]:
                    e.append("%s: %s is also set to %s, whose keys differ from the response of %s." % (where, var, rec, key))
            if key != "EELPGetUserContext" and not if_branches(after, var):
                e.append("%s: the result %s of %s is not tested in an If(%s.status = ...) with a success and a failure branch." % (where, var, key, var))
            for bad_, ok_ in if_branches(after, var):
                if re.search(r"\b(Reset|Navigate)\(", bad_):
                    e.append("%s: the failure branch of %s resets the form or navigates away, so the user's entries are lost." % (where, key))
            tested = re.findall(r"\b%s\.status (?:=|<>) \"(\w+)\"" % var, after)
            if not tested:
                e.append("%s: the result %s of %s is never tested." % (where, var, key))
            for st in tested:
                if st not in fx["statuses"]:
                    e.append("%s: %s.status is compared with %s, which %s never returns." % (where, var, st, key))
            if tested and APP_FLOW_SUCCESS[key] not in tested:
                e.append("%s: %s must be tested for the success status %s." % (where, var, APP_FLOW_SUCCESS[key]))
            if key != "EELPGetUserContext" and "%s.message" % var not in after:
                e.append("%s: the failure path of %s must show %s.message." % (where, key, var))
            if re.search(r"If\(\s*false\s*,", text):
                e.append("%s: unreachable branch If(false, ...) in a formula with a flow call." % where)
            # reachability: a hidden control must be selected by a visible one
            props = by_ctl.get(ctl, {})
            if ctl not in ("App",) and prop != "OnVisible" and props.get("Visible", "true").strip() == "false":
                sel = [x for x, ps in by_ctl.items() if ps.get("OnSelect", "").strip() == "Select(%s)" % ctl and ps.get("Visible", "true").strip() != "false"]
                if not sel:
                    e.append("%s: %s is hidden and no visible control selects it, so its call of %s is dead code." % (where, ctl, key))
            if prop not in ("OnSelect", "OnStart", "OnVisible", "OnChange"):
                e.append("%s: flows are called from behaviour properties only, found %s." % (where, prop))
    called = {c["flow"] for c in calls}
    for key in APP_FLOW_FILES:
        if key not in called:
            e.append("%s: %s is defined but never called by the app." % (tag, key))
    listed = re.search(r"^\| Power Automate \| (.+?) \(add", spec, re.M)
    if not listed or set(re.findall(r"`(EELP\w+)`", listed.group(1))) != called:
        e.append("%s: section 3 must list exactly the flows the app calls (%s)." % (tag, ", ".join(sorted(called))))
    # Get User Context on start, result consumed
    onstart_ = next((f for s_, c_, _, p_, f in forms if c_ == "App" and p_ == "OnStart"), "")
    gm = re.search(r"Set\((var\w+), IfError\(EELPGetUserContext\.Run\(\), Blank\(\)\)\)", onstart_)
    if not gm:
        e.append("%s: App.OnStart must call EELPGetUserContext.Run() inside IfError." % tag)
    else:
        cv = gm.group(1)
        okeys = facts.get("EELPGetUserContext", {}).get("keys", [[]])[0]
        for k in okeys:
            if "%s.%s" % (cv, k) not in onstart_:
                e.append("%s: App.OnStart never reads %s.%s returned by EELP Get User Context." % (tag, cv, k))
        derived, grew = {cv}, True
        sets = re.findall(r"(?:Set\((var\w+)|ClearCollect\((col\w+)), ([^\n]*)", no_comments(onstart_))
        while grew:
            grew = False
            for v1, v2, ex in sets:
                v = v1 or v2
                if v not in derived and any(re.search(r"\b%s\b" % d, ex) for d in derived):
                    derived.add(v)
                    grew = True
        derived.discard(cv)
        consumers = [f for s_, c_, _, p_, f in forms if c_ != "App" and "EELPGetUserContext.Run" not in f]
        for v in sorted(derived):
            if v in ("varThresholdText",):
                continue  # parsed into colThresholds in App.OnStart
            if not any(re.search(r"\b%s\b" % v, f) for f in consumers):
                e.append("%s: %s is derived from EELP Get User Context but no screen uses it." % (tag, v))
        home_err = [c_ for s_, c_, t_, p_, f in forms if s_ == "scrHome" and p_ == "Text" and f.strip() in ("varContextError",)]
        if not home_err or "!IsBlank(varContextError)" not in by_ctl.get(home_err[0], {}).get("Visible", ""):
            e.append("%s: Home must show the Get User Context error (a label with Text varContextError, visible when it is not blank)." % tag)
        if "varContextLoaded" not in onstart_ or not re.search(r'varContextLoaded, [^\n]*\.status = "Loaded"', onstart_):
            e.append("%s: varContextLoaded must require status Loaded from EELP Get User Context." % tag)
    # submit and cancel controls, attachments, creation of requests
    for scr, ctl, ctype, prop, f in forms:
        if ctype != "Button" or prop != "Text":
            continue
        label = f.strip().strip('"')
        osel = by_ctl.get(ctl, {}).get("OnSelect", "").strip()
        named = re.match(r"^btn(\w*?)(Submit|Cancel)", ctl)
        if named and not label.startswith(("Submit", "Cancel")):
            label = named.group(2) + " (by name)"
        if not label.startswith(("Submit", "Cancel")) or NAV_ONLY.match(osel):
            continue
        cs = app_flow_calls(osel)
        if label.startswith("Cancel") and not any(c["flow"] == "EELPRequestAction" and c["args"] and c["args"][-1] == '"Cancel"' for c in cs):
            e.append("%s: %s (%s) does not cancel through EELP Request Action." % (tag, ctl, label))
        if label.startswith("Submit") and not any((c["flow"] == "EELPRequestAction" and c["args"] and c["args"][-1] == '"Submit"') or c["flow"] == "EELPSubmitDocument" for c in cs):
            e.append("%s: %s (%s) does not submit through EELP Request Action or EELP Submit Document." % (tag, ctl, label))
    for scr, ctl, ctype, prop, f in forms:
        if ctype == "Attachments (modern)" and prop in ("MaxAttachments",):
            used = [c for c in calls if c["screen"] == scr and c["flow"] in ("EELPAttachFile", "EELPSubmitDocument") and any("First(%s.Attachments).Value" % ctl in a for a in (c["args"] or []))]
            if not used:
                e.append("%s: attachments control %s on %s is not passed to EELP Attach File or EELP Submit Document." % (tag, ctl, scr))
    submits = {l_ for l_ in facts.get("EELPRequestAction", {}).get("cases", set()) if any(n.startswith("Condition_Submit_%s_From_Draft" % l_.replace(" ", "")) for n in facts["EELPRequestAction"]["actions"])}
    for scr, ctl, ctype, prop, f in forms:
        for m in re.finditer(r"Patch\(('[^']+'), Defaults\(\1\), \{", no_comments(f)):
            T = list_of_table(m.group(1))
            if T not in REQUEST_LISTS:
                continue
            rec, _ = call_args(f, m.end())
            body = no_comments(f)[m.end():]
            st_field = next(l_["status"] for l_ in S.LISTS if l_["title"] == T)
            sm = re.search(r'\b%s: \{Value: "(\w+)"\}' % st_field, body) or re.search(r"'%s': LookUp\(Choices\([^)]*\), Value = \"(\w+)\"\)" % re.escape(S.FIELDS[st_field]["d"]), body)
            status = sm.group(1) if sm else None
            after_ = no_comments(f)[m.end():]
            ra_submit = 'EELPRequestAction.Run("%s", varSavedId, "Submit")' % T in after_
            if T in submits or T == "Document Approvals":
                if status != "Draft":
                    e.append("%s %s: %s is created with status %s; the request must be saved as Draft and submitted by %s." % (tag, ctl, T, status, "EELP Submit Document" if T == "Document Approvals" else "EELP Request Action"))
                if T == "Document Approvals" and "EELPSubmitDocument.Run(varSavedId" not in after_:
                    e.append("%s %s: the Document Approvals draft is never submitted with EELP Submit Document." % (tag, ctl))
                if T != "Document Approvals" and not ra_submit:
                    e.append("%s %s: the %s draft is never submitted with EELP Request Action." % (tag, ctl, T))
            elif ra_submit:
                e.append("%s %s: EELP Request Action has no Submit transition for %s." % (tag, ctl, T))
        for T in REQUEST_LISTS:
            st_field = next(l_["status"] for l_ in S.LISTS if l_["title"] == T)
            for m in re.finditer(r"\b(?:%s: \{Value: |'%s': LookUp\(Choices\([^)]*\), Value = )\"(Submitted|Cancelled|Approved|Rejected)\"" % (st_field, re.escape(S.FIELDS[st_field]["d"])), no_comments(f)):
                if "Defaults(" not in no_comments(f)[max(0, m.start() - 4000):m.start()].split("Patch(")[-1]:
                    e.append("%s %s: writes %s status %s directly; requesters change status only through EELP Request Action." % (tag, ctl, T, m.group(1)))
    return e, calls


def wiring_rows(calls):
    rows = []
    for c in calls:
        var = re.search(r"Set\((var\w+), IfError\($", c["text"][:c["start"]])
        ok = re.findall(r"\b%s\.status (?:=|<>) \"(\w+)\"" % var.group(1), c["text"][c["end"]:]) if var else []
        loc = "App.OnStart" if c["control"] == "App" else "%s.%s" % (c["control"], c["prop"])
        rows.append((c["screen"], c["flow"], c["control"], loc, ", ".join(c["args"] or []), "%s.status = \"%s\"" % (var.group(1) if var else "?", APP_FLOW_SUCCESS.get(c["flow"]) if APP_FLOW_SUCCESS.get(c["flow"]) in ok else (ok[0] if ok else "?"))))
    return rows


FLOW_DISPLAY = {"EELPGetUserContext": "EELP Get User Context", "EELPRequestAction": "EELP Request Action", "EELPAttachFile": "EELP Attach File", "EELPSubmitDocument": "EELP Submit Document"}


def check_wiring_doc(doc, calls, screens_):
    e = []
    sec2 = re.search(r"^## 2\. Wiring matrix\n(.*?)(?=^## 3\.)", doc, re.S | re.M)
    sec3 = re.search(r"^## 3\. Coverage[^\n]*\n(.*?)(?=^## 4\.)", doc, re.S | re.M)
    if not sec2 or not sec3:
        return ["docs/app-flow-wiring.md lacks the wiring matrix (section 2) or the coverage table (section 3)."]
    inv = {v: k for k, v in FLOW_DISPLAY.items()}
    doc_rows = []
    for line in sec2.group(1).splitlines():
        cells = [x.strip() for x in re.split(r"(?<!\\)\|", line)[1:-1]]
        if len(cells) != 9 or not cells[0].isdigit():
            continue
        ctl = re.match(r"`?(\w+)`?", cells[3]).group(1)
        doc_rows.append((cells[1], inv.get(cells[2], cells[2]), ctl, cells[4].strip("`"), "" if cells[5] == "none" else cells[5].strip("`").replace("\\|", "|"), cells[6].strip("`")))
        if not cells[7] or not cells[8]:
            e.append("docs/app-flow-wiring.md row %s has no success or failure behaviour." % cells[0])
    spec_rows = wiring_rows(calls)
    for r in sorted(set(spec_rows) - set(doc_rows)):
        e.append("docs/app-flow-wiring.md wiring matrix lacks the call %s." % (r,))
    for r in sorted(set(doc_rows) - set(spec_rows)):
        e.append("docs/app-flow-wiring.md wiring matrix lists %s, which is not in the app specification." % (r,))
    if len(doc_rows) != len(spec_rows):
        e.append("docs/app-flow-wiring.md wiring matrix has %d rows; the specification has %d calls." % (len(doc_rows), len(spec_rows)))
    head = re.search(r"^\| Screen \| (.+) \|$", sec3.group(1), re.M)
    flows_ = [inv.get(x.strip()) for x in head.group(1).split(" | ")] if head else []
    if set(flows_) != set(FLOW_DISPLAY):
        e.append("docs/app-flow-wiring.md coverage table must have one column per child flow.")
        return e
    seen = set()
    for line in sec3.group(1).splitlines():
        m = re.match(r"^\| .*?\(`(\w+)`\) \| (.+) \|$", line)
        if not m:
            continue
        scr = m.group(1)
        seen.add(scr)
        for key, cell in zip(flows_, m.group(2).split(" | ")):
            have = {c["control"] for c in calls if c["screen"] == scr and c["flow"] == key}
            if cell.startswith("Called: "):
                listed_ = set(re.findall(r"`(\w+)`", cell))
                if listed_ != have:
                    e.append("docs/app-flow-wiring.md coverage %s x %s lists %s; the specification calls it from %s." % (scr, FLOW_DISPLAY[key], sorted(listed_), sorted(have) or "nowhere"))
            elif cell.startswith("Not needed: ") and len(cell) > 20:
                if have:
                    e.append("docs/app-flow-wiring.md coverage %s x %s says not needed, but %s call it." % (scr, FLOW_DISPLAY[key], sorted(have)))
            else:
                e.append("docs/app-flow-wiring.md coverage %s x %s must be 'Called: ...' or 'Not needed: <reason>'." % (scr, FLOW_DISPLAY[key]))
    if seen != set(screens_) | {"App"}:
        e.append("docs/app-flow-wiring.md coverage table screens differ from the specification: %s" % sorted(seen ^ (set(screens_) | {"App"})))
    return e


wiring_calls = {}
for mode, spec in specs.items():
    errs_, calls_ = check_wiring("app/" + SPECS[mode], spec, flow_defs["dataverse"] if mode == "DV" else sp_defs)
    for x in errs_:
        err(x)
    wiring_calls[mode] = calls_
if len({tuple(wiring_rows(c)) for c in wiring_calls.values()}) > 1:
    err("The three app specifications call the child flows differently; only the loader and the write formulas may differ.")
if "SP" in specs:
    stats["child flow calls checked per specification"] = len(wiring_calls["SP"])
    if exists("docs", "app-flow-wiring.md"):
        scr_ = re.findall(r"^### 9\.\d+ .+? \(`(scr\w+)`\)", specs["SP"], re.M)
        for x in check_wiring_doc(read("docs", "app-flow-wiring.md"), wiring_calls["SP"], scr_):
            err(x)
    else:
        err("docs/app-flow-wiring.md is missing.")
    # mutation self-tests: each broken wiring must be reported
    base_ = specs["SP"]
    MUTATIONS = [  # (defect, text, replacement, part of the expected error)
        ("Request Action removed from the new hire submission", 'EELPRequestAction.Run("New Hire Requests", varSavedId, "Submit")', 'Blank()', "never submitted with EELP Request Action"),
        ("IfError removed around Attach File", 'Set(varAttachResult, IfError(EELPAttachFile.Run(', 'Set(varAttachResult, (EELPAttachFile.Run(', "must be called as Set(<result>, IfError(EELPAttachFile.Run"),
        ("wrong list passed to Attach File", 'EELPAttachFile.Run("Leave Requests"', 'EELPAttachFile.Run("Leave Request"', "does not accept the list"),
        ("Get User Context removed from App.OnStart", 'Set(varContext, IfError(EELPGetUserContext.Run(), Blank()));\nSet(varContextLoaded', 'Set(varContext, Blank());\nSet(varContextLoaded', "must call EELPGetUserContext.Run() inside IfError"),
        ("result check changed to a status the flow never returns", 'varActionResult.status = "Completed"', 'varActionResult.status = "Done"', "which EELPRequestAction never returns"),
        ("cancel action sent as Submit", 'EELPRequestAction.Run("Visitors", ThisItem.ItemId, "Cancel")', 'EELPRequestAction.Run("Visitors", ThisItem.ItemId, "Submit")', "has no \"Submit\" transition for Visitors"),
        ("Submit Document called with a missing parameter", 'EELPSubmitDocument.Run(varSavedId, {file:', 'EELPSubmitDocument.Run({file:', "takes 2 parameter(s)"),
        ("new hire created as Submitted", 'EelpRequestStatus: {Value: "Draft"}', 'EelpRequestStatus: {Value: "Submitted"}', "is created with status Submitted"),
        ("Get User Context error hidden on Home", "**Visible**\n```powerfx\n!IsBlank(varContextError)\n```", "**Visible**\n```powerfx\nfalse\n```", "Home must show the Get User Context error"),
        ("Cancel claim sends the leave list", 'EELPRequestAction.Run("Expense Claims", ThisItem.ItemId, "Cancel")', 'EELPRequestAction.Run("Leave Requests", ThisItem.ItemId, "Cancel")', "but the button sits in galGrid_Ec"),
        ("fallback record without filename", '{status: "Error", message: FirstError.Message, filename: ""})),\n      Set(varAttachResult', '{status: "Error", message: FirstError.Message})),\n      Set(varAttachResult', "the IfError fallback of EELPAttachFile has the keys"),
        ("failure branch clears the new hire form", 'Collect(colNewHires, {ItemId: varSavedId, Ref: varRef, EmployeeName: Trim(txtNewHireName_Nh.Text), JobTitle: Trim(txtJobTitle_Nh.Text), Department: ddDepartment_Nh.Selected.Value, StartDate: dpHireStart_Nh.SelectedDate, ApproverEmail: varManagerEmail, Status: "Draft"',
         'Reset(txtNewHireName_Nh); Collect(colNewHires, {ItemId: varSavedId, Ref: varRef, EmployeeName: Trim(txtNewHireName_Nh.Text), JobTitle: Trim(txtJobTitle_Nh.Text), Department: ddDepartment_Nh.Selected.Value, StartDate: dpHireStart_Nh.SelectedDate, ApproverEmail: varManagerEmail, Status: "Draft"',
         "resets the form or navigates away"),
    ]
    n_mut = 0
    for what, a_, b_, expect_ in MUTATIONS:
        if a_ not in base_:
            err("Wiring self-test '%s' could not be applied (the specification text changed)." % what)
            continue
        got_ = check_wiring("self-test", base_.replace(a_, b_), sp_defs)[0]
        if not any(expect_ in g for g in got_):
            err("Wiring self-test: %s was not detected (expected an error containing '%s', got %s)." % (what, expect_, got_[:2]))
        n_mut += 1
    if exists("docs", "app-flow-wiring.md"):
        doc_mut = read("docs", "app-flow-wiring.md").replace('`"Leave Requests", varSavedId, "Submit"`', '`"Leave Requests", varSavedId, "Cancel"`', 1)
        if not check_wiring_doc(doc_mut, wiring_calls["SP"], re.findall(r"^### 9\.\d+ .+? \(`(scr\w+)`\)", specs["SP"], re.M)):
            err("Wiring self-test: a wrong parameter in docs/app-flow-wiring.md was not detected.")
        n_mut += 1
    stats["child flow wiring self-tests"] = n_mut

# scenarios of the child flows: the named end-to-end runs exist, follow the app's call order, assert after every app call,
# and call the flows with parameters the app actually uses
E2E_REQUIRED = {"E2E-OB-01": "onboarding full approval", "E2E-OPS-01": "operations maintenance success", "E2E-LV-01": "submit and cancel through Request Action"}
FAILURE_PATHS = {"UC-03": "get-user-context.json", "RA-10": "request-action.json", "AT-06": "attach-file.json", "SD-05": "submit-document.json"}
app_params = {(c["flow"], tuple((c["args"] or [])[i] for i in ((0, 2) if c["flow"] == "EELPRequestAction" else (0,) if c["flow"] == "EELPAttachFile" else ()))) for c in wiring_calls.get("SP", [])}
by_file = {v: k for k, v in APP_FLOW_FILES.items()}
for cid, fn in FAILURE_PATHS.items():
    c_ = by_id.get(cid)
    if not c_ or not c_.get("failures") or not any(st.get("run") == fn and "inputs" in st for st in c_["steps"]) \
            or not any(ex.get("response", {}).get("status") == "Error" for ex in c_["expect"]):
        err("Flow scenario %s must inject a failure into %s and expect status Error in the response to the app." % (cid, fn))
def check_e2e(cid, c_):
    """The end-to-end scenario follows the app: Get User Context first, an assert after every app call, app parameters only."""
    out = []
    steps_ = c_["steps"]
    pa = [(n, st) for n, st in enumerate(steps_) if "inputs" in st]
    if not pa or pa[0][1]["run"] != "get-user-context.json" or any("run" in st or "create" in st for st in steps_[:pa[0][0]]):
        out.append("Flow scenario %s must start with EELP Get User Context, as App.OnStart does." % cid)
    need = {"get-user-context.json", "request-action.json", "attach-file.json", "submit-document.json"} if cid != "E2E-LV-01" else {"get-user-context.json", "request-action.json", "attach-file.json"}
    if not need <= {st["run"] for _, st in pa}:
        out.append("Flow scenario %s must call %s." % (cid, ", ".join(sorted(need - {st["run"] for _, st in pa}))))
    for n, st in pa:
        nxt = steps_[n + 1] if n + 1 < len(steps_) else {}
        if "assert" not in nxt or not any("response" in ex for ex in nxt["assert"]):
            out.append("Flow scenario %s step %d (%s) is not followed by an assert of the response." % (cid, n + 1, st["run"]))
            continue
        status_ = next(ex["response"].get("status") for ex in nxt["assert"] if "response" in ex)
        key_ = by_file[st["run"]]
        inp = st["inputs"]
        sig = (key_, tuple('"%s"' % inp[k] for k in (("text", "text_2") if key_ == "EELPRequestAction" else ("text",) if key_ == "EELPAttachFile" else ())))
        if status_ == APP_FLOW_SUCCESS[key_] and sig not in app_params:
            out.append("Flow scenario %s step %d calls %s with %s, which no control of the app does." % (cid, n + 1, key_, sig[1]))
    for n, st in enumerate(steps_):
        if ("run" in st and "inputs" not in st and not st.get("schedule")) or "poll" in st:
            later = steps_[n + 1:]
            if later and not any("assert" in x for x in later[:3]) and any("assert" in x for x in later):
                out.append("Flow scenario %s step %d (%s) has no assert within the next steps." % (cid, n + 1, st.get("run") or st.get("poll")))
    return out


for cid, what in E2E_REQUIRED.items():
    if cid not in by_id:
        err("Flow scenario %s (%s) is missing." % (cid, what))
        continue
    for e_ in check_e2e(cid, by_id[cid]):
        err(e_)
if "E2E-OB-01" in by_id:  # self-test: a scenario call with a list that no control of the app uses must be reported
    mut_ = _copy.deepcopy(by_id["E2E-OB-01"])
    for st in mut_["steps"]:
        if st.get("run") == "request-action.json":
            st["inputs"]["text"] = "Visitors"
    if not check_e2e("self-test E2E-OB-01", mut_):
        err("Scenario self-test: a Request Action call with parameters no control uses was not detected.")
    stats["child flow wiring self-tests"] = stats.get("child flow wiring self-tests", 0) + 1

# items created by scenario steps are seed data too
for c_ in cases:
    rows_ = [(st["create"][0], "step %d (Title %r)" % (n, st["create"][1].get("Title")), st["create"][1]) for n, st in enumerate(c_["steps"], 1) if "create" in st]
    for e_ in seed_row_errors("flow/test-cases.json %s" % c_["id"], rows_):
        err(e_)

# ================================================================== 6. icons
import build_app_spec  # noqa: E402
media = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(ROOT, "app", "media")) if f.endswith(".svg")} if exists("app", "media") else set()
reg = {v[0] for v in build_app_spec.ICONS.values()}
reg |= {build_app_spec.dark(m) for m in reg}
if len(reg) < 2 * 30:
    err("The icon registry must have at least 30 icons, each with a day and a night drawing (found %d files)." % len(reg))
if media != reg:
    err("app/media SVG files differ from the registry: %s" % sorted(media ^ reg))
for m in sorted(media):
    try:
        svg = ET.parse(os.path.join(ROOT, "app", "media", m + ".svg")).getroot()
        if not svg.tag.endswith("svg") or svg.get("viewBox") != "0 0 24 24":
            err("app/media/%s.svg is not a 24 x 24 SVG." % m)
        txt = read("app", "media", m + ".svg")
        if "Not an official Microsoft asset" not in txt:
            err("app/media/%s.svg must state that it is not an official Microsoft asset." % m)
    except Exception as e:  # noqa
        err("app/media/%s.svg is not valid SVG: %s" % (m, e))
if exists("app", "media", "NOTICE.md"):
    nt = read("app", "media", "NOTICE.md")
    if "MIT" not in nt or "not** official" not in nt:
        err("app/media/NOTICE.md must carry the MIT licence attribution and the not-official statement.")
else:
    err("app/media/NOTICE.md is missing.")
stats["icon files"] = len(media)

# ================================================================== 7. naming and wording rules across deliverables
DELIVERABLES = ["template/eelp.pnp.xml", "app", "flow", "dataverse", "MANUAL.md", "README.md", "docs", "scripts"]
LEGACY_OK = {"scripts/Update-EELPRelease.ps1", "template/eelp-plan.json", "docs/naming-conventions.md", "docs/qa-report.md", "README.md"}


def deliverable_files():
    for d in DELIVERABLES:
        p = os.path.join(ROOT, d)
        if os.path.isfile(p):
            yield d
        else:
            for dp, dn, fns in os.walk(p):
                for f in fns:
                    if f.endswith((".md", ".json", ".xml", ".ps1", ".csv", ".svg")):
                        yield os.path.relpath(os.path.join(dp, f), ROOT)


GREP = [(r"\bPending\b", "the retired status value Pending"), (r"['\"]Done['\"]|<CHOICE>Done<", "the retired task state Done"),
        (r"Document Url\b", "'Document Url' (use 'Document URL')"), (r"\bTask State\b", "the display name 'Task State' (use 'Task Status')"),
        (r"\bOpen (Request|Leave|Expense|Approval|Visitor|Asset|Assignment) Status\b|\bOpen Task State\b", "a technical view name"),
        (r"(?i)quick actions", "'quick actions' (use 'Common tasks')")]
for rel in deliverable_files():
    text = read(rel)
    for pat, what in GREP:
        if rel in LEGACY_OK and what.startswith(("the retired", "a technical", "the display name")):
            continue
        if re.search(pat, text):
            err("%s contains %s." % (rel, what))
# field glossary: a display name that is not the internal name in words needs a documented reason; display names are unique
_words = lambda n: " ".join(re.findall(r"[A-Z][a-z0-9]*", n[len("Eelp"):])).lower()
for f, spec_ in S.FIELDS.items():
    if _words(f) != spec_["d"].lower() and f not in S.NAME_EXCEPTIONS:
        err("Column %s is displayed as '%s' without an entry in NAME_EXCEPTIONS (field glossary, docs/naming-conventions.md section 7)." % (f, spec_["d"]))
for f in S.NAME_EXCEPTIONS:
    if f not in S.FIELDS or _words(f) == S.FIELDS[f]["d"].lower():
        err("NAME_EXCEPTIONS lists %s, whose display name matches its internal name or which does not exist." % f)
_disp = {}
for f, spec_ in S.FIELDS.items():
    _disp.setdefault(spec_["d"].lower(), []).append(f)
for d_, fs in sorted(_disp.items()):
    if len(fs) > 1:
        err("Site columns %s share the display name '%s'." % (", ".join(fs), S.FIELDS[fs[0]]["d"]))
for l in S.LISTS:
    names_ = [S.display(l["title"], f) for f in ["Title"] + [x for x, _ in l["fields"]]]
    if len(set(n.lower() for n in names_)) != len(names_):
        err("List %s shows two columns with the same display name." % l["title"])
for f, ch in list_choices.items():
    if "Pending" in ch or "Done" in ch:
        err("Choice column %s still offers Pending or Done." % f)

# ================================================================== 8. scripts
SCRIPTS = ["Deploy-EELP.ps1", "Import-SampleData.ps1", "Set-EELPSecurity.ps1", "Update-EELPRelease.ps1"]
for fn in SCRIPTS:
    if not exists("scripts", fn):
        err("scripts/%s is missing." % fn)
        continue
    s = read("scripts", fn)
    for need in ("$SiteUrl", "$ClientId", "[switch]$DryRun", "Connect-PnPOnline", "if ($DryRun)"):
        if need not in s:
            err("scripts/%s lacks %s." % (fn, need))
    if re.search(r"-ClientSecret|-Credentials|ConvertTo-SecureString|-Password", s):
        err("scripts/%s must not use secrets or credentials." % fn)
    for tok in set(EELP.findall(s)):
        if tok not in tpl_fields:
            err("scripts/%s references unknown column %s." % (fn, tok))
    pre = s.split("if ($DryRun)")[0]
    if "Connect-PnPOnline" in pre:
        err("scripts/%s connects before the DryRun exit." % fn)
    # CSV backup of complex field values (defect found live on 2026-12-22): FieldValues must never reach Export-Csv unconverted
    if re.search(r"\[pscustomobject\]\s*\$[\w.]*FieldValues\b", s, re.I):
        err("scripts/%s casts FieldValues to [pscustomobject]; complex values make Export-Csv fail. Convert every value to a string first." % fn)
    for line in s.splitlines():
        if "Export-Csv" in line and "FieldValues" in line:
            err("scripts/%s pipes FieldValues to Export-Csv without converting the values to strings." % fn)
if exists("scripts", "Update-EELPRelease.ps1"):
    s = read("scripts", "Update-EELPRelease.ps1")
    for need in ("function ConvertTo-EELPBackupValue", "function ConvertTo-EELPBackupRow", "ConvertTo-EELPBackupRow $_"):
        if need not in s:
            err("scripts/Update-EELPRelease.ps1 lacks %s (string conversion of backup values)." % need)
    for m in re.finditer(r"^(?!\s*#).*Export-Csv.*$", s, re.M):
        if not re.search(r"^\s*if \(\$rows\.Count -gt 0\) \{ \$rows \| Export-Csv", m.group(0)):
            err("scripts/Update-EELPRelease.ps1 exports something other than the converted backup rows: %s" % m.group(0).strip())
if exists("scripts", "Set-EELPSecurity.ps1"):
    s = read("scripts", "Set-EELPSecurity.ps1")
    for need in ("eelp-plan.json", "New-PnPGroup", "Add-PnPRoleDefinition", "Set-PnPListPermission", "Set-PnPFolderPermission", "ReadSecurity", "WriteSecurity", "Verification"):
        if need not in s:
            err("scripts/Set-EELPSecurity.ps1 lacks %s." % need)
    # own-item lists: unique enforcement removed before ReadSecurity/WriteSecurity are set
    off, own_set = s.find("EnforceUniqueValues = $false"), s.find("$list.ReadSecurity = 2")
    if off < 0 or own_set < 0 or off > own_set:
        err("scripts/Set-EELPSecurity.ps1 must turn off EnforceUniqueValues on own-item lists before setting ReadSecurity and WriteSecurity.")
    # folder principals: -Group only for SharePoint groups, -User otherwise, each removal guarded, failures reported
    removals = [l_ for l_ in s.splitlines() if "Set-PnPFolderPermission" in l_ and "-RemoveRole" in l_]
    if not any("-User" in l_ for l_ in removals) or not any("-Group" in l_ for l_ in removals):
        err("scripts/Set-EELPSecurity.ps1 must remove folder principals with -Group for SharePoint groups and -User for users.")
    if "PrincipalType" not in s or "$type -eq 'SharePointGroup'" not in s:
        err("scripts/Set-EELPSecurity.ps1 must choose -Group or -User from the principal type.")
    for l_ in removals:
        idx = s.find(l_)
        before = s[:idx]
        if before.rfind("try {") < before.rfind("catch"):
            err("scripts/Set-EELPSecurity.ps1: folder removal is not inside try/catch: %s" % l_.strip())
    if "$folderExceptions" not in s or "reported, not hidden" not in s:
        err("scripts/Set-EELPSecurity.ps1 must report folder principals it kept or could not remove.")
if exists("scripts", "Deploy-EELP.ps1"):
    s = read("scripts", "Deploy-EELP.ps1")
    for need in ("Invoke-PnPSiteTemplate", "EnforceUniqueValues", "0x0100", "eelp-plan.json", "Read-PnPSiteTemplate", "//pnp:SiteSecurityPermissions",
                 "uses own-item security and must not enforce unique columns"):
        if need not in s:
            err("scripts/Deploy-EELP.ps1 lacks %s." % need)
    if s.find("Read-PnPSiteTemplate") > s.find("Invoke-PnPSiteTemplate"):
        err("scripts/Deploy-EELP.ps1 must run Read-PnPSiteTemplate before Invoke-PnPSiteTemplate.")
if exists("scripts", "Import-SampleData.ps1"):
    s = read("scripts", "Import-SampleData.ps1")
    blocks_ = re.findall(r"^    '([^']+)' = @\($", s, re.M)
    for lt in blocks_:
        if lt not in ALL_LISTS:
            err("Import-SampleData.ps1 targets unknown list %s." % lt)
    for lt in S.ORIGINAL_LISTS + ["Leave Balance Transactions", "Approval Matrix"]:
        if lt not in blocks_:
            err("Import-SampleData.ps1 has no sample data for %s." % lt)
    ps_rows, ps_unreadable = ps_sample_rows(s)
    for e in ps_unreadable + seed_row_errors("scripts/Import-SampleData.ps1", ps_rows):
        err(e)
    for lt in blocks_:
        if not any(r[0] == lt for r in ps_rows):
            err("Import-SampleData.ps1: list '%s' has a block but no readable row." % lt)
    stats["seed rows checked for required fields (Import-SampleData.ps1)"] = len(ps_rows)
    if "Assert-EELPSeedRow" not in s or s.find("Assert-EELPSeedRow") > s.find("if ($DryRun)"):
        err("scripts/Import-SampleData.ps1 must check required columns of every row (Assert-EELPSeedRow) before the DryRun exit.")
    for m in re.finditer(r"(Eelp\w+) = '([^']*)'", s):
        ch = list_choices.get(m.group(1))
        if ch and m.group(2) not in ch:
            err("Import-SampleData.ps1 sets %s to '%s', which is not a choice." % (m.group(1), m.group(2)))
# PowerShell syntax check with the tree-sitter grammar when available (best effort; PowerShell itself is not required)
TS_DIR = os.environ.get("EELP_TREE_SITTER_DIR", "/opt/kiro-agent/node_modules")
if os.path.exists(os.path.join(TS_DIR, "web-tree-sitter", "web-tree-sitter.js")) and shutil.which("node"):
    try:
        r = subprocess.run(["node", os.path.join(ROOT, "tests", "ps_syntax.mjs")] + [os.path.join(ROOT, "scripts", f) for f in SCRIPTS],
                           capture_output=True, text=True, timeout=60, env=dict(os.environ, EELP_TREE_SITTER_DIR=TS_DIR))
        res = [l for l in r.stdout.splitlines() if l.startswith(("OK ", "ERR "))]
        for l in res:
            if l.startswith("ERR "):
                err("PowerShell syntax error reported by tree-sitter: %s" % l[4:].replace(ROOT + os.sep, ""))
        if len(res) != len(SCRIPTS):
            notes.append("PowerShell syntax check returned %d of %d results." % (len(res), len(SCRIPTS)))
        stats["PowerShell files parsed without syntax errors (tree-sitter)"] = len([l for l in res if l.startswith("OK ")])
    except Exception as e:  # noqa
        notes.append("PowerShell syntax check skipped: %s" % str(e)[:120])
else:
    notes.append("PowerShell syntax check skipped: tree-sitter grammar not available (set EELP_TREE_SITTER_DIR).")

# ================================================================== 9. documentation
BANNED_ID = ["sakelar", "tindakan cepat", "pustaka dokumen", "tipe konten", "aliran", "papan instrumen", "dasbor", "berkas templat", "kunci idempotensi", "antrean persetujuan"]
if exists("MANUAL.md"):
    mn = read("MANUAL.md")
    low = mn.lower()
    for b in BANNED_ID:
        if b in low:
            err("MANUAL.md uses the literal term '%s'." % b)
    for need in ("Glosarium", "Aturan bahasa", "Penerapan", "Sumber data", "flow yang gagal", "Koreksi saldo cuti", "Tinjauan hak akses", "Offboarding", "Pencadangan dan pemulihan",
                 "Rollback rilis", "Kepemilikan dukungan"):
        if need.lower() not in low:
            err("MANUAL.md lacks the section '%s'." % need)
    gl = re.search(r"## \d+\. Glosarium(.*?)(?=\n## )", mn, re.S)
    if gl:
        terms = re.findall(r"^\| \*\*([^*]+)\*\* \|", gl.group(1), re.M)
        if len(terms) < 12:
            err("MANUAL.md glossary must define at least 12 terms.")
        for t in terms:
            if mn.count(t) < 2:
                err("MANUAL.md glossary term '%s' is never used outside the glossary." % t)
    labels = set(re.findall(r'"([^"\n]{3,60})"', "\n".join(specs.get("ALL", "").split("```powerfx"))))
    labels |= {c for ch in list_choices.values() for c in ch}  # status and choice values as stored
    for lab in re.findall(r"\*\*([A-Z][A-Za-z ,]+)\*\*", mn):
        if lab in ("Catatan", "Penting") or lab in (terms if gl else []):
            continue
        if re.match(r"^[A-Z][a-z]+( [a-z]+)*( [A-Z]+)?$", lab) and lab not in labels and lab not in {"Approvals", "Home", "Assets", "Visitors", "Documents", "Onboarding", "Administration"} \
                and not any(lab == s_ for s_ in ["Operations overview", "My requests", "New leave request", "Expense claim"]):
            err("MANUAL.md refers to the UI label '%s', which does not exist in the app specification." % lab)
else:
    err("MANUAL.md is missing.")
if exists("README.md"):
    rd = read("README.md")
    for need in ("Architecture", "Data source", "Licensing", "Deployment", "Limits", "Evidence", "AI assistance", S.APP_NAME, "No SPFx"):
        if need.lower() not in rd.lower():
            err("README lacks '%s'." % need)
    if re.search(r'canvas app "EELP Employee"', rd):
        err("README still names the app EELP Employee.")
if exists("README.md") and "Read-PnPSiteTemplate" not in read("README.md"):
    err("README must state that every release passes Read-PnPSiteTemplate before deployment.")
if exists("docs", "naming-conventions.md"):
    nc = read("docs", "naming-conventions.md")
    if "duplicate reference check" not in nc or "own-item" not in nc:
        err("docs/naming-conventions.md must explain that reference uniqueness on own-item lists is enforced by the app and the flow duplicate reference check.")
for need in ("docs/flow-deployment-guide.md", "docs/visual-qa-checklist.md", "docs/qa-report.md"):
    if not exists(*need.split("/")):
        err("%s is missing." % need)
if exists("docs", "flow-deployment-guide.md"):
    g = read("docs", "flow-deployment-guide.md")
    for need in ("Connection references", "Environment variables", "Approvals", "Retry", "Concurrency", "Idempotency", "Test cases", "Dataverse", "Escalation"):
        if need.lower() not in g.lower():
            err("docs/flow-deployment-guide.md lacks '%s'." % need)
CATS = ["Architecture", "Data model", "App UX", "Fluent design", "Responsive behavior", "Flow logic", "Documentation", "Enterprise language"]
if exists("docs", "qa-report.md"):
    q = read("docs", "qa-report.md")
    for c in CATS:
        m = re.search(r"^\|\s*%s\s*\|\s*([0-9.]+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|" % re.escape(c), q, re.M)
        if not m:
            err("QA report lacks category '%s'." % c)
            continue
        score = float(m.group(1))
        for ref in re.findall(r"`([\w./-]+\.(?:md|json|xml|py|ps1|svg))`", m.group(2)):
            if not exists(*ref.split("/")):
                err("QA report evidence for %s names missing file %s." % (c, ref))
        if score < 8.5 and not m.group(4).strip():
            err("QA category %s scores %.1f without a stated reason." % (c, score))
        if score >= 9.0 and "live" not in m.group(2).lower():
            err("QA category %s scores %.1f without live evidence." % (c, score))
    for need in ("8.5", "Pending live evidence", "closing test"):
        if need.lower() not in q.lower():
            err("QA report lacks '%s'." % need)

# ================================================================== 10. repository hygiene
CRED = [r"(?i)(client_?secret|password|passwd|api_?key|account_?key|sharedaccesssignature)\s*[:=]\s*['\"]?[A-Za-z0-9+/_~.\-]{8,}",
        r"-----BEGIN [A-Z ]*PRIVATE KEY", r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}", r"AKIA[0-9A-Z]{16}",
        r"[?&]sig=[A-Za-z0-9%]{20,}", r"\b[A-Za-z0-9_-]{3}8Q~[A-Za-z0-9~._-]{20,}", r"\bgh[pousr]_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{20,}"]
BANNED = [r"\blorem\b", r"\bipsum\b", r"\bTODO\b", r"\bTBD\b", r"\bFIXME\b", r"\bplaceholder\b", r"\basdf\b", r"\bfoo\b", r"\bdummy\b"]
for dp, dn, fns in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in (".git", "node_modules", "__pycache__")]
    for f in fns:
        rel = os.path.relpath(os.path.join(dp, f), ROOT)
        if rel == os.path.join("tests", "validate.py"):
            continue
        try:
            text = open(os.path.join(dp, f), encoding="utf-8").read()
        except Exception:
            continue
        for pat in CRED:
            if re.search(pat, text):
                err("Credential-like pattern in %s." % rel)
        for pat in BANNED:
            if re.search(pat, text, re.I):
                err("Unprofessional or unfinished wording '%s' in %s." % (pat, rel))
try:  # tracked build output or tenant backups (defect: __pycache__ and eelp-backup folders in the owner workspace)
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.splitlines()
    for t_ in tracked:
        if re.search(r"(^|/)(__pycache__/|eelp-backup[^/]*/)|\.pyc$", t_):
            err("%s is tracked by git; build output and release backups must stay untracked." % t_)
    gi = read(".gitignore") if exists(".gitignore") else ""
    for need in ("__pycache__/", "*.pyc", "eelp-backup*/"):
        if need not in gi.splitlines():
            err(".gitignore lacks %s." % need)
except Exception as e:  # noqa
    notes.append("tracked file check skipped: %s" % e)
# one app name: the retired name must not reappear anywhere (built from parts so this file does not match itself)
RETIRED_APP_NAMES = ["EELP " + "Workplace", "EELP " + "Employee app"]
if S.APP_NAME != "EELP":
    err("tools/schema.py APP_NAME must be EELP (the live canvas app name), found %s." % S.APP_NAME)
for dp, dn, fns in os.walk(ROOT):
    dn[:] = [d for d in dn if d not in (".git", "node_modules", "__pycache__")]
    for f in fns:
        rel_ = os.path.relpath(os.path.join(dp, f), ROOT)
        try:
            txt_ = open(os.path.join(dp, f), encoding="utf-8").read()
        except Exception:
            continue
        for old_ in RETIRED_APP_NAMES:
            if old_ in txt_:
                err("%s uses the retired app name '%s'; the app is %s." % (rel_, old_, S.APP_NAME))
# Dataverse variant status: the same wording in the three release documents
DATAVERSE_STATUS = "Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes."
for doc_ in ("README.md", "MANUAL.md", "docs/qa-report.md"):
    if exists(*doc_.split("/")) and DATAVERSE_STATUS not in read(*doc_.split("/")):
        err("%s must state: %s" % (doc_, DATAVERSE_STATUS))
# documented scenario counts follow flow/test-cases.json
for doc_, pat_ in (("README.md", r"\((\d+) scenarios\)"), ("README.md", r"\| Flow behaviour \| (\d+) scenarios"), ("docs/flow-deployment-guide.md", r"holds (\d+) synthetic scenarios")):
    m_ = re.search(pat_, read(*doc_.split("/")))
    if not m_ or int(m_.group(1)) != len(cases):
        err("%s states %s flow scenarios; flow/test-cases.json has %d." % (doc_, m_.group(1) if m_ else "no number of", len(cases)))
# continuous integration: the validator runs on push and pull request
CI = os.path.join(".github", "workflows", "validate.yml")
if not exists(*CI.split(os.sep)):
    err("%s is missing (CI must run tests/validate.py on push and pull request)." % CI)
else:
    ci_ = read(*CI.split(os.sep))
    for need in ("push", "pull_request", "actions/setup-python", "python tests/validate.py", "python tests/run_flow_scenarios.py", "python tests/app_scenarios.py"):
        if need not in ci_:
            err("%s lacks %s." % (CI, need))
    if re.search(r"secrets\.", ci_):
        err("%s must not use secrets." % CI)
if exists("spfx"):
    err("spfx/ must not exist: SPFx is out of scope.")
try:
    authors = set(subprocess.run(["git", "log", "--format=%an <%ae>|%cn <%ce>"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.replace("|", "\n").split("\n")) - {""}
    trailers = subprocess.run(["git", "log", "--format=%(trailers:key=Co-authored-by)"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip()
    allowed = {"Muhamad Fahrurrozi <39186543+afahru@users.noreply.github.com>"}
    if authors - allowed:
        err("Commits by other identities: %s" % sorted(authors - allowed))
    if trailers:
        err("Co-authored-by trailers found; afahru must be the only contributor.")
except Exception as e:  # noqa
    notes.append("git identity check skipped: %s" % e)

# ================================================================== result
STATUS_AFTER = git_status()
if STATUS_BEFORE is not None and STATUS_AFTER != STATUS_BEFORE:
    err("The validator changed the working tree (git status differs before and after the run).")
print("EELP validation")
for k, v in stats.items():
    print("  %s: %s" % (k, v))
print("  repository unchanged by validation: %s" % ("yes" if STATUS_BEFORE == STATUS_AFTER else "no"))
for n in notes:
    print("  note:", n)
if errors:
    print("FAILED with %d error(s):" % len(errors))
    for e in errors[:120]:
        print("  - " + e)
    sys.exit(1)
print("PASSED")
