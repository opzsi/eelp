"""Data access per source for the app specification: column and table names (Src), the per-source
formula switch, and the collection loaders of App.OnStart."""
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


def loaders(src):
    out = []
    S = lambda t, a="r": Src(t, src, a)
    s = S("Leave Requests")
    out.append("ClearCollect(colLeaveRequests, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, Ref: %s, LeaveType: %s, StartDate: %s, EndDate: %s, Days: %s, Reason: %s, Status: %s, Stage: %s, ManagerEmail: %s, DecisionComment: %s, DecisionBy: %s, AuditNote: %s, ModifiedOn: %s}))" % (
        s.table(), s.c("EelpEmployeeEmail"), s.id(), s.r("Title"), s.ch("EelpLeaveType"), s.r("EelpLeaveStart"), s.r("EelpLeaveEnd"), s.r("EelpDays"), s.r("EelpReason"),
        s.ch("EelpLeaveStatus"), s.ch("EelpFlowStage"), s.r("EelpManagerEmail"), s.r("EelpManagerComment"), s.r("EelpDecisionBy"), s.r("EelpAuditNote"), s.modified()))
    s = S("Leave Balances")
    out.append("ClearCollect(colLeaveBalances, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, LeaveType: %s, BalanceYear: %s, Entitled: %s, Used: %s, Remaining: %s}))" % (
        s.table(), s.c("EelpEmployeeEmail"), s.id(), s.ch("EelpLeaveType"), s.r("EelpBalanceYear"), s.r("EelpEntitledDays"), s.r("EelpUsedDays"), s.r("EelpRemainingDays")))
    s = S("Expense Claims")
    out.append("ClearCollect(colExpenseClaims, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, Ref: %s, Category: %s, Amount: %s, CurrencyCode: %s, ExpenseDate: %s, Notes: %s, Status: %s, Stage: %s, ManagerEmail: %s, DecisionComment: %s, AuditNote: %s, ModifiedOn: %s}))" % (
        s.table(), s.c("EelpEmployeeEmail"), s.id(), s.r("Title"), s.ch("EelpExpenseCategory"), s.r("EelpAmount"), s.ch("EelpCurrencyCode"), s.r("EelpExpenseDate"),
        s.r("EelpExpenseNotes"), s.ch("EelpExpenseStatus"), s.ch("EelpFlowStage"), s.r("EelpManagerEmail"), s.r("EelpManagerComment"), s.r("EelpAuditNote"), s.modified()))
    s = S("Approval Queue")
    out.append("ClearCollect(colApprovals, ForAll(Filter(%s, %s = varUserEmail, %s = %s) As r, {ItemId: %s, Ref: %s, Module: %s, SubmitterEmail: %s, Stage: %s, Summary: %s, DueDate: %s, Status: %s}))" % (
        s.table(), s.c("EelpApproverEmail"), s.c("EelpQueueStatus"), '"Submitted"' if src == "SP" else "'Decision Status (EELP Approval Queue)'.Submitted",
        s.id(), s.r("EelpRequestRef"), s.ch("EelpSourceModule"), s.r("EelpSubmitterEmail"), s.ch("EelpApprovalStage"), s.r("EelpQueueSummary"), s.r("EelpDueDate"), s.ch("EelpQueueStatus")))
    if src == "SP":
        out[-1] = out[-1].replace("EelpQueueStatus = \"Submitted\"", "EelpQueueStatus.Value = \"Submitted\"")
    s, a = S("Asset Assignments"), S("Assets", "ast")
    out.append("ClearCollect(colMyAssets, ForAll(Filter(%s, %s = varUserEmail) As r, With({ast: LookUp(%s, %s = r.%s)}, {ItemId: %s, AssetTag: %s, AssetName: Coalesce(%s, %s), Category: %s, SerialNumber: %s, AssignedDate: %s, ReturnDate: %s, Status: %s})))" % (
        s.table(), s.c("EelpAssigneeEmail"), a.table(), a.c("Title"), s.c("EelpAssetTag"), s.id(), s.r("EelpAssetTag"), a.r("EelpAssetName"), s.r("EelpAssetTag"),
        a.ch("EelpAssetCategory"), a.r("EelpSerialNumber"), s.r("EelpAssignedDate"), s.r("EelpReturnDate"), s.ch("EelpAssignmentStatus")))
    s = S("Visitors")
    out.append("ClearCollect(colVisitors, ForAll(Filter(%s, %s >= DateAdd(varToday, -30, TimeUnit.Days)) As r, {ItemId: %s, VisitorName: %s, Company: %s, HostEmail: %s, VisitDate: %s, Purpose: %s, Status: %s, BadgeNumber: %s, ArrivalTime: %s, DepartureTime: %s, RegisteredBy: %s}))" % (
        s.table(), s.c("EelpVisitDate"), s.id(), s.r("Title"), s.r("EelpVisitorCompany"), s.r("EelpHostEmail"), s.r("EelpVisitDate"), s.r("EelpVisitPurpose"),
        s.ch("EelpVisitorStatus"), s.r("EelpBadgeNumber"), s.r("EelpArrivalTime"), s.r("EelpDepartureTime"), s.created_by()))
    s = S("New Hire Requests")
    out.append("ClearCollect(colNewHires, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, Ref: %s, EmployeeName: %s, JobTitle: %s, Department: %s, StartDate: %s, ApproverEmail: %s, Status: %s, DecisionComment: %s, ModifiedOn: %s}))" % (
        s.table(), s.c("EelpManagerEmail"), s.id(), s.r("Title"), s.r("EelpEmployeeName"), s.r("EelpJobTitle"), s.ch("EelpDepartment"), s.r("EelpHireStartDate"),
        s.r("EelpApproverEmail"), s.ch("EelpRequestStatus"), s.r("EelpApprovalComment"), s.modified()))
    s = S("Onboarding Tasks")
    out.append("ClearCollect(colTasks, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, TaskName: %s, RequestRef: %s, Category: %s, Status: %s, DueDate: %s}))" % (
        s.table(), s.c("EelpAssignedToEmail"), s.id(), s.r("Title"), s.r("EelpRequestRef"), s.ch("EelpTaskCategory"), s.ch("EelpTaskState"), s.r("EelpDueDate")))
    s = S("Document Approvals")
    out.append("ClearCollect(colDocuments, ForAll(Filter(%s, %s = varUserEmail) As r, {ItemId: %s, Title: %s, Ref: %s, DocumentType: %s, Department: %s, Version: %s, ExpiryDate: %s, ApproverEmail: %s, Status: %s, DecisionComment: %s, ModifiedOn: %s}))" % (
        s.table(), s.c("EelpSubmitterEmail"), s.id(), s.r("Title"), s.r("EelpRequestRef"), s.ch("EelpDocumentType"), s.ch("EelpDepartment"), s.r("EelpDocumentVersion"),
        s.r("EelpExpiryDate"), s.r("EelpApproverEmail"), s.ch("EelpApprovalStatus"), s.r("EelpApprovalComment"), s.modified()))
    s = S("Approval Matrix")
    out.append("ClearCollect(colMatrix, ForAll(Filter(%s, %s = true) As r, {DocumentType: %s, Department: %s, ApproverEmail: %s}))" % (
        s.table(), s.c("EelpMatrixActive"), s.ch("EelpDocumentType"), s.ch("EelpDepartment"), s.r("EelpApproverEmail")))
    return out


def ops_loaders(src):
    S = lambda t: Src(t, src)
    s = S("Operations Counters")
    a = S("Asset Assignments")
    ast = S("Assets")
    return [
        "If(varCanViewOperations, ClearCollect(colCounters, ForAll(%s As r, {Name: %s, Module: %s, Count: %s, Audience: %s, RefreshedOn: %s})), Clear(colCounters))" % (
            s.table(), s.r("Title"), s.ch("EelpSourceModule"), s.r("EelpCounterValue"), s.ch("EelpCounterAudience"), s.r("EelpRefreshedOn")),
        "If(varIsAdministrator, ClearCollect(colAvailableAssets, ForAll(Filter(%s, %s = %s) As r, {AssetTag: %s, AssetName: %s, Category: %s})), Clear(colAvailableAssets))" % (
            ast.table(), ast.c("EelpAssetStatus"), '"Available"' if src == "DV" else '"Available"', ast.r("Title"), ast.r("EelpAssetName"), ast.ch("EelpAssetCategory")),
        "If(varIsAdministrator, ClearCollect(colActiveAssignments, ForAll(Filter(%s, %s = %s) As r, {ItemId: %s, Ref: %s, AssetTag: %s, AssigneeEmail: %s, AssignedDate: %s})), Clear(colActiveAssignments))" % (
            a.table(), a.c("EelpAssignmentStatus"), '"Active"', a.id(), a.r("Title"), a.r("EelpAssetTag"), a.r("EelpAssigneeEmail"), a.r("EelpAssignedDate")),
    ]


def fix_choice_filters(src, text):
    """Choice comparisons inside Filter: SharePoint compares .Value, Dataverse compares the enumeration."""
    if src == "SP":
        text = text.replace('EelpAssetStatus = "Available"', 'EelpAssetStatus.Value = "Available"').replace('EelpAssignmentStatus = "Active"', 'EelpAssignmentStatus.Value = "Active"')
    else:
        text = text.replace("'Asset Status' = \"Available\"", "'Asset Status' = 'Asset Status (EELP Assets)'.Available").replace(
            "'Assignment Status' = \"Active\"", "'Assignment Status' = 'Assignment Status (EELP Asset Assignments)'.Active")
    return text


def load_block():
    def conc(src):
        items = [fix_choice_filters(src, x) for x in loaders(src) + ops_loaders(src)]
        return "Concurrent(\n" + ",\n".join("  " + x for x in items) + "\n)"
    if appctx.MODE == "ALL":
        body = ('If(\n  varDataSource = "SharePoint",\n  %s,\n  varDataSource = "Dataverse",\n  %s,\n'
                '  Error({Kind: ErrorKind.Custom, Message: "Unsupported data source setting: " & varDataSource})\n)' % (indent(conc("SP"), 2), indent(conc("DV"), 2)))
    else:
        body = conc(appctx.MODE)
    return lines(
        'Set(varLoadError, "");',
        "IfError(",
        "  " + indent(body, 2) + ";",
        "  Set(varLastLoaded, Now()),",
        "  Set(varLoadError, FirstError.Message);",
        '  Notify("EELP could not load your data. Select Refresh to try again. If the problem continues, contact the EELP Administrators group.", NotificationType.Error)',
        ")")
