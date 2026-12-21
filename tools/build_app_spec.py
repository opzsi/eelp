import os
import re
from schema import *
from appdata import load_block, Src, rec

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LOAD = load_block()
out = []


def w(s=""):
    out.append(s)


def code(s):
    w("```powerfx")
    w(s.strip("\n"))
    w("```")


def prop(name, formula):
    w("**%s**" % name)
    code(formula)


# ------------------------------------------------------------------ registry
ICONS = {  # Fluent System Icons (24 Regular): Fluent name -> (media name, native fallback)
    "Board": ("ic_board_24_regular", "Icon.Waffle"),
    "Home": ("ic_home_24_regular", "Icon.Home"),
    "CalendarAdd": ("ic_calendar_add_24_regular", "Icon.AddDocument"),
    "DocumentBulletList": ("ic_document_bullet_list_24_regular", "Icon.DetailList"),
    "Money": ("ic_money_24_regular", "Icon.Money"),
    "CheckmarkCircle": ("ic_checkmark_circle_24_regular", "Icon.CheckBadge"),
    "ArrowSync": ("ic_arrow_sync_24_regular", "Icon.Reload"),
    "Send": ("ic_send_24_regular", "Icon.Send"),
    "ArrowReset": ("ic_arrow_reset_24_regular", "Icon.Undo"),
    "Dismiss": ("ic_dismiss_24_regular", "Icon.Cancel"),
    "DismissCircle": ("ic_dismiss_circle_24_regular", "Icon.CancelBadge"),
    "CalendarCancel": ("ic_calendar_cancel_24_regular", "Icon.Cancel"),
    "Laptop": ("ic_laptop_24_regular", "Icon.Devices"),
    "People": ("ic_people_24_regular", "Icon.People"),
    "Document": ("ic_document_24_regular", "Icon.Page"),
    "PersonAdd": ("ic_person_add_24_regular", "Icon.AddUser"),
    "Warning": ("ic_warning_24_regular", "Icon.Warning"),
    "Checkmark": ("ic_checkmark_24_regular", "Icon.Check"),
}
M = lambda n: ICONS[n][0]

PHONE, TABLET = "App.Width < varBpPhone", "App.Width >= varBpTablet"
COLS3 = "With({n: If(App.Width >= varBpTablet, 3, App.Width >= varBpPhone, 2, 1)}, RoundDown((Parent.Width - varSp.L * (n - 1)) / n, 0))"
COLS2 = "With({n: If(App.Width >= varBpTablet, 2, 1)}, RoundDown((Parent.Width - varSp.L * (n - 1)) / n, 0))"
WRAP3 = "If(App.Width >= varBpTablet, 3, App.Width >= varBpPhone, 2, 1)"
PAD = "If(App.Width < varBpPhone, varSp.M, varSp.XL)"

# ------------------------------------------------------------------ data helpers
def sp_patch_new(title, pairs):
    parts = []
    for f, e, kind in pairs:
        c = sp_col(title, f)
        parts.append("%s: %s" % (c, "{Value: %s}" % e if kind == "c" else e))
    return "Patch(%s, Defaults(%s), {%s})" % (sp_list(title), sp_list(title), ", ".join(parts))


def dv_patch_new(title, pairs):
    parts = []
    T = dv_table(title)
    for f, e, kind in pairs:
        c = dv_col(title, f)
        parts.append("%s: %s" % (c, "LookUp(Choices([@%s].%s), Value = %s)" % (T, c, e) if kind == "c" else e))
    return "Patch(%s, Defaults(%s), {%s})" % (T, T, ", ".join(parts))


def sp_patch_existing(title, idexpr, pairs):
    parts = ["%s: %s" % (sp_col(title, f), "{Value: %s}" % e if k == "c" else e) for f, e, k in pairs]
    return "Patch(%s, LookUp(%s, ID = Value(%s)), {%s})" % (sp_list(title), sp_list(title), idexpr, ", ".join(parts))


def dv_patch_existing(title, idexpr, pairs):
    T = dv_table(title)
    parts = []
    for f, e, k in pairs:
        c = dv_col(title, f)
        parts.append("%s: %s" % (c, "LookUp(Choices([@%s].%s), Value = %s)" % (T, c, e) if k == "c" else e))
    return "Patch(%s, LookUp(%s, %s = GUID(%s)), {%s})" % (T, T, dv_id(title), idexpr, ", ".join(parts))


def status_read(title, field, idexpr):
    sp = "LookUp(%s, ID = Value(%s)).%s.Value" % (sp_list(title), idexpr, sp_col(title, field))
    dv = "Text(LookUp(%s, %s = GUID(%s)).%s)" % (dv_table(title), dv_id(title), idexpr, dv_col(title, field))
    return sp, dv


# ------------------------------------------------------------------ spec blocks
LEAVE_PAIRS = [("Title", "varRef", "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpLeaveType", "ddLeaveType_Lv.Selected.Value", "c"),
               ("EelpLeaveStart", "dpLeaveStart_Lv.SelectedDate", "v"), ("EelpLeaveEnd", "dpLeaveEnd_Lv.SelectedDate", "v"), ("EelpDays", "varLeaveDays", "v"),
               ("EelpReason", "Trim(txtLeaveReason_Lv.Text)", "v"), ("EelpLeaveStatus", '"Pending"', "c"),
               ("EelpManagerEmail", "Lower(Trim(txtLeaveManager_Lv.Text))", "v"), ("EelpFlowStage", '"None"', "c")]
EXP_PAIRS = [("Title", "varRef", "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpExpenseCategory", "ddExpenseCategory_Ex.Selected.Value", "c"),
             ("EelpAmount", "Value(txtExpenseAmount_Ex.Text)", "v"), ("EelpCurrencyCode", "ddExpenseCurrency_Ex.Selected.Value", "c"),
             ("EelpExpenseDate", "dpExpenseDate_Ex.SelectedDate", "v"), ("EelpExpenseNotes", "Trim(txtExpenseNotes_Ex.Text)", "v"),
             ("EelpExpenseStatus", '"Submitted"', "c"), ("EelpManagerEmail", "Lower(Trim(txtExpenseManager_Ex.Text))", "v"), ("EelpFlowStage", '"None"', "c")]


def pk(title):  # primary key expression of saved record
    return ".ID", ".%s" % dv_id(title)


def lines(*ls):
    return "\n".join(ls)


def leave_submit():
    sp = sp_patch_new("Leave Requests", LEAVE_PAIRS)
    dv = dv_patch_new("Leave Requests", LEAVE_PAIRS)
    return lines(
        'Set(varLeaveError, If(',
        '  IsBlank(ddLeaveType_Lv.Selected.Value), "Select a leave type.",',
        '  IsBlank(dpLeaveStart_Lv.SelectedDate) || IsBlank(dpLeaveEnd_Lv.SelectedDate), "Select a start date and an end date.",',
        '  dpLeaveEnd_Lv.SelectedDate < dpLeaveStart_Lv.SelectedDate, "The end date must not precede the start date.",',
        '  dpLeaveStart_Lv.SelectedDate < varToday, "The start date must not be in the past.",',
        '  varLeaveDays < 1, "The selected period contains no working days.",',
        '  !("@" in txtLeaveManager_Lv.Text) || Len(Trim(txtLeaveManager_Lv.Text)) < 5, "Enter the email address of the approving manager.",',
        '  Lower(Trim(txtLeaveManager_Lv.Text)) = varUserEmail, "You cannot select yourself as the approving manager.",',
        '  varLeaveOverlap, "The selected period overlaps an existing pending or approved leave request.",',
        '  ddLeaveType_Lv.Selected.Value <> "Unpaid" && varLeaveDays > varLeaveAvailable, "The available balance is insufficient. Available: " & Text(varLeaveAvailable) & " working days.",',
        '  ""));',
        'If(',
        '  !IsBlank(varLeaveError),',
        '  Notify(varLeaveError, NotificationType.Warning),',
        '  Set(varSubmitting, true);',
        '  Set(varRef, "LV-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(100, 999)));',
        '  IfError(',
        '    If(',
        '      varDataSource = "SharePoint",',
        '      Set(varSavedId, Text(%s.ID)),' % sp,
        '      Set(varSavedId, Text(%s.%s))' % (dv, dv_id("Leave Requests")),
        '    );',
        '    Collect(colLeaveRequests, {ItemId: varSavedId, Ref: varRef, EmployeeEmail: varUserEmail, LeaveType: ddLeaveType_Lv.Selected.Value, StartDate: dpLeaveStart_Lv.SelectedDate, EndDate: dpLeaveEnd_Lv.SelectedDate, Days: varLeaveDays, Reason: Trim(txtLeaveReason_Lv.Text), Status: "Pending", ManagerEmail: Lower(Trim(txtLeaveManager_Lv.Text)), ManagerComment: "", ModifiedOn: Now()});',
        '    Notify("Leave request " & varRef & " was submitted for approval.", NotificationType.Success);',
        '    Navigate(scrMyRequests, ScreenTransition.None),',
        '    Notify("The leave request could not be submitted. " & FirstError.Message, NotificationType.Error)',
        '  );',
        '  Set(varSubmitting, false)',
        ')')


def expense_submit():
    sp = sp_patch_new("Expense Claims", EXP_PAIRS)
    dv = dv_patch_new("Expense Claims", EXP_PAIRS)
    return lines(
        'Set(varExpenseError, If(',
        '  IsBlank(ddExpenseCategory_Ex.Selected.Value), "Select an expense category.",',
        '  !IsNumeric(txtExpenseAmount_Ex.Text), "Enter the amount as a number.",',
        '  Value(txtExpenseAmount_Ex.Text) <= 0 || Value(txtExpenseAmount_Ex.Text) > 1000000000, "The amount must be greater than zero and not exceed 1,000,000,000.",',
        '  IsBlank(dpExpenseDate_Ex.SelectedDate), "Select the expense date.",',
        '  dpExpenseDate_Ex.SelectedDate > varToday, "The expense date must not be in the future.",',
        '  dpExpenseDate_Ex.SelectedDate < DateAdd(varToday, -90, TimeUnit.Days), "Claims older than 90 days cannot be submitted.",',
        '  Len(Trim(txtExpenseNotes_Ex.Text)) < 10, "Provide a business justification of at least 10 characters.",',
        '  !("@" in txtExpenseManager_Ex.Text) || Len(Trim(txtExpenseManager_Ex.Text)) < 5, "Enter the email address of the approving manager.",',
        '  Lower(Trim(txtExpenseManager_Ex.Text)) = varUserEmail, "You cannot select yourself as the approving manager.",',
        '  CountRows(Filter(colExpenseClaims, EmployeeEmail = varUserEmail && Category = ddExpenseCategory_Ex.Selected.Value && Amount = Value(txtExpenseAmount_Ex.Text) && ExpenseDate = dpExpenseDate_Ex.SelectedDate && Status <> "Rejected")) > 0, "A claim with the same category, amount and date already exists.",',
        '  ""));',
        'If(',
        '  !IsBlank(varExpenseError),',
        '  Notify(varExpenseError, NotificationType.Warning),',
        '  Set(varSubmitting, true);',
        '  Set(varRef, "EX-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(100, 999)));',
        '  IfError(',
        '    If(',
        '      varDataSource = "SharePoint",',
        '      Set(varSavedId, Text(%s.ID)),' % sp,
        '      Set(varSavedId, Text(%s.%s))' % (dv, dv_id("Expense Claims")),
        '    );',
        '    Collect(colExpenseClaims, {ItemId: varSavedId, Ref: varRef, EmployeeEmail: varUserEmail, Category: ddExpenseCategory_Ex.Selected.Value, Amount: Value(txtExpenseAmount_Ex.Text), CurrencyCode: ddExpenseCurrency_Ex.Selected.Value, ExpenseDate: dpExpenseDate_Ex.SelectedDate, Notes: Trim(txtExpenseNotes_Ex.Text), Status: "Submitted", ManagerEmail: Lower(Trim(txtExpenseManager_Ex.Text)), ManagerComment: "", ModifiedOn: Now()});',
        '    Notify("Expense claim " & varRef & " was submitted for approval.", NotificationType.Success);',
        '    Navigate(scrMyRequests, ScreenTransition.None),',
        '    Notify("The expense claim could not be submitted. " & FirstError.Message, NotificationType.Error)',
        '  );',
        '  Set(varSubmitting, false)',
        ')')


def cancel_leave():
    r_sp, r_dv = status_read("Leave Requests", "EelpLeaveStatus", "ThisItem.ItemId")
    p_sp = sp_patch_existing("Leave Requests", "ThisItem.ItemId", [("EelpLeaveStatus", '"Cancelled"', "c")])
    p_dv = dv_patch_existing("Leave Requests", "ThisItem.ItemId", [("EelpLeaveStatus", '"Cancelled"', "c")])
    return lines(
        'Set(varCurrentStatus, If(varDataSource = "SharePoint", %s, %s));' % (r_sp, r_dv),
        'If(',
        '  varCurrentStatus <> "Pending",',
        '  Notify("The request can no longer be cancelled. Current status: " & varCurrentStatus & ".", NotificationType.Warning),',
        '  IfError(',
        '    If(varDataSource = "SharePoint", %s, %s);' % (p_sp, p_dv),
        '    UpdateIf(colLeaveRequests, ItemId = ThisItem.ItemId, {Status: "Cancelled", ModifiedOn: Now()});',
        '    Notify("Leave request " & ThisItem.Ref & " was cancelled.", NotificationType.Success),',
        '    Notify("The leave request could not be cancelled. " & FirstError.Message, NotificationType.Error)',
        '  )',
        ')')


def decide():
    lsp, ldv = status_read("Leave Requests", "EelpLeaveStatus", "varSelApproval.ItemId")
    esp, edv = status_read("Expense Claims", "EelpExpenseStatus", "varSelApproval.ItemId")
    cm = "Trim(txtApprovalComment_Ap.Text)"
    lp = [("EelpLeaveStatus", "varDecision", "c"), ("EelpManagerComment", cm, "v")]
    ep = [("EelpExpenseStatus", "varDecision", "c"), ("EelpManagerComment", cm, "v")]
    return lines(
        'Set(varSelApproval, galApprovals_Ap.Selected);',
        'If(',
        '  IsBlank(varSelApproval.ItemId),',
        '  Notify("Select a request before recording a decision.", NotificationType.Warning),',
        '  varDecision = "Rejected" && Len(Trim(txtApprovalComment_Ap.Text)) = 0,',
        '  Notify("A comment is required when rejecting a request.", NotificationType.Warning),',
        '  Set(varDeciding, true);',
        '  Set(varCurrentStatus, If(',
        '    varDataSource = "SharePoint",',
        '    If(varSelApproval.Source = "Leave", %s, %s),' % (lsp, esp),
        '    If(varSelApproval.Source = "Leave", %s, %s)' % (ldv, edv),
        '  ));',
        '  If(',
        '    varCurrentStatus <> varSelApproval.Status,',
        '    Notify("This request was already processed. Current status: " & varCurrentStatus & ".", NotificationType.Warning);',
        '    RemoveIf(colApprovals, Source = varSelApproval.Source && ItemId = varSelApproval.ItemId),',
        '    IfError(',
        '      If(',
        '        varDataSource = "SharePoint",',
        '        If(varSelApproval.Source = "Leave", %s, %s),' % (sp_patch_existing("Leave Requests", "varSelApproval.ItemId", lp), sp_patch_existing("Expense Claims", "varSelApproval.ItemId", ep)),
        '        If(varSelApproval.Source = "Leave", %s, %s)' % (dv_patch_existing("Leave Requests", "varSelApproval.ItemId", lp), dv_patch_existing("Expense Claims", "varSelApproval.ItemId", ep)),
        '      );',
        '      If(',
        '        varSelApproval.Source = "Leave",',
        '        UpdateIf(colLeaveRequests, ItemId = varSelApproval.ItemId, {Status: varDecision, ManagerComment: Trim(txtApprovalComment_Ap.Text), ModifiedOn: Now()}),',
        '        UpdateIf(colExpenseClaims, ItemId = varSelApproval.ItemId, {Status: varDecision, ManagerComment: Trim(txtApprovalComment_Ap.Text), ModifiedOn: Now()})',
        '      );',
        '      RemoveIf(colApprovals, Source = varSelApproval.Source && ItemId = varSelApproval.ItemId);',
        '      Reset(txtApprovalComment_Ap);',
        '      Notify("The request " & varSelApproval.Ref & " was recorded as " & Lower(varDecision) & ".", NotificationType.Success),',
        '      Notify("The decision could not be recorded. " & FirstError.Message, NotificationType.Error)',
        '    )',
        '  );',
        '  Set(varDeciding, false)',
        ')')


def onstart():
    return lines(
        '// 1. Data source switch. Single configuration point: "SharePoint" (default) or "Dataverse".',
        'Set(varDataSource, "SharePoint");',
        '// 2. Responsive breakpoints (pixels).',
        'Set(varBpPhone, 640);',
        'Set(varBpTablet, 1024);',
        '// 3. Fluent design tokens: 4 px spacing grid and one accent colour.',
        'Set(varSp, {XS: 4, S: 8, M: 12, L: 16, XL: 24});',
        'Set(varTheme, {Accent: ColorValue("#0F6CBD"), AccentHover: ColorValue("#115EA3"), AccentPressed: ColorValue("#0C3B5E"), Text: ColorValue("#242424"), Subtle: ColorValue("#616161"), Surface: ColorValue("#FFFFFF"), Background: ColorValue("#F5F5F5"), Stroke: ColorValue("#E0E0E0"), StrokeAccessible: ColorValue("#616161"), Danger: ColorValue("#B10E1C"), Success: ColorValue("#107C10"), Warning: ColorValue("#BC4B09"), Radius: 8, RadiusSmall: 4});',
        '// 4. User context.',
        'Set(varUserEmail, Lower(User().Email));',
        'Set(varUserName, User().FullName);',
        'Set(varToday, Today());',
        'Set(varManagerEmail, Coalesce(Lower(IfError(Office365Users.ManagerV2(User().Email).mail, "")), ""));',
        'Set(varActiveScreen, "Home");',
        'Set(varSubmitting, false);',
        'Set(varDeciding, false);',
        'Set(varLeaveError, "");',
        'Set(varExpenseError, "");',
        '// 5. Navigation model used by the responsive navigation galleries.',
        'ClearCollect(colNavItems, Table(',
        '  {Key: "Dashboard", Label: "Dashboard", Icon: %s},' % M("Board"),
        '  {Key: "Home", Label: "Home", Icon: %s},' % M("Home"),
        '  {Key: "NewLeave", Label: "New Leave Request", Icon: %s},' % M("CalendarAdd"),
        '  {Key: "MyRequests", Label: "My Requests", Icon: %s},' % M("DocumentBulletList"),
        '  {Key: "Expense", Label: "Expense Claim", Icon: %s},' % M("Money"),
        '  {Key: "Approvals", Label: "Manager Approvals", Icon: %s}' % M("CheckmarkCircle"),
        '));',
        '// 6. Load collections from the selected data source (identical to the Reload actions).',
        LOAD)


NAV = lambda g: ('Switch(%s.Selected.Key,\n  "Dashboard", Navigate(scrDashboard, ScreenTransition.None),\n  "Home", Navigate(scrHome, ScreenTransition.None),\n'
                 '  "NewLeave", Navigate(scrNewLeave, ScreenTransition.None),\n  "MyRequests", Navigate(scrMyRequests, ScreenTransition.None),\n'
                 '  "Expense", Navigate(scrExpense, ScreenTransition.None),\n  "Approvals", Navigate(scrManagerApprovals, ScreenTransition.None)\n)' % g)

RELOAD = LOAD + ';\nIf(IsBlank(varLoadError) || varLoadError = "", Notify("The application data was refreshed from " & varDataSource & ".", NotificationType.Success))'

# ------------------------------------------------------------------ control model
class Ctl:
    def __init__(self, name, typ, parent, preset="", layout="", icon="", props=None):
        self.name, self.type, self.parent, self.preset, self.layout, self.icon, self.props = name, typ, parent, preset, layout, icon, props or []


SCREENS = []


def screen(code_, name, title, suffix, icon, purpose, onvisible, mobile, tablet, desktop, controls, startprops=None):
    SCREENS.append(dict(code=code_, name=name, title=title, s=suffix, icon=icon, purpose=purpose, onvisible=onvisible, bp=(mobile, tablet, desktop), controls=controls))


def shell(s, title_key, icon, body):
    """Standard responsive shell for a screen suffix; body = list of Ctl placed in conContent_<s>."""
    c = []
    c.append(Ctl("conRoot_" + s, "Vertical container", "Screen", "Root", "X 0, Y 0, Width Parent.Width, Height Parent.Height, no absolute children"))
    c.append(Ctl("conHeader_" + s, "Horizontal container", "conRoot_" + s, "Header", "Height 56, fills width", ""))
    c.append(Ctl("icoHeader_" + s, "Image", "conHeader_" + s, "Icon.Header", "24 x 24", icon, [("Image", M(icon))]))
    c.append(Ctl("lblTitle_" + s, "Label", "conHeader_" + s, "Label.Title", "FillPortions 1", "", [("Text", '"%s"' % title_key)]))
    c.append(Ctl("lblSource_" + s, "Label", "conHeader_" + s, "Label.Badge", "Hidden on phone", "", [("Text", '"Data source: " & varDataSource'), ("Visible", "App.Width >= varBpPhone")]))
    c.append(Ctl("conShell_" + s, "Horizontal container", "conRoot_" + s, "Shell", "FillPortions 1"))
    c.append(Ctl("galSideNav_" + s, "Gallery (vertical)", "conShell_" + s, "Nav.Side", "Width 240 desktop, 64 tablet, hidden phone", "",
                 [("Items", "colNavItems"), ("Visible", "App.Width >= varBpPhone"), ("Width", "If(App.Width >= varBpTablet, 240, 64)"),
                  ("TemplateSize", "48"), ("OnSelect", NAV("galSideNav_" + s))]))
    c.append(Ctl("icoNavItem_" + s, "Image", "galSideNav_" + s, "Icon.Nav", "24 x 24, template child", "navigation items", [("Image", "ThisItem.Icon")]))
    c.append(Ctl("lblNavItem_" + s, "Label", "galSideNav_" + s, "Label.Body", "Visible on desktop only", "", [("Text", "ThisItem.Label"), ("Visible", "App.Width >= varBpTablet")]))
    c.append(Ctl("conContent_" + s, "Vertical container", "conShell_" + s, "Content", "FillPortions 1, vertical scroll"))
    c += body
    c.append(Ctl("galBottomNav_" + s, "Gallery (horizontal)", "conRoot_" + s, "Nav.Bottom", "Height 56, phone only", "",
                 [("Items", "colNavItems"), ("Visible", "App.Width < varBpPhone"), ("TemplateSize", "Parent.Width / CountRows(colNavItems)"), ("OnSelect", NAV("galBottomNav_" + s))]))
    c.append(Ctl("icoBottomItem_" + s, "Image", "galBottomNav_" + s, "Icon.Nav", "24 x 24, centred, template child", "navigation items", [("Image", "ThisItem.Icon")]))
    return c


def card(name, parent, width_formula=None, extra=""):
    props = [("Width", width_formula)] if width_formula else []
    return Ctl(name, "Vertical container", parent, "Card", extra, "", props)


def action(key, s, icon, text, onselect, parent, preset="Button.Primary", extra_props=None, vis=None):
    props = [("Text", '"%s"' % text), ("OnSelect", onselect)] + (extra_props or [])
    if vis:
        props.append(("Visible", vis))
    return [Ctl("ico%s_%s" % (key, s), "Image", parent, "Icon.Action", "20 x 20, OnSelect selects the button", icon, [("Image", M(icon)), ("OnSelect", "Select(btn%s_%s)" % (key, s))] + ([("Visible", vis)] if vis else [])),
            Ctl("btn%s_%s" % (key, s), "Button", parent, preset, "Height per preset", "", props)]


def field(fkey, s, caption, ctl, parent_con, width=COLS2):
    return [Ctl("conFld%s_%s" % (fkey, s), "Vertical container", parent_con, "Field", "", "", [("Width", width)]),
            Ctl("lblCap%s_%s" % (fkey, s), "Label", "conFld%s_%s" % (fkey, s), "Label.Caption", "", "", [("Text", '"%s"' % caption)]),
            ctl]


# ================= Dashboard
db = []
db.append(Ctl("lblIntro_Db", "Label", "conContent_Db", "Label.Body", "Full width", "", [("Text", '"Summary of your onboarding, leave, asset, visitor, expense and document activity. Source: " & varDataSource & ". Last refreshed: " & If(IsBlank(varLastLoaded), "not yet", Text(varLastLoaded, "dd mmm yyyy hh:mm"))')]))
db.append(Ctl("conActions_Db", "Horizontal container", "conContent_Db", "Row", "Wraps on phone"))
db += action("DashReload", "Db", "ArrowSync", "Refresh data", RELOAD, "conActions_Db", "Button.Secondary")
db.append(Ctl("conKpi_Db", "Horizontal container", "conContent_Db", "Wrap", "LayoutWrap true, gap 16"))
KPI = [("Onboarding", "PersonAdd", "Open onboarding items", 'Text(CountRows(Filter(colNewHires, Status = "Submitted")) + CountRows(Filter(colOnboardingTasks, State <> "Done")))'),
       ("Leave", "CalendarAdd", "Pending leave requests", 'Text(CountRows(Filter(colLeaveRequests, EmployeeEmail = varUserEmail && Status = "Pending")))'),
       ("Assets", "Laptop", "Assets assigned to you", 'Text(CountRows(Filter(colAssets, Status = "Active")))'),
       ("Visitors", "People", "Upcoming visitors", 'Text(CountRows(Filter(colVisitors, VisitDate >= varToday && Status = "Expected")))'),
       ("Expense", "Money", "Expense claims awaiting decision", 'Text(CountRows(Filter(colExpenseClaims, EmployeeEmail = varUserEmail && Status = "Submitted")))'),
       ("Documents", "Document", "Documents pending approval", 'Text(CountRows(Filter(colDocumentApprovals, Status = "Pending")))')]
for k, ic, cap, val in KPI:
    db.append(card("conCard%s_Db" % k, "conKpi_Db", COLS3, "Height 120"))
    db.append(Ctl("ico%sCard_Db" % k, "Image", "conCard%s_Db" % k, "Icon.Card", "24 x 24", ic, [("Image", M(ic))]))
    db.append(Ctl("lbl%sValue_Db" % k, "Label", "conCard%s_Db" % k, "Label.Metric", "", "", [("Text", val)]))
    db.append(Ctl("lbl%sCaption_Db" % k, "Label", "conCard%s_Db" % k, "Label.Caption", "", "", [("Text", '"%s"' % cap)]))
db.append(Ctl("conPanels_Db", "Horizontal container", "conContent_Db", "Wrap", "LayoutWrap true, gap 16"))
db.append(card("conPending_Db", "conPanels_Db", COLS2))
db.append(Ctl("lblPendingTitle_Db", "Label", "conPending_Db", "Label.Heading", "", "", [("Text", '"Pending approvals (" & CountRows(colApprovals) & ")"')]))
db.append(Ctl("galPending_Db", "Gallery (vertical)", "conPending_Db", "Gallery.List", "Height 280 phone, 320 otherwise", "",
              [("Items", 'FirstN(SortByColumns(colApprovals, "Ref", SortOrder.Ascending), 6)'), ("Height", "If(App.Width < varBpPhone, 280, 320)"), ("TemplateSize", "72"), ("OnSelect", "Navigate(scrManagerApprovals, ScreenTransition.None)")]))
db.append(Ctl("icoPendingSource_Db", "Image", "galPending_Db", "Icon.Row", "24 x 24, template child", "Calendar and money icons by source", [("Image", 'If(ThisItem.Source = "Leave", %s, %s)' % (M("CalendarAdd"), M("Money")))]))
db.append(Ctl("lblPendingRef_Db", "Label", "galPending_Db", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.Requester')]))
db.append(Ctl("lblPendingSummary_Db", "Label", "galPending_Db", "Label.Caption", "template child", "", [("Text", "ThisItem.Summary")]))
db.append(Ctl("lblPendingEmpty_Db", "Label", "conPending_Db", "Label.Caption", "", "", [("Text", '"No requests are awaiting your decision."'), ("Visible", "CountRows(colApprovals) = 0")]))
for key, title, coll in [("Leave", "Leave requests by status", "colChartLeave"), ("Expense", "Expense claims by status", "colChartExpense")]:
    db.append(card("conChart%s_Db" % key, "conPanels_Db", COLS2))
    db.append(Ctl("lblChart%sTitle_Db" % key, "Label", "conChart%s_Db" % key, "Label.Heading", "", "", [("Text", '"%s"' % title)]))
    db.append(Ctl("galChart%s_Db" % key, "Gallery (vertical)", "conChart%s_Db" % key, "Gallery.Chart", "Height 168", "", [("Items", coll), ("TemplateSize", "40")]))
    db.append(Ctl("lblBar%sLabel_Db" % key, "Label", "galChart%s_Db" % key, "Label.Caption", "Width 96, template child", "", [("Text", "ThisItem.Label")]))
    db.append(Ctl("recBar%s_Db" % key, "Rectangle", "galChart%s_Db" % key, "Bar", "Height 16, rounded", "", [("Width", "Max(4, (Parent.TemplateWidth - 160) * ThisItem.Count / Max(1, Max(%s, Count)))" % coll)]))
    db.append(Ctl("lblBar%sValue_Db" % key, "Label", "galChart%s_Db" % key, "Label.Caption", "Width 48, template child", "", [("Text", "Text(ThisItem.Count)")]))
db.append(card("conRecent_Db", "conPanels_Db", COLS2))
db.append(Ctl("lblRecentTitle_Db", "Label", "conRecent_Db", "Label.Heading", "", "", [("Text", '"Recent activity"')]))
db.append(Ctl("galRecent_Db", "Gallery (vertical)", "conRecent_Db", "Gallery.List", "Height 320", "", [("Items", "FirstN(SortByColumns(colRecentItems, \"ModifiedOn\", SortOrder.Descending), 8)"), ("TemplateSize", "64")]))
db.append(Ctl("icoRecent_Db", "Image", "galRecent_Db", "Icon.Row", "24 x 24, template child", "icon by module", [("Image", "ThisItem.Icon")]))
db.append(Ctl("lblRecentTitleItem_Db", "Label", "galRecent_Db", "Label.Body", "template child", "", [("Text", 'ThisItem.Module & ": " & ThisItem.Title')]))
db.append(Ctl("lblRecentDetail_Db", "Label", "galRecent_Db", "Label.Caption", "template child", "", [("Text", 'ThisItem.Detail & " | " & Text(ThisItem.ModifiedOn, "dd mmm yyyy hh:mm")')]))
db.append(Ctl("lblRecentEmpty_Db", "Label", "conRecent_Db", "Label.Caption", "", "", [("Text", '"No recent activity is available."'), ("Visible", "CountRows(colRecentItems) = 0")]))

DB_ONVISIBLE = lines(
    'Set(varActiveScreen, "Dashboard");',
    'Set(varToday, Today());',
    'ClearCollect(colChartLeave, ForAll(Table({Label: "Pending"}, {Label: "Approved"}, {Label: "Rejected"}, {Label: "Cancelled"}) As st, {Label: st.Label, Count: CountRows(Filter(colLeaveRequests, EmployeeEmail = varUserEmail && Status = st.Label))}));',
    'ClearCollect(colChartExpense, ForAll(Table({Label: "Submitted"}, {Label: "Approved"}, {Label: "Rejected"}, {Label: "Paid"}) As st, {Label: st.Label, Count: CountRows(Filter(colExpenseClaims, EmployeeEmail = varUserEmail && Status = st.Label))}));',
    'Clear(colRecentItems);',
    'Collect(colRecentItems, ForAll(colLeaveRequests As r, {Module: "Leave", Icon: %s, Title: r.Ref, Detail: r.LeaveType & " leave, " & r.Status, ModifiedOn: r.ModifiedOn}));' % M("CalendarAdd"),
    'Collect(colRecentItems, ForAll(colExpenseClaims As r, {Module: "Expense", Icon: %s, Title: r.Ref, Detail: r.Category & ", " & r.Status, ModifiedOn: r.ModifiedOn}));' % M("Money"),
    'Collect(colRecentItems, ForAll(colNewHires As r, {Module: "Onboarding", Icon: %s, Title: r.Ref, Detail: r.EmployeeName & ", " & r.Status, ModifiedOn: r.ModifiedOn}));' % M("PersonAdd"),
    'Collect(colRecentItems, ForAll(colDocumentApprovals As r, {Module: "Document", Icon: %s, Title: r.Ref, Detail: r.DocumentType & ", " & r.Status, ModifiedOn: r.ModifiedOn}))' % M("Document"))

screen(1, "scrDashboard", "Dashboard", "Db", "Board",
       "Module summary cards, pending approvals, recent activity and status charts for the signed-in user. Reads collections only.", DB_ONVISIBLE,
       "Single column. Cards and panels stack at full width. Bottom navigation visible. Header shows icon and title only.",
       "Two card columns, two panel columns where width allows. Navigation rail (icons only, 64 px).",
       "Three card columns, two panel columns. Navigation rail with labels (240 px).",
       shell("Db", "Dashboard", "Board", db))

# ================= Home
hm = []
hm.append(Ctl("lblGreeting_Hm", "Label", "conContent_Hm", "Label.Heading", "Full width", "", [("Text", '"Welcome, " & varUserName')]))
hm.append(Ctl("lblStatus_Hm", "Label", "conContent_Hm", "Label.Caption", "Full width", "", [("Text", '"Data source: " & varDataSource & ". Last refreshed: " & If(IsBlank(varLastLoaded), "not yet", Text(varLastLoaded, "dd mmm yyyy hh:mm"))')]))
hm.append(Ctl("lblLoadError_Hm", "Label", "conContent_Hm", "Label.Error", "Full width", "Warning", [("Text", "varLoadError"), ("Visible", '!IsBlank(varLoadError) && varLoadError <> ""')]))
hm.append(Ctl("conActions_Hm", "Horizontal container", "conContent_Hm", "Row", "LayoutWrap true, gap 8"))
hm += action("HomeLeave", "Hm", "CalendarAdd", "New leave request", "Navigate(scrNewLeave, ScreenTransition.None)", "conActions_Hm")
hm += action("HomeExpense", "Hm", "Money", "Submit expense claim", "Navigate(scrExpense, ScreenTransition.None)", "conActions_Hm", "Button.Secondary")
hm += action("HomeApprovals", "Hm", "CheckmarkCircle", "Manager approvals", "Navigate(scrManagerApprovals, ScreenTransition.None)", "conActions_Hm", "Button.Secondary", vis="CountRows(colApprovals) > 0")
hm += action("HomeReload", "Hm", "ArrowSync", "Refresh data", RELOAD, "conActions_Hm", "Button.Secondary")
hm.append(Ctl("conPanels_Hm", "Horizontal container", "conContent_Hm", "Wrap", "LayoutWrap true, gap 16"))
hm.append(card("conBalances_Hm", "conPanels_Hm", COLS3))
hm.append(Ctl("lblBalancesTitle_Hm", "Label", "conBalances_Hm", "Label.Heading", "", "", [("Text", '"Leave balances " & Year(varToday)')]))
hm.append(Ctl("galBalances_Hm", "Gallery (vertical)", "conBalances_Hm", "Gallery.List", "Height 240", "", [("Items", "Filter(colLeaveBalances, BalanceYear = Year(varToday))"), ("TemplateSize", "56")]))
hm.append(Ctl("lblBalanceType_Hm", "Label", "galBalances_Hm", "Label.Body", "template child", "", [("Text", "ThisItem.LeaveType")]))
hm.append(Ctl("lblBalanceValue_Hm", "Label", "galBalances_Hm", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.Remaining) & " of " & Text(ThisItem.Entitled) & " working days remaining"')]))
hm.append(card("conAssets_Hm", "conPanels_Hm", COLS3))
hm.append(Ctl("lblAssetsTitle_Hm", "Label", "conAssets_Hm", "Label.Heading", "", "Laptop", [("Text", '"Assigned assets"')]))
hm.append(Ctl("galAssets_Hm", "Gallery (vertical)", "conAssets_Hm", "Gallery.List", "Height 240", "", [("Items", 'Filter(colAssets, Status = "Active")'), ("TemplateSize", "64")]))
hm.append(Ctl("lblAssetName_Hm", "Label", "galAssets_Hm", "Label.Body", "template child", "", [("Text", 'ThisItem.AssetName & " (" & ThisItem.AssetTag & ")"')]))
hm.append(Ctl("lblAssetDetail_Hm", "Label", "galAssets_Hm", "Label.Caption", "template child", "", [("Text", 'ThisItem.Category & " | Assigned " & Text(ThisItem.AssignedDate, "dd mmm yyyy")')]))
hm.append(card("conVisitors_Hm", "conPanels_Hm", COLS3))
hm.append(Ctl("lblVisitorsTitle_Hm", "Label", "conVisitors_Hm", "Label.Heading", "", "People", [("Text", '"Upcoming visitors"')]))
hm.append(Ctl("galVisitors_Hm", "Gallery (vertical)", "conVisitors_Hm", "Gallery.List", "Height 240", "", [("Items", 'SortByColumns(Filter(colVisitors, VisitDate >= varToday && Status = "Expected"), "VisitDate", SortOrder.Ascending)'), ("TemplateSize", "64")]))
hm.append(Ctl("lblVisitorName_Hm", "Label", "galVisitors_Hm", "Label.Body", "template child", "", [("Text", 'ThisItem.VisitorName & ", " & ThisItem.Company')]))
hm.append(Ctl("lblVisitorDetail_Hm", "Label", "galVisitors_Hm", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.VisitDate, "dd mmm yyyy") & " | " & ThisItem.Purpose')]))
screen(2, "scrHome", "Home", "Hm", "Home", "Landing screen: quick actions, leave balances, assigned assets and upcoming visitors.",
       'Set(varActiveScreen, "Home");\nSet(varToday, Today())',
       "Single column; action buttons wrap one per row; panels stack.", "Two panel columns; actions in one wrapped row.", "Three panel columns; actions in one row.",
       shell("Hm", "Home", "Home", hm))

# ================= New Leave
lv = []
lv.append(card("conForm_Lv", "conContent_Lv", None, "Wraps fields"))
lv.append(Ctl("lblFormTitle_Lv", "Label", "conForm_Lv", "Label.Heading", "", "", [("Text", '"New leave request"')]))
lv.append(Ctl("conFields_Lv", "Horizontal container", "conForm_Lv", "Wrap", "LayoutWrap true, gap 16"))
lv += field("Type", "Lv", "Leave type", Ctl("ddLeaveType_Lv", "Dropdown", "conFldType_Lv", "Input", "Height per preset", "", [
    ("Items", '["Annual", "Sick", "Unpaid", "Maternity", "Other"]'), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
lv += field("Manager", "Lv", "Approving manager email", Ctl("txtLeaveManager_Lv", "Text input", "conFldManager_Lv", "Input", "Height per preset", "", [
    ("Default", "varManagerEmail"), ("HintText", '"Email address of the approving manager"')]), "conFields_Lv")
lv += field("Start", "Lv", "Start date", Ctl("dpLeaveStart_Lv", "Date picker", "conFldStart_Lv", "Input", "Height per preset", "", [
    ("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 2"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
lv += field("End", "Lv", "End date", Ctl("dpLeaveEnd_Lv", "Date picker", "conFldEnd_Lv", "Input", "Height per preset", "", [
    ("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 2"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
lv += field("Reason", "Lv", "Reason (optional)", Ctl("txtLeaveReason_Lv", "Text input (multiline)", "conFldReason_Lv", "Input", "Height 96, Mode Multiline", "", [
    ("HintText", '"Provide context for the approving manager"')]), "conFields_Lv", "Parent.Width")
lv.append(Ctl("lblLeaveSummary_Lv", "Label", "conForm_Lv", "Label.Body", "Full width", "", [("Text", '"Working days: " & Text(varLeaveDays) & ". Available balance after pending requests: " & If(ddLeaveType_Lv.Selected.Value = "Unpaid", "not applicable", Text(varLeaveAvailable) & " days") & "."')]))
lv.append(Ctl("lblLeaveError_Lv", "Label", "conForm_Lv", "Label.Error", "Full width", "Warning", [("Text", "varLeaveError"), ("Visible", '!IsBlank(varLeaveError) && varLeaveError <> ""')]))
lv.append(Ctl("lblOverlap_Lv", "Label", "conForm_Lv", "Label.Error", "Full width", "Warning", [("Text", '"The selected period overlaps an existing request."'), ("Visible", "varLeaveOverlap")]))
lv.append(Ctl("conButtons_Lv", "Horizontal container", "conForm_Lv", "Row", "LayoutWrap true, gap 8"))
lv += action("LeaveSubmit", "Lv", "Send", "Submit request", leave_submit(), "conButtons_Lv", extra_props=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
lv += action("LeaveReset", "Lv", "ArrowReset", "Reset form", "Reset(ddLeaveType_Lv); Reset(dpLeaveStart_Lv); Reset(dpLeaveEnd_Lv); Reset(txtLeaveReason_Lv); Reset(txtLeaveManager_Lv); Set(varLeaveError, \"\"); Select(btnLeaveRecalc_Lv)", "conButtons_Lv", "Button.Secondary")
lv.append(Ctl("btnLeaveRecalc_Lv", "Button", "conForm_Lv", "Hidden", "Visible false; recalculates live summary", "", [("Visible", "false"), ("OnSelect", lines(
    'Set(varLeaveDays, CountRows(Filter(ForAll(Sequence(Max(0, DateDiff(dpLeaveStart_Lv.SelectedDate, dpLeaveEnd_Lv.SelectedDate, TimeUnit.Days) + 1), 0) As sq, {D: DateAdd(dpLeaveStart_Lv.SelectedDate, sq.Value, TimeUnit.Days)}), Weekday(D, StartOfWeek.Monday) <= 5)));',
    'Set(varLeaveAvailable, Coalesce(LookUp(colLeaveBalances, LeaveType = ddLeaveType_Lv.Selected.Value && BalanceYear = Year(dpLeaveStart_Lv.SelectedDate)).Remaining, 0) - Sum(Filter(colLeaveRequests, EmployeeEmail = varUserEmail && LeaveType = ddLeaveType_Lv.Selected.Value && Status = "Pending" && Year(StartDate) = Year(dpLeaveStart_Lv.SelectedDate)), Days));',
    'Set(varLeaveOverlap, CountRows(Filter(colLeaveRequests, EmployeeEmail = varUserEmail && (Status = "Pending" || Status = "Approved") && StartDate <= dpLeaveEnd_Lv.SelectedDate && EndDate >= dpLeaveStart_Lv.SelectedDate)) > 0)'))]))
lv.append(card("conBalances_Lv", "conContent_Lv", None))
lv.append(Ctl("lblBalancesTitle_Lv", "Label", "conBalances_Lv", "Label.Heading", "", "", [("Text", '"Leave balances " & Year(varToday)')]))
lv.append(Ctl("galBalances_Lv", "Gallery (vertical)", "conBalances_Lv", "Gallery.List", "Height 200", "", [("Items", "Filter(colLeaveBalances, BalanceYear = Year(varToday))"), ("TemplateSize", "48"), ("WrapCount", WRAP3)]))
lv.append(Ctl("lblBalanceItem_Lv", "Label", "galBalances_Lv", "Label.Body", "template child", "", [("Text", 'ThisItem.LeaveType & ": " & Text(ThisItem.Remaining) & " of " & Text(ThisItem.Entitled) & " working days remaining"')]))
screen(3, "scrNewLeave", "New Leave Request", "Lv", "CalendarAdd", "Leave request form with working-day calculation, balance check, overlap check and submission to the selected data source.",
       lines('Set(varActiveScreen, "NewLeave");', 'Set(varToday, Today());', 'Set(varLeaveError, "");', 
             'Reset(ddLeaveType_Lv);', 'Reset(dpLeaveStart_Lv);', 'Reset(dpLeaveEnd_Lv);', 'Reset(txtLeaveReason_Lv);', 'Reset(txtLeaveManager_Lv);', 'Select(btnLeaveRecalc_Lv)'),
       "Form fields stack one per row; buttons wrap; balances gallery uses one column.", "Fields in two columns; balances in two columns.", "Fields in two columns inside a card; balances in three columns.",
       shell("Lv", "New Leave Request", "CalendarAdd", lv))

# ================= My Requests
rq = []
rq.append(Ctl("rdoType_Rq", "Radio", "conContent_Rq", "Input", "Horizontal layout on tablet and desktop", "", [("Items", '["Leave requests", "Expense claims"]'), ("Layout", "If(App.Width < varBpPhone, Layout.Vertical, Layout.Horizontal)")]))
rq.append(card("conLeave_Rq", "conContent_Rq", None, 'Visible when rdoType_Rq.Selected.Value = "Leave requests"'))
rq[-1].props.append(("Visible", 'rdoType_Rq.Selected.Value = "Leave requests"'))
rq.append(Ctl("lblLeaveTitle_Rq", "Label", "conLeave_Rq", "Label.Heading", "", "", [("Text", '"Leave requests"')]))
rq.append(Ctl("galLeave_Rq", "Gallery (vertical)", "conLeave_Rq", "Gallery.List", "Height 420", "", [
    ("Items", 'SortByColumns(Filter(colLeaveRequests, EmployeeEmail = varUserEmail), "StartDate", SortOrder.Descending)'), ("TemplateSize", "96"), ("WrapCount", "If(App.Width >= varBpTablet, 2, 1)")]))
rq.append(Ctl("lblLeaveRef_Rq", "Label", "galLeave_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.LeaveType')]))
rq.append(Ctl("lblLeaveDetail_Rq", "Label", "galLeave_Rq", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.StartDate, "dd mmm yyyy") & " to " & Text(ThisItem.EndDate, "dd mmm yyyy") & " | " & Text(ThisItem.Days) & " working days"')]))
rq.append(Ctl("lblLeaveStatus_Rq", "Label", "galLeave_Rq", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", 'Switch(ThisItem.Status, "Approved", varTheme.Success, "Rejected", varTheme.Danger, "Pending", varTheme.Warning, varTheme.Subtle)')]))
rq.append(Ctl("lblLeaveComment_Rq", "Label", "galLeave_Rq", "Label.Caption", "template child", "", [("Text", 'If(IsBlank(ThisItem.ManagerComment) || ThisItem.ManagerComment = "", "", "Manager comment: " & ThisItem.ManagerComment)')]))
rq += action("CancelLeave", "Rq", "CalendarCancel", "Cancel request", cancel_leave(), "galLeave_Rq", "Button.Secondary", vis='ThisItem.Status = "Pending"')
rq.append(card("conExpense_Rq", "conContent_Rq", None))
rq[-1].props.append(("Visible", 'rdoType_Rq.Selected.Value = "Expense claims"'))
rq.append(Ctl("lblExpenseTitle_Rq", "Label", "conExpense_Rq", "Label.Heading", "", "", [("Text", '"Expense claims"')]))
rq.append(Ctl("galExpense_Rq", "Gallery (vertical)", "conExpense_Rq", "Gallery.List", "Height 420", "", [
    ("Items", 'SortByColumns(Filter(colExpenseClaims, EmployeeEmail = varUserEmail), "ExpenseDate", SortOrder.Descending)'), ("TemplateSize", "96"), ("WrapCount", "If(App.Width >= varBpTablet, 2, 1)")]))
rq.append(Ctl("lblExpenseRef_Rq", "Label", "galExpense_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.Category')]))
rq.append(Ctl("lblExpenseDetail_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.Amount, "#,##0.00") & " " & ThisItem.CurrencyCode & " | " & Text(ThisItem.ExpenseDate, "dd mmm yyyy")')]))
rq.append(Ctl("lblExpenseStatus_Rq", "Label", "galExpense_Rq", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", 'Switch(ThisItem.Status, "Approved", varTheme.Success, "Paid", varTheme.Success, "Rejected", varTheme.Danger, "Submitted", varTheme.Warning, varTheme.Subtle)')]))
rq.append(Ctl("lblExpenseComment_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", 'If(IsBlank(ThisItem.ManagerComment) || ThisItem.ManagerComment = "", "", "Manager comment: " & ThisItem.ManagerComment)')]))
screen(4, "scrMyRequests", "My Requests", "Rq", "DocumentBulletList", "Own leave requests and expense claims with status, manager comments and cancellation of pending leave.",
       'Set(varActiveScreen, "MyRequests")',
       "Radio items stacked; galleries use one column.", "Galleries use one column; radio inline.", "Galleries use two columns; radio inline.",
       shell("Rq", "My Requests", "DocumentBulletList", rq))

# ================= Expense
ex = []
ex.append(card("conForm_Ex", "conContent_Ex", None))
ex.append(Ctl("lblFormTitle_Ex", "Label", "conForm_Ex", "Label.Heading", "", "", [("Text", '"New expense claim"')]))
ex.append(Ctl("conFields_Ex", "Horizontal container", "conForm_Ex", "Wrap", "LayoutWrap true, gap 16"))
ex += field("Category", "Ex", "Expense category", Ctl("ddExpenseCategory_Ex", "Dropdown", "conFldCategory_Ex", "Input", "Height per preset", "", [("Items", '["Travel", "Meals", "Accommodation", "Equipment", "Training", "Other"]')]), "conFields_Ex")
ex += field("Manager", "Ex", "Approving manager email", Ctl("txtExpenseManager_Ex", "Text input", "conFldManager_Ex", "Input", "Height per preset", "", [("Default", "varManagerEmail"), ("HintText", '"Email address of the approving manager"')]), "conFields_Ex")
ex += field("Amount", "Ex", "Amount", Ctl("txtExpenseAmount_Ex", "Text input", "conFldAmount_Ex", "Input", "Height per preset", "", [("Format", "TextFormat.Number"), ("HintText", '"0.00"')]), "conFields_Ex")
ex += field("Currency", "Ex", "Currency", Ctl("ddExpenseCurrency_Ex", "Dropdown", "conFldCurrency_Ex", "Input", "Height per preset", "", [("Items", '["USD", "IDR", "EUR", "SGD"]')]), "conFields_Ex")
ex += field("Date", "Ex", "Expense date", Ctl("dpExpenseDate_Ex", "Date picker", "conFldDate_Ex", "Input", "Height per preset", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday) - 1"), ("EndYear", "Year(varToday)")]), "conFields_Ex")
ex += field("Notes", "Ex", "Business justification", Ctl("txtExpenseNotes_Ex", "Text input (multiline)", "conFldNotes_Ex", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Describe the business purpose of this expense"')]), "conFields_Ex", "Parent.Width")
ex.append(Ctl("lblExpenseError_Ex", "Label", "conForm_Ex", "Label.Error", "Full width", "Warning", [("Text", "varExpenseError"), ("Visible", '!IsBlank(varExpenseError) && varExpenseError <> ""')]))
ex.append(Ctl("conButtons_Ex", "Horizontal container", "conForm_Ex", "Row", "LayoutWrap true, gap 8"))
ex += action("ExpenseSubmit", "Ex", "Send", "Submit claim", expense_submit(), "conButtons_Ex", extra_props=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
ex += action("ExpenseReset", "Ex", "ArrowReset", "Reset form", 'Reset(ddExpenseCategory_Ex); Reset(txtExpenseAmount_Ex); Reset(ddExpenseCurrency_Ex); Reset(dpExpenseDate_Ex); Reset(txtExpenseNotes_Ex); Reset(txtExpenseManager_Ex); Set(varExpenseError, "")', "conButtons_Ex", "Button.Secondary")
ex.append(card("conRecent_Ex", "conContent_Ex", None))
ex.append(Ctl("lblRecentTitle_Ex", "Label", "conRecent_Ex", "Label.Heading", "", "", [("Text", '"Recent claims"')]))
ex.append(Ctl("galRecent_Ex", "Gallery (vertical)", "conRecent_Ex", "Gallery.List", "Height 280", "", [("Items", 'FirstN(SortByColumns(Filter(colExpenseClaims, EmployeeEmail = varUserEmail), "ExpenseDate", SortOrder.Descending), 5)'), ("TemplateSize", "64"), ("WrapCount", "If(App.Width >= varBpTablet, 2, 1)")]))
ex.append(Ctl("lblRecentRef_Ex", "Label", "galRecent_Ex", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.Status')]))
ex.append(Ctl("lblRecentAmount_Ex", "Label", "galRecent_Ex", "Label.Caption", "template child", "", [("Text", 'ThisItem.Category & " | " & Text(ThisItem.Amount, "#,##0.00") & " " & ThisItem.CurrencyCode')]))
screen(5, "scrExpense", "Expense Claim", "Ex", "Money", "Expense claim form with validation, duplicate detection and submission to the selected data source.",
       lines('Set(varActiveScreen, "Expense");', 'Set(varToday, Today());', 'Set(varExpenseError, "");', 'Reset(ddExpenseCategory_Ex);', 'Reset(txtExpenseAmount_Ex);', 'Reset(ddExpenseCurrency_Ex);', 'Reset(dpExpenseDate_Ex);', 'Reset(txtExpenseNotes_Ex);', 'Reset(txtExpenseManager_Ex)'),
       "Fields stack one per row.", "Two field columns.", "Two field columns inside a card; recent claims in two columns.",
       shell("Ex", "Expense Claim", "Money", ex))

# ================= Approvals
ap = []
ap.append(Ctl("conSplit_Ap", "Horizontal container", "conContent_Ap", "Wrap", 'LayoutDirection If(App.Width >= varBpTablet, Horizontal, Vertical)', "", [("LayoutDirection", "If(App.Width >= varBpTablet, LayoutDirection.Horizontal, LayoutDirection.Vertical)")]))
ap.append(card("conList_Ap", "conSplit_Ap", None, "FillPortions 1"))
ap.append(Ctl("lblListTitle_Ap", "Label", "conList_Ap", "Label.Heading", "", "", [("Text", '"Requests awaiting your decision (" & CountRows(colApprovals) & ")"')]))
ap.append(Ctl("galApprovals_Ap", "Gallery (vertical)", "conList_Ap", "Gallery.List", "Height 360 phone, 480 otherwise", "", [("Items", 'SortByColumns(colApprovals, "Ref", SortOrder.Ascending)'), ("Height", "If(App.Width < varBpPhone, 360, 480)"), ("TemplateSize", "80")]))
ap.append(Ctl("icoApprovalSource_Ap", "Image", "galApprovals_Ap", "Icon.Row", "24 x 24, template child", "Calendar and money icons by source", [("Image", 'If(ThisItem.Source = "Leave", %s, %s)' % (M("CalendarAdd"), M("Money")))]))
ap.append(Ctl("lblApprovalRef_Ap", "Label", "galApprovals_Ap", "Label.Body", "template child", "", [("Text", 'ThisItem.Source & " | " & ThisItem.Ref')]))
ap.append(Ctl("lblApprovalRequester_Ap", "Label", "galApprovals_Ap", "Label.Caption", "template child", "", [("Text", 'ThisItem.Requester & " | " & ThisItem.Summary')]))
ap.append(Ctl("lblNoApprovals_Ap", "Label", "conList_Ap", "Label.Caption", "", "", [("Text", '"No requests are awaiting your decision."'), ("Visible", "CountRows(colApprovals) = 0")]))
ap.append(card("conDecision_Ap", "conSplit_Ap", None, "FillPortions 1"))
ap.append(Ctl("lblDecisionTitle_Ap", "Label", "conDecision_Ap", "Label.Heading", "", "", [("Text", '"Decision"')]))
ap.append(Ctl("lblDecisionSummary_Ap", "Label", "conDecision_Ap", "Label.Body", "", "", [("Text", 'If(IsBlank(galApprovals_Ap.Selected.ItemId), "Select a request from the list.", galApprovals_Ap.Selected.Ref & ": " & galApprovals_Ap.Selected.Summary)')]))
ap.append(Ctl("txtApprovalComment_Ap", "Text input (multiline)", "conDecision_Ap", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Comment (required when rejecting)"'), ("DisplayMode", "If(IsBlank(galApprovals_Ap.Selected.ItemId) || varDeciding, DisplayMode.Disabled, DisplayMode.Edit)")]))
ap.append(Ctl("conButtons_Ap", "Horizontal container", "conDecision_Ap", "Row", "LayoutWrap true, gap 8"))
ap += action("Approve", "Ap", "Checkmark", "Approve", 'Set(varDecision, "Approved");\n' + decide(), "conButtons_Ap", extra_props=[("DisplayMode", "If(IsBlank(galApprovals_Ap.Selected.ItemId) || varDeciding, DisplayMode.Disabled, DisplayMode.Edit)")])
ap += action("Reject", "Ap", "DismissCircle", "Reject", 'Set(varDecision, "Rejected");\n' + decide(), "conButtons_Ap", "Button.Danger", extra_props=[("DisplayMode", "If(IsBlank(galApprovals_Ap.Selected.ItemId) || varDeciding, DisplayMode.Disabled, DisplayMode.Edit)")])
screen(6, "scrManagerApprovals", "Manager Approvals", "Ap", "CheckmarkCircle", "Manager decisions on pending leave requests and submitted expense claims with concurrency check and mandatory rejection comment.",
       lines('Set(varActiveScreen, "Approvals");', 'Reset(txtApprovalComment_Ap)'),
       "List above decision panel (vertical layout).", "List above decision panel (vertical layout).", "List and decision panel side by side (horizontal layout).",
       shell("Ap", "Manager Approvals", "CheckmarkCircle", ap))

# ------------------------------------------------------------------ presets
PRESETS = [
    ("Root", [("Fill", "varTheme.Background"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "0")]),
    ("Header", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Light"), ("Height", "56"), ("LayoutAlignItems", "LayoutAlignItems.Center"), ("LayoutGap", "varSp.M"), ("PaddingLeft", "varSp.L"), ("PaddingRight", "varSp.L")]),
    ("Shell", [("LayoutDirection", "LayoutDirection.Horizontal"), ("FillPortions", "1"), ("LayoutGap", "0")]),
    ("Content", [("FillPortions", "1"), ("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSp.L"), ("LayoutOverflowY", "LayoutOverflow.Scroll"), ("PaddingTop", PAD), ("PaddingBottom", PAD), ("PaddingLeft", PAD), ("PaddingRight", PAD)]),
    ("Card", [("Fill", "varTheme.Surface"), ("DropShadow", "DropShadow.Regular"), ("RadiusTopLeft", "varTheme.Radius"), ("RadiusTopRight", "varTheme.Radius"), ("RadiusBottomLeft", "varTheme.Radius"), ("RadiusBottomRight", "varTheme.Radius"), ("PaddingTop", "varSp.L"), ("PaddingBottom", "varSp.L"), ("PaddingLeft", "varSp.L"), ("PaddingRight", "varSp.L"), ("LayoutGap", "varSp.S"), ("LayoutDirection", "LayoutDirection.Vertical"), ("Width", "Parent.Width")]),
    ("Wrap", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSp.L"), ("Width", "Parent.Width")]),
    ("Row", [("LayoutDirection", "LayoutDirection.Horizontal"), ("LayoutWrap", "true"), ("LayoutGap", "varSp.S"), ("LayoutAlignItems", "LayoutAlignItems.Center")]),
    ("Field", [("LayoutDirection", "LayoutDirection.Vertical"), ("LayoutGap", "varSp.XS")]),
    ("Label.Title", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "20"), ("Color", "varTheme.Text")]),
    ("Label.Heading", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "16"), ("Color", "varTheme.Text")]),
    ("Label.Body", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text")]),
    ("Label.Caption", [("Font", "Font.'Segoe UI'"), ("Size", "12"), ("Color", "varTheme.Subtle")]),
    ("Label.Metric", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "28"), ("Color", "varTheme.Accent")]),
    ("Label.Badge", [("Font", "Font.'Segoe UI'"), ("Size", "12"), ("Color", "varTheme.Accent"), ("Fill", "ColorFade(varTheme.Accent, 90%)"), ("Align", "Align.Center")]),
    ("Label.Status", [("Font", "Font.'Segoe UI'"), ("FontWeight", "FontWeight.Semibold"), ("Size", "12")]),
    ("Label.Error", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Danger")]),
    ("Button.Primary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Accent"), ("Color", "varTheme.Surface"), ("HoverFill", "varTheme.AccentHover"), ("PressedFill", "varTheme.AccentPressed"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBpPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Secondary", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Surface"), ("Color", "varTheme.Accent"), ("BorderColor", "varTheme.Accent"), ("BorderThickness", "1"), ("HoverFill", "ColorFade(varTheme.Accent, 90%)"), ("PressedFill", "ColorFade(varTheme.Accent, 80%)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBpPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Button.Danger", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Fill", "varTheme.Danger"), ("Color", "varTheme.Surface"), ("HoverFill", "ColorFade(varTheme.Danger, -10%)"), ("PressedFill", "ColorFade(varTheme.Danger, -20%)"), ("BorderThickness", "0"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Height", "If(App.Width < varBpPhone, 44, 40)"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2")]),
    ("Input", [("Font", "Font.'Segoe UI'"), ("Size", "14"), ("Color", "varTheme.Text"), ("Fill", "varTheme.Surface"), ("BorderColor", "varTheme.StrokeAccessible"), ("HoverBorderColor", "varTheme.Accent"), ("FocusedBorderColor", "varTheme.AccentPressed"), ("FocusedBorderThickness", "2"), ("BorderThickness", "1"), ("Height", "If(App.Width < varBpPhone, 44, 40)"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall"), ("Width", "Parent.Width")]),
    ("Gallery.List", [("Width", "Parent.Width"), ("TemplateFill", "varTheme.Surface"), ("TemplatePadding", "varSp.S"), ("ShowScrollbar", "true")]),
    ("Gallery.Chart", [("Width", "Parent.Width"), ("TemplateFill", "RGBA(0, 0, 0, 0)"), ("TemplatePadding", "varSp.XS")]),
    ("Bar", [("Fill", "varTheme.Accent"), ("RadiusTopLeft", "varTheme.RadiusSmall"), ("RadiusTopRight", "varTheme.RadiusSmall"), ("RadiusBottomLeft", "varTheme.RadiusSmall"), ("RadiusBottomRight", "varTheme.RadiusSmall")]),
    ("Nav.Side", [("Fill", "varTheme.Surface"), ("TemplatePadding", "varSp.S"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Nav.Bottom", [("Fill", "varTheme.Surface"), ("Height", "56"), ("Width", "Parent.Width"), ("TemplatePadding", "varSp.S"), ("TemplateFill", "RGBA(0, 0, 0, 0)")]),
    ("Icon.Header", [("Width", "24"), ("Height", "24")]), ("Icon.Nav", [("Width", "24"), ("Height", "24")]), ("Icon.Action", [("Width", "20"), ("Height", "20")]),
    ("Icon.Card", [("Width", "24"), ("Height", "24")]), ("Icon.Row", [("Width", "24"), ("Height", "24")]),
    ("Hidden", [("Visible", "false")]),
]
PRESET_NAMES = {p for p, _ in PRESETS}
for sc in SCREENS:
    for c in sc["controls"]:
        base = c.preset.split(" ")[0]
        if c.preset and base not in PRESET_NAMES:
            c.layout = (c.layout + "; " + c.preset).strip("; ")
            c.preset = ""

FLUENT_MAP = [
    ("Gallery (vertical/horizontal)", "Creator Kit: none required; use native Gallery with Fluent tokens", "Native Gallery (build baseline)"),
    ("Button", "Creator Kit Button or modern Button (Icon property takes the Fluent icon name)", "Native Button with adjacent Fluent Image icon"),
    ("Text input / Text input (multiline)", "Creator Kit TextInput or modern Text input (reads .Value instead of .Text)", "Native Text input"),
    ("Dropdown", "Creator Kit Dropdown or modern Combo box (reads .Selected.Value)", "Native Dropdown"),
    ("Date picker", "Creator Kit DatePicker or modern Date picker (SelectedDate unchanged)", "Native Date picker"),
    ("Radio", "Creator Kit ChoiceGroup or modern Radio", "Native Radio"),
    ("Label", "Creator Kit Label or modern Text", "Native Label"),
    ("Container", "Native horizontal and vertical containers (Fluent layout primitive)", "Native containers (no fallback needed)"),
]

# ------------------------------------------------------------------ emit
w("# EELP Canvas App Specification")
w()
w("Application: **EELP Employee** (canvas app, tablet format, responsive). Generated by `tools/build.py`; do not edit by hand. Reference site: `https://2s57pg.sharepoint.com/sites/EELP` (example value).")
w()
w("This document is build-ready. Every list, column, collection, control and formula uses the exact names of `template/eelp.pnp.xml` and `dataverse/tables.json`. Each formula block is copy-ready.")
w()
w("## 1. Naming conventions")
w()
w("| Object | Convention | Example |\n|---|---|---|\n| Screen | `scr` + PascalCase | `scrManagerApprovals` |\n| Control | type prefix + PascalCase name + `_` + screen suffix | `btnLeaveSubmit_Lv` |\n| Prefixes | `con` container, `gal` gallery, `lbl` label, `txt` text input, `dd` dropdown, `dp` date picker, `rdo` radio, `btn` button, `ico` Fluent icon image, `rec` rectangle | `icoLeaveSubmit_Lv` |\n| Screen suffixes | `Db` Dashboard, `Hm` Home, `Lv` New Leave Request, `Rq` My Requests, `Ex` Expense Claim, `Ap` Manager Approvals | `galApprovals_Ap` |\n| Collection | `col` + PascalCase | `colLeaveRequests` |\n| Variable | `var` + PascalCase | `varDataSource` |\n| SharePoint column | `Eelp` + PascalCase internal name | `EelpLeaveStatus` |\n| Dataverse column | `eelp_` + lowercase logical name, display name used in formulas | `'Leave Status'` |")
w()
w("## 2. Application settings")
w()
w("| Setting | Value |\n|---|---|\n| Format | Tablet, 1366 x 768 design size |\n| Scale to fit | Off |\n| Lock aspect ratio | Off |\n| Lock orientation | Off |\n| Data row limit | 2000 |\n| Formula-level error management | On |\n| Start screen (`App.StartScreen`) | `scrHome` |\n| Fluent font | Segoe UI |")
w()
w("`App.StartScreen`:")
code("scrHome")
w()
w("## 3. Data sources and media")
w()
w("Add exactly these data sources. Screens never reference them; only `App.OnStart`, the Reload actions and the submit/decision formulas do.")
w()
w("| Mode | Connector | Data sources to add |\n|---|---|---|")
w("| SharePoint (default) | SharePoint, site `https://2s57pg.sharepoint.com/sites/EELP` | " + ", ".join(sp_list(l["title"]) for l in LISTS) + " |")
w("| Dataverse (optional) | Microsoft Dataverse | " + ", ".join(dv_table(l["title"]) for l in LISTS) + " |")
w("| Both | Office 365 Users | `Office365Users` |")
w()
w("Add both connectors to the app. Unused connectors do not issue calls when `varDataSource` selects the other source. To remove the Dataverse dependency entirely for a SharePoint-only deployment, delete the `varDataSource = \"Dataverse\"` branches.")
w()
w("### 3.1 Fluent icon registry")
w()
w("Icons are **Microsoft Fluent System Icons**, size 24, style Regular (MIT licence, `github.com/microsoft/fluentui-system-icons`). Download the SVG named in the second column, and import it under Media with the exact media name shown. The native fallback applies when the SVG cannot be imported.")
w()
w("| Fluent icon | Media name | Native fallback | Used for |\n|---|---|---|---|")
USE = {"Board": "Dashboard navigation and header", "Home": "Home navigation and header", "CalendarAdd": "New leave request", "DocumentBulletList": "My requests", "Money": "Expense claim",
       "CheckmarkCircle": "Manager approvals", "ArrowSync": "Refresh data", "Send": "Submit actions", "ArrowReset": "Reset form", "Dismiss": "Dismiss", "DismissCircle": "Reject", "CalendarCancel": "Cancel leave request",
       "Laptop": "Assets", "People": "Visitors", "Document": "Documents", "PersonAdd": "Onboarding", "Warning": "Error messages", "Checkmark": "Approve"}
for k, (m, fb) in ICONS.items():
    w("| `%s` | `%s` | `%s` | %s |" % (k, m, fb, USE[k]))
w()
w("## 4. Responsive design system")
w()
w("### 4.1 Breakpoints")
w()
w("| Breakpoint | Width | Navigation | Cards | Forms |\n|---|---|---|---|---|\n| Phone | `App.Width < varBpPhone` (640) | Bottom navigation gallery, 56 px | 1 column | 1 column |\n| Tablet | 640 to 1023 | Navigation rail, icons only, 64 px | 2 columns | 2 columns |\n| Desktop | `App.Width >= varBpTablet` (1024) | Navigation rail with labels, 240 px | 3 columns | 2 columns |")
w()
w("### 4.2 Layout rules")
w()
w("- Every screen uses a **vertical container** root (`conRoot_<suffix>`) holding a **horizontal container** header, a **horizontal container** shell (navigation gallery plus content) and a phone bottom navigation. No main layout control uses X or Y.")
w("- Content is a **vertical container** with scroll. Card groups are **horizontal containers** with `LayoutWrap = true` and a width formula per breakpoint (`COLS3`, `COLS2` below).")
w("- Padding and gaps use only the 4 px grid: 4, 8, 12, 16, 24 (`varSp`).")
w("- Gallery column count uses `WrapCount` per breakpoint. Form fields change from two columns to one column through the field container `Width` formula.")
w()
w("`COLS3` (three, two or one column), used as `Width` of dashboard cards and home panels:")
code(COLS3)
w("`COLS2` (two or one column), used as `Width` of form fields and dashboard panels:")
code(COLS2)
w()

def _lum(h):
    h = h.lstrip("#")
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, bl = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl


def contrast(a, b):
    x, y = sorted([_lum(a), _lum(b)], reverse=True)
    return (x + 0.05) / (y + 0.05)


def tint(accent, t=0.9):  # ColorFade(accent, 90%) approximated as a blend with white
    a = accent.lstrip("#")
    return "#" + "".join("%02X" % round(int(a[i:i + 2], 16) * (1 - t) + 255 * t) for i in (0, 2, 4))


w("### 4.3 Fluent design tokens")
w()
w("All tokens live in `varTheme` and `varSp` (see `App.OnStart`). No control may use a literal colour, size or spacing outside this table.")
w()
w("**Colour** (Fluent 2 web light palette, one accent):")
w()
w("| Token | Hex | Role |\n|---|---|---|")
for t_, h_, r_ in [("Accent", "#0F6CBD", "Brand foreground, primary button fill, metric values, selected state"), ("AccentHover", "#115EA3", "Primary button hover"),
                   ("AccentPressed", "#0C3B5E", "Primary button pressed, focus indicator"), ("Text", "#242424", "Primary text"), ("Subtle", "#616161", "Secondary text and captions"),
                   ("Surface", "#FFFFFF", "Cards, header, navigation, inputs"), ("Background", "#F5F5F5", "Page background"), ("Stroke", "#E0E0E0", "Dividers only"),
                   ("StrokeAccessible", "#616161", "Input and control borders (3:1 minimum for non-text contrast)"), ("Danger", "#B10E1C", "Error text, reject button"),
                   ("Success", "#107C10", "Approved and paid status text"), ("Warning", "#BC4B09", "Pending status text")]:
    w("| `%s` | `%s` | %s |" % (t_, h_, r_))
w()
w("Semantic colours (Danger, Success, Warning) are used for status text and the reject button only. The accent is the single brand colour.")
w()
w("**Typography scale** (Segoe UI; sizes in pixels, line height in pixels):")
w()
w("| Fluent style | Size / line | Weight | Used by preset |\n|---|---|---|---|\n| Title 2 | 28 / 36 | Semibold | `Label.Metric` |\n| Subtitle 1 | 20 / 28 | Semibold | `Label.Title` |\n| Subtitle 2 | 16 / 22 | Semibold | `Label.Heading` |\n| Body 1 | 14 / 20 | Regular | `Label.Body`, buttons, inputs |\n| Caption 1 | 12 / 16 | Regular | `Label.Caption`, `Label.Badge`, `Label.Status` |")
w()
w("The minimum text size is 12 px. Text must remain legible when the device font size is increased; controls use flexible containers and never clip text by fixed height.")
w()
w("**Spacing, shape and elevation:**")
w()
w("| Token | Value | Notes |\n|---|---|---|\n| Spacing | `varSp`: XS 4, S 8, M 12, L 16, XL 24 | 4 px grid; no other value is used for padding or gap |\n| Corner radius | `varTheme.Radius` 8 (cards), `varTheme.RadiusSmall` 4 (buttons, inputs) | Fluent large and medium radius |\n| Stroke width | 1 (default), 2 (focus) | |\n| Elevation: header | `DropShadow.Light` | Fluent shadow 4 equivalent |\n| Elevation: card | `DropShadow.Regular` | Fluent shadow 8 equivalent |\n| Elevation: none | `DropShadow.None` | Navigation, inputs |\n| Icon size | 24 px navigation, header and cards; 20 px on actions | Fluent System Icons 24 Regular, scaled |\n| Motion | `ScreenTransition.None` | Avoids unnecessary animation |")
w()
w("### 4.4 Creator Kit and modern controls")
w()
w("Preferred component source: **Power Platform Creator Kit** Fluent components, then Microsoft modern controls, then native controls. The formulas in this document target native controls so the build has no external dependency. The tables below name the Creator Kit component for every control type and, per screen, for every control. Swapping a component changes the control type and the property names listed; collection, navigation and Patch formulas do not change.")
w()
w("Creator Kit component names are those of the Creator Kit component library (Button, Text input, Dropdown, Date picker, Choice group, Label). Property names differ between Creator Kit releases, so confirm each mapped property in the installed version before replacing a control. This mapping has not been executed in Studio.")
w()
CK = {
    "Button": ("Button", "Text -> Text; OnSelect -> OnSelect; DisplayMode -> DisplayMode; Fluent icon -> the component's icon name property (use the Fluent icon name from section 3.1)", "Native Button with adjacent `ico*` Image"),
    "Text input": ("Text input", "Default -> default value; HintText -> hint text; read the entered text from the component output used in place of `.Text`", "Native Text input"),
    "Text input (multiline)": ("Text input (multiline option)", "Same as Text input; enable the multiline option; height 96", "Native Text input, Mode Multiline"),
    "Dropdown": ("Dropdown", "Items -> options table (Key and Text columns); `.Selected.Value` -> selected key output", "Native Dropdown"),
    "Date picker": ("Date picker", "DefaultDate -> default selected date; SelectedDate -> selected date output", "Native Date picker"),
    "Radio": ("Choice group", "Items -> options; Selected output replaces `.Selected.Value`; Layout -> horizontal or vertical option", "Native Radio"),
    "Label": ("Label", "Text -> Text; weight and size from the typography scale", "Native Label"),
    "Image": ("None (Fluent System Icons SVG)", "Icons remain Image controls bound to the imported SVG media", "Native Icon control (`Icon.*` fallback in section 3.1)"),
    "Rectangle": ("None", "Bars are native rectangles driven by data", "Native Rectangle"),
    "Gallery (vertical)": ("None (native Gallery; Details list is optional for tabular data)", "Gallery stays native; template children use Creator Kit Label where preferred", "Native Gallery"),
    "Gallery (horizontal)": ("None (native Gallery)", "Phone bottom navigation stays a native Gallery; Creator Kit Nav is not suited to a bottom bar", "Native Gallery"),
    "Horizontal container": ("None (native container)", "Containers are the Fluent layout primitive", "Native container"),
    "Vertical container": ("None (native container)", "Containers are the Fluent layout primitive", "Native container"),
}
w("| Native control type | Creator Kit component | Property mapping | Fallback |\n|---|---|---|---|")
for k_, (a_, b_, c_) in CK.items():
    w("| %s | %s | %s | %s |" % (k_, a_, b_, c_))
w()
w("### 4.5 Style presets")
w()
w("Apply the preset named in each control table. Set every listed property exactly once per control.")
w()
for pn, pl in PRESETS:
    w("#### Preset `%s`" % pn)
    w()
    for pp, ff in pl:
        w("- **%s**: `%s`" % (pp, ff))
    w()
w("### 4.6 Accessibility requirements")
w()
w("| Requirement | Standard | Implementation |\n|---|---|---|\n| Text contrast | WCAG 2.2 AA, 4.5:1 | Ratios in the table below, all computed from the tokens |\n| Non-text contrast | WCAG 2.2 AA, 3:1 | Input borders use `StrokeAccessible` (6.19:1); focus indicator is 2 px `AccentPressed` |\n| Touch targets | 44 x 44 px on phone, 40 x 40 px on tablet and desktop | Button and input preset heights; navigation rows 48 px |\n| Keyboard | All actions reachable by Tab, Enter and Space | Buttons and inputs are focusable; decorative icons have TabIndex -1 |\n| Screen reader | Every interactive control has an `AccessibleLabel` | Tables per screen in section 8 |\n| Colour independence | WCAG 1.4.1 | Status is always shown as text; colour is supplementary |\n| Errors | WCAG 3.3.1, 3.3.3 | Inline error label plus `Notify`; every message states the condition and the corrective action |\n| Motion | WCAG 2.3.3 | No screen transitions |\n| Language | Formal English | All labels, messages and hints |")
w()
w("| Pair | Foreground | Background | Ratio | Requirement |\n|---|---|---|---|---|")
PAIRS = [("Text on Background", "#242424", "#F5F5F5"), ("Text on Surface", "#242424", "#FFFFFF"), ("Subtle text on Surface", "#616161", "#FFFFFF"),
         ("Subtle text on Background", "#616161", "#F5F5F5"), ("Accent on Surface", "#0F6CBD", "#FFFFFF"), ("Surface on Accent (primary button)", "#FFFFFF", "#0F6CBD"),
         ("Surface on AccentHover", "#FFFFFF", "#115EA3"), ("Surface on AccentPressed", "#FFFFFF", "#0C3B5E"), ("Danger on Surface", "#B10E1C", "#FFFFFF"),
         ("Surface on Danger (reject button)", "#FFFFFF", "#B10E1C"), ("Success on Surface", "#107C10", "#FFFFFF"), ("Warning on Surface", "#BC4B09", "#FFFFFF"),
         ("Accent on accent tint (badge)", "#0F6CBD", tint("#0F6CBD")), ("StrokeAccessible on Surface (input border)", "#616161", "#FFFFFF")]
for n_, f_, b_ in PAIRS:
    need = 3.0 if "border" in n_ else 4.5
    w("| %s | `%s` | `%s` | %.2f:1 | %.1f:1 |" % (n_, f_, b_, contrast(f_, b_), need))
w()
w("## 5. Collections")
w()
w("All screens bind to these collections only. Column names are identical for both data sources.")
w()
w("| Collection | Columns |\n|---|---|")
w("| `colLeaveRequests` | ItemId, Ref, EmployeeEmail, LeaveType, StartDate, EndDate, Days, Reason, Status, ManagerEmail, ManagerComment, ModifiedOn |")
w("| `colLeaveBalances` | ItemId, EmployeeEmail, LeaveType, BalanceYear, Entitled, Used, Remaining |")
w("| `colExpenseClaims` | ItemId, Ref, EmployeeEmail, Category, Amount, CurrencyCode, ExpenseDate, Notes, Status, ManagerEmail, ManagerComment, ModifiedOn |")
w("| `colAssets` | ItemId, AssetTag, AssetName, Category, SerialNumber, AssignedDate, Status |")
w("| `colVisitors` | ItemId, VisitorName, Company, HostEmail, VisitDate, Purpose, Status, BadgeNumber |")
w("| `colApprovals` | Source, ItemId, Ref, Requester, Summary, Status, ManagerEmail |")
w("| `colNewHires` | ItemId, Ref, EmployeeName, JobTitle, Department, StartDate, ManagerEmail, Status, ModifiedOn |")
w("| `colOnboardingTasks` | ItemId, TaskName, RequestRef, Category, State, DueDate |")
w("| `colDocumentApprovals` | ItemId, Ref, DocumentType, SubmitterEmail, ApproverEmail, Status, SubmittedDate, ModifiedOn |")
w("| `colNavItems` | Key, Label, Icon |")
w("| `colChartLeave`, `colChartExpense` | Label, Count (built on Dashboard `OnVisible`) |")
w("| `colRecentItems` | Module, Icon, Title, Detail, ModifiedOn (built on Dashboard `OnVisible`) |")
w()
w("`ItemId` is text in both sources: the SharePoint item ID (`Text(ID)`) or the Dataverse row GUID.")
w()
w("## 6. App object")
w()
w("**App.OnStart** (copy the whole block; section 6 of it is the shared loader):")
code(onstart())
w()
w("Variables used outside `OnStart`: `varActiveScreen`, `varSubmitting`, `varDeciding`, `varLeaveError`, `varExpenseError`, `varLeaveDays`, `varLeaveAvailable`, `varLeaveOverlap`, `varRef`, `varSavedId`, `varCurrentStatus`, `varDecision`, `varSelApproval`, `varLoadError`, `varLastLoaded`.")
w()
w("## 7. Data source switch (administrator procedure)")
w()
w("`varDataSource` in `App.OnStart` is the single switch. Accepted values: `\"SharePoint\"` (default) and `\"Dataverse\"`.")
w()
w("1. Create the Dataverse tables and migrate data using `dataverse/migration-guide.md`.")
w("2. In Power Apps Studio, add the Dataverse data sources listed in section 3 (the display names must match exactly).")
w("3. Edit `App.OnStart`, first statement: change `Set(varDataSource, \"SharePoint\");` to `Set(varDataSource, \"Dataverse\");`.")
w("4. Run OnStart (App, three-dot menu, Run OnStart). Confirm that the Home screen shows `Data source: Dataverse` and that collections are populated.")
w("5. Execute the acceptance tests in section 9 against Dataverse, then publish.")
w("6. Re-point the Power Automate flows (see `dataverse/migration-guide.md`, section Flows) before users submit requests, because the delivered flows trigger on SharePoint lists.")
w()
w("What does not change: all screens, controls, navigation, validation, collections and column names in collections. What changes: the data source connector, submit/decision Patch branches (already present), and the flow triggers.")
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
    w("| Breakpoint | Behaviour |\n|---|---|\n| Phone (< 640) | %s |\n| Tablet (640 to 1023) | %s |\n| Desktop (>= 1024) | %s |" % sc["bp"])
    w()
    w("**%s.OnVisible**" % sc["name"])
    code(sc["onvisible"])
    w()
    w("**Controls** (create in this order; parents must exist first):")
    w()
    w("| # | Control | Type | Parent | Preset | Layout notes | Fluent icon (native fallback) |\n|---|---|---|---|---|---|---|")
    for i, c in enumerate(sc["controls"], 1):
        ic = "`%s` (`%s`)" % (c.icon, ICONS[c.icon][1]) if c.icon in ICONS else ""
        w("| %d | `%s` | %s | `%s` | %s | %s | %s |" % (i, c.name, c.type, c.parent, ("`%s`" % c.preset) if c.preset else "", c.layout, ic or (c.icon if c.icon else "")))
    w()
    w("**Fluent component mapping** (Creator Kit component per control; native control is the build baseline):")
    w()
    w("| Control | Creator Kit component | Native fallback |\n|---|---|---|")
    for c in sc["controls"]:
        ck = CK.get(c.type)
        if ck is None:
            continue
        w("| `%s` | %s | %s |" % (c.name, ck[0], ck[2]))
    w()
    w("**Accessibility** (every interactive control; decorative icons are hidden from assistive technology):")
    w()
    w("| Order | Control | AccessibleLabel | TabIndex | Minimum target |\n|---|---|---|---|---|")
    caps = {}
    for c in sc["controls"]:
        if c.name.startswith("lblCap"):
            caps[c.name[6:]] = dict(c.props)["Text"].strip('"')
    order = 0
    for c in sc["controls"]:
        pre = re.match(r"[a-z]+", c.name).group(0)
        if pre == "ico":
            w("| - | `%s` | none (decorative) | -1 | not focusable |" % c.name)
        elif pre in ("btn",) and "Visible" in dict(c.props) and dict(c.props)["Visible"] == "false":
            continue
        elif pre == "btn":
            order += 1
            w("| %d | `%s` | %s | 0 | 44 x 44 phone, 40 x 40 otherwise |" % (order, c.name, dict(c.props)["Text"]))
        elif pre in ("dd", "dp", "txt", "rdo"):
            order += 1
            key = c.parent[6:] if c.parent.startswith("conFld") else None
            label = '"%s"' % caps[key] if key in caps else ('"Approval comment"' if c.name.startswith("txtApproval") else '"Request type"')
            w("| %d | `%s` | %s | 0 | 44 x 44 phone, 40 x 40 otherwise |" % (order, c.name, label))
        elif pre == "gal":
            order += 1
            if "Nav" in c.name:
                label = '"Primary navigation"'
            elif c.name == "galApprovals_Ap":
                label = '"Requests awaiting your decision"'
            else:
                label = '"%s list"' % re.sub(r"(?<!^)([A-Z])", r" \1", c.name[3:].split("_")[0]).lower().capitalize()
            w("| %d | `%s` | %s | 0 | template row at least 48 high |" % (order, c.name, label))
    w()
    w("Focus order follows the order column from top to bottom, matching the visual reading order; navigation galleries come first on tablet and desktop. The visible focus indicator is the 2 px `AccentPressed` border set by the presets.")
    w()
    w("**Properties**")
    w()
    for c in sc["controls"]:
        if not c.props:
            continue
        w("#### `%s` (%s)" % (c.name, c.type))
        w()
        for pn_, pf in c.props:
            prop(pn_, pf)
        w()
w("## 9. Acceptance tests")
w()
w("| # | Test | Expected result |\n|---|---|---|")
tests = [
    ("Start the app with `varDataSource = \"SharePoint\"`.", "Home shows `Data source: SharePoint`; collections hold only rows of the signed-in user or the user as manager."),
    ("Resize the window below 640 px, between 640 and 1023 px, and above 1024 px.", "Navigation changes between bottom bar, icon rail and labelled rail; cards change between 1, 2 and 3 columns."),
    ("Submit a leave request with an end date before the start date.", "A warning notification states that the end date must not precede the start date; no record is created."),
    ("Submit an Annual leave request longer than the available balance.", "A warning notification states the available working days; no record is created."),
    ("Submit a leave request that overlaps a pending request.", "A warning notification reports the overlap; no record is created."),
    ("Submit a valid leave request.", "A success notification appears, a Pending item exists in `Leave Requests`, and My Requests lists it."),
    ("As the manager, open Manager Approvals and reject without a comment.", "A warning notification requires a comment."),
    ("As the manager, approve a pending request.", "Status becomes Approved in the source, the request leaves the list, and the flow sends the employee notification."),
    ("Approve a request that another manager session already decided.", "A warning notification states the request was already processed."),
    ("Submit a duplicate expense claim.", "A warning notification reports the duplicate."),
    ("Disconnect the data source and select Refresh data.", "An error notification states that the application data could not be loaded and the error text appears on Home."),
    ("Switch `varDataSource` to `\"Dataverse\"` after migration and repeat tests 1 to 8.", "Identical behaviour."),
]
for i, (a, b) in enumerate(tests, 1):
    w("| %d | %s | %s |" % (i, a, b))
w()
w("## 10. Notification catalogue")
w()
w("All user messages use `Notify`. Success messages use `NotificationType.Success`, validation messages `NotificationType.Warning`, and failures `NotificationType.Error` followed by `FirstError.Message`. Every Patch is wrapped in `IfError`; every data refresh is wrapped in `IfError`.")
w()
w("## 11. Known limits")
w()
w("- Delegation: collections load up to the data row limit (2000). Users or managers with more rows require additional filters.")
w("- The working-day calculation excludes weekends and does not exclude public holidays.")
w("- Fluent icons are imported SVG media; Creator Kit or modern control substitution is optional and must be re-tested.")
w("- `Select` on the hidden recalculation button relies on documented Power Apps behaviour; confirm in Studio during build.")
w("- Dataverse choice columns are written with `LookUp(Choices(...))`; confirm column display names in the studio data pane after creating the tables.")
w("")
with open(os.path.join(ROOT, "app", "app-spec.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out))
