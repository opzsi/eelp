"""Data access per source for the app specification: column and table names (Src), the per-source
formula switch, and the collection loaders of App.OnStart and Refresh.

Two kinds of collections: personal collections (the signed-in user's own items, loaded for everyone) and
organisation collections (colOrg*, colQueueAll, colAssets, colAssignments, colBalanceExceptions, colOrgAcks), loaded only for the roles whose
permissions already allow them to read every item. The gate in the app hides nothing that permissions allow;
permissions on the lists and tables protect the data."""
import app_context as appctx
from app_context import *


# ------------------------------------------------------------------ data access per source
class Src:
    def __init__(self, title, source, alias="r"):
        self.t, self.s, self.a = title, source, alias

    def table(self):
        return sp_list(self.t) if self.s == "SP" else dv_table(self.t)

    def c(self, f):
        return sp_col(self.t, f) if self.s == "SP" else dv_col(self.t, f)

    def r(self, f):
        return "%s.%s" % (self.a, self.c(f))

    def ch(self, f):
        return "%s.%s.Value" % (self.a, self.c(f)) if self.s == "SP" else "Text(%s.%s)" % (self.a, self.c(f))

    def id(self):
        return "Text(%s.ID)" % self.a if self.s == "SP" else "Text(%s.%s)" % (self.a, dv_id(self.t))

    def created_by(self):
        """Registrant (the item author), the owner checked by EELP Request Action."""
        return "Lower(%s.'Created By'.Email)" % self.a if self.s == "SP" else "Lower(%s.'Created By'.'Primary Email')" % self.a

    def modified(self):
        return "%s.Modified" % self.a if self.s == "SP" else "%s.'Modified On'" % self.a

    def created(self):
        return "%s.Created" % self.a if self.s == "SP" else "%s.'Created On'" % self.a

    def modcol(self):
        return "Modified" if self.s == "SP" else "'Modified On'"

    def is_choice(self, f, value):
        """Delegable comparison of a choice column with one value inside Filter."""
        if self.s == "SP":
            return '%s.Value = "%s"' % (self.c(f), value)
        return "%s = '%s (%s)'.%s" % (self.c(f), FIELDS[f]["d"], dv_table(self.t).strip("'"), "'%s'" % value if " " in value else value)

    def val(self, f, expr, kind):
        """Write value for Patch: kind c = choice label expression, v = plain value."""
        if kind == "c":
            return "{Value: %s}" % expr if self.s == "SP" else "LookUp(Choices(%s.%s), Value = %s)" % (self.table(), self.c(f), expr)
        return expr

    def rec(self, pairs):
        return "{" + ", ".join("%s: %s" % (self.c(f), self.val(f, e, k)) for f, e, k in pairs) + "}"

    def new(self, pairs):
        return "Patch(%s, Defaults(%s), %s)" % (self.table(), self.table(), self.rec(pairs))

    def lookup(self, idexpr):
        return "LookUp(%s, ID = Value(%s))" % (self.table(), idexpr) if self.s == "SP" else "LookUp(%s, %s = GUID(%s))" % (self.table(), dv_id(self.t), idexpr)

    def upd(self, idexpr, pairs):
        return "Patch(%s, %s, %s)" % (self.table(), self.lookup(idexpr), self.rec(pairs))

    def saved_id(self, patch):
        return "Text(%s.ID)" % patch if self.s == "SP" else "Text(%s.%s)" % (patch, dv_id(self.t))

    def fresh_status(self, idexpr, f):
        return "%s.%s.Value" % (self.lookup(idexpr), self.c(f)) if self.s == "SP" else "Text(%s.%s)" % (self.lookup(idexpr), self.c(f))

    def ref_taken(self, refexpr):
        return "!IsBlank(LookUp(%s, %s = %s))" % (self.table(), self.c("Title"), refexpr)


def per_source(fn):
    """fn(source) -> formula text. Returns the formula for the current appctx.MODE (switch in ALL)."""
    if appctx.MODE == "SP":
        return fn("SP")
    if appctx.MODE == "DV":
        return fn("DV")
    return 'If(\n  varDataSource = "SharePoint",\n  %s,\n  %s\n)' % (indent(fn("SP"), 2), indent(fn("DV"), 2))


def indent(s, n):
    return s.replace("\n", "\n" + " " * n)


# ------------------------------------------------------------------ collection definitions
# (collection, list, gate or None, filter(src) -> text, columns(src) -> [(column, expr)], description)
def _leave_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("Owner", "Lower(%s)" % s.r("EelpEmployeeEmail")), ("LeaveType", s.ch("EelpLeaveType")), ("StartDate", s.r("EelpLeaveStart")),
            ("EndDate", s.r("EelpLeaveEnd")), ("Days", s.r("EelpDays")), ("Reason", s.r("EelpReason")), ("Status", s.ch("EelpLeaveStatus")), ("Stage", s.ch("EelpFlowStage")),
            ("ManagerEmail", s.r("EelpManagerEmail")), ("DecisionComment", s.r("EelpManagerComment")), ("DecisionBy", s.r("EelpDecisionBy")), ("DecisionOn", s.r("EelpDecisionOn")),
            ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _expense_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("Owner", "Lower(%s)" % s.r("EelpEmployeeEmail")), ("Category", s.ch("EelpExpenseCategory")), ("Amount", s.r("EelpAmount")),
            ("CurrencyCode", s.ch("EelpCurrencyCode")), ("ExpenseDate", s.r("EelpExpenseDate")), ("Notes", s.r("EelpExpenseNotes")), ("Status", s.ch("EelpExpenseStatus")),
            ("Stage", s.ch("EelpFlowStage")), ("ManagerEmail", s.r("EelpManagerEmail")), ("DecisionComment", s.r("EelpManagerComment")), ("DecisionBy", s.r("EelpDecisionBy")),
            ("DecisionOn", s.r("EelpDecisionOn")), ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _queue_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("EelpRequestRef")), ("QueueRef", s.r("Title")), ("Module", s.ch("EelpSourceModule")), ("SubmitterEmail", s.r("EelpSubmitterEmail")),
            ("ApproverEmail", s.r("EelpApproverEmail")), ("Stage", s.ch("EelpApprovalStage")), ("Summary", s.r("EelpQueueSummary")), ("DueDate", s.r("EelpDueDate")),
            ("Status", s.ch("EelpQueueStatus")), ("RequestedDecision", s.ch("EelpRequestedDecision")), ("DecisionComment", s.r("EelpManagerComment")),
            ("DelegateEmail", s.r("EelpDelegateEmail")), ("DecisionBy", s.r("EelpDecisionBy")), ("DecisionOn", s.r("EelpDecisionOn")), ("AuditNote", s.r("EelpAuditNote")),
            ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _newhire_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("Owner", "Lower(%s)" % s.r("EelpManagerEmail")), ("EmployeeName", s.r("EelpEmployeeName")), ("NewHireEmail", s.r("EelpNewHireEmail")),
            ("JobTitle", s.r("EelpJobTitle")), ("Department", s.ch("EelpDepartment")), ("StartDate", s.r("EelpHireStartDate")), ("ApproverEmail", s.r("EelpApproverEmail")),
            ("Status", s.ch("EelpRequestStatus")), ("Stage", s.ch("EelpFlowStage")), ("DecisionComment", s.r("EelpApprovalComment")), ("DecisionBy", s.r("EelpDecisionBy")),
            ("DecisionOn", s.r("EelpDecisionOn")), ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _task_cols(s):
    return [("ItemId", s.id()), ("TaskName", s.r("Title")), ("RequestRef", s.r("EelpRequestRef")), ("Category", s.ch("EelpTaskCategory")), ("AssignedTo", "Lower(%s)" % s.r("EelpAssignedToEmail")),
            ("Status", s.ch("EelpTaskState")), ("DueDate", s.r("EelpDueDate")), ("AuditNote", s.r("EelpAuditNote")), ("ModifiedOn", s.modified())]


def _doc_cols(s):
    return [("ItemId", s.id()), ("Title", s.r("Title")), ("Ref", s.r("EelpRequestRef")), ("Owner", "Lower(%s)" % s.r("EelpSubmitterEmail")), ("DocumentType", s.ch("EelpDocumentType")),
            ("Department", s.ch("EelpDepartment")), ("Version", s.r("EelpDocumentVersion")), ("ExpiryDate", s.r("EelpExpiryDate")), ("ApproverEmail", s.r("EelpApproverEmail")),
            ("Status", s.ch("EelpApprovalStatus")), ("DecisionComment", s.r("EelpApprovalComment")), ("DecisionBy", s.r("EelpDecisionBy")), ("DecisionOn", s.r("EelpDecisionOn")),
            ("SubmittedDate", s.r("EelpSubmittedDate")), ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _visitor_cols(s):
    return [("ItemId", s.id()), ("VisitorName", s.r("Title")), ("Company", s.r("EelpVisitorCompany")), ("HostEmail", "Lower(%s)" % s.r("EelpHostEmail")), ("VisitDate", s.r("EelpVisitDate")),
            ("Purpose", s.r("EelpVisitPurpose")), ("Status", s.ch("EelpVisitorStatus")), ("BadgeNumber", s.r("EelpBadgeNumber")), ("ArrivalTime", s.r("EelpArrivalTime")),
            ("DepartureTime", s.r("EelpDepartureTime")), ("RegisteredBy", s.created_by()), ("DecisionBy", s.r("EelpDecisionBy")), ("DecisionOn", s.r("EelpDecisionOn")),
            ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _asset_cols(s):
    return [("ItemId", s.id()), ("AssetTag", s.r("Title")), ("AssetName", s.r("EelpAssetName")), ("Category", s.ch("EelpAssetCategory")), ("SerialNumber", s.r("EelpSerialNumber")),
            ("Status", s.ch("EelpAssetStatus")), ("PurchaseDate", s.r("EelpPurchaseDate")), ("PurchaseCost", s.r("EelpPurchaseCost")), ("CurrencyCode", s.ch("EelpCurrencyCode")),
            ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _assignment_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("AssetTag", s.r("EelpAssetTag")), ("AssigneeEmail", "Lower(%s)" % s.r("EelpAssigneeEmail")), ("AssignedDate", s.r("EelpAssignedDate")),
            ("ReturnDate", s.r("EelpReturnDate")), ("Status", s.ch("EelpAssignmentStatus")), ("AuditNote", s.r("EelpAuditNote")), ("CreatedOn", s.created()), ("ModifiedOn", s.modified())]


def _ack_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("DocumentRef", s.r("EelpRequestRef")), ("Version", s.r("EelpDocumentVersion")), ("EmployeeEmail", "Lower(%s)" % s.r("EelpEmployeeEmail")),
            ("AcknowledgedOn", s.r("EelpAcknowledgedOn"))]


def _txn_cols(s):
    return [("ItemId", s.id()), ("Ref", s.r("Title")), ("RequestRef", s.r("EelpRequestRef")), ("EmployeeEmail", "Lower(%s)" % s.r("EelpEmployeeEmail")), ("LeaveType", s.ch("EelpLeaveType")),
            ("TransactionType", s.ch("EelpTransactionType")), ("Days", s.r("EelpDaysDelta")), ("Status", s.ch("EelpTransactionStatus")), ("AuditNote", s.r("EelpAuditNote")), ("ModifiedOn", s.modified())]


def _days_back(s, field, n):
    return "%s >= DateAdd(varToday, -%d, TimeUnit.Days)" % (s.c(field), n)


ME = lambda f: lambda s: "%s = varUserEmail" % s.c(f)
COLLECTIONS = [  # name, list, gate, filter, columns, audience text
    ("colLeaveRequests", "Leave Requests", None, ME("EelpEmployeeEmail"), _leave_cols, "Own leave requests"),
    ("colOrgLeave", "Leave Requests", "varIsHr || varIsAdministrator", lambda s: _days_back(s, "EelpLeaveStart", 365), _leave_cols, "EELP HR and EELP Administrators: every leave request starting in the last 365 days or later"),
    ("colLeaveBalances", "Leave Balances", None, ME("EelpEmployeeEmail"),
     lambda s: [("ItemId", s.id()), ("LeaveType", s.ch("EelpLeaveType")), ("BalanceYear", s.r("EelpBalanceYear")), ("Entitled", s.r("EelpEntitledDays")), ("Used", s.r("EelpUsedDays")),
                ("Remaining", s.r("EelpRemainingDays"))], "Own leave balances"),
    ("colBalanceExceptions", "Leave Balance Transactions", "varIsHr || varIsAdministrator", lambda s: "%s || %s" % (s.is_choice("EelpTransactionStatus", "Error"), s.is_choice("EelpTransactionStatus", "Rejected")),
     _txn_cols, "EELP HR and EELP Administrators: balance transactions with status Error or Rejected"),
    ("colExpenseClaims", "Expense Claims", None, ME("EelpEmployeeEmail"), _expense_cols, "Own expense claims"),
    ("colOrgExpenses", "Expense Claims", "varIsFinance || varIsAdministrator", lambda s: _days_back(s, "EelpExpenseDate", 365), _expense_cols, "EELP Finance and EELP Administrators: every claim dated in the last 365 days"),
    ("colApprovals", "Approval Queue", None, lambda s: "%s = varUserEmail, %s" % (s.c("EelpApproverEmail"), s.is_choice("EelpQueueStatus", "Submitted")), _queue_cols, "Approval tasks awaiting the user"),
    ("colQueueAll", "Approval Queue", "varIsHr || varIsAdministrator", lambda s: _days_back(s, "EelpDueDate", 400), _queue_cols, "EELP HR and EELP Administrators: every approval task due in the last 400 days or later"),
    ("colMyAssets", "Asset Assignments", None, ME("EelpAssigneeEmail"), None, "Own asset assignments with the asset record"),
    ("colAssets", "Assets", "varIsHr || varIsAdministrator", None, _asset_cols, "EELP HR and EELP Administrators: the asset register"),
    ("colAssignments", "Asset Assignments", "varIsHr || varIsAdministrator", lambda s: _days_back(s, "EelpAssignedDate", 1825), _assignment_cols, "EELP HR and EELP Administrators: assignment history of the last five years"),
    ("colVisitors", "Visitors", None, lambda s: _days_back(s, "EelpVisitDate", 30), _visitor_cols, "Own registrations and visits of the last 30 days and later (reception sees every visit)"),
    ("colNewHires", "New Hire Requests", None, ME("EelpManagerEmail"), _newhire_cols, "New hire requests raised by the user"),
    ("colOrgNewHires", "New Hire Requests", "varIsHr || varIsAdministrator", lambda s: _days_back(s, "EelpHireStartDate", 180), _newhire_cols, "EELP HR and EELP Administrators: every new hire starting in the last 180 days or later"),
    ("colTasks", "Onboarding Tasks", None, ME("EelpAssignedToEmail"), _task_cols, "Onboarding tasks assigned to the user"),
    ("colOrgTasks", "Onboarding Tasks", "varIsHr || varIsAdministrator", lambda s: _days_back(s, "EelpDueDate", 270), _task_cols, "EELP HR and EELP Administrators: every onboarding task due in the last 270 days or later"),
    ("colDocuments", "Document Approvals", None, ME("EelpSubmitterEmail"), _doc_cols, "Documents submitted by the user"),
    ("colOrgDocuments", "Document Approvals", "varIsHr || varIsAdministrator", lambda s: "%s >= DateAdd(varToday, -1095, TimeUnit.Days)" % s.modcol(), _doc_cols, "EELP HR and EELP Administrators: every document changed in the last three years"),
    ("colAcks", "Document Acknowledgements", None, ME("EelpEmployeeEmail"), _ack_cols, "Acknowledgements recorded by the user"),
    ("colOrgAcks", "Document Acknowledgements", "varIsHr || varIsAdministrator", lambda s: "%s >= DateAdd(varToday, -1095, TimeUnit.Days)" % s.c("EelpAcknowledgedOn"), _ack_cols, "EELP HR and EELP Administrators: every acknowledgement of the last three years"),
    ("colMatrix", "Approval Matrix", None, lambda s: "%s = true" % s.c("EelpMatrixActive"),
     lambda s: [("DocumentType", s.ch("EelpDocumentType")), ("Department", s.ch("EelpDepartment")), ("ApproverEmail", s.r("EelpApproverEmail"))], "Active approval matrix rules"),
    ("colCounters", "Operations Counters", "varCanViewOperations", None,
     lambda s: [("Name", s.r("Title")), ("Module", s.ch("EelpSourceModule")), ("Count", s.r("EelpCounterValue")), ("Audience", s.ch("EelpCounterAudience")), ("RefreshedOn", s.r("EelpRefreshedOn"))],
     "EELP HR, EELP Finance and EELP Administrators: operations counters"),
    ("colAvailableAssets", "Assets", "varIsAdministrator", lambda s: s.is_choice("EelpAssetStatus", "Available"),
     lambda s: [("AssetTag", s.r("Title")), ("AssetName", s.r("EelpAssetName")), ("Category", s.ch("EelpAssetCategory"))], "EELP Administrators: assets available for assignment"),
]


def loader(name, title, gate, flt, cols, src):
    s = Src(title, src)
    if name == "colMyAssets":
        a = Src("Assets", src, "ast")
        body = ("ClearCollect(colMyAssets, ForAll(Filter(%s, %s = varUserEmail) As r, With({ast: LookUp(%s, %s = r.%s)}, {ItemId: %s, AssetTag: %s, AssetName: Coalesce(%s, %s), Category: %s, "
                "SerialNumber: %s, AssignedDate: %s, ReturnDate: %s, Status: %s})))" % (
                    s.table(), s.c("EelpAssigneeEmail"), a.table(), a.c("Title"), s.c("EelpAssetTag"), s.id(), s.r("EelpAssetTag"), a.r("EelpAssetName"), s.r("EelpAssetTag"),
                    a.ch("EelpAssetCategory"), a.r("EelpSerialNumber"), s.r("EelpAssignedDate"), s.r("EelpReturnDate"), s.ch("EelpAssignmentStatus")))
    else:
        src_expr = "Filter(%s, %s)" % (s.table(), flt(s)) if flt else s.table()
        rec = "{" + ", ".join("%s: %s" % kv for kv in cols(s)) + "}"
        body = "ClearCollect(%s, ForAll(%s As r, %s))" % (name, src_expr, rec)
    return "If(%s, %s, Clear(%s))" % (gate, body, name) if gate else body


def collection_columns(name):
    for n, t, g, f, cols, aud in COLLECTIONS:
        if n == name:
            if cols is None:
                return ["ItemId", "AssetTag", "AssetName", "Category", "SerialNumber", "AssignedDate", "ReturnDate", "Status"]
            return [k for k, _ in cols(Src(t, "SP"))]
    raise KeyError(name)


def load_block():
    def conc(src):
        items = [loader(n, t, g, f, c, src) for n, t, g, f, c, aud in COLLECTIONS]
        return "Concurrent(\n" + ",\n".join("  " + x for x in items) + "\n)"
    if appctx.MODE == "ALL":
        body = ('If(\n  varDataSource = "SharePoint",\n  %s,\n  varDataSource = "Dataverse",\n  %s,\n'
                '  Error({Kind: ErrorKind.Custom, Message: "Unsupported data source setting: " & varDataSource})\n)' % (indent(conc("SP"), 2), indent(conc("DV"), 2)))
    else:
        body = conc(appctx.MODE)
    return lines(
        'Set(varLoadError, "");',
        "Set(varLoading, true);",
        "Set(varLoadStarted, Now());",
        "IfError(",
        "  " + indent(body, 2) + ";",
        "  Set(varLastLoaded, Now()),",
        "  Set(varLoadError, FirstError.Message);",
        '  Notify("EELP could not load your data. Select Refresh to try again. If the problem continues, contact the EELP Administrators group.", NotificationType.Error)',
        ");",
        "Set(varLoading, false)")
