"""Flows called by the canvas app (Power Apps trigger): user context, attach file, submit document, request action."""
from flow_blocks import *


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
    config = {"hrmailbox": at(P("eelp_HumanResourcesMailbox")), "approvalscenterurl": at(P("eelp_ApprovalsCenterUrl")),
              "expensethresholds": at(P("eelp_ExpenseThresholds")),
              "maxattachmentmegabytes": at("string(%s)" % P("eelp_MaxAttachmentMegabytes"))}
    body = dict(config, ishr=at(member("Is_HR")), isfinance=at(member("Is_Finance")), isadministrator=at(member("Is_Administrator")), ismanager=at(member("Is_Manager")),
                status="Loaded", message="")
    main = chain(acts + [("Respond_Context", respond(body))])
    # failure response: same keys; no role is granted and the app shows that the roles could not be confirmed
    fail = respond(dict(config, ishr="false", isfinance="false", isadministrator="false", ismanager="false", status="Error",
                        message="The EELP group membership could not be read."))
    return wrap(A, "EELP Get User Context", "Called by EELP at start and by Refresh while the roles are unconfirmed. Returns configuration from environment variables, the caller's EELP group membership "
                "and status Loaded, or status Error with no role when the membership could not be read. "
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
            ("Condition_%s_Owner" % key, cond("@" + owner_ok, chain([("Store_%s_File" % key, store), ("Respond_%s_Stored" % key, respond({"status": "Stored", "message": "The file was attached.", "filename": at(name)}))]),
                                              {"Respond_%s_Denied" % key: respond({"status": "Denied", "message": "Files can be added only to your own draft requests.", "filename": ""})})),
        ])
    sw = {"type": "Switch", "expression": "@" + target, "cases": {T.replace(" ", ""): {"case": T, "actions": acts} for T, acts in branches.items()},
          "default": {"actions": {"Respond_Unknown_Target": respond({"status": "Denied", "message": "Files can be attached only to leave requests and expense claims.", "filename": ""})}}}
    main = {"Condition_File_Valid": {"type": "If", "runAfter": {}, "expression": "@and(%s, lessOrEquals(%s, float(%s)))" % (ok_type, size_mb, P("eelp_MaxAttachmentMegabytes")),
                                     "actions": {"Switch_Target": sw},
                                     "else": {"actions": {"Respond_Invalid_File": respond({"status": "Rejected", "message": "Only PDF, JPG and PNG files up to %s MB are accepted." % i(P("eelp_MaxAttachmentMegabytes")), "filename": ""})}}}}
    return wrap(A, "EELP Attach File", "Called by EELP. Accepts one PDF, JPG or PNG file within the size limit and stores it on a draft request owned by the caller; returns the stored file name.",
                pa_trigger([("text", "text", "Target list: Leave Requests or Expense Claims"), ("text_1", "text", "Item identifier"), ("file", "file", "File to attach")], ["text", "text_1", "file"]),
                main, response_failure=respond({"status": "Error", "message": "The file could not be stored. Try again or contact the EELP Administrators group.", "filename": ""}), trigger_name="manual")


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
            ("Respond_Submitted", respond({"status": "Submitted", "message": "The document was stored and sent for approval.", "filename": at(fname)}))]),
            {"Respond_Not_Owner": respond({"status": "Denied", "message": "Only the submitter can send a draft document for approval.", "filename": ""})})),
    ]), "else": {"actions": {"Respond_Invalid_File": respond({"status": "Rejected", "message": "Only PDF, DOCX, XLSX and PPTX documents are accepted.", "filename": ""})}}}}
    return wrap(A, "EELP Submit Document", "Called by EELP. Stores the document in the department folder, restricts contract files to Human Resources, "
                "links the file to the Document Approvals item, submits it for approval and returns the stored file name.",
                pa_trigger([("text", "text", "Document Approvals item identifier"), ("file", "file", "Document file")], ["text", "file"]), main,
                response_failure=respond({"status": "Error", "message": "The document could not be stored. Try again or contact the EELP Administrators group.", "filename": ""}), trigger_name="manual")


REQUEST_ACTIONS = {  # list -> (owner column, status column, allowed transitions action -> [(from, to)])
    "Leave Requests": ("EelpEmployeeEmail", "EelpLeaveStatus", {"Submit": [("Draft", "Submitted")], "Cancel": [("Draft", "Cancelled"), ("Submitted", "Cancelled"), ("Approved", "Cancelled")]}),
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
                writes = [(status, "c", to), ("EelpAuditNote", "v", "%s by %s on %s through EELP." % ({"Submit": "Submitted", "Cancel": "Cancelled"}[act], i(CALLER), i("utcNow()")))]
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
    return wrap(A, "EELP Request Action", "Called by EELP. Submits or cancels the caller's own request after checking ownership and the allowed status transition. "
                "Requesters have no edit permission on their items, so a status can only change through this flow or the approval flows.",
                pa_trigger([("text", "text", "Request list"), ("text_1", "text", "Item identifier"), ("text_2", "text", "Action: Submit or Cancel")], ["text", "text_1", "text_2"]),
                {"Switch_Request_Type": sw}, response_failure=respond({"status": "Error", "message": "The request could not be updated. Try again. If the problem continues, contact the EELP Administrators group."}),
                trigger_name="manual")
