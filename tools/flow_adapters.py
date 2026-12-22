"""Data source adapters. SP writes SharePoint connector actions, DV the same actions for the Dataverse
connector; every flow builder receives one of them, so both variants share one business logic."""
from flow_wdl import *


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

    def item_id(self, title, item_raw):
        """Row identifier of an item returned by Get items (loop item): ID on SharePoint, <entity>id on Dataverse."""
        return "%s?['ID']" % item_raw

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

    def guard_target_title(self, title, pairs):
        """An update of another list never takes Title from the trigger item: the trigger Title is the reference of the
        trigger item (an assignment reference such as ASG-SMOKE), not the Title of the target item (asset tag AST-0003).
        Live defect 2026-12-22: Update_Asset_Status wrote the assignment reference over the asset tag."""
        if title == self.trigger_list:
            return
        trig_title = self.t("Title")
        for fld, _, val in pairs:
            if fld == "Title" and trig_title in str(val):
                raise ValueError("%s: Title of an update on another list than the trigger list %s must come from the target item or "
                                 "explicit context for %s, never from the trigger Title (%s)" % (title, self.trigger_list, title, val))

    def update(self, title, id_raw, pairs, src=TRIGGER):
        full = self.complete(title, pairs, src)
        self.guard_target_title(title, full)
        return self.op("PatchItem", dataset=self.site(), table=self.table(title), id=at(id_raw), **self.pairs(title, full))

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

    def item_id(self, title, item_raw):
        return "%s?['%sid']" % (item_raw, self.ent(title))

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
        self.guard_target_title(title, pairs)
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
