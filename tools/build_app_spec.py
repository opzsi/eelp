"""Generates the EELP Workplace canvas app specifications from tools/schema.py.

app/app-spec.md             combined specification, one varDataSource switch (SharePoint default, Dataverse alternative)
app/app-spec-sharepoint.md  SharePoint-only build (no Dataverse reference)
app/app-spec-dataverse.md   Dataverse-only build (no SharePoint reference)
Screens bind only to collections in all three; only the loader and the write formulas differ."""
import os, re
from schema import *

MODE = "ALL"  # ALL | SP | DV, set by build_all()
BP_PHONE, BP_TABLET = 640, 1024

# ------------------------------------------------------------------ Fluent icon registry (18 files in app/media)
ICONS = {  # key -> (media name, native fallback, use)
    "Board": ("ic_board_24_regular", "Icon.Waffle", "Operations Overview navigation and header"),
    "Home": ("ic_home_24_regular", "Icon.Home", "Home navigation and header"),
    "CalendarAdd": ("ic_calendar_add_24_regular", "Icon.AddDocument", "New leave request"),
    "DocumentBulletList": ("ic_document_bullet_list_24_regular", "Icon.DetailList", "My requests"),
    "Money": ("ic_money_24_regular", "Icon.Money", "Expense claim"),
    "CheckmarkCircle": ("ic_checkmark_circle_24_regular", "Icon.CheckBadge", "Approvals"),
    "ArrowSync": ("ic_arrow_sync_24_regular", "Icon.Reload", "Refresh data"),
    "Send": ("ic_send_24_regular", "Icon.Send", "Submit actions"),
    "ArrowReset": ("ic_arrow_reset_24_regular", "Icon.Undo", "Reset form"),
    "Settings": ("ic_settings_24_regular", "Icon.Settings", "Administration diagnostics"),
    "DismissCircle": ("ic_dismiss_circle_24_regular", "Icon.CancelBadge", "Cancel a claim, report an asset lost"),
    "CalendarCancel": ("ic_calendar_cancel_24_regular", "Icon.Cancel", "Cancel a leave request"),
    "Laptop": ("ic_laptop_24_regular", "Icon.Devices", "Assets"),
    "People": ("ic_people_24_regular", "Icon.People", "Visitors"),
    "Document": ("ic_document_24_regular", "Icon.Page", "Documents and attachments"),
    "PersonAdd": ("ic_person_add_24_regular", "Icon.AddUser", "Onboarding"),
    "Warning": ("ic_warning_24_regular", "Icon.Warning", "Error and blocking messages"),
    "Checkmark": ("ic_checkmark_24_regular", "Icon.Check", "Save, record arrival or return"),
}
M = lambda n: ICONS[n][0]

COLS3 = "With({n: If(App.Width >= varBreakpointTablet, 3, App.Width >= varBreakpointPhone, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
COLS2 = "With({n: If(App.Width >= varBreakpointTablet, 2, 1)}, RoundDown((Parent.Width - varSpacing.L * (n - 1)) / n, 0))"
WRAP2 = "If(App.Width >= varBreakpointTablet, 2, 1)"
PAD = "If(App.Width < varBreakpointPhone, varSpacing.M, varSpacing.XL)"
DATE = '"dd mmm yyyy"'


def money(a, c):
    """Currency formatting rule: ISO 4217 code after the amount; IDR without decimals, other currencies two decimals."""
    return 'Text(%s, If(%s = "IDR", "#,##0", "#,##0.00")) & " " & %s' % (a, c, c)


ERR_TAIL = '"Try again. If the problem continues, contact the EELP Administrators group and quote this detail: " & FirstError.Message'


def lines(*ls):
    return "\n".join(ls)


def sel(all_, sp, dv):
    return {"ALL": all_, "SP": sp, "DV": dv}[MODE]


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
    """fn(source) -> formula text. Returns the formula for the current MODE (switch in ALL)."""
    if MODE == "SP":
        return fn("SP")
    if MODE == "DV":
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
    out.append("ClearCollect(colVisitors, ForAll(Filter(%s, %s >= DateAdd(varToday, -30, TimeUnit.Days)) As r, {ItemId: %s, VisitorName: %s, Company: %s, HostEmail: %s, VisitDate: %s, Purpose: %s, Status: %s, BadgeNumber: %s, ArrivalTime: %s, DepartureTime: %s}))" % (
        s.table(), s.c("EelpVisitDate"), s.id(), s.r("Title"), s.r("EelpVisitorCompany"), s.r("EelpHostEmail"), s.r("EelpVisitDate"), s.r("EelpVisitPurpose"),
        s.ch("EelpVisitorStatus"), s.r("EelpBadgeNumber"), s.r("EelpArrivalTime"), s.r("EelpDepartureTime")))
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
    if MODE == "ALL":
        body = ('If(\n  varDataSource = "SharePoint",\n  %s,\n  varDataSource = "Dataverse",\n  %s,\n'
                '  Error({Kind: ErrorKind.Custom, Message: "Unsupported data source setting: " & varDataSource})\n)' % (indent(conc("SP"), 2), indent(conc("DV"), 2)))
    else:
        body = conc(MODE)
    return lines(
        'Set(varLoadError, "");',
        "IfError(",
        "  " + indent(body, 2) + ";",
        "  Set(varLastLoaded, Now()),",
        "  Set(varLoadError, FirstError.Message);",
        '  Notify("EELP Workplace could not load your data. Select Refresh to try again. If the problem continues, contact the EELP Administrators group.", NotificationType.Error)',
        ")")


# ------------------------------------------------------------------ control model
class Ctl:
    def __init__(self, name, typ, parent, preset="", layout="", icon="", props=None):
        self.name, self.type, self.parent, self.preset, self.layout, self.icon, self.props = name, typ, parent, preset, layout, icon, props or []


SCREENS = []
NAV = [  # key, label, icon, screen, visibility, primary on phone
    ("Home", "Home", "Home", "scrHome", "true", True),
    ("NewLeave", "New leave request", "CalendarAdd", "scrNewLeave", "true", True),
    ("Expense", "Expense claim", "Money", "scrExpense", "true", True),
    ("Approvals", "Approvals", "CheckmarkCircle", "scrManagerApprovals", "true", True),
    ("MyRequests", "My requests", "DocumentBulletList", "scrMyRequests", "true", True),
    ("Onboarding", "Onboarding", "PersonAdd", "scrOnboarding", "varIsManager || varIsHr", False),
    ("Assets", "Assets", "Laptop", "scrAssets", "true", False),
    ("Visitors", "Visitors", "People", "scrVisitors", "true", False),
    ("Documents", "Documents", "Document", "scrDocuments", "true", False),
    ("Operations", "Operations overview", "Board", "scrDashboard", "varCanViewOperations", False),
    ("Administration", "Administration", "Settings", "scrAdminDiagnostics", "varIsAdministrator", False),
]


def nav_formula(g):
    return "Switch(%s.Selected.Key,\n%s\n)" % (g, ",\n".join('  "%s", Navigate(%s, ScreenTransition.None)' % (k, s) for k, _, _, s, _, _ in NAV))


def screen(code_, name, title, suffix, icon, purpose, onvisible, mobile, tablet, desktop, controls):
    SCREENS.append(dict(code=code_, name=name, title=title, s=suffix, icon=icon, purpose=purpose, onvisible=onvisible, bp=(mobile, tablet, desktop), controls=controls))


def shell(s, title, icon, body):
    c = [Ctl("conRoot_" + s, "Vertical container", "Screen", "Root", "X 0, Y 0, Width Parent.Width, Height Parent.Height, no absolute children"),
         Ctl("conHeader_" + s, "Horizontal container", "conRoot_" + s, "Header", "Height 56, fills width"),
         Ctl("icoHeader_" + s, "Image", "conHeader_" + s, "Icon.Header", "24 x 24", icon, [("Image", M(icon))]),
         Ctl("lblTitle_" + s, "Label", "conHeader_" + s, "Label.Title", "FillPortions 1", "", [("Text", '"%s"' % title)]),
         Ctl("lblUser_" + s, "Label", "conHeader_" + s, "Label.Caption", "Hidden on phone", "", [("Text", "varUserName"), ("Visible", "App.Width >= varBreakpointPhone")]),
         Ctl("conShell_" + s, "Horizontal container", "conRoot_" + s, "Shell", "FillPortions 1"),
         Ctl("galSideNav_" + s, "Gallery (vertical)", "conShell_" + s, "Nav.Side", "Width 240 desktop, 64 tablet, hidden phone", "",
             [("Items", "colNavItems"), ("Visible", "App.Width >= varBreakpointPhone"), ("Width", "If(App.Width >= varBreakpointTablet, 240, 64)"), ("TemplateSize", "48"),
              ("TemplateFill", 'If(ThisItem.Key = varActiveScreen, ColorFade(varTheme.Accent, 90%), RGBA(0, 0, 0, 0))'), ("OnSelect", nav_formula("galSideNav_" + s))]),
         Ctl("icoNavItem_" + s, "Image", "galSideNav_" + s, "Icon.Nav", "24 x 24, template child", "navigation items", [("Image", "ThisItem.Icon")]),
         Ctl("lblNavItem_" + s, "Label", "galSideNav_" + s, "Label.Body", "Visible on desktop only", "", [("Text", "ThisItem.Label"), ("Visible", "App.Width >= varBreakpointTablet")]),
         Ctl("conContent_" + s, "Vertical container", "conShell_" + s, "Content", "FillPortions 1, vertical scroll")]
    c += body
    c += [Ctl("galBottomNav_" + s, "Gallery (horizontal)", "conRoot_" + s, "Nav.Bottom", "Height 56, phone only", "",
              [("Items", "Filter(colNavItems, Primary)"), ("Visible", "App.Width < varBreakpointPhone"), ("TemplateSize", "Parent.Width / CountRows(Filter(colNavItems, Primary))"),
               ("OnSelect", nav_formula("galBottomNav_" + s))]),
          Ctl("icoBottomItem_" + s, "Image", "galBottomNav_" + s, "Icon.Nav", "24 x 24, centred, template child", "navigation items", [("Image", "ThisItem.Icon")])]
    return c


def card(name, parent, width=None, extra="", vis=None):
    props = ([("Width", width)] if width else []) + ([("Visible", vis)] if vis else [])
    return Ctl(name, "Vertical container", parent, "Card", extra, "", props)


def action(key, s, icon, text, onselect, parent, preset="Button.Primary", extra=None, vis=None):
    props = [("Text", '"%s"' % text), ("OnSelect", onselect)] + (extra or [])
    if vis:
        props.append(("Visible", vis))
    return [Ctl("ico%s_%s" % (key, s), "Image", parent, "Icon.Action", "20 x 20, OnSelect selects the button", icon,
                [("Image", M(icon)), ("OnSelect", "Select(btn%s_%s)" % (key, s))] + ([("Visible", vis)] if vis else [])),
            Ctl("btn%s_%s" % (key, s), "Button", parent, preset, "Height per preset", "", props)]


def field(key, s, caption, ctl, parent, width=COLS2):
    text = caption[1:] if caption.startswith("=") else '"%s"' % caption  # "=" marks a formula caption
    return [Ctl("conFld%s_%s" % (key, s), "Vertical container", parent, "Field", "", "", [("Width", width)]),
            Ctl("lblCap%s_%s" % (key, s), "Label", "conFld%s_%s" % (key, s), "Label.Caption", "", "", [("Text", text)]),
            ctl]


def readonly(key, s, caption, text, parent, width=COLS2):
    return field(key, s, caption, Ctl("lbl%sValue_%s" % (key, s), "Label", "conFld%s_%s" % (key, s), "Label.ReadOnly", "Read-only value", "", [("Text", text)]), parent, width)


def heading(name, parent, text, icon=""):
    return Ctl(name, "Label", parent, "Label.Heading", "", icon, [("Text", text)])


def err_label(name, parent, var):
    return Ctl(name, "Label", parent, "Label.Error", "Full width", "Warning", [("Text", var), ("Visible", "!IsBlank(%s)" % var)])


def empty_label(name, parent, text, cond):
    return Ctl(name, "Label", parent, "Label.Caption", "", "", [("Text", '"%s"' % text), ("Visible", cond)])


NO_MANAGER = ('"Your manager is not recorded in the company directory, so this request cannot be routed for approval. '
              'Contact Human Resources at " & varHrMailbox & " to have your manager recorded, then submit again."')
TYPE_OK = 'Lower(Last(Split(First(%s.Attachments).Name, ".")).Value) in ["pdf", "jpg", "jpeg", "png"]'
STATUS_COLOR = ('Switch(ThisItem.Status, "Approved", varTheme.Success, "Completed", varTheme.Success, "Paid", varTheme.Success, "Expected", varTheme.Success, '
                '"Rejected", varTheme.Danger, "Error", varTheme.Danger, "Submitted", varTheme.Warning, varTheme.Subtle)')


def attach_and_submit(src_title, att, idvar, after_ok, label):
    """Draft -> attach (EELP Attach File) -> Submitted. Keeps the draft when the file is refused."""
    return lines(
        "If(",
        "  CountRows(%s.Attachments) > 0," % att,
        '  Set(varAttachResult, EELPAttachFile.Run("%s", %s, {file: {contentBytes: First(%s.Attachments).Value, name: First(%s.Attachments).Name}})),' % (src_title, idvar, att, att),
        '  Set(varAttachResult, {status: "Stored", message: ""})',
        ");",
        "If(",
        '  varAttachResult.status <> "Stored",',
        '  Notify("%s " & varRef & " was saved as a draft because the file was not accepted: " & varAttachResult.message, NotificationType.Warning),' % label,
        "  " + indent(after_ok, 2),
        ")")


# ================================================================== Home (My workload)
def build_screens():
    del SCREENS[:]
    hm = [Ctl("lblGreeting_Hm", "Label", "conContent_Hm", "Label.Heading", "Full width", "", [("Text", '"Good " & If(Hour(Now()) < 12, "morning", Hour(Now()) < 17, "afternoon", "evening") & ", " & varUserName')]),
          Ctl("lblWorkloadIntro_Hm", "Label", "conContent_Hm", "Label.Body", "Full width", "", [("Text", '"My workload shows what needs your attention today. Operations figures for Human Resources, Finance and administrators are on the Operations overview screen."')]),
          err_label("lblLoadError_Hm", "conContent_Hm", "varLoadError"),
          Ctl("lblNoManager_Hm", "Label", "conContent_Hm", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
          Ctl("conKpi_Hm", "Horizontal container", "conContent_Hm", "Wrap", "LayoutWrap true, gap 16")]
    KPI = [("Requests", "DocumentBulletList", "My requests in progress", 'CountRows(Filter(colLeaveRequests, Status = "Submitted")) + CountRows(Filter(colExpenseClaims, Status = "Submitted")) + CountRows(Filter(colDocuments, Status = "Submitted"))', "scrMyRequests"),
           ("Decisions", "CheckmarkCircle", "Decisions awaiting you", "CountRows(colApprovals)", "scrManagerApprovals"),
           ("Tasks", "PersonAdd", "Onboarding tasks assigned to you", 'CountRows(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled"))', "scrOnboarding"),
           ("Visitors", "People", "Your visitors today", 'CountRows(Filter(colVisitors, VisitDate = varToday && (HostEmail = varUserEmail) && (Status = "Expected" || Status = "Checked In")))', "scrVisitors")]
    for k, ic, cap, val, target in KPI:
        hm += [card("conCard%s_Hm" % k, "conKpi_Hm", COLS3 if k != "Visitors" else COLS3, "Height 112"),
               Ctl("ico%sCard_Hm" % k, "Image", "conCard%s_Hm" % k, "Icon.Card", "24 x 24", ic, [("Image", M(ic))]),
               Ctl("lbl%sValue_Hm" % k, "Label", "conCard%s_Hm" % k, "Label.Metric", "", "", [("Text", "Text(%s)" % val)]),
               Ctl("lbl%sCaption_Hm" % k, "Label", "conCard%s_Hm" % k, "Label.Caption", "", "", [("Text", '"%s"' % cap)])]
        hm += action("Open%s" % k, "Hm", ic, "Open", "Navigate(%s, ScreenTransition.None)" % target, "conCard%s_Hm" % k, "Button.Subtle")
    hm += [card("conCommon_Hm", "conContent_Hm"), heading("lblCommonTitle_Hm", "conCommon_Hm", '"Common tasks"'),
           Ctl("conCommonRow_Hm", "Horizontal container", "conCommon_Hm", "Row", "LayoutWrap true, gap 8")]
    hm += action("HomeLeave", "Hm", "CalendarAdd", "Request leave", "Navigate(scrNewLeave, ScreenTransition.None)", "conCommonRow_Hm")
    hm += action("HomeExpense", "Hm", "Money", "Submit an expense claim", "Navigate(scrExpense, ScreenTransition.None)", "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeVisitor", "Hm", "People", "Register a visitor", "Navigate(scrVisitors, ScreenTransition.None)", "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeDocument", "Hm", "Document", "Submit a document", "Navigate(scrDocuments, ScreenTransition.None)", "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeNewHire", "Hm", "PersonAdd", "Request a new hire", "Navigate(scrOnboarding, ScreenTransition.None)", "conCommonRow_Hm", "Button.Secondary", vis="varIsManager")
    hm += action("HomeReload", "Hm", "ArrowSync", "Refresh", "Select(btnReload_Hm)", "conCommonRow_Hm", "Button.Secondary")
    hm.append(Ctl("btnReload_Hm", "Button", "conCommon_Hm", "Hidden", "Visible false; shared refresh logic", "", [("Visible", "false"), ("OnSelect", "@RELOAD")]))
    hm += [Ctl("conPanels_Hm", "Horizontal container", "conContent_Hm", "Wrap", "LayoutWrap true, gap 16"),
           card("conBalances_Hm", "conPanels_Hm", COLS2), heading("lblBalancesTitle_Hm", "conBalances_Hm", '"Leave balances " & Text(Year(varToday))'),
           Ctl("galBalances_Hm", "Gallery (vertical)", "conBalances_Hm", "Gallery.List", "Height 224", "", [("Items", "SortByColumns(Filter(colLeaveBalances, BalanceYear = Year(varToday)), \"LeaveType\", SortOrder.Ascending)"), ("TemplateSize", "56")]),
           Ctl("lblBalanceType_Hm", "Label", "galBalances_Hm", "Label.Body", "template child", "", [("Text", "ThisItem.LeaveType")]),
           Ctl("lblBalanceValue_Hm", "Label", "galBalances_Hm", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.Remaining) & " of " & Text(ThisItem.Entitled) & " working days remaining"')]),
           empty_label("lblBalancesEmpty_Hm", "conBalances_Hm", "No leave balance is recorded for this year. Human Resources loads balances at the start of each year.", "CountRows(Filter(colLeaveBalances, BalanceYear = Year(varToday))) = 0"),
           card("conRecent_Hm", "conPanels_Hm", COLS2), heading("lblRecentTitle_Hm", "conRecent_Hm", '"Recent requests"'),
           Ctl("galRecent_Hm", "Gallery (vertical)", "conRecent_Hm", "Gallery.List", "Height 224", "", [("Items", 'FirstN(SortByColumns(colRecent, "ModifiedOn", SortOrder.Descending), 5)'), ("TemplateSize", "64")]),
           Ctl("lblRecentRef_Hm", "Label", "galRecent_Hm", "Label.Body", "template child", "", [("Text", 'ThisItem.Module & " " & ThisItem.Ref')]),
           Ctl("lblRecentStatus_Hm", "Label", "galRecent_Hm", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)]),
           empty_label("lblRecentEmpty_Hm", "conRecent_Hm", "You have no recent requests.", "CountRows(colRecent) = 0")]
    screen(1, "scrHome", "Home", "Hm", "Home", "My workload for every user: requests in progress, decisions awaiting the user, assigned onboarding tasks, today's visitors, leave balances and common tasks.",
           lines('Set(varActiveScreen, "Home");', "Set(varToday, Today());", "ClearCollect(colRecent,",
                 '  ForAll(colLeaveRequests As r, {Module: "Leave", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn}),',
                 '  ForAll(colExpenseClaims As r, {Module: "Expense", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn}),',
                 '  ForAll(colDocuments As r, {Module: "Document", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn})', ")"),
           "Cards stack in one column; common tasks wrap one per row; bottom navigation.", "Cards in two columns; icon rail.", "Cards in three columns; labelled rail.",
           shell("Hm", "Home", "Home", hm))

    # ================================================================== Operations overview (gated)
    db = [Ctl("lblIntro_Db", "Label", "conContent_Db", "Label.Body", "Full width", "", [("Text", '"Operations figures are refreshed by the EELP Operations Maintenance flow every 30 minutes. Last refreshed: " & If(CountRows(colCounters) = 0, "not yet available", Text(Max(colCounters, RefreshedOn), "dd mmm yyyy hh:mm"))')]),
          Ctl("conKpi_Db", "Horizontal container", "conContent_Db", "Wrap", "LayoutWrap true, gap 16"),
          Ctl("galCounters_Db", "Gallery (vertical)", "conKpi_Db", "Gallery.Cards", "WrapCount by breakpoint", "",
              [("Items", 'SortByColumns(Filter(colCounters, (Audience = "Human Resources" && varIsHr) || (Audience = "Finance" && varIsFinance) || varIsAdministrator), "Module", SortOrder.Ascending)'),
               ("WrapCount", "If(App.Width >= varBreakpointTablet, 3, App.Width >= varBreakpointPhone, 2, 1)"), ("TemplateSize", "112"), ("Height", "If(App.Width < varBreakpointPhone, 480, 360)")]),
          Ctl("lblCounterValue_Db", "Label", "galCounters_Db", "Label.Metric", "template child", "", [("Text", "Text(ThisItem.Count)")]),
          Ctl("lblCounterName_Db", "Label", "galCounters_Db", "Label.Caption", "template child", "", [("Text", 'ThisItem.Name & " (" & ThisItem.Module & ")"')]),
          empty_label("lblCountersEmpty_Db", "conContent_Db", "No operations figures are available yet. The first refresh runs within 30 minutes of the maintenance flow being turned on.", "CountRows(colCounters) = 0")]
    db += action("DashReload", "Db", "ArrowSync", "Refresh", "Select(btnReload_Hm)", "conContent_Db", "Button.Secondary")
    screen(2, "scrDashboard", "Operations overview", "Db", "Board", "Operations overview for EELP HR, EELP Finance and EELP Administrators only, read from the Operations Counters source maintained by a flow. Hidden from other users and guarded in OnVisible; the data itself is protected by permissions.",
           lines('If(!varCanViewOperations, Notify("Operations overview is available only to members of EELP HR, EELP Finance and EELP Administrators. Contact the EELP Administrators group if you need access.", NotificationType.Warning); Navigate(scrHome, ScreenTransition.None));',
                 'Set(varActiveScreen, "Operations")'),
           "Counter cards in one column.", "Counter cards in two columns.", "Counter cards in three columns.", shell("Db", "Operations overview", "Board", db))

    # ================================================================== New leave
    LT = FIELDS["EelpLeaveType"]["c"]
    lv = [card("conForm_Lv", "conContent_Lv"), heading("lblFormTitle_Lv", "conForm_Lv", '"New leave request"'),
          Ctl("conFields_Lv", "Horizontal container", "conForm_Lv", "Wrap", "LayoutWrap true, gap 16")]
    lv += field("Type", "Lv", "Leave type", Ctl("ddLeaveType_Lv", "Dropdown", "conFldType_Lv", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in LT)), ("AllowEmptySelection", "true"), ("Default", '""'), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += readonly("Approver", "Lv", "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Lv")
    lv += field("Start", "Lv", "Start date", Ctl("dpLeaveStart_Lv", "Date picker", "conFldStart_Lv", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += field("End", "Lv", "End date", Ctl("dpLeaveEnd_Lv", "Date picker", "conFldEnd_Lv", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += field("Reason", "Lv", "Reason (optional)", Ctl("txtLeaveReason_Lv", "Text input (multiline)", "conFldReason_Lv", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Context for your manager"'), ("MaxLength", "1000")]), "conFields_Lv", "Parent.Width")
    lv += field("Attachment", "Lv", "Supporting document (optional): PDF, JPG or PNG, up to " + "\" & varMaxAttachmentMb & \"" + " MB", Ctl("attLeave_Lv", "Attachments (modern)", "conFldAttachment_Lv", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")]), "conFields_Lv", "Parent.Width")
    lv += [Ctl("lblLeaveSummary_Lv", "Label", "conForm_Lv", "Label.Body", "Full width", "", [("Text", '"Working days: " & Text(varLeaveDays) & ". Available balance after requests awaiting a decision: " & If(ddLeaveType_Lv.Selected.Value = "Unpaid", "Not applicable", Text(varLeaveAvailable) & " working days") & "."')]),
           Ctl("lblNoManager_Lv", "Label", "conForm_Lv", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
           err_label("lblLeaveError_Lv", "conForm_Lv", "varLeaveError"),
           Ctl("conButtons_Lv", "Horizontal container", "conForm_Lv", "Row", "LayoutWrap true, gap 8")]
    lv += action("LeaveSubmit", "Lv", "Send", "Submit request", "@LEAVE_SUBMIT", "conButtons_Lv", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    lv += action("LeaveReset", "Lv", "ArrowReset", "Clear form", 'Reset(ddLeaveType_Lv); Reset(dpLeaveStart_Lv); Reset(dpLeaveEnd_Lv); Reset(txtLeaveReason_Lv); Reset(attLeave_Lv); Set(varLeaveError, ""); Select(btnLeaveRecalc_Lv)', "conButtons_Lv", "Button.Secondary")
    lv.append(Ctl("btnLeaveRecalc_Lv", "Button", "conForm_Lv", "Hidden", "Visible false; recalculates the live summary", "", [("Visible", "false"), ("OnSelect", lines(
        "Set(varLeaveDays, CountRows(Filter(ForAll(Sequence(Max(0, DateDiff(dpLeaveStart_Lv.SelectedDate, dpLeaveEnd_Lv.SelectedDate, TimeUnit.Days) + 1), 0) As sq, {D: DateAdd(dpLeaveStart_Lv.SelectedDate, sq.Value, TimeUnit.Days)}), Weekday(D, StartOfWeek.Monday) <= 5)));",
        'Set(varLeaveAvailable, Coalesce(LookUp(colLeaveBalances, LeaveType = ddLeaveType_Lv.Selected.Value && BalanceYear = Year(dpLeaveStart_Lv.SelectedDate)).Remaining, 0) - Sum(Filter(colLeaveRequests, LeaveType = ddLeaveType_Lv.Selected.Value && Status = "Submitted" && Year(StartDate) = Year(dpLeaveStart_Lv.SelectedDate)), Days));',
        'Set(varLeaveOverlap, CountRows(Filter(colLeaveRequests, (Status = "Submitted" || Status = "Approved") && StartDate <= dpLeaveEnd_Lv.SelectedDate && EndDate >= dpLeaveStart_Lv.SelectedDate)) > 0)'))]))
    screen(3, "scrNewLeave", "New leave request", "Lv", "CalendarAdd", "Leave request with working-day calculation, balance and overlap checks, read-only directory approver, optional supporting document, and submission through the approval flow.",
           lines('Set(varActiveScreen, "NewLeave");', "Set(varToday, Today());", 'Set(varLeaveError, "");', "Reset(ddLeaveType_Lv);", "Reset(dpLeaveStart_Lv);", "Reset(dpLeaveEnd_Lv);",
                 "Reset(txtLeaveReason_Lv);", "Reset(attLeave_Lv);", "Select(btnLeaveRecalc_Lv)"),
           "Fields stack one per row; buttons wrap.", "Fields in two columns.", "Fields in two columns inside a card.", shell("Lv", "New leave request", "CalendarAdd", lv))

    # ================================================================== My requests
    rq = [Ctl("rdoType_Rq", "Radio", "conContent_Rq", "Input", "Horizontal on tablet and desktop", "", [("Items", '["Leave requests", "Expense claims", "Documents"]'), ("Default", '"Leave requests"'), ("Layout", "If(App.Width < varBreakpointPhone, Layout.Vertical, Layout.Horizontal)")]),
          card("conLeave_Rq", "conContent_Rq", None, "", 'rdoType_Rq.Selected.Value = "Leave requests"'), heading("lblLeaveTitle_Rq", "conLeave_Rq", '"Leave requests"'),
          Ctl("galLeave_Rq", "Gallery (vertical)", "conLeave_Rq", "Gallery.List", "Height 440", "", [("Items", 'SortByColumns(colLeaveRequests, "StartDate", SortOrder.Descending)'), ("TemplateSize", "112"), ("WrapCount", WRAP2)]),
          Ctl("lblLeaveRef_Rq", "Label", "galLeave_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.LeaveType & " leave"')]),
          Ctl("lblLeaveDetail_Rq", "Label", "galLeave_Rq", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.StartDate, %s) & " to " & Text(ThisItem.EndDate, %s) & " | " & Text(ThisItem.Days) & " working days"' % (DATE, DATE))]),
          Ctl("lblLeaveStatus_Rq", "Label", "galLeave_Rq", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)]),
          Ctl("lblLeaveComment_Rq", "Label", "galLeave_Rq", "Label.Caption", "template child", "", [("Text", 'If(IsBlank(ThisItem.DecisionComment), If(IsBlank(ThisItem.AuditNote), "", ThisItem.AuditNote), "Decision Comment: " & ThisItem.DecisionComment)')])]
    rq += action("CancelLeave", "Rq", "CalendarCancel", "Cancel request", "@CANCEL_LEAVE", "galLeave_Rq", "Button.Secondary", vis='ThisItem.Status = "Submitted" || (ThisItem.Status = "Approved" && ThisItem.StartDate > varToday)')
    rq += [empty_label("lblLeaveEmpty_Rq", "conLeave_Rq", "You have no leave requests.", "CountRows(colLeaveRequests) = 0"),
           card("conExpense_Rq", "conContent_Rq", None, "", 'rdoType_Rq.Selected.Value = "Expense claims"'), heading("lblExpenseTitle_Rq", "conExpense_Rq", '"Expense claims"'),
           Ctl("galExpense_Rq", "Gallery (vertical)", "conExpense_Rq", "Gallery.List", "Height 440", "", [("Items", 'SortByColumns(colExpenseClaims, "ExpenseDate", SortOrder.Descending)'), ("TemplateSize", "112"), ("WrapCount", WRAP2)]),
           Ctl("lblExpenseRef_Rq", "Label", "galExpense_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.Category')]),
           Ctl("lblExpenseDetail_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", money("ThisItem.Amount", "ThisItem.CurrencyCode") + ' & " | " & Text(ThisItem.ExpenseDate, %s)' % DATE)]),
           Ctl("lblExpenseStatus_Rq", "Label", "galExpense_Rq", "Label.Status", "template child", "", [("Text", 'ThisItem.Status & If(ThisItem.Stage = "Finance Review", " (Finance Review)", "")'), ("Color", STATUS_COLOR)]),
           Ctl("lblExpenseComment_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", 'If(IsBlank(ThisItem.DecisionComment), If(IsBlank(ThisItem.AuditNote), "", ThisItem.AuditNote), "Decision Comment: " & ThisItem.DecisionComment)')])]
    rq += action("CancelClaim", "Rq", "DismissCircle", "Cancel claim", "@CANCEL_CLAIM", "galExpense_Rq", "Button.Secondary", vis='ThisItem.Status = "Draft" || ThisItem.Status = "Submitted"')
    rq += [empty_label("lblExpenseEmpty_Rq", "conExpense_Rq", "You have no expense claims.", "CountRows(colExpenseClaims) = 0"),
           card("conDocuments_Rq", "conContent_Rq", None, "", 'rdoType_Rq.Selected.Value = "Documents"'), heading("lblDocumentsTitle_Rq", "conDocuments_Rq", '"Documents"'),
           Ctl("galDocuments_Rq", "Gallery (vertical)", "conDocuments_Rq", "Gallery.List", "Height 440", "", [("Items", 'SortByColumns(colDocuments, "ModifiedOn", SortOrder.Descending)'), ("TemplateSize", "88"), ("WrapCount", WRAP2)]),
           Ctl("lblDocumentRef_Rq", "Label", "galDocuments_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Title & ", version " & ThisItem.Version')]),
           Ctl("lblDocumentStatus_Rq", "Label", "galDocuments_Rq", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)]),
           empty_label("lblDocumentsEmpty_Rq", "conDocuments_Rq", "You have not submitted any documents.", "CountRows(colDocuments) = 0")]
    screen(4, "scrMyRequests", "My requests", "Rq", "DocumentBulletList", "The user's own leave requests, expense claims and documents with status, decision comment or audit note; cancellation of leave and claims where the lifecycle allows it.",
           'Set(varActiveScreen, "MyRequests")', "Request type options stacked; one gallery column.", "One gallery column; options inline.", "Two gallery columns; options inline.",
           shell("Rq", "My requests", "DocumentBulletList", rq))

    # ================================================================== Expense
    ex = [card("conForm_Ex", "conContent_Ex"), heading("lblFormTitle_Ex", "conForm_Ex", '"New expense claim"'),
          Ctl("conFields_Ex", "Horizontal container", "conForm_Ex", "Wrap", "LayoutWrap true, gap 16")]
    ex += field("Category", "Ex", "Expense category", Ctl("ddExpenseCategory_Ex", "Dropdown", "conFldCategory_Ex", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpExpenseCategory"]["c"])), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Ex")
    ex += readonly("Approver", "Ex", "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Ex")
    ex += field("Amount", "Ex", "Amount", Ctl("txtExpenseAmount_Ex", "Text input", "conFldAmount_Ex", "Input", "", "", [("Format", "TextFormat.Number"), ("HintText", '"For example 245.50"')]), "conFields_Ex")
    ex += field("Currency", "Ex", "Currency", Ctl("ddExpenseCurrency_Ex", "Dropdown", "conFldCurrency_Ex", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpCurrencyCode"]["c"])), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Ex")
    ex += field("Date", "Ex", "Expense date", Ctl("dpExpenseDate_Ex", "Date picker", "conFldDate_Ex", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday) - 1"), ("EndYear", "Year(varToday)")]), "conFields_Ex")
    ex += field("Notes", "Ex", "Business justification", Ctl("txtExpenseNotes_Ex", "Text input (multiline)", "conFldNotes_Ex", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Business purpose of the expense"'), ("MaxLength", "1000")]), "conFields_Ex", "Parent.Width")
    ex += field("Receipt", "Ex", '=If(IsBlank(ddExpenseCurrency_Ex.Selected.Value), "Receipt: PDF, JPG or PNG, up to " & varMaxAttachmentMb & " MB. Select the currency to see when a receipt is required.", "Receipt: PDF, JPG or PNG, up to " & varMaxAttachmentMb & " MB. Required above " & Text(LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Receipt, If(ddExpenseCurrency_Ex.Selected.Value = "IDR", "#,##0", "#,##0.00")) & " " & ddExpenseCurrency_Ex.Selected.Value & ".")', Ctl("attReceipt_Ex", "Attachments (modern)", "conFldReceipt_Ex", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")]), "conFields_Ex", "Parent.Width")
    ex += [Ctl("lblFinanceNote_Ex", "Label", "conForm_Ex", "Label.Caption", "Full width", "", [("Text", '"Claims above " & Text(LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Finance, If(ddExpenseCurrency_Ex.Selected.Value = "IDR", "#,##0", "#,##0.00")) & " " & ddExpenseCurrency_Ex.Selected.Value & " are approved by Finance after your manager."'),
                                                                                                 ("Visible", "!IsBlank(ddExpenseCurrency_Ex.Selected.Value) && Value(txtExpenseAmount_Ex.Text) > LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Finance")]),
           Ctl("lblNoManager_Ex", "Label", "conForm_Ex", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
           err_label("lblExpenseError_Ex", "conForm_Ex", "varExpenseError"),
           Ctl("conButtons_Ex", "Horizontal container", "conForm_Ex", "Row", "LayoutWrap true, gap 8")]
    ex += action("ExpenseSubmit", "Ex", "Send", "Submit claim", "@EXPENSE_SUBMIT", "conButtons_Ex", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    ex += action("ExpenseReset", "Ex", "ArrowReset", "Clear form", 'Reset(ddExpenseCategory_Ex); Reset(txtExpenseAmount_Ex); Reset(ddExpenseCurrency_Ex); Reset(dpExpenseDate_Ex); Reset(txtExpenseNotes_Ex); Reset(attReceipt_Ex); Set(varExpenseError, "")', "conButtons_Ex", "Button.Secondary")
    screen(5, "scrExpense", "Expense claim", "Ex", "Money", "Expense claim with validation, duplicate detection, receipt rule, read-only directory approver and submission through the approval flow (manager, then Finance above the threshold).",
           lines('Set(varActiveScreen, "Expense");', "Set(varToday, Today());", 'Set(varExpenseError, "");', "Reset(ddExpenseCategory_Ex);", "Reset(txtExpenseAmount_Ex);",
                 "Reset(ddExpenseCurrency_Ex);", "Reset(dpExpenseDate_Ex);", "Reset(txtExpenseNotes_Ex);", "Reset(attReceipt_Ex)"),
           "Fields stack one per row.", "Fields in two columns.", "Fields in two columns inside a card.", shell("Ex", "Expense claim", "Money", ex))

    # ================================================================== Approvals
    ap = [Ctl("lblIntro_Ap", "Label", "conContent_Ap", "Label.Body", "Full width", "", [("Text", '"Decisions are recorded in Microsoft Approvals: in the Outlook message, in the Approvals app in Microsoft Teams, or in Power Automate through Open Approvals. This list shows what is waiting for you."')]),
          card("conList_Ap", "conContent_Ap"), heading("lblListTitle_Ap", "conList_Ap", '"Awaiting your decision (" & CountRows(colApprovals) & ")"'),
          Ctl("galApprovals_Ap", "Gallery (vertical)", "conList_Ap", "Gallery.List", "Height 400 phone, 480 otherwise", "", [("Items", 'SortByColumns(colApprovals, "DueDate", SortOrder.Ascending)'), ("Height", "If(App.Width < varBreakpointPhone, 400, 480)"), ("TemplateSize", "96"), ("WrapCount", WRAP2)]),
          Ctl("lblApprovalRef_Ap", "Label", "galApprovals_Ap", "Label.Body", "template child", "", [("Text", 'ThisItem.Module & " | " & ThisItem.Ref & " | " & ThisItem.Stage & " decision"')]),
          Ctl("lblApprovalSummary_Ap", "Label", "galApprovals_Ap", "Label.Caption", "template child", "", [("Text", 'ThisItem.SubmitterEmail & " | " & ThisItem.Summary')]),
          Ctl("lblApprovalDue_Ap", "Label", "galApprovals_Ap", "Label.Status", "template child", "", [("Text", '"Escalates on " & Text(ThisItem.DueDate, %s)' % DATE), ("Color", "If(ThisItem.DueDate <= DateAdd(varToday, 2, TimeUnit.Days), varTheme.Warning, varTheme.Subtle)")]),
          empty_label("lblNoApprovals_Ap", "conList_Ap", "Nothing is waiting for your decision.", "CountRows(colApprovals) = 0"),
          Ctl("conButtons_Ap", "Horizontal container", "conContent_Ap", "Row", "LayoutWrap true, gap 8")]
    ap += action("OpenApprovals", "Ap", "CheckmarkCircle", "Open Approvals", "Launch(varApprovalsUrl)", "conButtons_Ap")
    ap += action("ApprovalsReload", "Ap", "ArrowSync", "Refresh", "Select(btnReload_Hm)", "conButtons_Ap", "Button.Secondary")
    screen(6, "scrManagerApprovals", "Approvals", "Ap", "CheckmarkCircle", "Read-only list of approval tasks assigned to the user (leave, expense, document, visitor and onboarding) with due date before escalation, and a link to Microsoft Approvals where the decision is recorded. The app never writes a decision, so the approval trail stays in one place.",
           'Set(varActiveScreen, "Approvals")', "One gallery column.", "One gallery column.", "Two gallery columns.", shell("Ap", "Approvals", "CheckmarkCircle", ap))

    # ================================================================== Onboarding
    DEPTS = "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpDepartment"]["c"])
    ob = [card("conForm_Ob", "conContent_Ob", None, "", "varIsManager"), heading("lblFormTitle_Ob", "conForm_Ob", '"New hire request"'),
          Ctl("conFields_Ob", "Horizontal container", "conForm_Ob", "Wrap", "LayoutWrap true, gap 16")]
    ob += field("Name", "Ob", "New employee name", Ctl("txtNewHireName_Ob", "Text input", "conFldName_Ob", "Input", "", "", [("HintText", '"Full name as on the employment contract"'), ("MaxLength", "120")]), "conFields_Ob")
    ob += field("Email", "Ob", "New employee email (if already issued)", Ctl("txtNewHireEmail_Ob", "Text input", "conFldEmail_Ob", "Input", "", "", [("HintText", '"name@company.example"'), ("MaxLength", "120")]), "conFields_Ob")
    ob += field("JobTitle", "Ob", "Job title", Ctl("txtJobTitle_Ob", "Text input", "conFldJobTitle_Ob", "Input", "", "", [("MaxLength", "120")]), "conFields_Ob")
    ob += field("Department", "Ob", "Department", Ctl("ddDepartment_Ob", "Dropdown", "conFldDepartment_Ob", "Input", "", "", [("Items", DEPTS), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Ob")
    ob += field("Start", "Ob", "Start date", Ctl("dpHireStart_Ob", "Date picker", "conFldStart_Ob", "Input", "", "", [("DefaultDate", "DateAdd(varToday, 14, TimeUnit.Days)"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1")]), "conFields_Ob")
    ob += readonly("Approver", "Ob", "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Ob")
    ob += [err_label("lblNewHireError_Ob", "conForm_Ob", "varNewHireError"), Ctl("conButtons_Ob", "Horizontal container", "conForm_Ob", "Row", "LayoutWrap true, gap 8")]
    ob += action("NewHireSubmit", "Ob", "Send", "Submit request", "@NEWHIRE_SUBMIT", "conButtons_Ob", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    ob += [card("conRequests_Ob", "conContent_Ob", None, "", "varIsManager"), heading("lblRequestsTitle_Ob", "conRequests_Ob", '"My new hire requests"'),
           Ctl("galNewHires_Ob", "Gallery (vertical)", "conRequests_Ob", "Gallery.List", "Height 280", "", [("Items", 'SortByColumns(colNewHires, "StartDate", SortOrder.Descending)'), ("TemplateSize", "72"), ("WrapCount", WRAP2)]),
           Ctl("lblNewHireRef_Ob", "Label", "galNewHires_Ob", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.EmployeeName & ", " & ThisItem.JobTitle')]),
           Ctl("lblNewHireStatus_Ob", "Label", "galNewHires_Ob", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)]),
           card("conTasks_Ob", "conContent_Ob"), heading("lblTasksTitle_Ob", "conTasks_Ob", '"Onboarding tasks assigned to you"'),
           Ctl("galTasks_Ob", "Gallery (vertical)", "conTasks_Ob", "Gallery.List", "Height 360", "", [("Items", 'SortByColumns(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled"), "DueDate", SortOrder.Ascending)'), ("TemplateSize", "120"), ("WrapCount", WRAP2)]),
           Ctl("lblTaskName_Ob", "Label", "galTasks_Ob", "Label.Body", "template child", "", [("Text", 'ThisItem.TaskName & " | " & ThisItem.RequestRef')]),
           Ctl("lblTaskDue_Ob", "Label", "galTasks_Ob", "Label.Caption", "template child", "", [("Text", '"Due " & Text(ThisItem.DueDate, %s) & " | " & ThisItem.Status' % DATE)]),
           Ctl("ddTaskStatus_Ob", "Dropdown", "galTasks_Ob", "Input", "template child", "", [("Items", '["Not Started", "In Progress", "Blocked", "Completed"]'), ("Default", "ThisItem.Status")])]
    ob += action("SaveTask", "Ob", "Checkmark", "Save status", "@SAVE_TASK", "galTasks_Ob", "Button.Secondary")
    ob.append(empty_label("lblTasksEmpty_Ob", "conTasks_Ob", "No onboarding tasks are assigned to you.", 'CountRows(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled")) = 0'))
    screen(7, "scrOnboarding", "Onboarding", "Ob", "PersonAdd", "New hire request by the hiring manager (approved by the hiring manager's directory manager) and status updates on onboarding tasks assigned to the user.",
           lines('Set(varActiveScreen, "Onboarding");', 'Set(varNewHireError, "")'), "Form fields and galleries stack.", "Fields and galleries in two columns.", "Fields and galleries in two columns.",
           shell("Ob", "Onboarding", "PersonAdd", ob))

    # ================================================================== Assets
    asx = [card("conMine_As", "conContent_As"), heading("lblMineTitle_As", "conMine_As", '"Assets assigned to you"'),
           Ctl("galMyAssets_As", "Gallery (vertical)", "conMine_As", "Gallery.List", "Height 280", "", [("Items", 'Filter(colMyAssets, Status = "Active")'), ("TemplateSize", "72"), ("WrapCount", WRAP2)]),
           Ctl("lblAssetName_As", "Label", "galMyAssets_As", "Label.Body", "template child", "", [("Text", 'ThisItem.AssetName & " (" & ThisItem.AssetTag & ")"')]),
           Ctl("lblAssetDetail_As", "Label", "galMyAssets_As", "Label.Caption", "template child", "", [("Text", 'ThisItem.Category & " | Serial " & ThisItem.SerialNumber & " | Since " & Text(ThisItem.AssignedDate, %s)' % DATE)]),
           empty_label("lblMineEmpty_As", "conMine_As", "No assets are assigned to you.", 'CountRows(Filter(colMyAssets, Status = "Active")) = 0'),
           card("conAssign_As", "conContent_As", None, "", "varIsAdministrator"), heading("lblAssignTitle_As", "conAssign_As", '"Assign an asset"'),
           Ctl("conAssignFields_As", "Horizontal container", "conAssign_As", "Wrap", "LayoutWrap true, gap 16")]
    asx += field("Asset", "As", "Available asset", Ctl("ddAsset_As", "Dropdown", "conFldAsset_As", "Input", "", "", [("Items", "SortByColumns(colAvailableAssets, \"AssetTag\", SortOrder.Ascending)"), ("Value", "AssetTag"), ("AllowEmptySelection", "true")]), "conAssignFields_As")
    asx += field("Assignee", "As", "Employee", Ctl("cmbAssignee_As", "Combo box", "conFldAssignee_As", "Input", "Search the company directory", "", [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: true}).value"), ("SearchFields", '["DisplayName", "Mail"]'), ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true")]), "conAssignFields_As")
    asx += field("AssignDate", "As", "Assigned date", Ctl("dpAssigned_As", "Date picker", "conFldAssignDate_As", "Input", "", "", [("DefaultDate", "varToday")]), "conAssignFields_As")
    asx += [err_label("lblAssignError_As", "conAssign_As", "varAssetError"), Ctl("conAssignButtons_As", "Horizontal container", "conAssign_As", "Row", "LayoutWrap true, gap 8")]
    asx += action("AssignAsset", "As", "Checkmark", "Record assignment", "@ASSIGN_ASSET", "conAssignButtons_As", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    asx += [card("conActive_As", "conContent_As", None, "", "varIsAdministrator"), heading("lblActiveTitle_As", "conActive_As", '"Active assignments"'),
            Ctl("galActive_As", "Gallery (vertical)", "conActive_As", "Gallery.List", "Height 360", "", [("Items", 'SortByColumns(colActiveAssignments, "AssignedDate", SortOrder.Descending)'), ("TemplateSize", "136"), ("WrapCount", WRAP2)]),
            Ctl("lblActiveRef_As", "Label", "galActive_As", "Label.Body", "template child", "", [("Text", 'ThisItem.AssetTag & " | " & ThisItem.AssigneeEmail')]),
            Ctl("txtReturnNote_As", "Text input", "galActive_As", "Input", "template child", "", [("HintText", '"Condition on return"'), ("MaxLength", "500")])]
    asx += action("ReturnAsset", "As", "Checkmark", "Record return", "@RETURN_ASSET", "galActive_As", "Button.Secondary")
    asx += action("LostAsset", "As", "DismissCircle", "Report lost", "@LOST_ASSET", "galActive_As", "Button.Danger")
    screen(8, "scrAssets", "Assets", "As", "Laptop", "Assets assigned to the user; for EELP Administrators, assignment of an available asset, return with condition notes and loss reporting. The EELP Asset Status Sync flow updates the asset register.",
           lines('Set(varActiveScreen, "Assets");', 'Set(varAssetError, "")'), "Panels stack.", "Galleries in two columns.", "Galleries in two columns.", shell("As", "Assets", "Laptop", asx))

    # ================================================================== Visitors
    vs = [card("conForm_Vs", "conContent_Vs"), heading("lblFormTitle_Vs", "conForm_Vs", '"Register a visitor"'),
          Ctl("conFields_Vs", "Horizontal container", "conForm_Vs", "Wrap", "LayoutWrap true, gap 16")]
    vs += field("Name", "Vs", "Visitor name", Ctl("txtVisitorName_Vs", "Text input", "conFldName_Vs", "Input", "", "", [("MaxLength", "120")]), "conFields_Vs")
    vs += field("Company", "Vs", "Company", Ctl("txtVisitorCompany_Vs", "Text input", "conFldCompany_Vs", "Input", "", "", [("MaxLength", "120")]), "conFields_Vs")
    vs += field("Date", "Vs", "Visit date", Ctl("dpVisitDate_Vs", "Date picker", "conFldDate_Vs", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1")]), "conFields_Vs")
    vs += field("Host", "Vs", "Host (the person being visited)", Ctl("cmbVisitorHost_Vs", "Combo box", "conFldHost_Vs", "Input", "Search the company directory; defaults to you", "", [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: false}).value"), ("SearchFields", '["DisplayName", "Mail"]'), ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true"), ("DefaultSelectedItems", "[Office365Users.MyProfileV2()]")]), "conFields_Vs")
    vs += field("Purpose", "Vs", "Purpose of the visit", Ctl("txtVisitPurpose_Vs", "Text input", "conFldPurpose_Vs", "Input", "", "", [("MaxLength", "200")]), "conFields_Vs", "Parent.Width")
    vs += [Ctl("chkPrivacy_Vs", "Check box", "conForm_Vs", "Input.Check", "Full width", "", [("Text", '"The visitor has received the visitor privacy notice. Personal data is redacted " & Text(varVisitorRetentionDays) & " days after the visit."'), ("Default", "false")]),
           err_label("lblVisitorError_Vs", "conForm_Vs", "varVisitorError"), Ctl("conButtons_Vs", "Horizontal container", "conForm_Vs", "Row", "LayoutWrap true, gap 8")]
    vs += action("RegisterVisitor", "Vs", "Send", "Register visitor", "@REGISTER_VISITOR", "conButtons_Vs", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    vs += [card("conList_Vs", "conContent_Vs"), heading("lblListTitle_Vs", "conList_Vs", 'If(varIsHr || varIsAdministrator, "Visitors today", "Your visitor registrations")'),
           Ctl("galVisitors_Vs", "Gallery (vertical)", "conList_Vs", "Gallery.List", "Height 400", "", [("Items", 'SortByColumns(If(varIsHr || varIsAdministrator, Filter(colVisitors, VisitDate = varToday), colVisitors), "VisitDate", SortOrder.Descending)'), ("TemplateSize", "136"), ("WrapCount", WRAP2)]),
           Ctl("lblVisitorName_Vs", "Label", "galVisitors_Vs", "Label.Body", "template child", "", [("Text", 'ThisItem.VisitorName & ", " & ThisItem.Company')]),
           Ctl("lblVisitorDetail_Vs", "Label", "galVisitors_Vs", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.VisitDate, %s) & " | Host " & ThisItem.HostEmail & " | " & ThisItem.Status' % DATE)]),
           Ctl("txtBadge_Vs", "Text input", "galVisitors_Vs", "Input", "template child, reception only", "", [("HintText", '"Badge number"'), ("MaxLength", "20"), ("Visible", '(varIsHr || varIsAdministrator) && ThisItem.Status = "Expected"')])]
    vs += action("Arrive", "Vs", "Checkmark", "Record arrival", "@VISITOR_ARRIVE", "galVisitors_Vs", "Button.Secondary", vis='(varIsHr || varIsAdministrator) && ThisItem.Status = "Expected"')
    vs += action("Depart", "Vs", "ArrowReset", "Record departure", "@VISITOR_DEPART", "galVisitors_Vs", "Button.Secondary", vis='(varIsHr || varIsAdministrator) && ThisItem.Status = "Checked In"')
    vs.append(empty_label("lblVisitorsEmpty_Vs", "conList_Vs", "No visitors to show.", "CountRows(colVisitors) = 0"))
    screen(9, "scrVisitors", "Visitors", "Vs", "People", "Visitor registration with privacy acknowledgement and host confirmation through the EELP Visitor Host Approval flow; for reception (EELP HR and EELP Administrators), arrival with badge number and departure.",
           lines('Set(varActiveScreen, "Visitors");', 'Set(varVisitorError, "")'), "Form and list stack.", "Fields in two columns.", "Fields and list in two columns.", shell("Vs", "Visitors", "People", vs))

    # ================================================================== Documents
    dc = [card("conForm_Dc", "conContent_Dc"), heading("lblFormTitle_Dc", "conForm_Dc", '"Submit a document for approval"'),
          Ctl("conFields_Dc", "Horizontal container", "conForm_Dc", "Wrap", "LayoutWrap true, gap 16")]
    dc += field("Title", "Dc", "Document title", Ctl("txtDocTitle_Dc", "Text input", "conFldTitle_Dc", "Input", "", "", [("MaxLength", "200")]), "conFields_Dc")
    dc += field("Type", "Dc", "Document type", Ctl("ddDocType_Dc", "Dropdown", "conFldType_Dc", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpDocumentType"]["c"])), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Dc")
    dc += field("Department", "Dc", "Department", Ctl("ddDocDepartment_Dc", "Dropdown", "conFldDepartment_Dc", "Input", "", "", [("Items", DEPTS), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Dc")
    dc += field("Version", "Dc", "Version", Ctl("txtDocVersion_Dc", "Text input", "conFldVersion_Dc", "Input", "", "", [("Default", '"1.0"'), ("MaxLength", "10")]), "conFields_Dc")
    dc += field("Expiry", "Dc", "Review or expiry date (optional)", Ctl("dpDocExpiry_Dc", "Date picker", "conFldExpiry_Dc", "Input", "", "", [("DefaultDate", "Blank()"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 5")]), "conFields_Dc")
    dc += readonly("Approver", "Dc", "Approver (from the Approval Matrix)", 'Coalesce(varDocApprover, "Select a document type and department")', "conFields_Dc")
    dc += field("File", "Dc", "Document file: PDF, DOCX, XLSX or PPTX", Ctl("attDocument_Dc", "Attachments (modern)", "conFldFile_Dc", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")]), "conFields_Dc", "Parent.Width")
    dc += [err_label("lblDocError_Dc", "conForm_Dc", "varDocError"), Ctl("conButtons_Dc", "Horizontal container", "conForm_Dc", "Row", "LayoutWrap true, gap 8")]
    dc += action("DocSubmit", "Dc", "Send", "Submit for approval", "@DOC_SUBMIT", "conButtons_Dc", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    dc += [card("conList_Dc", "conContent_Dc"), heading("lblListTitle_Dc", "conList_Dc", '"Your documents"'),
           Ctl("galDocuments_Dc", "Gallery (vertical)", "conList_Dc", "Gallery.List", "Height 320", "", [("Items", 'SortByColumns(colDocuments, "ModifiedOn", SortOrder.Descending)'), ("TemplateSize", "88"), ("WrapCount", WRAP2)]),
           Ctl("lblDocName_Dc", "Label", "galDocuments_Dc", "Label.Body", "template child", "", [("Text", 'ThisItem.Title & ", version " & ThisItem.Version & " | " & ThisItem.DocumentType')]),
           Ctl("lblDocStatus_Dc", "Label", "galDocuments_Dc", "Label.Status", "template child", "", [("Text", 'ThisItem.Status & If(IsBlank(ThisItem.ExpiryDate), "", " | Expires " & Text(ThisItem.ExpiryDate, %s))' % DATE), ("Color", STATUS_COLOR)]),
           empty_label("lblDocumentsEmpty_Dc", "conList_Dc", "You have not submitted any documents.", "CountRows(colDocuments) = 0")]
    screen(10, "scrDocuments", "Documents", "Dc", "Document", "Document submission: the file is stored in the department folder by the EELP Submit Document flow, the approver comes from the approval matrix (read-only), and the EELP Document Approval flow records the decision.",
           lines('Set(varActiveScreen, "Documents");', 'Set(varDocError, "");', 'Set(varDocApprover, "")'), "Form and list stack.", "Fields in two columns.", "Fields in two columns.",
           shell("Dc", "Documents", "Document", dc))
    for c in dc:
        if c.name in ("ddDocType_Dc", "ddDocDepartment_Dc"):
            c.props.append(("OnChange", 'Set(varDocApprover, LookUp(colMatrix, DocumentType = ddDocType_Dc.Selected.Value && Department = ddDocDepartment_Dc.Selected.Value).ApproverEmail)'))

    # ================================================================== Administration diagnostics
    src_text = sel("varDataSource", '"SharePoint Online"', '"Microsoft Dataverse"')
    ad = [card("conDiag_Ad", "conContent_Ad"), heading("lblDiagTitle_Ad", "conDiag_Ad", '"Diagnostics"'),
          Ctl("lblDataSource_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Data source: " & %s' % src_text)]),
          Ctl("lblVersion_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Release: %s"' % SOLUTION_VERSION)]),
          Ctl("lblLastLoad_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Last load: " & If(IsBlank(varLastLoaded), "Not yet loaded", Text(varLastLoaded, "dd mmm yyyy hh:mm:ss"))')]),
          Ctl("lblContext_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"User context: " & If(varContextLoaded, "loaded from EELP Get User Context", "not available; operations screens are hidden")')]),
          Ctl("lblManager_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Directory manager: " & If(varHasManager, varManagerEmail, "not recorded")')]),
          Ctl("lblRoles_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Groups: " & Concat(Filter(Table({N: "EELP HR", V: varIsHr}, {N: "EELP Finance", V: varIsFinance}, {N: "EELP Administrators", V: varIsAdministrator}, {N: "EELP Managers", V: varIsManager}), V), N, ", ")')]),
          err_label("lblLoadError_Ad", "conDiag_Ad", "varLoadError")]
    ad += action("AdminReload", "Ad", "ArrowSync", "Refresh", "Select(btnReload_Hm)", "conDiag_Ad", "Button.Secondary")
    screen(11, "scrAdminDiagnostics", "Administration", "Ad", "Settings", "Diagnostics for EELP Administrators: data source, release, last load, user context, directory manager, group membership and the last load error.",
           lines('If(!varIsAdministrator, Navigate(scrHome, ScreenTransition.None));', 'Set(varActiveScreen, "Administration")'),
           "Single column.", "Single column.", "Single column.", shell("Ad", "Administration", "Settings", ad))


# ------------------------------------------------------------------ write formulas
def leave_submit():
    pairs = lambda status: [("Title", "varRef", "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpLeaveType", "ddLeaveType_Lv.Selected.Value", "c"),
                            ("EelpLeaveStart", "dpLeaveStart_Lv.SelectedDate", "v"), ("EelpLeaveEnd", "dpLeaveEnd_Lv.SelectedDate", "v"), ("EelpDays", "varLeaveDays", "v"),
                            ("EelpReason", "Trim(txtLeaveReason_Lv.Text)", "v"), ("EelpLeaveStatus", status, "c"), ("EelpManagerEmail", "varManagerEmail", "v"),
                            ("EelpFlowStage", '"Not Started"', "c")]
    T = "Leave Requests"
    create = per_source(lambda s: lines(
        "If(%s, Set(varRef, varRef & \"-\" & Text(RandBetween(10, 99))));" % Src(T, s).ref_taken("varRef"),
        "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs('"Draft"')))))
    after_ok = lines('Set(varActionResult, EELPRequestAction.Run("Leave Requests", varSavedId, "Submit"));',
                     'If(varActionResult.status <> "Completed", Notify("Leave request " & varRef & " was saved as a draft but not submitted: " & varActionResult.message, NotificationType.Warning),',
                     'Collect(colLeaveRequests, {ItemId: varSavedId, Ref: varRef, LeaveType: ddLeaveType_Lv.Selected.Value, StartDate: dpLeaveStart_Lv.SelectedDate, EndDate: dpLeaveEnd_Lv.SelectedDate, Days: varLeaveDays, Reason: Trim(txtLeaveReason_Lv.Text), Status: "Submitted", Stage: "Not Started", ManagerEmail: varManagerEmail, DecisionComment: "", DecisionBy: "", AuditNote: "", ModifiedOn: Now()});',
                     'Notify("Leave request " & varRef & " was sent to " & varManagerName & " for approval.", NotificationType.Success);',
                     "Navigate(scrMyRequests, ScreenTransition.None))")
    return lines(
        "Select(btnLeaveRecalc_Lv);",
        "Set(varLeaveError, If(",
        "  !varHasManager, " + NO_MANAGER + ",",
        '  IsBlank(ddLeaveType_Lv.Selected.Value), "Select a leave type.",',
        '  IsBlank(dpLeaveStart_Lv.SelectedDate) || IsBlank(dpLeaveEnd_Lv.SelectedDate), "Select a start date and an end date.",',
        '  dpLeaveEnd_Lv.SelectedDate < dpLeaveStart_Lv.SelectedDate, "The end date must not be earlier than the start date.",',
        '  dpLeaveStart_Lv.SelectedDate < varToday, "The start date must not be in the past.",',
        '  varLeaveDays < 1, "The selected period contains no working days.",',
        '  varLeaveOverlap, "The selected period overlaps another leave request that is submitted or approved.",',
        '  ddLeaveType_Lv.Selected.Value <> "Unpaid" && varLeaveDays > varLeaveAvailable, "Your available balance is " & Text(varLeaveAvailable) & " working days. Shorten the period or choose another leave type.",',
        '  CountRows(attLeave_Lv.Attachments) > 0 && !(' + TYPE_OK % "attLeave_Lv" + '), "Attach a PDF, JPG or PNG file.",',
        '  ""));',
        "If(",
        "  !IsBlank(varLeaveError),",
        "  Notify(varLeaveError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "LV-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    " + indent(attach_and_submit(T, "attLeave_Lv", "varSavedId", after_ok, "Leave request"), 4) + ",",
        '    Notify("The leave request could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def expense_submit():
    T = "Expense Claims"
    pairs = lambda status: [("Title", "varRef", "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpExpenseCategory", "ddExpenseCategory_Ex.Selected.Value", "c"),
                            ("EelpAmount", "Value(txtExpenseAmount_Ex.Text)", "v"), ("EelpCurrencyCode", "ddExpenseCurrency_Ex.Selected.Value", "c"),
                            ("EelpExpenseDate", "dpExpenseDate_Ex.SelectedDate", "v"), ("EelpExpenseNotes", "Trim(txtExpenseNotes_Ex.Text)", "v"),
                            ("EelpExpenseStatus", status, "c"), ("EelpManagerEmail", "varManagerEmail", "v"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: lines(
        "If(%s, Set(varRef, varRef & \"-\" & Text(RandBetween(10, 99))));" % Src(T, s).ref_taken("varRef"),
        "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs('"Draft"')))))
    after_ok = lines('Set(varActionResult, EELPRequestAction.Run("Expense Claims", varSavedId, "Submit"));',
                     'If(varActionResult.status <> "Completed", Notify("Expense claim " & varRef & " was saved as a draft but not submitted: " & varActionResult.message, NotificationType.Warning),',
                     'Collect(colExpenseClaims, {ItemId: varSavedId, Ref: varRef, Category: ddExpenseCategory_Ex.Selected.Value, Amount: Value(txtExpenseAmount_Ex.Text), CurrencyCode: ddExpenseCurrency_Ex.Selected.Value, ExpenseDate: dpExpenseDate_Ex.SelectedDate, Notes: Trim(txtExpenseNotes_Ex.Text), Status: "Submitted", Stage: "Not Started", ManagerEmail: varManagerEmail, DecisionComment: "", AuditNote: "", ModifiedOn: Now()});',
                     'Notify("Expense claim " & varRef & " was sent to " & varManagerName & " for approval.", NotificationType.Success);',
                     "Navigate(scrMyRequests, ScreenTransition.None))")
    return lines(
        "Set(varExpenseError, If(",
        "  !varHasManager, " + NO_MANAGER + ",",
        '  IsBlank(ddExpenseCategory_Ex.Selected.Value), "Select an expense category.",',
        '  IsBlank(ddExpenseCurrency_Ex.Selected.Value), "Select the currency of the receipt.",',
        '  !IsNumeric(txtExpenseAmount_Ex.Text), "Enter the amount as a number, for example 245.50.",',
        '  Value(txtExpenseAmount_Ex.Text) <= 0 || Value(txtExpenseAmount_Ex.Text) > 1000000000, "The amount must be greater than zero and no more than 1,000,000,000.",',
        '  IsBlank(dpExpenseDate_Ex.SelectedDate), "Select the expense date.",',
        '  dpExpenseDate_Ex.SelectedDate > varToday, "The expense date must not be in the future.",',
        '  dpExpenseDate_Ex.SelectedDate < DateAdd(varToday, -90, TimeUnit.Days), "Claims older than 90 days cannot be submitted. Contact Finance for an exception.",',
        '  Len(Trim(txtExpenseNotes_Ex.Text)) < 10, "Describe the business purpose in at least 10 characters.",',
        '  Value(txtExpenseAmount_Ex.Text) > LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Receipt && CountRows(attReceipt_Ex.Attachments) = 0, "A receipt is required for claims above " & Text(LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Receipt, If(ddExpenseCurrency_Ex.Selected.Value = "IDR", "#,##0", "#,##0.00")) & " " & ddExpenseCurrency_Ex.Selected.Value & ". Attach a PDF, JPG or PNG file.",',
        '  CountRows(attReceipt_Ex.Attachments) > 0 && !(' + TYPE_OK % "attReceipt_Ex" + '), "Attach the receipt as a PDF, JPG or PNG file.",',
        '  CountRows(Filter(colExpenseClaims, Category = ddExpenseCategory_Ex.Selected.Value && Amount = Value(txtExpenseAmount_Ex.Text) && ExpenseDate = dpExpenseDate_Ex.SelectedDate && Status <> "Rejected" && Status <> "Cancelled")) > 0, "A claim with the same category, amount and date already exists.",',
        '  ""));',
        "If(",
        "  !IsBlank(varExpenseError),",
        "  Notify(varExpenseError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "EX-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    " + indent(attach_and_submit(T, "attReceipt_Ex", "varSavedId", after_ok, "Expense claim"), 4) + ",",
        '    Notify("The expense claim could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def cancel(T, field, allowed_expr, coll, label, approved_note=""):
    """Requesters cannot edit their items; the EELP Request Action flow checks ownership and the transition."""
    return lines(
        "If(",
        "  !(%s)," % allowed_expr,
        '  Notify("This %s can no longer be cancelled. Current status: " & ThisItem.Status & ".", NotificationType.Warning),' % label,
        '  Set(varActionResult, IfError(EELPRequestAction.Run("%s", ThisItem.ItemId, "Cancel"), {status: "Error", message: FirstError.Message}));' % T,
        "  If(",
        '    varActionResult.status = "Completed",',
        '    UpdateIf(%s, ItemId = ThisItem.ItemId, {Status: "Cancelled", ModifiedOn: Now()});' % coll,
        '    Notify("%s " & ThisItem.Ref & " was cancelled.%s", NotificationType.Success),' % (label[0].upper() + label[1:], approved_note),
        '    Notify("The %s was not cancelled: " & varActionResult.message, NotificationType.Warning)' % label,
        "  )",
        ")")


def newhire_submit():
    T = "New Hire Requests"
    pairs = [("Title", "varRef", "v"), ("EelpEmployeeName", "Trim(txtNewHireName_Ob.Text)", "v"), ("EelpNewHireEmail", "Lower(Trim(txtNewHireEmail_Ob.Text))", "v"),
             ("EelpJobTitle", "Trim(txtJobTitle_Ob.Text)", "v"), ("EelpDepartment", "ddDepartment_Ob.Selected.Value", "c"), ("EelpHireStartDate", "dpHireStart_Ob.SelectedDate", "v"),
             ("EelpManagerEmail", "varUserEmail", "v"), ("EelpApproverEmail", "varManagerEmail", "v"), ("EelpRequestStatus", '"Submitted"', "c"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: lines("If(%s, Set(varRef, varRef & \"-\" & Text(RandBetween(10, 99))));" % Src(T, s).ref_taken("varRef"), "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs))))
    return lines(
        "Set(varNewHireError, If(",
        "  !varHasManager, " + NO_MANAGER + ",",
        '  Len(Trim(txtNewHireName_Ob.Text)) < 3, "Enter the full name of the new employee.",',
        '  !IsBlank(txtNewHireEmail_Ob.Text) && !IsMatch(Trim(txtNewHireEmail_Ob.Text), Match.Email), "Enter a valid email address or leave it empty.",',
        '  Len(Trim(txtJobTitle_Ob.Text)) < 2, "Enter the job title.",',
        '  IsBlank(ddDepartment_Ob.Selected.Value), "Select the department.",',
        '  dpHireStart_Ob.SelectedDate < DateAdd(varToday, 5, TimeUnit.Days), "The start date must be at least 5 days ahead so that IT, Human Resources and Facilities can prepare.",',
        '  ""));',
        "If(",
        "  !IsBlank(varNewHireError),",
        "  Notify(varNewHireError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "NH-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        '    Collect(colNewHires, {ItemId: varSavedId, Ref: varRef, EmployeeName: Trim(txtNewHireName_Ob.Text), JobTitle: Trim(txtJobTitle_Ob.Text), Department: ddDepartment_Ob.Selected.Value, StartDate: dpHireStart_Ob.SelectedDate, ApproverEmail: varManagerEmail, Status: "Submitted", DecisionComment: "", ModifiedOn: Now()});',
        '    Notify("New hire request " & varRef & " was sent to " & varManagerName & " for approval.", NotificationType.Success);',
        "    Reset(txtNewHireName_Ob); Reset(txtNewHireEmail_Ob); Reset(txtJobTitle_Ob); Reset(ddDepartment_Ob); Reset(dpHireStart_Ob),",
        '    Notify("The new hire request could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def save_task():
    T = "Onboarding Tasks"
    write = per_source(lambda s: Src(T, s).upd("ThisItem.ItemId", [("EelpTaskState", "ddTaskStatus_Ob.Selected.Value", "c"),
                                                                     ("EelpAuditNote", '"Status set to " & ddTaskStatus_Ob.Selected.Value & " by " & varUserEmail & " on " & Text(Now(), "yyyy-mm-dd hh:mm")', "v")]))
    return lines("IfError(", "  " + indent(write, 2) + ";",
                 "  UpdateIf(colTasks, ItemId = ThisItem.ItemId, {Status: ddTaskStatus_Ob.Selected.Value});",
                 '  Notify("Task " & ThisItem.TaskName & " is now " & ddTaskStatus_Ob.Selected.Value & ".", NotificationType.Success),',
                 '  Notify("The task status could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)', ")")


def assign_asset():
    T = "Asset Assignments"
    pairs = [("Title", "varRef", "v"), ("EelpAssetTag", "ddAsset_As.Selected.AssetTag", "v"), ("EelpAssigneeEmail", "Lower(cmbAssignee_As.Selected.Mail)", "v"),
             ("EelpAssignedDate", "dpAssigned_As.SelectedDate", "v"), ("EelpAssignmentStatus", '"Active"', "c")]
    create = per_source(lambda s: Src(T, s).new(pairs))
    return lines(
        "Set(varAssetError, If(",
        '  IsBlank(ddAsset_As.Selected.AssetTag), "Select an available asset.",',
        '  IsBlank(cmbAssignee_As.Selected.Mail), "Select the employee from the directory.",',
        '  dpAssigned_As.SelectedDate > varToday, "The assignment date must not be in the future.",',
        '  ""));',
        "If(!IsBlank(varAssetError), Notify(varAssetError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "AS-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    RemoveIf(colAvailableAssets, AssetTag = ddAsset_As.Selected.AssetTag);",
        '    Notify("Asset " & ddAsset_As.Selected.AssetTag & " is recorded as assigned to " & cmbAssignee_As.Selected.DisplayName & ". The asset register will be updated within a few minutes.", NotificationType.Success);',
        "    Reset(ddAsset_As); Reset(cmbAssignee_As),",
        '    Notify("The assignment could not be recorded. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def close_assignment(status, note_expr, label, what):
    T = "Asset Assignments"
    write = per_source(lambda s: Src(T, s).upd("ThisItem.ItemId", [("EelpAssignmentStatus", '"%s"' % status, "c"), ("EelpReturnDate", "varToday", "v"), ("EelpAuditNote", note_expr, "v")]))
    return lines("IfError(", "  " + indent(write, 2) + ";", "  RemoveIf(colActiveAssignments, ItemId = ThisItem.ItemId);",
                 '  Notify("Asset " & ThisItem.AssetTag & " is recorded as %s." , NotificationType.Success),' % label,
                 '  Notify("The %s could not be recorded. " & %s, NotificationType.Error)' % (what, ERR_TAIL), ")")


def register_visitor():
    T = "Visitors"
    pairs = [("Title", "Trim(txtVisitorName_Vs.Text)", "v"), ("EelpVisitorCompany", "Trim(txtVisitorCompany_Vs.Text)", "v"), ("EelpHostEmail", "Lower(cmbVisitorHost_Vs.Selected.Mail)", "v"),
             ("EelpVisitDate", "dpVisitDate_Vs.SelectedDate", "v"), ("EelpVisitPurpose", "Trim(txtVisitPurpose_Vs.Text)", "v"), ("EelpPrivacyConsent", "chkPrivacy_Vs.Value", "v"),
             ("EelpVisitorStatus", '"Submitted"', "c"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs)))
    return lines(
        "Set(varVisitorError, If(",
        '  Len(Trim(txtVisitorName_Vs.Text)) < 3, "Enter the visitor\'s full name.",',
        '  IsBlank(cmbVisitorHost_Vs.Selected.Mail), "Select the host from the directory.",',
        '  dpVisitDate_Vs.SelectedDate < varToday, "The visit date must not be in the past.",',
        '  Len(Trim(txtVisitPurpose_Vs.Text)) < 5, "Describe the purpose of the visit.",',
        '  !chkPrivacy_Vs.Value, "Confirm that the visitor has received the privacy notice.",',
        '  ""));',
        "If(!IsBlank(varVisitorError), Notify(varVisitorError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        "  IfError(",
        "    " + indent(create, 4) + ";",
        '    Collect(colVisitors, {ItemId: varSavedId, VisitorName: Trim(txtVisitorName_Vs.Text), Company: Trim(txtVisitorCompany_Vs.Text), HostEmail: Lower(cmbVisitorHost_Vs.Selected.Mail), VisitDate: dpVisitDate_Vs.SelectedDate, Purpose: Trim(txtVisitPurpose_Vs.Text), Status: "Submitted", BadgeNumber: "", ArrivalTime: Blank(), DepartureTime: Blank()});',
        '    Notify(If(Lower(cmbVisitorHost_Vs.Selected.Mail) = varUserEmail, "The visit is registered and confirmed.", "The visit is registered. " & cmbVisitorHost_Vs.Selected.DisplayName & " has been asked to confirm the visit."), NotificationType.Success);',
        "    Reset(txtVisitorName_Vs); Reset(txtVisitorCompany_Vs); Reset(txtVisitPurpose_Vs); Reset(chkPrivacy_Vs),",
        '    Notify("The visit could not be registered. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def visitor_move(status, extra, label):
    T = "Visitors"
    write = per_source(lambda s: Src(T, s).upd("ThisItem.ItemId", [("EelpVisitorStatus", '"%s"' % status, "c")] + extra))
    guard = '"Expected"' if status == "Checked In" else '"Checked In"'
    wrong = ('"An arrival can only be recorded for an expected visitor. Current status: " & varCurrentStatus & "."' if status == "Checked In"
             else '"A departure can only be recorded for a checked-in visitor. Current status: " & varCurrentStatus & "."')
    body = lines(
        "Set(varCurrentStatus, %s);" % per_source(lambda s: Src(T, s).fresh_status("ThisItem.ItemId", "EelpVisitorStatus")),
        "If(varCurrentStatus <> %s, Notify(%s, NotificationType.Warning)," % (guard, wrong),
        "  IfError(",
        "    " + indent(write, 4) + ";",
        '    UpdateIf(colVisitors, ItemId = ThisItem.ItemId, {Status: "%s"});' % status,
        '    Notify(ThisItem.VisitorName & " is recorded as %s.", NotificationType.Success),' % label,
        '    Notify("The %s could not be recorded. " & %s, NotificationType.Error)' % ("arrival" if status == "Checked In" else "departure", ERR_TAIL),
        "  )", ")")
    if status == "Checked In":
        return lines('If(IsBlank(Trim(txtBadge_Vs.Text)), Notify("Enter the badge number before recording the arrival.", NotificationType.Warning),', "  " + indent(body, 2), ")")
    return body


def doc_submit():
    T = "Document Approvals"
    pairs = [("Title", "Trim(txtDocTitle_Dc.Text)", "v"), ("EelpDocumentType", "ddDocType_Dc.Selected.Value", "c"), ("EelpDepartment", "ddDocDepartment_Dc.Selected.Value", "c"),
             ("EelpDocumentVersion", "Trim(txtDocVersion_Dc.Text)", "v"), ("EelpExpiryDate", "dpDocExpiry_Dc.SelectedDate", "v"), ("EelpSubmitterEmail", "varUserEmail", "v"),
             ("EelpApproverEmail", "varDocApprover", "v"), ("EelpApprovalStatus", '"Draft"', "c"), ("EelpRequestRef", "varRef", "v"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs)))
    return lines(
        "Set(varDocError, If(",
        '  Len(Trim(txtDocTitle_Dc.Text)) < 3, "Enter the document title.",',
        '  IsBlank(ddDocType_Dc.Selected.Value) || IsBlank(ddDocDepartment_Dc.Selected.Value), "Select the document type and the department.",',
        '  IsBlank(varDocApprover), "No approver is defined for this document type and department. Ask Human Resources to add a rule to the Approval Matrix.",',
        '  varDocApprover = varUserEmail, "You are the approver for this document type and department. Ask Human Resources to name another approver; self-approval is not permitted.",',
        '  !IsMatch(Trim(txtDocVersion_Dc.Text), "^\\d+(\\.\\d+){0,2}$"), "Enter the version as a number such as 1.0 or 2.1.",',
        '  !IsBlank(dpDocExpiry_Dc.SelectedDate) && dpDocExpiry_Dc.SelectedDate <= varToday, "The expiry date must be in the future.",',
        '  CountRows(attDocument_Dc.Attachments) = 0, "Attach the document file.",',
        '  !(Lower(Last(Split(First(attDocument_Dc.Attachments).Name, ".")).Value) in ["pdf", "docx", "xlsx", "pptx"]), "Attach the document as a PDF, DOCX, XLSX or PPTX file.",',
        '  ""));',
        "If(!IsBlank(varDocError), Notify(varDocError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "DA-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    Set(varDocResult, EELPSubmitDocument.Run(varSavedId, {file: {contentBytes: First(attDocument_Dc.Attachments).Value, name: First(attDocument_Dc.Attachments).Name}}));",
        "    If(",
        '      varDocResult.status = "Submitted",',
        '      Collect(colDocuments, {ItemId: varSavedId, Title: Trim(txtDocTitle_Dc.Text), Ref: varRef, DocumentType: ddDocType_Dc.Selected.Value, Department: ddDocDepartment_Dc.Selected.Value, Version: Trim(txtDocVersion_Dc.Text), ExpiryDate: dpDocExpiry_Dc.SelectedDate, ApproverEmail: varDocApprover, Status: "Submitted", DecisionComment: "", ModifiedOn: Now()});',
        '      Notify("The document was stored in the " & ddDocDepartment_Dc.Selected.Value & " folder and sent to " & varDocApprover & " for approval.", NotificationType.Success);',
        "      Reset(txtDocTitle_Dc); Reset(ddDocType_Dc); Reset(ddDocDepartment_Dc); Reset(txtDocVersion_Dc); Reset(dpDocExpiry_Dc); Reset(attDocument_Dc); Set(varDocApprover, \"\"),",
        '      Notify("The document was saved as a draft and not sent: " & varDocResult.message, NotificationType.Warning)',
        "    ),",
        '    Notify("The document could not be submitted. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def onstart():
    nav = ",\n".join('  {Key: "%s", Label: "%s", Icon: %s, Primary: %s, Show: %s}' % (k, l, M(ic), "true" if p else "false", v) for k, l, ic, _, v, p in NAV)
    first = ['// 1. Data source switch. Single configuration point: "SharePoint" (default) or "Dataverse".', 'Set(varDataSource, "SharePoint");'] if MODE == "ALL" else \
            ["// 1. Data source: %s. This build has no data source switch." % sel("", "SharePoint Online", "Microsoft Dataverse")]
    return lines(*first,
                 "// 2. Responsive breakpoints (pixels).", "Set(varBreakpointPhone, %d);" % BP_PHONE, "Set(varBreakpointTablet, %d);" % BP_TABLET,
                 "// 3. Fluent design tokens: 4 px spacing grid and one accent colour.",
                 "Set(varSpacing, {XS: 4, S: 8, M: 12, L: 16, XL: 24});",
                 'Set(varTheme, {Accent: ColorValue("#0F6CBD"), AccentHover: ColorValue("#115EA3"), AccentPressed: ColorValue("#0C3B5E"), Text: ColorValue("#242424"), Subtle: ColorValue("#616161"), Surface: ColorValue("#FFFFFF"), Background: ColorValue("#F5F5F5"), Stroke: ColorValue("#E0E0E0"), StrokeAccessible: ColorValue("#616161"), Danger: ColorValue("#B10E1C"), Success: ColorValue("#107C10"), Warning: ColorValue("#BC4B09"), Radius: 8, RadiusSmall: 4});',
                 "// 4. Signed-in user and directory manager (read-only approver; never typed by the user).",
                 "Set(varUserEmail, Lower(User().Email));", "Set(varUserName, User().FullName);", "Set(varToday, Today());",
                 'Set(varManager, IfError(Office365Users.ManagerV2(varUserEmail), Blank()));',
                 'Set(varManagerEmail, Lower(Coalesce(varManager.mail, varManager.userPrincipalName, "")));',
                 'Set(varManagerName, Coalesce(varManager.displayName, varManagerEmail));',
                 "Set(varHasManager, !IsBlank(varManagerEmail) && varManagerEmail <> varUserEmail);",
                 "// 5. Configuration and group membership from the EELP Get User Context flow (environment variables, EELP groups).",
                 'Set(varContext, IfError(EELPGetUserContext.Run(), Blank()));',
                 "Set(varContextLoaded, !IsBlank(varContext));",
                 'Set(varHrMailbox, Coalesce(varContext.hrmailbox, "the Human Resources service desk"));',
                 'Set(varApprovalsUrl, Coalesce(varContext.approvalscenterurl, "https://make.powerautomate.com/approvals/received"));',
                 'Set(varThresholdText, Coalesce(varContext.expensethresholds, "IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300"));',
                 'ClearCollect(colThresholds, ForAll(Split(varThresholdText, ";") As t, With({p: Split(t.Value, ":")}, {Code: Index(p, 1).Value, Receipt: Value(Index(p, 2).Value), Finance: Value(Index(p, 3).Value)})));',
                 'Set(varMaxAttachmentMb, Value(Coalesce(varContext.maxattachmentmegabytes, "10")));',
                 "Set(varVisitorRetentionDays, 30);",
                 'Set(varIsHr, varContext.ishr = "true");', 'Set(varIsFinance, varContext.isfinance = "true");',
                 'Set(varIsAdministrator, varContext.isadministrator = "true");', 'Set(varIsManager, varContext.ismanager = "true" || varIsHr);',
                 "Set(varCanViewOperations, varIsHr || varIsFinance || varIsAdministrator);",
                 'Set(varActiveScreen, "Home");', "Set(varSubmitting, false);",
                 'Set(varLeaveError, ""); Set(varExpenseError, ""); Set(varNewHireError, ""); Set(varAssetError, ""); Set(varVisitorError, ""); Set(varDocError, "");',
                 "// 6. Navigation: screens a user may not use are not listed.",
                 "ClearCollect(colNavItems, Filter(Table(\n%s\n), Show));" % nav,
                 "// 7. Load collections (identical to the Refresh action).",
                 load_block())


# ------------------------------------------------------------------ presets
PRESETS = [
    ("Root", [("Fill", "varTheme.Background"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "0")]),
    ("Header", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Light"), ("Height", "56"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("LayoutGap", "varSpacing.M"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L")]),
    ("Shell", [("LayoutDirection", "LayoutDirection.Horizontal"), ("FillPortions", "1"), ("LayoutGap", "0")]),
    ("Content", [("FillPortions", "1"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.L"), ("LayoutOverflowY", "LayoutOverflow.Scroll"), ("PaddingTop", PAD), ("PaddingBottom", PAD), ("PaddingLeft", PAD), ("PaddingRight", PAD)]),
    ("Card", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Regular"), ("RadiusTopLeft", "varTheme.Radius"), ("RadiusTopRight", "varTheme.Radius"), ("RadiusBottomLeft", "varTheme.Radius"), ("RadiusBottomRight", "varTheme.Radius"), ("PaddingTop", "varSpacing.L"), ("PaddingBottom", "varSpacing.L"), ("PaddingLeft", "varSpacing.L"), ("PaddingRight", "varSpacing.L"), ("LayoutGap", "varSpacing.S"), ("LayoutDirection", "LayoutDirection.Vertical"), ("Width", "Parent.Width")]),
    ("Wrap", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.L"), ("Width", "Parent.Width")]),
    ("Row", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSpacing.S"), ("LayoutAlignItems", "LayoutAlignItems.Center")]),
    ("Field", [("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSpacing.XS")]),
    ("Label.Title", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "20"), ("Color", "varTheme.Text")]),
    ("Label.Heading", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "16"), ("Color", "varTheme.Text")]),
    ("Label.Body", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text")]),
    ("Label.ReadOnly", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Background"), ("PaddingLeft", "varSpacing.S"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("Width", "Parent.Width")]),
    ("Label.Caption", [("Font", "Font.'Segoe UI'"), ("Size", "12"), ("Color", "varTheme.Subtle")]),
    ("Label.Metric", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "28"), ("Color", "varTheme.Accent")]),
    ("Label.Status", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "12")]),
    ("Label.Error", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Danger")]),
    ("Button.Primary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Accent"), ("Color", "varTheme.Surface"), ("HoverFill", "varTheme.AccentHover"), ("PressedFill", "varTheme.AccentPressed"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Secondary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Surface"), ("Color", "varTheme.Accent"), ("BorderColor", "varTheme.Accent"), ("BorderThickness", "1"), ("HoverFill", "ColorFade(varTheme.Accent, 90%)"), ("PressedFill", "ColorFade(varTheme.Accent, 80%)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Subtle", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "RGBA(0, 0, 0, 0)"), ("Color", "varTheme.Accent"), ("BorderThickness", "0"), ("HoverFill", "ColorFade(varTheme.Accent, 90%)"), ("PressedFill", "ColorFade(varTheme.Accent, 80%)"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Danger", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Danger"), ("Color", "varTheme.Surface"), ("HoverFill", "ColorFade(varTheme.Danger, -10%)"), ("PressedFill", "ColorFade(varTheme.Danger, -20%)"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Input", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("HoverBorderColor", "varTheme.Accent"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2"), ("BorderThickness", "1"), ("Height", "If(App.Width < varBreakpointPhone, 44, 40)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Width", "Parent.Width")]),
    ("Input.Attachment", [("Width", "Parent.Width"), ("Height", "If(App.Width < varBreakpointPhone, 120, 96)")]),
    ("Input.Check", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("CheckboxBorderColor", "varTheme.StrokeAccessible"), ("CheckmarkFill", "varTheme.Surface"), ("CheckboxBackgroundFill", "If(Self.Value, varTheme.Accent, varTheme.Surface)"), ("Height", "If(App.Width < varBreakpointPhone, 56, 44)"), ("Width", "Parent.Width")]),
    ("Gallery.List", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S"), ("ShowScrollbar", "true")]),
    ("Gallery.Cards", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S")]),
    ("Nav.Side", [("Fill", "varTheme.Surface"), ("TemplatePadding", "varSpacing.S")]),
    ("Nav.Bottom", [("Fill", "varTheme.Surface"), ("Height", "56"), ("Width", "Parent.Width"), ("TemplatePadding", "varSpacing.S"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Icon.Header", [("Width", "24"), ("Height", "24")]), ("Icon.Nav", [("Width", "24"), ("Height", "24")]), ("Icon.Action", [("Width", "20"), ("Height", "20")]),
    ("Icon.Card", [("Width", "24"), ("Height", "24")]),
    ("Hidden", [("Visible", "false")]),
]
CK = {  # control type -> (Creator Kit component per the components overview, fallback). Property mappings are deliberately not stated.
    "Button": ("Button", "Native Button with adjacent `ico*` Image"),
    "Text input": ("Text box", "Native Text input"),
    "Text input (multiline)": ("Text box (multiline)", "Native Text input, Mode Multiline"),
    "Dropdown": ("Dropdown", "Native Dropdown"),
    "Combo box": ("None (native Combo box searches the directory)", "Native Combo box"),
    "Date picker": ("Date picker", "Native Date picker"),
    "Radio": ("Choice group", "Native Radio"),
    "Check box": ("Checkbox", "Native Check box"),
    "Attachments (modern)": ("None (modern Attachments control)", "Classic Attachments control copied from a form"),
    "Label": ("Label", "Native Label"),
    "Image": ("None (Fluent System Icons SVG)", "Native Icon control (`Icon.*` fallback in section 3.1)"),
    "Gallery (vertical)": ("None (native Gallery)", "Native Gallery"),
    "Gallery (horizontal)": ("None (native Gallery)", "Native Gallery"),
    "Horizontal container": ("None (native container)", "Native container"),
    "Vertical container": ("None (native container)", "Native container"),
}

PAIRS = [("Text on Background", "#242424", "#F5F5F5"), ("Text on Surface", "#242424", "#FFFFFF"), ("Subtle text on Surface", "#616161", "#FFFFFF"),
         ("Subtle text on Background", "#616161", "#F5F5F5"), ("Accent on Surface", "#0F6CBD", "#FFFFFF"), ("Surface on Accent (primary button)", "#FFFFFF", "#0F6CBD"),
         ("Surface on AccentHover", "#FFFFFF", "#115EA3"), ("Surface on AccentPressed", "#FFFFFF", "#0C3B5E"), ("Danger on Surface", "#B10E1C", "#FFFFFF"),
         ("Surface on Danger (danger button)", "#FFFFFF", "#B10E1C"), ("Success on Surface", "#107C10", "#FFFFFF"), ("Warning on Surface", "#BC4B09", "#FFFFFF"),
         ("Text on Background (read-only value)", "#242424", "#F5F5F5"), ("Accent on accent tint (selected navigation)", "#0F6CBD", "#E7F0F8"),
         ("StrokeAccessible on Surface (input border)", "#616161", "#FFFFFF")]


def _lum(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


# ------------------------------------------------------------------ emit
def resolve(formula):
    reload = load_block() + ';\nIf(IsBlank(varLoadError), Notify("Your data is up to date.", NotificationType.Success))'
    table = {"@RELOAD": reload, "@LEAVE_SUBMIT": leave_submit(), "@EXPENSE_SUBMIT": expense_submit(),
             "@CANCEL_LEAVE": cancel("Leave Requests", "EelpLeaveStatus", 'ThisItem.Status = "Submitted" || (ThisItem.Status = "Approved" && ThisItem.StartDate > varToday)', "colLeaveRequests", "leave request",
                                     '" & If(ThisItem.Status = "Approved", " Your balance will be restored within a few minutes.", "") & "'),
             "@CANCEL_CLAIM": cancel("Expense Claims", "EelpExpenseStatus", 'ThisItem.Status = "Draft" || ThisItem.Status = "Submitted"', "colExpenseClaims", "expense claim"),
             "@NEWHIRE_SUBMIT": newhire_submit(), "@SAVE_TASK": save_task(), "@ASSIGN_ASSET": assign_asset(),
             "@RETURN_ASSET": close_assignment("Returned", '"Returned on " & Text(varToday, "yyyy-mm-dd") & ". Condition: " & Coalesce(Trim(txtReturnNote_As.Text), "not stated")', "returned", "return"),
             "@LOST_ASSET": close_assignment("Lost", '"Reported lost by " & varUserEmail & " on " & Text(varToday, "yyyy-mm-dd")', "lost", "loss"),
             "@REGISTER_VISITOR": register_visitor(),
             "@VISITOR_ARRIVE": visitor_move("Checked In", [("EelpArrivalTime", "Now()", "v"), ("EelpBadgeNumber", "Trim(txtBadge_Vs.Text)", "v")], "arrived"),
             "@VISITOR_DEPART": visitor_move("Checked Out", [("EelpDepartureTime", "Now()", "v")], "departed"),
             "@DOC_SUBMIT": doc_submit()}
    return table.get(formula, formula)


def generate():
    out = []
    w = lambda s="": out.append(s)
    code = lambda s: (w("```powerfx"), w(s.strip("\n")), w("```"))
    build_screens()
    for sc in SCREENS:
        for c in sc["controls"]:
            c.props = [(p, resolve(f)) for p, f in c.props]
    variant = sel("combined (SharePoint default, Dataverse alternative)", "SharePoint", "Dataverse")
    w("# %s canvas app specification: %s build" % (APP_NAME, variant))
    w()
    w("Application: **%s** (canvas app, responsive). Generated by `tools/build.py` from `tools/schema.py`; do not edit by hand. Release %s." % (APP_NAME, SOLUTION_VERSION))
    w()
    if MODE == "ALL":
        w("This specification contains both data sources behind one `varDataSource` switch. Two single-source builds are generated from the same model: "
          "`app/app-spec-sharepoint.md` and `app/app-spec-dataverse.md`. Screens, controls, collections and validation are identical in all three; only the loader and the write formulas differ.")
    elif MODE == "SP":
        w("This build uses SharePoint Online lists only. Screens bind to collections; the loader and the write formulas use the lists in section 3.")
    else:
        w("This build uses Microsoft Dataverse tables only. Screens bind to collections; the loader and the write formulas use the tables in section 3.")
    w()
    w("## 1. Naming conventions")
    w()
    w("| Object | Convention | Example |\n|---|---|---|\n| Screen | `scr` + PascalCase | `scrManagerApprovals` |\n| Control | type prefix + PascalCase name + `_` + screen suffix | `btnLeaveSubmit_Lv` |\n"
      "| Prefixes | `con` container, `gal` gallery, `lbl` label, `txt` text input, `dd` dropdown, `dp` date picker, `cmb` combo box, `chk` check box, `att` attachments, `rdo` radio, `btn` button, `ico` Fluent icon image | `attReceipt_Ex` |\n"
      "| Screen suffixes | `Hm` Home, `Db` Operations overview, `Lv` New leave request, `Rq` My requests, `Ex` Expense claim, `Ap` Approvals, `Ob` Onboarding, `As` Assets, `Vs` Visitors, `Dc` Documents, `Ad` Administration | `galApprovals_Ap` |\n"
      "| Collection | `col` + PascalCase | `colLeaveRequests` |\n| Variable | `var` + PascalCase | `varManagerEmail` |")
    w()
    w("User-facing text: formal business English, sentence case for labels and buttons, Title Case only for list, table and screen names. Every message states what happened and what to do next. "
      "Amounts follow the currency rule: ISO 4217 code after the amount, two decimals, no decimals for IDR (`Text(Amount, If(CurrencyCode = \"IDR\", \"#,##0\", \"#,##0.00\")) & \" \" & CurrencyCode`). Dates display as `dd mmm yyyy`.")
    w()
    w("## 2. Application settings")
    w()
    w("| Setting | Value |\n|---|---|\n| Name | %s |\n| Format | Tablet, 1366 x 768 design size |\n| Scale to fit | Off |\n| Lock aspect ratio | Off |\n| Lock orientation | Off |\n"
      "| Data row limit | 2000 |\n| Formula-level error management | On |\n| Modern controls and themes | On (required for the modern Attachments control) |\n| Start screen (`App.StartScreen`) | `scrHome` |\n| Font | Segoe UI |" % APP_NAME)
    w()
    w("## 3. Data sources, flows and media")
    w()
    w("| Item | Add to the app |\n|---|---|")
    if MODE in ("ALL", "SP"):
        w("| SharePoint Online (site `%s`, example value) | %s |" % (SITE_URL_EXAMPLE, ", ".join("`%s`" % sp_list(l["title"]) for l in LISTS)))
    if MODE in ("ALL", "DV"):
        w("| Microsoft Dataverse | %s |" % ", ".join("`%s`" % dv_table(l["title"]) for l in LISTS))
    w("| Office 365 Users | `Office365Users` (manager lookup, people search) |")
    w("| Power Automate | `EELPGetUserContext`, `EELPAttachFile`, `EELPRequestAction`, `EELPSubmitDocument` (add from the Power Automate pane after importing the flows) |")
    w()
    if MODE == "ALL":
        w("Licensing consequence: the SharePoint build uses only connectors included with Microsoft 365 for the app user. Adding Dataverse tables makes the app a premium app: "
          "every user then needs a Power Apps Premium (or per-app) licence, whether or not `varDataSource` selects Dataverse. Build from `app/app-spec-sharepoint.md` when Dataverse is not licensed.")
    elif MODE == "SP":
        w("Licensing: SharePoint, Office 365 Users and Power Automate flows called from the app with standard connectors are included with Microsoft 365 licences for the app user.")
    else:
        w("Licensing: Dataverse tables make this a premium app. Every user needs a Power Apps Premium or per-app licence.")
    w()
    w("### 3.1 Fluent icon registry")
    w()
    w("The 18 icons are bundled as SVG files in `app/media/` with the exact media names below. They are EELP equivalents drawn on the Fluent 24 px Regular grid; "
      "they are not official Microsoft assets. `app/media/NOTICE.md` states their origin, the MIT licence and how to replace them with the official Microsoft Fluent UI System Icons (same file names). "
      "Import every file under Media; the native fallback applies only when SVG import is blocked by policy.")
    w()
    w("| Icon | Media name | File | Native fallback | Used for |\n|---|---|---|---|---|")
    for k, (m, fb, use) in ICONS.items():
        w("| `%s` | `%s` | `app/media/%s.svg` | `%s` | %s |" % (k, m, m, fb, use))
    w()
    w("## 4. Responsive design system")
    w()
    w("### 4.1 Breakpoints")
    w()
    w("| Breakpoint | Width | Navigation | Cards | Forms |\n|---|---|---|---|---|\n| Phone | `App.Width < varBreakpointPhone` (%d) | Bottom navigation, five primary items, 56 px | 1 column | 1 column |\n"
      "| Tablet | %d to %d | Navigation rail, icons only, 64 px | 2 columns | 2 columns |\n| Desktop | `App.Width >= varBreakpointTablet` (%d) | Navigation rail with labels, 240 px | 3 columns | 2 columns |" % (BP_PHONE, BP_PHONE, BP_TABLET - 1, BP_TABLET))
    w()
    w("### 4.2 Layout rules")
    w()
    w("- Every screen uses a **vertical container** root (`conRoot_<suffix>`) with a **horizontal container** header, a **horizontal container** shell (navigation plus content) and the phone bottom navigation. No main layout control uses X or Y.")
    w("- Content is a scrolling **vertical container**. Card groups are **horizontal containers** with `LayoutWrap = true` and a width formula per breakpoint (`COLS3`, `COLS2`).")
    w("- Padding and gaps use the 4 px grid only: 4, 8, 12, 16, 24 (`varSpacing`). Gallery columns use `WrapCount` per breakpoint.")
    w("- On phone the bottom navigation shows the five primary items; the other screens are reached from Home, section Common tasks.")
    w()
    w("`COLS3`:")
    code(COLS3)
    w("`COLS2`:")
    code(COLS2)
    w()
    w("### 4.3 Fluent design tokens")
    w()
    w("All tokens live in `varTheme` and `varSpacing` (see `App.OnStart`). No control uses a literal colour, size or spacing outside this table.")
    w()
    w("| Token | Hex | Role |\n|---|---|---|")
    for t_, h_, r_ in [("Accent", "#0F6CBD", "Brand foreground, primary button, metrics, selected navigation"), ("AccentHover", "#115EA3", "Primary button hover"),
                       ("AccentPressed", "#0C3B5E", "Pressed state and focus indicator"), ("Text", "#242424", "Primary text"), ("Subtle", "#616161", "Secondary text"),
                       ("Surface", "#FFFFFF", "Cards, header, navigation, inputs"), ("Background", "#F5F5F5", "Page background, read-only values"), ("Stroke", "#E0E0E0", "Dividers only"),
                       ("StrokeAccessible", "#616161", "Input borders (3:1 non-text contrast)"), ("Danger", "#B10E1C", "Errors, danger button"),
                       ("Success", "#107C10", "Approved, completed, paid"), ("Warning", "#BC4B09", "Submitted, due soon")]:
        w("| `%s` | `%s` | %s |" % (t_, h_, r_))
    w()
    w("| Fluent style | Size / line | Weight | Preset |\n|---|---|---|---|\n| Title 2 | 28 / 36 | Semibold | `Label.Metric` |\n| Subtitle 1 | 20 / 28 | Semibold | `Label.Title` |\n"
      "| Subtitle 2 | 16 / 22 | Semibold | `Label.Heading` |\n| Body 1 | 14 / 20 | Regular | `Label.Body`, `Label.ReadOnly`, buttons, inputs |\n| Caption 1 | 12 / 16 | Regular | `Label.Caption`, `Label.Status` |")
    w()
    w("| Token | Value |\n|---|---|\n| Spacing | `varSpacing`: XS 4, S 8, M 12, L 16, XL 24 |\n| Corner radius | 8 cards, 4 buttons and inputs |\n| Stroke width | 1 default, 2 focus |\n"
      "| Elevation | `DropShadow.Light` header, `DropShadow.Regular` cards, none for navigation and inputs |\n| Icon size | 24 px navigation, header, cards; 20 px actions |\n| Motion | `ScreenTransition.None` |")
    w()
    w("### 4.4 Component choice")
    w()
    w("The build baseline is native and modern Power Apps controls styled with the tokens above. Creator Kit components are listed only as optional alternatives by component name, "
      "taken from the Creator Kit components overview (learn.microsoft.com/power-platform/guidance/creator-kit/components). Their property names could not be confirmed against Microsoft documentation "
      "while this release was prepared, so no property mapping is given; anyone substituting a component confirms its properties in the installed Creator Kit version and repeats the visual checklist in `docs/visual-qa-checklist.md`.")
    w()
    w("| Control type | Optional Creator Kit component | Baseline |\n|---|---|---|")
    for k_, (a_, b_) in CK.items():
        w("| %s | %s | %s |" % (k_, a_, b_))
    w()
    w("### 4.5 Style presets")
    w()
    for pn, pl in PRESETS:
        w("#### Preset `%s`" % pn)
        w()
        for pp, ff in pl:
            w("- **%s**: `%s`" % (pp, ff))
        w()
    w("### 4.6 Accessibility requirements")
    w()
    w("| Requirement | Standard | Implementation |\n|---|---|---|\n| Text contrast | WCAG 2.2 AA, 4.5:1 | Ratios below, computed from the tokens |\n| Non-text contrast | WCAG 2.2 AA, 3:1 | Input borders `StrokeAccessible`; focus 2 px `AccentPressed` |\n"
      "| Touch targets | 44 x 44 px phone, 40 x 40 px otherwise | Button and input preset heights; navigation rows 48 px |\n| Keyboard | All actions by Tab, Enter, Space | Decorative icons TabIndex -1 |\n"
      "| Screen reader | `AccessibleLabel` on every interactive control | Tables per screen |\n| Colour independence | WCAG 1.4.1 | Status always shown as text |\n| Errors | WCAG 3.3.1, 3.3.3 | Inline error label plus `Notify` with the corrective action |\n| Language | Formal English | All labels and messages |")
    w()
    w("| Pair | Foreground | Background | Ratio | Requirement |\n|---|---|---|---|---|")
    for n_, f_, b_ in PAIRS:
        need = 3.0 if "border" in n_ else 4.5
        w("| %s | `%s` | `%s` | %.2f:1 | %.1f:1 |" % (n_, f_, b_, contrast(f_, b_), need))
    w()
    w("## 5. Collections")
    w()
    w("All screens bind to these collections only. Column names are identical for every data source.")
    w()
    w("| Collection | Columns |\n|---|---|")
    for c, cols in [("colLeaveRequests", "ItemId, Ref, LeaveType, StartDate, EndDate, Days, Reason, Status, Stage, ManagerEmail, DecisionComment, DecisionBy, AuditNote, ModifiedOn"),
                    ("colLeaveBalances", "ItemId, LeaveType, BalanceYear, Entitled, Used, Remaining"),
                    ("colExpenseClaims", "ItemId, Ref, Category, Amount, CurrencyCode, ExpenseDate, Notes, Status, Stage, ManagerEmail, DecisionComment, AuditNote, ModifiedOn"),
                    ("colApprovals", "ItemId, Ref, Module, SubmitterEmail, Stage, Summary, DueDate, Status"),
                    ("colMyAssets", "ItemId, AssetTag, AssetName, Category, SerialNumber, AssignedDate, ReturnDate, Status"),
                    ("colAvailableAssets", "AssetTag, AssetName, Category (administrators only)"),
                    ("colActiveAssignments", "ItemId, Ref, AssetTag, AssigneeEmail, AssignedDate (administrators only)"),
                    ("colVisitors", "ItemId, VisitorName, Company, HostEmail, VisitDate, Purpose, Status, BadgeNumber, ArrivalTime, DepartureTime"),
                    ("colNewHires", "ItemId, Ref, EmployeeName, JobTitle, Department, StartDate, ApproverEmail, Status, DecisionComment, ModifiedOn"),
                    ("colTasks", "ItemId, TaskName, RequestRef, Category, Status, DueDate"),
                    ("colDocuments", "ItemId, Title, Ref, DocumentType, Department, Version, ExpiryDate, ApproverEmail, Status, DecisionComment, ModifiedOn"),
                    ("colMatrix", "DocumentType, Department, ApproverEmail"),
                    ("colThresholds", "Code, Receipt, Finance (per-currency expense thresholds from `eelp_ExpenseThresholds`)"),
                    ("colCounters", "Name, Module, Count, Audience, RefreshedOn (operations groups only)"),
                    ("colNavItems", "Key, Label, Icon, Primary, Show"), ("colRecent", "Module, Ref, Status, ModifiedOn (built on Home OnVisible)")]:
        w("| `%s` | %s |" % (c, cols))
    w()
    w("## 6. App object")
    w()
    w("**App.OnStart**:")
    code(onstart())
    w()
    w("Approver rule: no screen has an input for a manager or approver. The leave, expense and new hire approver is `varManagerEmail` from `Office365Users.ManagerV2`, shown read-only; "
      "the document approver comes from the approval matrix, shown read-only. When no manager is recorded, submission is blocked with a message that names the Human Resources mailbox from the `eelp_HumanResourcesMailbox` environment variable. "
      "Each approval flow re-reads the manager with Get manager (V2) and stops a request whose recorded approver differs, with status Error and an audit note.")
    w()
    w("Operations overview gate: `varCanViewOperations` is set in `App.OnStart` from EELP group membership returned by `EELPGetUserContext`. The gate only hides navigation; the Operations Counters data is readable only by EELP HR, EELP Finance and EELP Administrators.")
    w()
    w("## 7. Data source")
    w()
    if MODE == "ALL":
        w("`varDataSource` in `App.OnStart` is the single switch: `\"SharePoint\"` (default) or `\"Dataverse\"`.")
        w()
        w("1. Import the Dataverse solution (`dataverse/solution/`, see `dataverse/migration-guide.md`) and migrate the data.")
        w("2. Add the Dataverse tables in section 3. Display names must match exactly.")
        w("3. Change the first statement of `App.OnStart` to `Set(varDataSource, \"Dataverse\");`, run OnStart, open Administration and confirm `Data source: Dataverse`.")
        w("4. Turn off the SharePoint flows and turn on the Dataverse flows from `flow/dataverse/` (same display names, so the app's flow calls do not change).")
        w("5. Run the acceptance tests in section 9 and publish.")
        w()
        w("For a single-source app without the unused connector, build from `app/app-spec-sharepoint.md` or `app/app-spec-dataverse.md` instead.")
    else:
        w("This build has a single data source. The combined specification `app/app-spec.md` describes the switchable build.")
    w()
    w("## 8. Screens")
    w()
    for sc in SCREENS:
        w("### 8.%d %s (`%s`)" % (sc["code"], sc["title"], sc["name"]))
        w()
        w("**Purpose:** %s" % sc["purpose"])
        w()
        w("**Fluent icon (header and navigation):** `%s` (`%s`)." % (sc["icon"], M(sc["icon"])))
        w()
        w("| Breakpoint | Behaviour |\n|---|---|\n| Phone (< %d) | %s |\n| Tablet (%d to %d) | %s |\n| Desktop (>= %d) | %s |" % (BP_PHONE, sc["bp"][0], BP_PHONE, BP_TABLET - 1, sc["bp"][1], BP_TABLET, sc["bp"][2]))
        w()
        w("**%s.OnVisible**" % sc["name"])
        code(sc["onvisible"])
        w()
        w("**Controls** (create in this order; parents first; Horizontal container and Vertical container are the layout primitives):")
        w()
        w("| # | Control | Type | Parent | Preset | Layout notes | Fluent icon (native fallback) |\n|---|---|---|---|---|---|---|")
        for i_, c in enumerate(sc["controls"], 1):
            ic = "`%s` (`%s`)" % (c.icon, ICONS[c.icon][1]) if c.icon in ICONS else (c.icon or "")
            w("| %d | `%s` | %s | `%s` | %s | %s | %s |" % (i_, c.name, c.type, c.parent, "`%s`" % c.preset if c.preset else "", c.layout, ic))
        w()
        w("**Component choice** (baseline control and optional Creator Kit component):")
        w()
        w("| Control | Optional Creator Kit component | Baseline |\n|---|---|---|")
        for c in sc["controls"]:
            if c.type in CK:
                w("| `%s` | %s | %s |" % (c.name, CK[c.type][0], CK[c.type][1]))
        w()
        w("**Accessibility**:")
        w()
        w("| Order | Control | AccessibleLabel | TabIndex | Minimum target |\n|---|---|---|---|---|")
        caps = {c.name[6:]: dict(c.props)["Text"].strip('"') for c in sc["controls"] if c.name.startswith("lblCap")}
        order = 0
        for c in sc["controls"]:
            pre = re.match(r"[a-z]+", c.name).group(0)
            if pre == "ico":
                w("| - | `%s` | none (decorative) | -1 | not focusable |" % c.name)
            elif pre == "btn" and dict(c.props).get("Visible") == "false":
                continue
            elif pre == "btn":
                order += 1
                w("| %d | `%s` | %s | 0 | 44 x 44 phone, 40 x 40 otherwise |" % (order, c.name, dict(c.props)["Text"]))
            elif pre in ("dd", "dp", "txt", "rdo", "cmb", "chk", "att"):
                order += 1
                key = c.parent[6:] if c.parent.startswith("conFld") else None
                lab = caps.get(key) or {"rdoType_Rq": "Request type", "ddTaskStatus_Ob": "Task status", "txtReturnNote_As": "Condition on return",
                                        "txtBadge_Vs": "Badge number", "chkPrivacy_Vs": "Visitor privacy notice received"}.get(c.name, c.name)
                w("| %d | `%s` | \"%s\" | 0 | 44 x 44 phone, 40 x 40 otherwise |" % (order, c.name, lab.split(":")[0].split(" (")[0].replace('" & ', "").replace(' & "', "")))
            elif pre == "gal":
                order += 1
                lab = "Primary navigation" if "Nav" in c.name else re.sub(r"(?<!^)([A-Z])", r" \1", c.name[3:].split("_")[0]).lower().capitalize() + " list"
                w("| %d | `%s` | \"%s\" | 0 | template row at least 48 high |" % (order, c.name, lab))
        w()
        w("Focus order follows the order column, matching the visual reading order. The visible focus indicator is the 2 px `AccentPressed` border from the presets.")
        w()
        w("**Properties**")
        w()
        for c in sc["controls"]:
            if not c.props:
                continue
            w("#### `%s` (%s)" % (c.name, c.type))
            w()
            for pn_, pf in c.props:
                w("**%s**" % pn_)
                code(pf)
            w()
    w("## 9. Acceptance tests")
    w()
    w("| # | Test | Expected result |\n|---|---|---|")
    tests = [
        ("Sign in as a user whose manager is not recorded in the directory and open New leave request.", "Submit is disabled and the message names the Human Resources mailbox. No input for a manager exists on any screen."),
        ("Resize the window below %d px, between %d and %d px, and above %d px." % (BP_PHONE, BP_PHONE, BP_TABLET - 1, BP_TABLET), "Bottom navigation, icon rail and labelled rail appear in turn; cards use 1, 2 and 3 columns."),
        ("Submit leave longer than the available balance.", "A warning states the available working days; nothing is saved."),
        ("Submit a valid leave request with a PDF.", "The request is Submitted, the PDF is attached, and the directory manager receives an approval in Outlook and Teams."),
        ("Submit an expense claim above the receipt threshold without a receipt.", "A warning requires a receipt; nothing is saved."),
        ("Attach a file with a .exe extension.", "A warning requires PDF, JPG or PNG; the flow also refuses the file if the app check is bypassed."),
        ("Submit a claim above the Finance threshold and approve it as the manager.", "A second approval goes to the Finance approvers; the claim stays Submitted with stage Finance review."),
        ("Cancel an approved leave request that starts in the future.", "Status Cancelled; a Reversal entry is posted and the balance is restored."),
        ("Open Approvals as a manager with pending tasks.", "The list shows module, reference, stage and escalation date; Open Approvals launches the approvals center."),
        ("Sign in as a member of EELP Employees only.", "Operations overview and Administration are not in the navigation; opening the screen by deep link returns to Home."),
        ("Sign in as EELP Finance.", "Operations overview shows only Finance counters."),
        ("Register a visitor for another host.", "Status Submitted; the host receives an approval; after approval the status is Expected."),
        ("As reception, record arrival without a badge number.", "A warning asks for the badge number."),
        ("Submit a document whose type and department have no matrix rule.", "A warning asks Human Resources to add a rule; nothing is saved."),
        ("Record an asset return as an administrator.", "The assignment is Returned; within minutes the asset is Available."),
        ("Disconnect the data source and select Refresh.", "An error notification asks the user to retry and names the EELP Administrators group; Administration shows the error text."),
    ]
    if MODE == "ALL":
        tests.append(("Switch `varDataSource` to `\"Dataverse\"` after migration and repeat tests 1 to 15.", "Identical behaviour."))
    for i_, (a, b) in enumerate(tests, 1):
        w("| %d | %s | %s |" % (i_, a, b))
    w()
    w("## 10. Notification catalogue")
    w()
    w("All messages use `Notify`: success with `NotificationType.Success`, validation with `NotificationType.Warning`, failures with `NotificationType.Error` and the instruction to retry or contact the EELP Administrators group. "
      "Every write and every load is wrapped in `IfError`.")
    w()
    w("## 11. Known limits")
    w()
    w("- Delegation: collections load at most the data row limit (2000 rows) per source for the signed-in user.")
    w("- Working days exclude weekends but not public holidays.")
    w("- Requesters create items but cannot edit them. Submission and cancellation go through the `EELPRequestAction` flow, which checks ownership and the allowed status change.")
    w("- The modern Attachments control limits the number of files (`MaxAttachments`). Its size-limit and file-type property names were not confirmed; the app checks the file extension and the `EELP Attach File` flow enforces type and size on the server.")
    w("- Formulas have been checked by `tests/validate.py` for names, brackets and structure, not executed in Power Apps Studio.")
    w("")
    return "\n".join(out)


def build_all(out):
    global MODE
    os.makedirs(os.path.join(out, "app"), exist_ok=True)
    for mode, fn in (("ALL", "app-spec.md"), ("SP", "app-spec-sharepoint.md"), ("DV", "app-spec-dataverse.md")):
        MODE = mode
        text = generate()
        with open(os.path.join(out, "app", fn), "w", encoding="utf-8") as fh:
            fh.write(text)
    MODE = "ALL"
