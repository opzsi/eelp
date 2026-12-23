"""EELP deployment settings: contract, template writer and checker (Python standard library only).

The contract is read from tools/schema.py (environment variables, connection references, SharePoint groups,
Dataverse security roles, release, currency codes, list titles), so it cannot drift from the generated flows.
This module writes no file inside the generated paths of tools/build.py and touches no tenant.

Usage:
  python3 tools/deployment_settings.py check FILE [--strict]
      Checks a filled deployment settings file. Exit code 0: no error (warnings allowed unless --strict),
      1: at least one error (or a warning with --strict), 2: the file cannot be read.
  python3 tools/deployment_settings.py template --data-source SharePoint|Dataverse [--out FILE]
      Prints (or writes) the fill-in template for one data source. The committed templates in packaging/
      are this output; tests/test_deployment_settings.py fails when they differ.

Rules (docs/packaging-inventory.md, section Deployment settings contract):
  - every key outside the contract is an error (a mistyped key would otherwise leave the real setting unset);
  - every {{TOKEN}} or <...> value left in the file is an error, also when it is embedded in a longer value
    (https://<tenant>.sharepoint.com/...), nested (<<NAME>>, {{{NAME}}}) or spaced ({ {NAME} });
  - leading or trailing white space, control characters (tab, line break), invisible format characters (zero-width
    space, byte order mark) and non-standard spaces (no-break space) are errors in every value: they are copied into
    the environment variable or compared with a typed confirmation, and cannot be seen when the file is reviewed;
  - numbers are plain ASCII decimals (no NaN, Infinity, exponent, digit separator or non-ASCII digit);
  - email addresses keep the RFC 5321 length limits (64 characters local part, 254 in total, 63 per domain label);
  - reserved example domains (example.com, example.org, example.net), the all-zero GUID and the repository's own
    reference site, app and environment values (tools/schema.py) are errors: they are not the client's tenant;
  - choosing Dataverse is a warning: the Dataverse variant is experimental and excluded from release claims;
  - secrets are never accepted: connections are created interactively and referenced by connection ID only."""
import argparse, json, os, re, sys, unicodedata
from urllib.parse import urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schema as S  # noqa: E402

FORMAT = "eelp-deployment-settings/1"
DATA_SOURCES = ("SharePoint", "Dataverse")  # the values of varDataSource in App.OnStart
SCOPE = {"SharePoint": ("both", "sharepoint"), "Dataverse": ("both", "dataverse")}
CONNECTOR_PREFIX = "/providers/Microsoft.PowerApps/apis/"
TOKEN_RE = re.compile(r"\{\s*\{|\}\s*\}|^<[^<>]+>$|<[^<>]*[A-Za-z][^<>]*>")  # {{X}}, { {X} }, <...>, embedded <tenant>
GUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+$")
SITE_HOST_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\.sharepoint\.com$")
SITE_PATH_RE = re.compile(r"^/(sites|teams)/[A-Za-z0-9_.-]+/?$")
ENV_URL_HOST_RE = re.compile(r"^[a-z0-9][a-z0-9-]*\.crm[0-9]*\.dynamics\.com$")
RESERVED_DOMAINS = ("example.com", "example.org", "example.net")
SECRET_KEY_RE = re.compile(r"(?i)secret|passw|pwd|api_?key|credential|certificate|thumbprint|token")
SECRET_VALUE_RES = [re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}"),  # JSON web token
                    re.compile(r"[A-Za-z0-9_-]{3}8Q~[A-Za-z0-9~._-]{20,}"),  # Entra ID client secret
                    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"), re.compile(r"[?&]sig=[A-Za-z0-9%]{20,}")]

MAILBOX_VARS = {"eelp_AdministratorEmail", "eelp_HumanResourcesMailbox", "eelp_FinanceMailbox", "eelp_ItServiceMailbox", "eelp_FacilitiesMailbox"}
RULES = {"eelp_SiteUrl": "site_url", "eelp_FinanceApprovers": "email_list", "eelp_ApplicationUrl": "app_url",
         "eelp_ApprovalsCenterUrl": "https_url", "eelp_ExpenseThresholds": "thresholds",
         "eelp_VisitorRetentionDays": "positive_integer", "eelp_MaxAttachmentMegabytes": "attachment_megabytes"}
RULES.update({n: "email" for n in MAILBOX_VARS})
TENANT_SPECIFIC = {"eelp_SiteUrl", "eelp_FinanceApprovers", "eelp_ApplicationUrl"} | MAILBOX_VARS  # no usable default


def rule_for(name):
    """Value rule of one environment variable; list and library titles must equal the deployed title."""
    if name in RULES:
        return RULES[name]
    if name.startswith(("eelp_List", "eelp_Library")):
        return "title"
    return None


def token(name):
    return "{{%s}}" % name


def unfilled(v):
    """True when a string still holds a fill-in token ({{...}} or <...>), also with white space around it."""
    return isinstance(v, str) and bool(TOKEN_RE.search(v.strip()))


DECIMAL_RE = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


def decimal(v):
    """The number of a plain ASCII decimal string, else None. float() alone would accept NaN, Infinity, 1e3, 1_000,
    non-ASCII digits and surrounding white space, which the flow expressions do not read the same way."""
    return float(v) if isinstance(v, str) and DECIMAL_RE.fullmatch(v) else None


def hidden_characters(v):
    """Characters that cannot be seen in a reviewed file: controls (tab, line break), format characters (zero-width
    space, byte order mark, direction marks) and every space other than U+0020."""
    out = []
    for ch in v:
        cat = unicodedata.category(ch)
        if cat in ("Cc", "Cf", "Zl", "Zp") or (cat == "Zs" and ch != " "):
            name = unicodedata.name(ch, "")
            code = "U+%04X%s" % (ord(ch), " " + name if name else "")
            if code not in out:
                out.append(code)
    return out


def env_token(schema_name):
    words = re.findall(r"[A-Z][a-z0-9]*", schema_name[len("eelp_"):])
    return token("_".join(w.upper() for w in words))


def conn_token(logical):
    return token("CONNECTION_ID_" + logical[len("eelp_"):].upper())


def contract(data_source):
    """Everything a settings file for one data source must contain, derived from tools/schema.py."""
    scopes = SCOPE[data_source]
    env = [dict(schema=n, display=d, type=t, default=v, scope=sc, rule=rule_for(n)) for n, d, t, v, _, sc in S.ENV_VARS if sc in scopes]
    conns = [dict(logical=n, connector=c, display=d) for n, c, d, sc in S.CONNECTION_REFERENCES if sc in scopes]
    c = dict(data_source=data_source, release=S.SOLUTION_VERSION, env=env, conns=conns)
    if data_source == "SharePoint":
        c["principals_key"], c["principals"] = "securityGroups", [g for g, _ in S.GROUPS]
        c["sections"] = {"environment": ("displayName", "id", "url"), "sharePoint": ("siteUrl", "pnpClientId")}
    else:
        c["principals_key"], c["principals"] = "securityRoles", list(S.DV_ROLE_NAMES)
        c["sections"] = {"environment": ("displayName", "id", "url")}
    c["top"] = ("$comment", "settingsFormat", "release", "dataSource", "serviceAccount", c["principals_key"], "EnvironmentVariables", "ConnectionReferences") + tuple(c["sections"])
    return c


def template(data_source):
    c = contract(data_source)
    t = {"$comment": "EELP deployment settings, release %s, data source %s. Replace every {{...}} value with the client's own value, keep filled copies "
                     "outside the repository, then run: python3 tools/deployment_settings.py check <file>. No secret belongs in this file." % (c["release"], data_source),
         "settingsFormat": FORMAT, "release": c["release"], "dataSource": data_source,
         "environment": {"displayName": token("ENVIRONMENT_DISPLAY_NAME"), "id": token("ENVIRONMENT_ID"), "url": token("ENVIRONMENT_URL")}}
    if data_source == "SharePoint":
        t["sharePoint"] = {"siteUrl": token("SITE_URL"), "pnpClientId": token("PNP_CLIENT_ID")}
    t["serviceAccount"] = token("SERVICE_ACCOUNT_UPN")
    t[c["principals_key"]] = list(c["principals"])
    t["EnvironmentVariables"] = [{"SchemaName": e["schema"], "Value": env_token(e["schema"]) if e["schema"] in TENANT_SPECIFIC else str(e["default"])} for e in c["env"]]
    t["ConnectionReferences"] = [{"LogicalName": x["logical"], "ConnectionId": conn_token(x["logical"]), "ConnectorId": CONNECTOR_PREFIX + x["connector"]} for x in c["conns"]]
    return t


def template_text(data_source):
    return json.dumps(template(data_source), indent=2, ensure_ascii=False) + "\n"


# ------------------------------------------------------------------ checker
class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where, msg):
        self.errors.append("%s: %s" % (where, msg))

    def warn(self, where, msg):
        self.warnings.append("%s: %s" % (where, msg))


def _reject_duplicate_keys(pairs):
    seen, out = set(), {}
    for k, v in pairs:
        if k in seen:
            raise ValueError("duplicate key %r" % k)
        seen.add(k)
        out[k] = v
    return out


def parse(text):
    """Parses JSON and rejects duplicate keys at every level (json.loads would silently keep the last one). One leading
    byte order mark is accepted: Windows editors (Notepad, PowerShell Set-Content -Encoding utf8BOM) write it."""
    if text.startswith("\ufeff"):
        text = text[1:]
    return json.loads(text, object_pairs_hook=_reject_duplicate_keys)


def reference_values():
    """The repository's own reference tenant values (tools/schema.py). A client file must never contain them."""
    vals = {}
    host = urlsplit(S.SITE_URL_EXAMPLE).hostname
    if host:
        vals[host.lower()] = "the repository reference site"
    for attr, what in (("LIVE_APP_ID", "the repository reference app ID"), ("LIVE_ENVIRONMENT_ID", "the repository reference environment ID")):
        v = getattr(S, attr, None)
        if v:
            vals[v.lower()] = what
            if v.lower().startswith("default-"):
                vals[v.lower()[len("default-"):]] = what
    return vals


def _item_label(v, i):
    """Names a list item by its SchemaName or LogicalName, so messages read EnvironmentVariables[eelp_SiteUrl]."""
    if isinstance(v, dict):
        for k in ("SchemaName", "LogicalName"):
            if isinstance(v.get(k), str) and v[k]:
                return v[k]
    return str(i)


def _walk_strings(node, path):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk_strings(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk_strings(v, "%s[%s]" % (path, _item_label(v, i)))
    elif isinstance(node, str):
        yield path, node


def _walk_keys(node, path):
    if isinstance(node, dict):
        for k, v in node.items():
            yield "%s.%s" % (path, k), k
            yield from _walk_keys(v, "%s.%s" % (path, k))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk_keys(v, "%s[%d]" % (path, i))


def _domain_reserved(email):
    dom = email.rsplit("@", 1)[-1].lower()
    return any(dom == d or dom.endswith("." + d) for d in RESERVED_DOMAINS)


def check_email(r, where, v):
    if not EMAIL_RE.fullmatch(v):
        r.error(where, "%r is not a valid email address." % v)
    elif len(v) > 254 or len(v.rsplit("@", 1)[0]) > 64 or any(len(x) > 63 for x in v.rsplit("@", 1)[1].split(".")):
        r.error(where, "%r exceeds the email address length limits (64 characters before @, 63 per domain label, 254 in total)." % v)
    elif _domain_reserved(v):
        r.error(where, "%r uses a reserved example domain; set the client's mailbox." % v)
    elif v != v.lower():
        r.warn(where, "%r contains capital letters; EELP stores and compares addresses in lowercase." % v)


def _https(r, where, v):
    try:
        u = urlsplit(v)
    except ValueError:
        u = None
    if u is None or u.scheme != "https" or not u.hostname or re.search(r"\s", v):  # urlsplit silently drops tab and line break
        r.error(where, "%r is not a valid https URL." % v)
        return None
    return u


def check_site_url(r, where, v):
    u = _https(r, where, v)
    if not u:
        return
    host = u.hostname.lower()
    if not SITE_HOST_RE.fullmatch(host) or host.endswith(("-admin.sharepoint.com", "-my.sharepoint.com")):
        r.error(where, "%r is not a SharePoint Online site host (<tenant>.sharepoint.com; admin and OneDrive hosts are refused)." % v)
    if not SITE_PATH_RE.fullmatch(u.path or "") or u.query or u.fragment:
        r.error(where, "%r must be the site address https://<tenant>.sharepoint.com/sites/<name> (or /teams/<name>) without page, query or fragment." % v)


def check_app_url(r, where, v):
    u = _https(r, where, v)
    if u and (u.hostname.lower() != "apps.powerapps.com" or not u.path.startswith("/play/")):
        r.error(where, "%r is not a deep link to the published app (https://apps.powerapps.com/play/...); copy it from the app details in Power Apps." % v)


def check_thresholds(r, where, v):
    codes = S.FIELDS["EelpCurrencyCode"]["c"]
    seen = {}
    if re.search(r"\s", v):
        r.error(where, "%r contains white space; the flow splits the value at ';' and matches 'CODE:' exactly, so an entry with a space is never found." % v)
        return
    for part in v.split(";"):
        bits = part.strip().split(":")
        if len(bits) != 3:
            r.error(where, "entry %r must be code:receipt:finance." % part)
            continue
        code, receipt, finance = (b.strip() for b in bits)
        rec, fin = decimal(receipt), decimal(finance)
        if rec is None or fin is None:
            r.error(where, "entry %r has a threshold that is not a number (plain digits with an optional decimal point)." % part)
            continue
        if code in seen:
            r.error(where, "currency %s is listed twice." % code)
        if code not in codes:
            r.error(where, "currency %s is not a value of the Currency Code column (%s)." % (code, ", ".join(codes)))
        if rec < 0 or fin < 0:
            r.error(where, "entry %r has a negative threshold." % part)
        elif rec > fin:
            r.warn(where, "currency %s: the receipt threshold is above the Finance approval threshold." % code)
        seen[code] = (rec, fin)
    for code in codes:
        if code not in seen:
            r.error(where, "currency %s of the Currency Code column has no entry (every currency must be present)." % code)


def check_value(r, where, e, v, data_source):
    rule = e["rule"]
    if rule is None:
        r.error(where, "no value rule is defined for %s (extend RULES in tools/deployment_settings.py)." % e["schema"])
    elif rule == "email":
        check_email(r, where, v)
    elif rule == "email_list":
        raw = v.split(";")
        items = [x.strip() for x in raw]
        if any(not x for x in items):
            r.error(where, "empty entry in the semicolon-separated list %r." % v)
        if any(x and x != x.strip() for x in raw):
            r.error(where, "white space around an entry of %r; the flow splits the list at ';' without trimming, so the account would not match." % v)
        for x in (x for x in items if x):
            check_email(r, where, x)
        if len({x.lower() for x in items}) != len(items):
            r.error(where, "the same account is listed twice in %r." % v)
    elif rule == "site_url":
        check_site_url(r, where, v)
    elif rule == "app_url":
        check_app_url(r, where, v)
    elif rule == "https_url":
        _https(r, where, v)
    elif rule == "thresholds":
        check_thresholds(r, where, v)
    elif rule in ("positive_integer", "attachment_megabytes"):
        n = decimal(v)
        if n is None:
            r.error(where, "%r is not a number (plain digits with an optional decimal point, for example 30 or 2.5)." % v)
            return
        if rule == "positive_integer" and (n != int(n) or n < 1):
            r.error(where, "%r must be a whole number of at least 1." % v)
        if rule == "attachment_megabytes":
            if n <= 0:
                r.error(where, "%r must be greater than 0." % v)
            limit = min(kb for _, _, kb in S.DV_FILE_COLUMNS.values()) / 1024.0
            if data_source == "Dataverse" and n > limit:
                r.error(where, "%r exceeds the %g MB maximum of the Dataverse file columns (tools/schema.py DV_FILE_COLUMNS)." % (v, limit))
    elif rule == "title":
        if v != e["default"]:
            r.error(where, "%r differs from the title %r that template/eelp.pnp.xml creates; the scripts and the app use that title." % (v, e["default"]))


def check_keys(r, obj, allowed, where):
    for k in obj:
        if k not in allowed:
            r.error("%s.%s" % (where, k) if where else k, "unknown key (allowed: %s)." % ", ".join(allowed))


def check(doc):
    """Checks a parsed settings document. Returns a Report."""
    r = Report()
    if not isinstance(doc, dict):
        r.error("(root)", "the settings file must be a JSON object.")
        return r
    for where, k in _walk_keys(doc, "$"):
        if SECRET_KEY_RE.search(k) and k not in ("$comment",):
            r.error(where, "keys that hold secrets are not part of the contract; connections are signed in interactively and referenced by ConnectionId.")
    refs = reference_values()
    for where, v in _walk_strings(doc, "$"):
        if where == "$.$comment":
            continue
        if unfilled(v):
            r.error(where, "unfilled value %r." % v)
        hidden = hidden_characters(v)
        if hidden:
            r.error(where, "contains a control, invisible or non-standard space character (%s); retype the value." % ", ".join(hidden))
        elif v.strip() and v != v.strip():
            r.error(where, "%r has leading or trailing white space; the value is used exactly as written." % v)
        for rx in SECRET_VALUE_RES:
            if rx.search(v):
                r.error(where, "the value looks like a secret (token, client secret, private key or signature); remove it.")
        low = v.lower()
        for ref, what in refs.items():
            if ref in low:
                r.error(where, "contains %s from tools/schema.py; set the client's own value." % what)
        if "00000000-0000-0000-0000-000000000000" in low:
            r.error(where, "the all-zero GUID is not a real identifier.")

    ds = doc.get("dataSource")
    if ds not in DATA_SOURCES:
        hint = [d for d in DATA_SOURCES if isinstance(ds, str) and d.lower() == ds.strip().lower()]
        r.error("dataSource", "%r is not a data source; use %s%s." % (ds, " or ".join(DATA_SOURCES), " (exact spelling %r)" % hint[0] if hint else ""))
        check_keys(r, doc, sorted(set(contract("SharePoint")["top"]) | set(contract("Dataverse")["top"])), "")
        return r
    c = contract(ds)
    if ds == "Dataverse":
        r.warn("dataSource", "Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes (docs/flow-deployment-guide.md section 11).")
    check_keys(r, doc, c["top"], "")
    for k in c["top"]:
        if k != "$comment" and k not in doc:
            r.error(k, "missing.")
    if "settingsFormat" in doc and doc["settingsFormat"] != FORMAT:
        r.error("settingsFormat", "%r is not %r." % (doc["settingsFormat"], FORMAT))
    if "release" in doc and doc["release"] != c["release"]:
        r.error("release", "%r does not match the repository release %s (tools/schema.py SOLUTION_VERSION)." % (doc["release"], c["release"]))

    for sec, fields in c["sections"].items():
        obj = doc.get(sec)
        if sec in doc and not isinstance(obj, dict):
            r.error(sec, "must be an object.")
            continue
        if obj is None:
            continue
        check_keys(r, obj, fields, sec)
        for f in fields:
            if f not in obj:
                r.error("%s.%s" % (sec, f), "missing.")
            elif not isinstance(obj[f], str) or not obj[f].strip():
                r.error("%s.%s" % (sec, f), "must be a non-empty string.")
    env_obj = doc.get("environment") if isinstance(doc.get("environment"), dict) else {}
    if isinstance(env_obj.get("id"), str) and not unfilled(env_obj["id"]):
        i = env_obj["id"]
        if not GUID_RE.fullmatch(i[len("Default-"):] if i.startswith("Default-") else i):
            r.error("environment.id", "%r is not an environment ID (GUID, or Default-<tenant GUID> for the default environment)." % i)
    if isinstance(env_obj.get("url"), str) and not unfilled(env_obj["url"]):
        u = _https(r, "environment.url", env_obj["url"])
        if u and (not ENV_URL_HOST_RE.fullmatch(u.hostname.lower()) or u.path not in ("", "/")):
            r.error("environment.url", "%r is not an environment URL (https://<org>.crm<n>.dynamics.com/)." % env_obj["url"])
    sp = doc.get("sharePoint") if isinstance(doc.get("sharePoint"), dict) else {}
    if isinstance(sp.get("siteUrl"), str) and not unfilled(sp["siteUrl"]):
        check_site_url(r, "sharePoint.siteUrl", sp["siteUrl"])
    if isinstance(sp.get("pnpClientId"), str) and not unfilled(sp["pnpClientId"]) and not GUID_RE.fullmatch(sp["pnpClientId"]):
        r.error("sharePoint.pnpClientId", "%r is not an application (client) ID GUID." % sp["pnpClientId"])
    sa = doc.get("serviceAccount")
    if "serviceAccount" in doc:
        if not isinstance(sa, str):
            r.error("serviceAccount", "must be a string.")
        elif not unfilled(sa):
            check_email(r, "serviceAccount", sa)

    pk = c["principals_key"]
    pr = doc.get(pk)
    if pk in doc:
        if not isinstance(pr, list) or not all(isinstance(x, str) for x in pr):
            r.error(pk, "must be a list of names.")
        else:
            for x in pr:
                if x not in c["principals"]:
                    close = [p for p in c["principals"] if p.lower() == x.strip().lower()]
                    r.error(pk, "%r is not an EELP %s%s; the flows and the app look the names up exactly (%s)." % (
                        x, "SharePoint group" if pk == "securityGroups" else "Dataverse security role", " (exact spelling %r)" % close[0] if close else "", ", ".join(c["principals"])))
            for p in c["principals"]:
                if p not in pr:
                    r.error(pk, "%r is missing." % p)
            if len(set(pr)) != len(pr):
                r.error(pk, "a name is listed twice.")

    env_map = {e["schema"]: e for e in c["env"]}
    other = {n for n, _, _, _, _, sc in S.ENV_VARS} - set(env_map)
    ev = doc.get("EnvironmentVariables")
    seen = set()
    if "EnvironmentVariables" in doc:
        if not isinstance(ev, list):
            r.error("EnvironmentVariables", "must be a list.")
            ev = []
        for i, item in enumerate(ev):
            where = "EnvironmentVariables[%d]" % i
            if not isinstance(item, dict):
                r.error(where, "must be an object with SchemaName and Value.")
                continue
            check_keys(r, item, ("SchemaName", "Value"), where)
            n = item.get("SchemaName")
            if not isinstance(n, str):
                r.error(where, "SchemaName is missing.")
                continue
            where = "EnvironmentVariables[%s]" % n
            if n in seen:
                r.error(where, "listed twice.")
            seen.add(n)
            if n not in env_map:
                r.error(where, "is used only by the other data source." if n in other else "is not an EELP environment variable (flow/environment-variables.json).")
                continue
            if "Value" not in item:
                r.error(where, "Value is missing.")
                continue
            v = item["Value"]
            if not isinstance(v, str):
                r.error(where, "Value must be a string (deployment settings format of the Power Platform CLI), for example \"30\".")
                continue
            if not v.strip():
                r.error(where, "Value is empty.")
                continue
            if unfilled(v):
                continue  # already reported as an unfilled value
            check_value(r, where, env_map[n], v, ds)
        for n in env_map:
            if n not in seen:
                r.error("EnvironmentVariables[%s]" % n, "missing.")
        site_var = next((x.get("Value") for x in ev if isinstance(x, dict) and x.get("SchemaName") == "eelp_SiteUrl"), None)
        if ds == "SharePoint" and isinstance(site_var, str) and isinstance(sp.get("siteUrl"), str) and site_var.rstrip("/").lower() != sp["siteUrl"].rstrip("/").lower():
            r.error("EnvironmentVariables[eelp_SiteUrl]", "%r differs from sharePoint.siteUrl %r; the scripts and the flows must target the same site." % (site_var, sp["siteUrl"]))

    conn_map = {x["logical"]: x for x in c["conns"]}
    other_c = {n for n, _, _, _ in S.CONNECTION_REFERENCES} - set(conn_map)
    cr = doc.get("ConnectionReferences")
    seen = set()
    if "ConnectionReferences" in doc:
        if not isinstance(cr, list):
            r.error("ConnectionReferences", "must be a list.")
            cr = []
        for i, item in enumerate(cr):
            where = "ConnectionReferences[%d]" % i
            if not isinstance(item, dict):
                r.error(where, "must be an object with LogicalName, ConnectionId and ConnectorId.")
                continue
            check_keys(r, item, ("LogicalName", "ConnectionId", "ConnectorId"), where)
            n = item.get("LogicalName")
            if not isinstance(n, str):
                r.error(where, "LogicalName is missing.")
                continue
            where = "ConnectionReferences[%s]" % n
            if n in seen:
                r.error(where, "listed twice.")
            seen.add(n)
            if n not in conn_map:
                r.error(where, "is used only by the other data source." if n in other_c else "is not an EELP connection reference (flow/environment-variables.json).")
                continue
            want = CONNECTOR_PREFIX + conn_map[n]["connector"]
            if item.get("ConnectorId") != want:
                r.error(where, "ConnectorId %r must be %r." % (item.get("ConnectorId"), want))
            cid = item.get("ConnectionId")
            if not isinstance(cid, str) or not cid.strip():
                r.error(where, "ConnectionId is empty: the connection reference is not mapped to a connection.")
            elif not unfilled(cid) and re.search(r"\s", cid):
                r.error(where, "ConnectionId %r contains white space." % cid)
        for n in conn_map:
            if n not in seen:
                r.error("ConnectionReferences[%s]" % n, "missing: the connection reference is not mapped.")
    return r


def check_text(text):
    r = Report()
    try:
        doc = parse(text)
    except ValueError as e:
        r.error("(file)", "malformed JSON: %s" % e)
        return r
    return check(doc)


def main(argv=None):
    ap = argparse.ArgumentParser(description="EELP deployment settings: check a filled file or write the template.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a deployment settings file")
    c.add_argument("file")
    c.add_argument("--strict", action="store_true", help="treat warnings as errors")
    t = sub.add_parser("template", help="print or write the template for one data source")
    t.add_argument("--data-source", required=True, choices=DATA_SOURCES)
    t.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "template":
        text = template_text(a.data_source)
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        else:
            sys.stdout.write(text)
        return 0
    try:
        with open(a.file, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        print("ERROR cannot read %s: %s" % (a.file, e))
        return 2
    r = check_text(text)
    for e in r.errors:
        print("ERROR " + e)
    for w in r.warnings:
        print("WARNING " + w)
    failed = bool(r.errors) or (a.strict and bool(r.warnings))
    print("%s: %d error(s), %d warning(s)%s" % ("FAILED" if failed else "PASSED", len(r.errors), len(r.warnings), " (--strict)" if a.strict else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
