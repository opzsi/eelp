"""EELP Asset Status Sync: keeps the asset register aligned with assignments."""
from flow_blocks import *


def build_asset(A):
    T, AS = "Asset Assignments", "Assets"
    ID = A.tid(T)
    st = A.tc("EelpAssignmentStatus")
    corr_empty = "empty(coalesce(%s, ''))" % A.t("EelpCorrelationId")
    trig = A.trigger_changed(T, "@and(not(%s), or(%s, not(%s)))" % (A.is_(st, "EelpAssignmentStatus", "Error"), corr_empty, A.is_(st, "EelpAssignmentStatus", "Active")))
    target = "if(%s, 'Assigned', if(%s, 'Available', 'Retired'))" % (A.is_(st, "EelpAssignmentStatus", "Active"), A.is_(st, "EelpAssignmentStatus", "Returned"))
    asset_status = A.oc("Get_Asset", "EelpAssetStatus", True)
    asset_id = A.oid("Get_Asset", AS, True)
    # Title of the asset row as stored (the asset tag, e.g. AST-0003), read from Get_Asset, which looked the row up by
    # EelpAssetTag. Never the trigger Title: that is the assignment reference (live defect 2026-12-22, ASG-SMOKE).
    asset_title = A.o("Get_Asset", "Title", True)
    conflict = "@and(%s, greater(length(%s), 1))" % (A.is_(st, "EelpAssignmentStatus", "Active"), A.items("Get_Active_Assignments"))
    flag = lambda note: [("EelpAssignmentStatus", "c", "Error"), ("EelpAuditNote", "v", note), ("EelpCorrelationId", "v", i(RUN))]
    sync = chain([
        ("Get_Active_Assignments", A.get_items(T, [("EelpAssetTag", "s", A.t("EelpAssetTag")), ("EelpAssignmentStatus", "c", "Active")], top=5)),
        ("Condition_Already_Assigned", cond(conflict, {"Flag_Double_Assignment": A.update(T, ID, flag("Asset %s already has an active assignment. Return it before assigning it again." % i(A.t("EelpAssetTag"))))}, chain([
            ("Compose_Target_Status", compose(at(target))),
            ("Condition_Status_Differs", cond({"not": {"equals": ["@" + ("coalesce(%s, '')" % asset_status if A.kind == "sharepoint" else asset_status),
                                                                  "@" + ("outputs('Compose_Target_Status')" if A.kind == "sharepoint" else A.label_to_value("EelpAssetStatus", "outputs('Compose_Target_Status')"))]}},
                {"Update_Asset_Status": A.update(AS, asset_id, [("Title", "v", at(asset_title)), ("EelpAssetStatus", "cx", "outputs('Compose_Target_Status')")],
                                                 src_action("Get_Asset", True))})),
            ("Condition_First_Processing", cond("@" + corr_empty, chain(A.grant("Assignee", T, ID, A.t("EelpAssigneeEmail"), "Read") + [
                ("Stamp_Assignment", A.update(T, ID, [("EelpCorrelationId", "v", i(RUN))])),
                ("Send_Assignment_Email", mail(i(A.t("EelpAssigneeEmail")), "Asset assigned to you: %s" % i(A.t("EelpAssetTag")),
                    "<p>Asset %s is recorded as assigned to you from %s. Review it under My assets in EELP.</p>" % (i(A.t("EelpAssetTag")), i(A.t("EelpAssignedDate"))))),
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
