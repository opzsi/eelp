"""Collection loaders for both data sources. Generates identical-schema collections from SharePoint or Dataverse."""
from schema import *

ST = lambda *a: None


class Src:
    """Column accessors for one list on one source."""
    def __init__(self, title, source, alias):
        self.t, self.s, self.a = title, source, alias

    def table(self):
        return sp_list(self.t) if self.s == "SP" else dv_table(self.t)

    def c(self, f):  # raw column, bare for SP, quoted for DV
        return sp_col(self.t, f) if self.s == "SP" else dv_col(self.t, f)

    def r(self, f):  # record.column
        return "%s.%s" % (self.a, self.c(f))

    def choice(self, f):
        return "%s.%s.Value" % (self.a, self.c(f)) if self.s == "SP" else "Text(%s.%s)" % (self.a, self.c(f))

    def id(self):
        return "Text(%s.ID)" % self.a if self.s == "SP" else "Text(%s.%s)" % (self.a, dv_id(self.t))

    def modified(self):
        return "%s.Modified" % self.a if self.s == "SP" else "%s.'Modified On'" % self.a


def rec(pairs):
    return "{" + ", ".join("%s: %s" % (k, v) for k, v in pairs) + "}"


def loaders(source):
    out = {}
    # Leave requests
    s = Src("Leave Requests", source, "lr")
    flt = "%s = varUserEmail || %s = varUserEmail" % (s.c("EelpEmployeeEmail"), s.c("EelpManagerEmail"))
    out["colLeaveRequests"] = "ClearCollect(colLeaveRequests, ForAll(Filter(%s, %s) As lr, %s))" % (s.table(), flt, rec([
        ("ItemId", s.id()), ("Ref", s.r("Title")), ("EmployeeEmail", s.r("EelpEmployeeEmail")), ("LeaveType", s.choice("EelpLeaveType")),
        ("StartDate", s.r("EelpLeaveStart")), ("EndDate", s.r("EelpLeaveEnd")), ("Days", s.r("EelpDays")), ("Reason", s.r("EelpReason")),
        ("Status", s.choice("EelpLeaveStatus")), ("ManagerEmail", s.r("EelpManagerEmail")), ("ManagerComment", s.r("EelpManagerComment")),
        ("ModifiedOn", s.modified())]))
    s = Src("Leave Balances", source, "lb")
    out["colLeaveBalances"] = "ClearCollect(colLeaveBalances, ForAll(Filter(%s, %s = varUserEmail) As lb, %s))" % (s.table(), s.c("EelpEmployeeEmail"), rec([
        ("ItemId", s.id()), ("EmployeeEmail", s.r("EelpEmployeeEmail")), ("LeaveType", s.choice("EelpLeaveType")), ("BalanceYear", s.r("EelpBalanceYear")),
        ("Entitled", s.r("EelpEntitledDays")), ("Used", s.r("EelpUsedDays")), ("Remaining", s.r("EelpRemainingDays"))]))
    s = Src("Expense Claims", source, "ec")
    flt = "%s = varUserEmail || %s = varUserEmail" % (s.c("EelpEmployeeEmail"), s.c("EelpManagerEmail"))
    out["colExpenseClaims"] = "ClearCollect(colExpenseClaims, ForAll(Filter(%s, %s) As ec, %s))" % (s.table(), flt, rec([
        ("ItemId", s.id()), ("Ref", s.r("Title")), ("EmployeeEmail", s.r("EelpEmployeeEmail")), ("Category", s.choice("EelpExpenseCategory")),
        ("Amount", s.r("EelpAmount")), ("CurrencyCode", s.choice("EelpCurrencyCode")), ("ExpenseDate", s.r("EelpExpenseDate")),
        ("Notes", s.r("EelpExpenseNotes")), ("Status", s.choice("EelpExpenseStatus")), ("ManagerEmail", s.r("EelpManagerEmail")),
        ("ManagerComment", s.r("EelpManagerComment")), ("ModifiedOn", s.modified())]))
    s = Src("Asset Assignments", source, "asg")
    a = Src("Assets", source, "ast")
    lookup = "LookUp(%s, %s = asg.%s)" % (a.table(), "Title" if source == "SP" else dv_col("Assets", "Title"), s.c("EelpAssetTag"))
    out["colAssets"] = "ClearCollect(colAssets, ForAll(Filter(%s, %s = varUserEmail) As asg, With({ast: %s}, %s)))" % (
        s.table(), s.c("EelpAssigneeEmail"), lookup, rec([
            ("ItemId", s.id()), ("AssetTag", s.r("EelpAssetTag")),
            ("AssetName", "Coalesce(%s, asg.%s)" % (a.r("EelpAssetName"), s.c("EelpAssetTag"))),
            ("Category", a.choice("EelpAssetCategory")), ("SerialNumber", a.r("EelpSerialNumber")),
            ("AssignedDate", s.r("EelpAssignedDate")), ("Status", s.choice("EelpAssignmentStatus"))]))
    s = Src("Visitors", source, "vs")
    out["colVisitors"] = "ClearCollect(colVisitors, ForAll(Filter(%s, %s = varUserEmail) As vs, %s))" % (s.table(), s.c("EelpHostEmail"), rec([
        ("ItemId", s.id()), ("VisitorName", s.r("Title")), ("Company", s.r("EelpVisitorCompany")), ("HostEmail", s.r("EelpHostEmail")),
        ("VisitDate", s.r("EelpVisitDate")), ("Purpose", s.r("EelpVisitPurpose")), ("Status", s.choice("EelpVisitorStatus")),
        ("BadgeNumber", s.r("EelpBadgeNumber"))]))
    s = Src("New Hire Requests", source, "nh")
    out["colNewHires"] = "ClearCollect(colNewHires, ForAll(Filter(%s, %s = varUserEmail) As nh, %s))" % (s.table(), s.c("EelpManagerEmail"), rec([
        ("ItemId", s.id()), ("Ref", s.r("Title")), ("EmployeeName", s.r("EelpEmployeeName")), ("JobTitle", s.r("EelpJobTitle")),
        ("Department", s.choice("EelpDepartment")), ("StartDate", s.r("EelpHireStartDate")), ("ManagerEmail", s.r("EelpManagerEmail")),
        ("Status", s.choice("EelpRequestStatus")), ("ModifiedOn", s.modified())]))
    s = Src("Onboarding Tasks", source, "ot")
    out["colOnboardingTasks"] = "ClearCollect(colOnboardingTasks, ForAll(Filter(%s, %s = varUserEmail) As ot, %s))" % (s.table(), s.c("EelpAssignedToEmail"), rec([
        ("ItemId", s.id()), ("TaskName", s.r("Title")), ("RequestRef", s.r("EelpRequestRef")), ("Category", s.choice("EelpTaskCategory")),
        ("State", s.choice("EelpTaskState")), ("DueDate", s.r("EelpDueDate"))]))
    s = Src("Document Approvals", source, "da")
    flt = "%s = varUserEmail || %s = varUserEmail" % (s.c("EelpApproverEmail"), s.c("EelpSubmitterEmail"))
    out["colDocumentApprovals"] = "ClearCollect(colDocumentApprovals, ForAll(Filter(%s, %s) As da, %s))" % (s.table(), flt, rec([
        ("ItemId", s.id()), ("Ref", s.r("Title")), ("DocumentType", s.choice("EelpDocumentType")), ("SubmitterEmail", s.r("EelpSubmitterEmail")),
        ("ApproverEmail", s.r("EelpApproverEmail")), ("Status", s.choice("EelpApprovalStatus")), ("SubmittedDate", s.r("EelpSubmittedDate")),
        ("ModifiedOn", s.modified())]))
    return out


ORDER = ["colLeaveRequests", "colLeaveBalances", "colExpenseClaims", "colAssets", "colVisitors", "colNewHires", "colOnboardingTasks", "colDocumentApprovals"]

APPROVALS = [
    'ClearCollect(colApprovals, ForAll(Filter(colLeaveRequests, ManagerEmail = varUserEmail && EmployeeEmail <> varUserEmail && Status = "Pending") As ap, {Source: "Leave", ItemId: ap.ItemId, Ref: ap.Ref, Requester: ap.EmployeeEmail, Summary: ap.LeaveType & " leave, " & Text(ap.StartDate, "dd mmm yyyy") & " to " & Text(ap.EndDate, "dd mmm yyyy") & ", " & Text(ap.Days) & " working days", Status: ap.Status, ManagerEmail: ap.ManagerEmail}))',
    'Collect(colApprovals, ForAll(Filter(colExpenseClaims, ManagerEmail = varUserEmail && EmployeeEmail <> varUserEmail && Status = "Submitted") As ap, {Source: "Expense", ItemId: ap.ItemId, Ref: ap.Ref, Requester: ap.EmployeeEmail, Summary: ap.Category & ", " & Text(ap.Amount, "#,##0.00") & " " & ap.CurrencyCode, Status: ap.Status, ManagerEmail: ap.ManagerEmail}))',
]


def load_block():
    sp, dv = loaders("SP"), loaders("DV")
    def conc(d):
        return "Concurrent(\n" + ",\n".join("      " + d[k] for k in ORDER) + "\n    )"
    lines = [
        'Set(varLoadError, "");',
        'IfError(',
        '  If(',
        '    varDataSource = "SharePoint",',
        '    ' + conc(sp) + ',',
        '    varDataSource = "Dataverse",',
        '    ' + conc(dv) + ',',
        '    Error({Kind: ErrorKind.Custom, Message: "Invalid data source configuration: " & varDataSource})',
        '  );',
        '  ' + APPROVALS[0] + ';',
        '  ' + APPROVALS[1] + ';',
        '  Set(varLastLoaded, Now()),',
        '  Set(varLoadError, FirstError.Message);',
        '  Notify("The application data could not be loaded. " & FirstError.Message, NotificationType.Error)',
        ')',
    ]
    return "\n".join(lines)
