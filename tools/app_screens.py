"""Screens and controls of the app specification (build_screens), the module map (list, detail and form screen
per module) and the KPI drill-down map. Every list screen uses the operable grid of app_controls.grid."""
import app_context as appctx
from app_formulas import *
from flows_maintenance import COUNTERS

HRA = "varIsHr || varIsAdministrator"
FIN = "varIsFinance || varIsAdministrator"
OWN = "ThisItem.Owner = varUserEmail"
GO = lambda scr: "Navigate(%s, ScreenTransition.None)" % scr

# ------------------------------------------------------------------ module map: every business module has a list, a record detail and a form
MODULES = [  # module, list screen, detail screen, form screen, open control on the list, form command on the list
    ("Leave", "scrLeave", "scrRecord", "scrNewLeave", "btnOpen_Le", "btnNewLeave_Le"),
    ("Expense", "scrExpenses", "scrRecord", "scrExpense", "btnOpen_Ec", "btnNewClaim_Ec"),
    ("Onboarding", "scrOnboarding", "scrJourney", "scrNewHire", "btnJourney_Ob", "btnNewHire_Ob"),
    ("Asset", "scrAssets", "scrRecord", "scrAssetForm", "btnOpen_As", "btnAssignAsset_As"),
    ("Visitor", "scrVisitors", "scrRecord", "scrVisitorForm", "btnOpen_Vs", "btnPreRegister_Vs"),
    ("Document", "scrDocuments", "scrRecord", "scrDocumentForm", "btnOpen_Dc", "btnSubmitDocument_Dc"),
    ("Approvals", "scrManagerApprovals", "scrRecord", None, "btnOpen_Ap", None),
]
FORM_NOTE = {"Approvals": "No separate form: the decision card on the Approvals screen (approve, reject with reason, delegate) writes the Approval Queue item; the approval flows apply it."}

# ------------------------------------------------------------------ KPI drill-down: Operations Counters (tools/flows_maintenance.py COUNTERS) to filtered lists
DRILL = {  # counter name -> (target screen suffix, view, chip)
    "Leave requests awaiting decision": ("Le", "All leave", "Submitted"),
    "Leave requests needing attention": ("Le", "All leave", "Error"),
    "Balance transactions needing attention": ("Le", "Balance exceptions", "All"),
    "Onboarding requests awaiting decision": ("Ob", "All new hires", "Submitted"),
    "Onboarding tasks blocked": ("Ob", "All open tasks", "Blocked"),
    "Visitors expected": ("Vs", "All recent", "Expected"),
    "Documents awaiting decision": ("Dc", "All documents", "Submitted"),
    "Expense claims awaiting decision": ("Ec", "All claims", "Submitted"),
    "Expense claims awaiting payment": ("Ec", "All claims", "Approved"),
    "Expense claims needing attention": ("Ec", "All claims", "Error"),
    "Assets available": ("As", "Asset register", "Available"),
    "Approval tasks expired": ("Ap", "Expired approvals", "All"),
}
for _row in COUNTERS:
    if _row[1] not in DRILL:
        raise ValueError("Operations counter %r has no drill-down target in DRILL" % _row[1])
HOME_TILES = []  # (persona, caption, target suffix, view, chip), filled by build_screens; listed in the specification


def chips_of(field, extra=()):
    return [("All", "true")] + [(v, 'row.Status = "%s"' % v) for v in FIELDS[field]["c"]] + list(extra)


def nav_cmd(key, s, icon, text, target, preset="Button.Primary", vis=None):
    return action(key, s, icon, text, GO(target), "conCommand_" + s, preset, vis=vis)


def back_cmd(s):
    return action("Back", s, "ArrowLeft", "Back", "Back()", "conCommand_" + s, "Button.Command")


def list_onvisible(s, key, grids=("",)):
    return lines('Set(varActiveScreen, "%s");' % key, "Set(varToday, Today());", "Set(varPanelOpen, false);", drill_receiver(s, grids))


def build_screens():
    del SCREENS[:]
    VIEWS.clear()
    GRIDS.clear()
    del HOME_TILES[:]
    DEPTS = "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpDepartment"]["c"])

    # ================================================================== 1. Home (role-based)
    s = "Hm"
    hm = [Ctl("lblGreeting_Hm", "Label", "conContent_Hm", "Label.Display", "Full width", "", [("Text", '"Good " & If(Hour(Now()) < 12, "morning", Hour(Now()) < 17, "afternoon", "evening") & ", " & varUserName')]),
          Ctl("lblWorkloadIntro_Hm", "Label", "conContent_Hm", "Label.Body", "Full width", "",
              [("Text", '"My workload: what needs your attention today, arranged for your role. Select a figure to open the filtered list."')]),
          err_label("lblLoadError_Hm", "conContent_Hm", "varLoadError"),
          err_label("lblContextError_Hm", "conContent_Hm", "varContextError"),
          Ctl("lblNoManager_Hm", "Label", "conContent_Hm", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
          Ctl("conPersona_Hm", "Horizontal container", "conContent_Hm", "Toolbar", "Visible when the user holds more than one role", "", [("Visible", "CountRows(colPersonas) > 1")]),
          Ctl("lblPersona_Hm", "Label", "conPersona_Hm", "Label.Caption", "", "", [("Text", '"Show the home page for"')]),
          Ctl("galPersona_Hm", "Gallery (horizontal)", "conPersona_Hm", "Gallery.Chips", "Width 480", "", [("Items", "colPersonas"), ("Width", "480")], aria="Home page role"),
          Ctl("btnPersona_Hm", "Button", "galPersona_Hm", "Button.Chip", "Template child", "", [("Text", "ThisItem.Value"), ("OnSelect", "Set(varPersona, ThisItem.Value)"),
              ("Fill", "If(ThisItem.Value = varPersona, varTheme.AccentFill, varTheme.Surface)"), ("Color", "If(ThisItem.Value = varPersona, varTheme.OnAccent, varTheme.Text)")], aria="Role")]
    tiles = {
        "Employee": [("MyOpen", "TaskList", "My open requests and tasks", 'CountRows(Filter(colMyWork, Status = "Draft" || Status = "Submitted" || Kind = "Task"))', ("Mw", "Open items", "All")),
                     ("Annual", "CalendarAdd", "Annual leave days remaining", 'Coalesce(LookUp(colLeaveBalances, LeaveType = "Annual" && BalanceYear = Year(varToday)).Remaining, 0)', ("Le", "My leave", "All")),
                     ("Ack", "DocumentCheckmark", "Documents to acknowledge", 'CountRows(Filter(colMyWork, Kind = "Acknowledgement"))', ("Dc", "Policies to acknowledge", "To acknowledge")),
                     ("MyAssets", "Laptop", "Assets assigned to me", 'CountRows(Filter(colMyAssets, Status = "Active"))', ("As", "My assets", "All")),
                     ("MyVisitors", "People", "My visitors today", 'CountRows(Filter(colVisitors, VisitDate = varToday && HostEmail = varUserEmail && (Status = "Expected" || Status = "Checked In")))', ("Vs", "Today", "All"))],
        "Manager": [("Decisions", "CheckmarkCircle", "Decisions awaiting me", "CountRows(colApprovals)", ("Ap", "Awaiting my decision", "All")),
                    ("Overdue", "Clock", "Decisions overdue", "CountRows(Filter(colApprovals, DueDate < varToday))", ("Ap", "Awaiting my decision", "Overdue")),
                    ("Starting", "PersonAdd", "My new hires in preboarding", 'CountRows(Filter(colNewHires, Status = "Approved" && StartDate > varToday))', ("Ob", "My new hire requests", "Preboarding")),
                    ("MyTasks", "TaskList", "Onboarding tasks assigned to me", 'CountRows(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled"))', ("Ob", "My onboarding tasks", "All")),
                    ("Hosted", "People", "Visitors I host today", 'CountRows(Filter(colVisitors, VisitDate = varToday && HostEmail = varUserEmail))', ("Vs", "Today", "All"))],
        "Human Resources": [("HrLeave", "CalendarAdd", "Leave requests awaiting decision", 'CountRows(Filter(colOrgLeave, Status = "Submitted"))', ("Le", "All leave", "Submitted")),
                            ("HrErrors", "Warning", "Leave requests needing attention", 'CountRows(Filter(colOrgLeave, Status = "Error"))', ("Le", "All leave", "Error")),
                            ("HrStarting", "PersonAdd", "New hires in preboarding", 'CountRows(Filter(colOrgNewHires, Status = "Approved" && StartDate > varToday))', ("Ob", "All new hires", "Preboarding")),
                            ("HrBlocked", "Warning", "Onboarding tasks blocked", 'CountRows(Filter(colOrgTasks, Status = "Blocked"))', ("Ob", "All open tasks", "Blocked")),
                            ("HrOnSite", "People", "Visitors on site", 'CountRows(Filter(colVisitors, Status = "Checked In"))', ("Vs", "Today", "Checked In")),
                            ("HrExpiring", "Document", "Documents expiring within 30 days", 'CountRows(Filter(colOrgDocuments, Status = "Approved" && !IsBlank(ExpiryDate) && ExpiryDate >= varToday && ExpiryDate <= DateAdd(varToday, 30, TimeUnit.Days)))', ("Dc", "All documents", "Expiring"))],
    }
    for persona, ts in tiles.items():
        key = persona.replace(" ", "")
        hm += [Ctl("conTiles%s_Hm" % key, "Horizontal container", "conContent_Hm", "Wrap", "LayoutWrap true, gap 16", "", [("Visible", 'varPersona = "%s"' % persona)])]
        for k, ic, cap, val, (tgt, view, chip) in ts:
            HOME_TILES.append((persona, cap, tgt, view, chip))
            hm += tile(s, k, "conTiles%s_Hm" % key, ic, cap, val, drill(tgt, view, chip))
    hm += [card("conCommon_Hm", "conContent_Hm"), heading("lblCommonTitle_Hm", "conCommon_Hm", '"Common tasks"'),
           Ctl("conCommonRow_Hm", "Horizontal container", "conCommon_Hm", "Row", "LayoutWrap true, gap 8")]
    hm += action("HomeLeave", s, "CalendarAdd", "Request leave", GO("scrNewLeave"), "conCommonRow_Hm")
    hm += action("HomeExpense", s, "Money", "Claim an expense", GO("scrExpense"), "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeVisitor", s, "People", "Pre-register a visitor", GO("scrVisitorForm"), "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeDocument", s, "Document", "Send a document for approval", GO("scrDocumentForm"), "conCommonRow_Hm", "Button.Secondary")
    hm += action("HomeNewHire", s, "PersonAdd", "Request a new hire", GO("scrNewHire"), "conCommonRow_Hm", "Button.Secondary", vis="varIsManager")
    hm += action("HomeMyWork", s, "TaskList", "Open my work", GO("scrMyWork"), "conCommonRow_Hm", "Button.Secondary")
    hm += [Ctl("conPanels_Hm", "Horizontal container", "conContent_Hm", "Wrap", "LayoutWrap true, gap 16"),
           card("conBalances_Hm", "conPanels_Hm", COLS2), heading("lblBalancesTitle_Hm", "conBalances_Hm", '"Leave balances " & Text(Year(varToday))'),
           Ctl("galBalances_Hm", "Gallery (vertical)", "conBalances_Hm", "Gallery.List", "Height 224", "", [("Items", 'SortByColumns(Filter(colLeaveBalances, BalanceYear = Year(varToday)), "LeaveType", SortOrder.Ascending)'), ("TemplateSize", "56")], aria="Leave balances"),
           Ctl("lblBalanceType_Hm", "Label", "galBalances_Hm", "Label.Strong", "template child", "", [("Text", "ThisItem.LeaveType")]),
           Ctl("lblBalanceValue_Hm", "Label", "galBalances_Hm", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.Remaining) & " of " & Text(ThisItem.Entitled) & " working days remaining"')]),
           empty_label("lblBalancesEmpty_Hm", "conBalances_Hm", "No leave balance is recorded for this year. Human Resources loads balances at the start of each year.", "CountRows(Filter(colLeaveBalances, BalanceYear = Year(varToday))) = 0"),
           card("conRecent_Hm", "conPanels_Hm", COLS2), heading("lblRecentTitle_Hm", "conRecent_Hm", '"Recent requests"'),
           Ctl("galRecent_Hm", "Gallery (vertical)", "conRecent_Hm", "Gallery.List", "Height 224", "", [("Items", 'FirstN(SortByColumns(colRecent, "ModifiedOn", SortOrder.Descending), 5)'), ("TemplateSize", "64"),
               ("OnSelect", drill("Mw", "All", "All", "ThisItem.Ref"))], aria="Recent requests"),
           Ctl("lblRecentRef_Hm", "Label", "galRecent_Hm", "Label.Strong", "template child", "", [("Text", 'ThisItem.Module & " " & ThisItem.Ref')]),
           pill("lblRecentStatus_Hm", "galRecent_Hm", "ThisItem.Status"),
           empty_label("lblRecentEmpty_Hm", "conRecent_Hm", "You have no recent requests.", "CountRows(colRecent) = 0")]
    screen(1, "scrHome", "Home", s, "Home", "Role-based home (My workload) for Employee, Manager and Human Resources, chosen from EELP Get User Context: KPI tiles with drill-down to filtered lists, common tasks, leave balances and recent requests.",
           lines('Set(varActiveScreen, "Home");', "Set(varToday, Today());", MYWORK_BUILD + ";", "ClearCollect(colRecent,",
                 '  ForAll(colLeaveRequests As r, {Module: "Leave", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn}),',
                 '  ForAll(colExpenseClaims As r, {Module: "Expense", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn}),',
                 '  ForAll(colNewHires As r, {Module: "Onboarding", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn}),',
                 '  ForAll(colDocuments As r, {Module: "Document", Ref: r.Ref, Status: r.Status, ModifiedOn: r.ModifiedOn})', ")"),
           "Tiles one per row; common tasks wrap; bottom navigation.", "Tiles in two columns; icon rail.", "Tiles in four columns; labelled navigation.",
           shell(s, "Home", "Home", "Home", [], [], hm), "Home", "home")

    # ================================================================== 2. My work (unified)
    s = "Mw"
    mw = view_bar(s, [("Open items", "true"), ("All", "true")], '"Open items"')
    closed = '["Approved", "Rejected", "Completed", "Cancelled", "Paid", "Checked Out", "Returned"]'
    mw += grid(s, "", "conContent_Mw", "My work", 'If(%s, Filter(colMyWork, !(Status in %s)), colMyWork)' % (view_is(s, "Open items"), closed),
               [("Kind", "ThisItem.Kind", "120"), ("Module", "ThisItem.Module", "120"), ("Reference", "ThisItem.Ref", "200"), ("Item", "ThisItem.Title", "Parent.Width - 760"),
                ("Due", 'If(IsBlank(ThisItem.Due), "", Text(ThisItem.Due, %s))' % DATE, "120")],
               [("All", "true"), ("Requests", 'row.Kind = "Request"'), ("Tasks", 'row.Kind = "Task"'), ("Approvals", 'row.Kind = "Approval"'), ("Visitors", 'row.Kind = "Visitor"'),
                ("Assets", 'row.Kind = "Asset"'), ("Acknowledgements", 'row.Kind = "Acknowledgement"'),
                ("Overdue", '!IsBlank(row.Due) && row.Due < varToday && (row.Kind = "Task" || row.Kind = "Approval")')],
               [("Due date", "Due", True), ("Newest first", "ModifiedOn", False), ("Module", "Module", True), ("Reference", "Ref", True)], ["Ref", "Title", "Module", "Status", "Kind"], "ThisItem.Status",
               open_formula=lines('Set(varDrill, {Screen: ThisItem.Target, View: ThisItem.View, Chip: "All", Search: ThisItem.Ref});',
                                  'Switch(ThisItem.Target, %s)' % ", ".join('"%s", %s' % (t, GO(n)) for t, n in (("Le", "scrLeave"), ("Ec", "scrExpenses"), ("Ob", "scrOnboarding"), ("As", "scrAssets"),
                                                                                                           ("Vs", "scrVisitors"), ("Dc", "scrDocuments"), ("Ap", "scrManagerApprovals")))),
               bulk=[("EmailMyList", "Mail", "Email selected to me", mail_self("Mw", "EELP: my work list"), "true")], select=("ThisItem.Ref", "varUserEmail"),
               panel=False, empty=("Nothing needs your attention.", "New requests, tasks, approvals and documents to acknowledge appear here."), search_words=("reference", "item", "module"))
    screen(2, "scrMyWork", "My work", s, "TaskList", "Unified work list of the signed-in user: own requests in every module, assigned onboarding tasks, approval tasks, hosted visitors, assigned assets and documents to acknowledge. Open goes to the module list, filtered to the reference.",
           lines(list_onvisible(s, "MyWork"), MYWORK_BUILD),
           "Rows stack their fields; chips scroll.", "Grid with header; icon rail.", "Grid with header; labelled navigation.",
           shell(s, "My work", "TaskList", "MyWork", ["My work"], [], mw), "MyWork", "list")

    # ================================================================== 3. Approvals inbox
    s = "Ap"
    ap = view_bar(s, [("Awaiting my decision", "true"), ("All open approvals", HRA), ("Expired approvals", HRA)], '"Awaiting my decision"')
    src = 'Switch(ddView_Ap.Selected.Label, "All open approvals", Filter(colQueueAll, Status = "Submitted"), "Expired approvals", Filter(colQueueAll, Status = "Expired"), colApprovals)'
    ap += [Ctl("conKpi_Ap", "Horizontal container", "conContent_Ap", "Wrap", "LayoutWrap true, gap 16")]
    for k, ic, cap, val, chip in [("Waiting", "CheckmarkCircle", "Awaiting my decision", "CountRows(colApprovals)", "All"), ("Overdue", "Clock", "Overdue", "CountRows(Filter(colApprovals, DueDate < varToday))", "Overdue"),
                                  ("Today", "Clock", "Due today", "CountRows(Filter(colApprovals, DueDate = varToday))", "Due today"),
                                  ("Soon", "Clock", "Due within 2 days", "CountRows(Filter(colApprovals, DueDate > varToday && DueDate <= DateAdd(varToday, 2, TimeUnit.Days)))", "Due soon")]:
        ap += tile(s, k, "conKpi_Ap", ic, cap, val, 'Set(varView_Ap, "Awaiting my decision"); Reset(ddView_Ap); Set(varChip_Ap, "%s")' % chip)
    SEL = "galGrid_Ap.Selected"
    ap += [Ctl("lblIntro_Ap", "Label", "conContent_Ap", "Label.Caption", "Full width", "",
               [("Text", '"Decide here: select a task, then approve, reject with a reason, or delegate to a colleague; select several tasks to approve or reject them together. EELP records the decision on the Approval Queue and the approval flow applies it within 15 minutes."')])]
    ap += grid(s, "", "conContent_Ap", "Approval tasks", src,
               [("Module", "ThisItem.Module", "120"), ("Reference", "ThisItem.Ref", "200"), ("Submitted by", "ThisItem.SubmitterEmail", "220"), ("Stage", "ThisItem.Stage", "140"),
                ("Escalates on", "Text(ThisItem.DueDate, %s)" % DATE, "120")],
               [("All", "true"), ("Overdue", 'row.Status = "Submitted" && row.DueDate < varToday'), ("Due today", 'row.Status = "Submitted" && row.DueDate = varToday'),
                ("Due soon", 'row.Status = "Submitted" && row.DueDate > varToday && row.DueDate <= DateAdd(varToday, 2, TimeUnit.Days)'),
                ("On track", 'row.Status = "Submitted" && row.DueDate > DateAdd(varToday, 2, TimeUnit.Days)'),
                ("Decision pending", 'row.Status = "Submitted" && row.RequestedDecision in %s' % PENDING)] + [(m, 'row.Module = "%s"' % m) for m in ["Leave", "Expense", "Onboarding", "Document", "Visitor"]],
               [("Escalation date", "DueDate", True), ("Newest first", "CreatedOn", False), ("Module", "Module", True), ("Submitter", "SubmitterEmail", True)], ["Ref", "Module", "SubmitterEmail", "Summary", "Stage"], sla("ThisItem"),
               row_actions=action("ApproveRow", s, "Checkmark", "Approve", "@QD_APPROVE_ROW", "galGrid_Ap", "Button.Secondary",
                                  extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CAN_DECIDE % (("ThisItem",) * 4)),
               bulk=[("BulkApprove", "Checkmark", "Approve selected", "@QD_BULK_APPROVE", "true"),
                     ("BulkReject", "DismissCircle", "Reject selected", "@QD_BULK_REJECT", "true"),
                     ("BulkDelegate", "PersonAdd", "Delegate selected", "@QD_BULK_DELEGATE", "true"),
                     ("EmailRequesters", "Mail", "Email selected submitters", mail_selected("Ap", "EELP approval"), "true")],
               bulk_extra=[Ctl("txtBulkReason_Ap", "Text input", "conBulk_Ap", "Input.Compact", "Width 280; reason for Reject selected", "",
                               [("HintText", '"Reason for rejection (sent to every requester)"'), ("MaxLength", "1000"), ("Width", "280")], aria="Reason for rejecting the selected tasks"),
                           Ctl("cmbBulkDelegate_Ap", "Combo box", "conBulk_Ap", "Input.Compact", "Width 240; colleague for Delegate selected", "",
                               [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: true}).value"), ("SearchFields", '["DisplayName", "Mail"]'),
                                ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true"), ("Width", "240")], aria="Delegate the selected tasks to")],
               select=("ThisItem.Ref", "ThisItem.SubmitterEmail"), open_formula=open_record("Approval"), select_only=True,
               empty=("Nothing is waiting for your decision.", "Approval tasks assigned to you appear here with their escalation date."), search_words=("reference", "module", "submitter", "summary"))
    can_sel = CAN_DECIDE % ((SEL,) * 4)
    ap += [card("conDecision_Ap", "conContent_Ap", None, "Full width; shown when a task is selected", "!IsBlank(%s)" % SEL),
           heading("lblDecisionTitle_Ap", "conDecision_Ap", '"Decision on " & %s.Module & " " & %s.Ref' % (SEL, SEL), "CheckmarkCircle"),
           Ctl("lblDecisionSummary_Ap", "Label", "conDecision_Ap", "Label.Body", "Full width", "", [("Text", '%s.Summary & " | Submitted by " & %s.SubmitterEmail & " | Escalates on " & Text(%s.DueDate, %s)' % (SEL, SEL, SEL, DATE))]),
           pill("lblDecisionSla_Ap", "conDecision_Ap", sla(SEL)),
           Ctl("lblDecisionState_Ap", "Label", "conDecision_Ap", "Label.Caption", "Full width; explains why no decision is possible", "",
               [("Text", 'If(%s.Status <> "Submitted", "This task is closed: " & %s.Status & ".", %s.RequestedDecision in %s, "A " & Lower(%s.RequestedDecision) & " decision is recorded and is being applied.", "Only the assigned approver or delegate, EELP HR or EELP Administrators can decide on this task.")' % (SEL, SEL, SEL, PENDING, SEL)),
                ("Visible", "!" + can_sel)]),
           Ctl("conDecisionFields_Ap", "Horizontal container", "conDecision_Ap", "Wrap", "LayoutWrap true, gap 16", "", [("Visible", can_sel)])]
    ap += field("Reason", s, "Decision comment (required to reject; sent to the requester)", Ctl("txtReason_Ap", "Text input (multiline)", "conFldReason_Ap", "Input", "Height 96, Mode Multiline", "",
                [("HintText", '"Reason or remark for the requester"'), ("MaxLength", "1000"), ("Mode", "TextMode.MultiLine")]), "conDecisionFields_Ap")
    ap += field("Delegate", s, "Delegate to (search the company directory)", Ctl("cmbDelegate_Ap", "Combo box", "conFldDelegate_Ap", "Input", "Search the company directory", "",
                [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: true}).value"), ("SearchFields", '["DisplayName", "Mail"]'),
                 ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true")]), "conDecisionFields_Ap")
    ap += [Ctl("conDecisionButtons_Ap", "Horizontal container", "conDecision_Ap", "Row", "LayoutWrap true, gap 8", "", [("Visible", can_sel)])]
    dm = [("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")]
    ap += action("Approve", s, "Checkmark", "Approve", "@QD_APPROVE", "conDecisionButtons_Ap", "Button.Primary", extra=dm)
    ap += action("Reject", s, "DismissCircle", "Reject", "@QD_REJECT", "conDecisionButtons_Ap", "Button.Danger", extra=dm)
    ap += action("Delegate", s, "PersonAdd", "Delegate", "@QD_DELEGATE", "conDecisionButtons_Ap", "Button.Secondary", extra=dm)
    ap += action("OpenTask", s, "History", "Open record and timeline", open_record("Approval", SEL), "conDecisionButtons_Ap", "Button.Subtle")
    panel = detail_panel(s, "galGrid_Ap", 'galGrid_Ap.Selected.Module & " " & galGrid_Ap.Selected.Ref', sla("galGrid_Ap.Selected"),
                         [("Summary", "galGrid_Ap.Selected.Summary"), ("Submitted by", "galGrid_Ap.Selected.SubmitterEmail"), ("Stage", "galGrid_Ap.Selected.Stage"),
                          ("Escalates on", "Text(galGrid_Ap.Selected.DueDate, %s)" % DATE), ("Approver", "galGrid_Ap.Selected.ApproverEmail"),
                          ("Requested decision", 'Coalesce(galGrid_Ap.Selected.RequestedDecision, "None")'), ("Audit note", 'Coalesce(galGrid_Ap.Selected.AuditNote, "")')],
                         [("PanelOpen", "Open", "Open record", open_record("Approval", "galGrid_Ap.Selected"), "Button.Primary")])
    screen(3, "scrManagerApprovals", "Approvals", s, "CheckmarkCircle", "Unified approvals inbox on the Approval Queue: service-level pills (overdue, due today, due soon, on track, decision pending), KPI tiles, filter chips by service level and module, search, sort; approve, reject with a required reason and delegate to a colleague; bulk approve, bulk reject with one reason and bulk delegate to one colleague; bulk email; right detail panel and record detail with the decision timeline. The app writes the requested decision on the queue item after a fresh check (task open, nothing pending, user is the approver, the delegate, EELP HR or EELP Administrators); the approval flow repeats the authorisation against the editor of the item and applies the decision within 15 minutes.",
           list_onvisible(s, "Approvals"), "Rows stack; tiles one per row.", "Grid; detail panel on the right.", "Grid with header; detail panel on the right.",
           shell(s, "Approvals", "CheckmarkCircle", "Approvals", ["Approvals"], [], ap, panel), "Approvals", "list")

    # ================================================================== 4. Operations overview (drill-down)
    s = "Db"
    drill_sw = "Switch(ThisItem.Name,\n%s\n)" % ",\n".join('  "%s", %s' % (n, indent(drill(*DRILL[n]), 2).replace("\n", " ")) for n in [r[1] for r in COUNTERS])
    db = [Ctl("lblIntro_Db", "Label", "conContent_Db", "Label.Body", "Full width", "", [("Text", '"Operations figures are refreshed by the EELP Operations Maintenance flow every 30 minutes. Select a figure to open the filtered list. Last refreshed: " & If(CountRows(colCounters) = 0, "not yet available", Text(Max(colCounters, RefreshedOn), %s))' % DATETIME)]),
          Ctl("galCounters_Db", "Gallery (vertical)", "conContent_Db", "Gallery.Cards", "WrapCount by breakpoint", "",
              [("Items", 'SortByColumns(Filter(colCounters, (Audience = "Human Resources" && varIsHr) || (Audience = "Finance" && varIsFinance) || varIsAdministrator), "Module", SortOrder.Ascending)'),
               ("WrapCount", "If(App.Width >= varBreakpointTablet, 4, App.Width >= varBreakpointPhone, 2, 1)"), ("TemplateSize", "136"), ("Height", "If(App.Width < varBreakpointPhone, 560, 440)"),
               ("OnSelect", drill_sw)], aria="Operations figures"),
          img("icoCounter_Db", "galCounters_Db", "Board", "Icon.Card", "24 x 24"),
          Ctl("lblCounterValue_Db", "Label", "galCounters_Db", "Label.Metric", "template child", "", [("Text", "Text(ThisItem.Count)")]),
          Ctl("lblCounterName_Db", "Label", "galCounters_Db", "Label.Caption", "template child", "", [("Text", 'ThisItem.Name & " (" & ThisItem.Module & ")"')]),
          Ctl("btnCounterOpen_Db", "Button", "galCounters_Db", "Button.Subtle", "template child", "", [("Text", '"View list"'), ("OnSelect", "Select(Parent)")], aria="View the filtered list"),
          Ctl("lblLoading_Db", "Label", "conContent_Db", "Label.Caption", "Loading state", "", [("Text", '"Loading figures..."'), ("Visible", "varLoading")]),
          err_label("lblLoadError_Db", "conContent_Db", "varLoadError"),
          empty_label("lblCountersEmpty_Db", "conContent_Db", "No operations figures are available yet. The first refresh runs within 30 minutes of the maintenance flow being turned on.", "CountRows(colCounters) = 0 && !varLoading")]
    screen(4, "scrDashboard", "Operations overview", s, "Board", "Operations overview for EELP HR, EELP Finance and EELP Administrators only, read from the Operations Counters source maintained by a flow. Every figure drills down to the filtered list (section 8.0, KPI drill-down). Hidden from other users and guarded in OnVisible; the data itself is protected by permissions.",
           lines('If(!varCanViewOperations, Notify("Operations overview is available only to members of EELP HR, EELP Finance and EELP Administrators. Contact the EELP Administrators group if you need access.", NotificationType.Warning); Navigate(scrHome, ScreenTransition.None));',
                 'Set(varActiveScreen, "Operations")'),
           "Figures in one column.", "Figures in two columns.", "Figures in four columns.", shell(s, "Operations overview", "Board", "Operations", ["Operations overview"], [], db), "Operations", "dashboard")

    # ================================================================== 5. Leave register
    s = "Le"
    le = view_bar(s, [("My leave", "true"), ("All leave", HRA), ("Balance exceptions", HRA)], '"My leave"')
    src = 'If(%s, colOrgLeave, colLeaveRequests)' % view_is(s, "All leave")
    row = action("SubmitDraftLeave", s, "Send", "Submit draft", "@SUBMIT_DRAFT_LEAVE", "galGrid_Le", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft" && ' + OWN)
    row += action("CancelLeave", s, "CalendarCancel", "Cancel request", "@CANCEL_LEAVE", "galGrid_Le", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis="(%s) && %s" % (CANCEL_LEAVE_WHEN, OWN))
    le += grid(s, "", "conContent_Le", "Leave requests", src,
               [("Reference", "ThisItem.Ref", "200"), ("Employee", "ThisItem.Owner", "220"), ("Type", "ThisItem.LeaveType", "120"),
                ("Period", 'Text(ThisItem.StartDate, %s) & " to " & Text(ThisItem.EndDate, %s)' % (DATE, DATE), "220"), ("Days", "Text(ThisItem.Days)", "64")],
               chips_of("EelpLeaveStatus"), [("Newest first", "ModifiedOn", False), ("Start date", "StartDate", True), ("Reference", "Ref", True), ("Status", "Status", True)],
               ["Ref", "LeaveType", "Status", "Owner"], "ThisItem.Status", row_actions=row,
               bulk=[("MailLeave", "Mail", "Email selected employees", mail_selected("Le", "EELP leave request"), HRA)], select=("ThisItem.Ref", "ThisItem.Owner"),
               open_formula=open_record("Leave"), vis="!(%s)" % view_is(s, "Balance exceptions"),
               empty=("No leave requests match.", "Select New leave request to request leave, or clear the filters."), search_words=("reference", "type", "status", "employee"))
    le += [card("conBalances_Le", "conContent_Le", None, "", view_is(s, "My leave")), heading("lblBalancesTitle_Le", "conBalances_Le", '"My leave balances " & Text(Year(varToday))'),
           Ctl("galBalances_Le", "Gallery (horizontal)", "conBalances_Le", "Gallery.Cards", "Height 96", "", [("Items", 'Filter(colLeaveBalances, BalanceYear = Year(varToday))'), ("TemplateSize", "200"), ("Height", "96")], aria="Leave balances"),
           Ctl("lblBalanceType_Le", "Label", "galBalances_Le", "Label.Strong", "template child", "", [("Text", "ThisItem.LeaveType")]),
           Ctl("lblBalanceValue_Le", "Label", "galBalances_Le", "Label.Metric", "template child", "", [("Text", "Text(ThisItem.Remaining)")]),
           Ctl("lblBalanceUnit_Le", "Label", "galBalances_Le", "Label.Caption", "template child", "", [("Text", '"of " & Text(ThisItem.Entitled) & " working days left"')]),
           card("conExceptions_Le", "conContent_Le", None, "", view_is(s, "Balance exceptions")), heading("lblExceptionsTitle_Le", "conExceptions_Le", '"Balance transactions needing attention"'),
           Ctl("galExceptions_Le", "Gallery (vertical)", "conExceptions_Le", "Gallery.List", "Height 480", "", [("Items", 'SortByColumns(colBalanceExceptions, "ModifiedOn", SortOrder.Descending)'), ("TemplateSize", "88")], aria="Balance transactions needing attention"),
           Ctl("lblExceptionRef_Le", "Label", "galExceptions_Le", "Label.Strong", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.RequestRef & " | " & ThisItem.EmployeeEmail')]),
           Ctl("lblExceptionNote_Le", "Label", "galExceptions_Le", "Label.Caption", "template child", "", [("Text", 'ThisItem.TransactionType & " of " & Text(ThisItem.Days) & " days, " & ThisItem.LeaveType & ". " & ThisItem.AuditNote')]),
           pill("lblExceptionStatus_Le", "galExceptions_Le", "ThisItem.Status"),
           empty_label("lblExceptionsEmpty_Le", "conExceptions_Le", "No balance transaction needs attention.", "CountRows(colBalanceExceptions) = 0")]
    panel = detail_panel(s, "galGrid_Le", 'galGrid_Le.Selected.Ref', "galGrid_Le.Selected.Status",
                         [("Employee", "galGrid_Le.Selected.Owner"), ("Leave", 'galGrid_Le.Selected.LeaveType & ", " & Text(galGrid_Le.Selected.Days) & " working days"'),
                          ("Period", 'Text(galGrid_Le.Selected.StartDate, %s) & " to " & Text(galGrid_Le.Selected.EndDate, %s)' % (DATE, DATE)), ("Approver", "galGrid_Le.Selected.ManagerEmail"),
                          ("Decision comment", 'Coalesce(galGrid_Le.Selected.DecisionComment, "None")')],
                         [("PanelOpen", "Open", "Open record", open_record("Leave", "galGrid_Le.Selected"), "Button.Primary")])
    screen(5, "scrLeave", "Leave", s, "CalendarAdd", "Leave register: own requests for everyone, every request for EELP HR (view All leave), balance exceptions for Human Resources; search, filter chips by status, sort, bulk email, right detail panel, record detail with audit timeline; Submit draft and Cancel request through EELP Request Action.",
           list_onvisible(s, "Leave"), "Rows stack their fields; balances scroll.", "Grid; detail panel on the right.", "Grid with header; detail panel on the right.",
           shell(s, "Leave", "CalendarAdd", "Leave", ["Leave"], nav_cmd("NewLeave", s, "Add", "New leave request", "scrNewLeave"), le, panel), "Leave", "list")

    # ================================================================== 6. New leave request
    s = "Lv"
    LT = FIELDS["EelpLeaveType"]["c"]
    lv = [card("conForm_Lv", "conContent_Lv"), heading("lblFormTitle_Lv", "conForm_Lv", '"New leave request"'),
          Ctl("conFields_Lv", "Horizontal container", "conForm_Lv", "Wrap", "LayoutWrap true, gap 16")]
    lv += field("Type", s, "Leave type", Ctl("ddLeaveType_Lv", "Dropdown", "conFldType_Lv", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in LT)), ("AllowEmptySelection", "true"), ("Default", '""'), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += readonly("Approver", s, "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Lv")
    lv += field("Start", s, "Start date", Ctl("dpLeaveStart_Lv", "Date picker", "conFldStart_Lv", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += field("End", s, "End date", Ctl("dpLeaveEnd_Lv", "Date picker", "conFldEnd_Lv", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1"), ("OnChange", "Select(btnLeaveRecalc_Lv)")]), "conFields_Lv")
    lv += field("Reason", s, "Reason (optional)", Ctl("txtLeaveReason_Lv", "Text input (multiline)", "conFldReason_Lv", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Context for your manager"'), ("MaxLength", "1000")]), "conFields_Lv", "Parent.Width")
    lv += field("Attachment", s, "Supporting document (optional): PDF, JPG or PNG, up to " + "\" & varMaxAttachmentMb & \"" + " MB", Ctl("attLeave_Lv", "Attachments (modern)", "conFldAttachment_Lv", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")], aria="Supporting document"), "conFields_Lv", "Parent.Width")
    lv += [Ctl("lblLeaveSummary_Lv", "Label", "conForm_Lv", "Label.Body", "Full width", "", [("Text", '"Working days: " & Text(varLeaveDays) & ". Available balance after requests awaiting a decision: " & If(ddLeaveType_Lv.Selected.Value = "Unpaid", "Not applicable", Text(varLeaveAvailable) & " working days") & "."')]),
           Ctl("lblNoManager_Lv", "Label", "conForm_Lv", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
           err_label("lblLeaveError_Lv", "conForm_Lv", "varLeaveError"),
           Ctl("conButtons_Lv", "Horizontal container", "conForm_Lv", "Row", "LayoutWrap true, gap 8")]
    lv += action("LeaveSubmit", s, "Send", "Submit request", "@LEAVE_SUBMIT", "conButtons_Lv", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    lv += action("LeaveReset", s, "ArrowReset", "Clear form", 'Reset(ddLeaveType_Lv); Reset(dpLeaveStart_Lv); Reset(dpLeaveEnd_Lv); Reset(txtLeaveReason_Lv); Reset(attLeave_Lv); Set(varLeaveError, ""); Select(btnLeaveRecalc_Lv)', "conButtons_Lv", "Button.Secondary")
    lv.append(Ctl("btnLeaveRecalc_Lv", "Button", "conForm_Lv", "Hidden", "Visible false; recalculates the live summary", "", [("Visible", "false"), ("OnSelect", lines(
        "Set(varLeaveDays, CountRows(Filter(ForAll(Sequence(Max(0, DateDiff(dpLeaveStart_Lv.SelectedDate, dpLeaveEnd_Lv.SelectedDate, TimeUnit.Days) + 1), 0) As sq, {D: DateAdd(dpLeaveStart_Lv.SelectedDate, sq.Value, TimeUnit.Days)}), Weekday(D, StartOfWeek.Monday) <= 5)));",
        'Set(varLeaveAvailable, Coalesce(LookUp(colLeaveBalances, LeaveType = ddLeaveType_Lv.Selected.Value && BalanceYear = Year(dpLeaveStart_Lv.SelectedDate)).Remaining, 0) - Sum(Filter(colLeaveRequests, LeaveType = ddLeaveType_Lv.Selected.Value && Status = "Submitted" && Year(StartDate) = Year(dpLeaveStart_Lv.SelectedDate)), Days));',
        'Set(varLeaveOverlap, CountRows(Filter(colLeaveRequests, (Status = "Draft" || Status = "Submitted" || Status = "Approved") && StartDate <= dpLeaveEnd_Lv.SelectedDate && EndDate >= dpLeaveStart_Lv.SelectedDate)) > 0)'))]))
    screen(6, "scrNewLeave", "New leave request", s, "CalendarAdd", "Leave request form with working-day calculation, balance and overlap checks, read-only directory approver, optional supporting document, and submission through the approval flow.",
           lines('Set(varActiveScreen, "Leave");', "Set(varToday, Today());", 'Set(varLeaveError, "");', "Reset(ddLeaveType_Lv);", "Reset(dpLeaveStart_Lv);", "Reset(dpLeaveEnd_Lv);",
                 "Reset(txtLeaveReason_Lv);", "Reset(attLeave_Lv);", "Select(btnLeaveRecalc_Lv)"),
           "Fields stack one per row; buttons wrap.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "New leave request", "CalendarAdd", "Leave", ["Leave", "New leave request"], back_cmd(s), lv), "Leave", "form")

    # ================================================================== 7. Expense register
    s = "Ec"
    ec = view_bar(s, [("My claims", "true"), ("All claims", FIN)], '"My claims"')
    src = 'If(%s, colOrgExpenses, colExpenseClaims)' % view_is(s, "All claims")
    row = action("SubmitDraftClaim", s, "Send", "Submit draft", "@SUBMIT_DRAFT_CLAIM", "galGrid_Ec", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft" && ' + OWN)
    row += action("CancelClaim", s, "DismissCircle", "Cancel claim", "@CANCEL_CLAIM", "galGrid_Ec", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis="(%s) && %s" % (CANCEL_CLAIM_WHEN, OWN))
    ec += grid(s, "", "conContent_Ec", "Expense claims", src,
               [("Reference", "ThisItem.Ref", "200"), ("Employee", "ThisItem.Owner", "220"), ("Category", "ThisItem.Category", "140"), ("Amount", money("ThisItem.Amount", "ThisItem.CurrencyCode"), "160"),
                ("Expense date", "Text(ThisItem.ExpenseDate, %s)" % DATE, "120")],
               chips_of("EelpExpenseStatus", [("Finance review", 'row.Stage = "Finance Review"')]),
               [("Newest first", "ModifiedOn", False), ("Expense date", "ExpenseDate", False), ("Amount", "Amount", False), ("Reference", "Ref", True)],
               ["Ref", "Category", "Status", "Owner", "CurrencyCode"], 'ThisItem.Status', row_actions=row,
               bulk=[("MailClaims", "Mail", "Email selected employees", mail_selected("Ec", "EELP expense claim"), FIN)], select=("ThisItem.Ref", "ThisItem.Owner"),
               open_formula=open_record("Expense"), empty=("No expense claims match.", "Select New expense claim to claim an expense, or clear the filters."), search_words=("reference", "category", "status", "employee"))
    panel = detail_panel(s, "galGrid_Ec", "galGrid_Ec.Selected.Ref", "galGrid_Ec.Selected.Status",
                         [("Employee", "galGrid_Ec.Selected.Owner"), ("Amount", money("galGrid_Ec.Selected.Amount", "galGrid_Ec.Selected.CurrencyCode")), ("Category", "galGrid_Ec.Selected.Category"),
                          ("Processing stage", "galGrid_Ec.Selected.Stage"), ("Decision comment", 'Coalesce(galGrid_Ec.Selected.DecisionComment, "None")')],
                         [("PanelOpen", "Open", "Open record", open_record("Expense", "galGrid_Ec.Selected"), "Button.Primary")])
    screen(7, "scrExpenses", "Expenses", s, "Money", "Expense register: own claims for everyone, every claim for EELP Finance and EELP Administrators (view All claims); search, chips by status and Finance review, sort, bulk email, right detail panel, record detail with audit timeline; Submit draft and Cancel claim through EELP Request Action.",
           list_onvisible(s, "Expenses"), "Rows stack their fields.", "Grid; detail panel on the right.", "Grid with header; detail panel on the right.",
           shell(s, "Expenses", "Money", "Expenses", ["Expenses"], nav_cmd("NewClaim", s, "Add", "New expense claim", "scrExpense"), ec, panel), "Expenses", "list")

    # ================================================================== 8. Expense claim form
    s = "Ex"
    ex = [card("conForm_Ex", "conContent_Ex"), heading("lblFormTitle_Ex", "conForm_Ex", '"New expense claim"'),
          Ctl("conFields_Ex", "Horizontal container", "conForm_Ex", "Wrap", "LayoutWrap true, gap 16")]
    ex += field("Category", s, "Expense category", Ctl("ddExpenseCategory_Ex", "Dropdown", "conFldCategory_Ex", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpExpenseCategory"]["c"])), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Ex")
    ex += readonly("Approver", s, "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Ex")
    ex += field("Amount", s, "Amount", Ctl("txtExpenseAmount_Ex", "Text input", "conFldAmount_Ex", "Input", "", "", [("Format", "TextFormat.Number"), ("HintText", '"For example 245.50"')]), "conFields_Ex")
    ex += field("Currency", s, "Currency", Ctl("ddExpenseCurrency_Ex", "Dropdown", "conFldCurrency_Ex", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpCurrencyCode"]["c"])), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Ex")
    ex += field("Date", s, "Expense date", Ctl("dpExpenseDate_Ex", "Date picker", "conFldDate_Ex", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday) - 1"), ("EndYear", "Year(varToday)")]), "conFields_Ex")
    ex += field("Notes", s, "Business justification", Ctl("txtExpenseNotes_Ex", "Text input (multiline)", "conFldNotes_Ex", "Input", "Height 96, Mode Multiline", "", [("HintText", '"Business purpose of the expense"'), ("MaxLength", "1000")]), "conFields_Ex", "Parent.Width")
    ex += field("Receipt", s, '=If(IsBlank(ddExpenseCurrency_Ex.Selected.Value), "Receipt: PDF, JPG or PNG, up to " & varMaxAttachmentMb & " MB. Select the currency to see when a receipt is required.", "Receipt: PDF, JPG or PNG, up to " & varMaxAttachmentMb & " MB. Required above " & Text(LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Receipt, If(ddExpenseCurrency_Ex.Selected.Value = "IDR", "#,##0", "#,##0.00")) & " " & ddExpenseCurrency_Ex.Selected.Value & ".")',
                Ctl("attReceipt_Ex", "Attachments (modern)", "conFldReceipt_Ex", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")], aria="Receipt"), "conFields_Ex", "Parent.Width")
    ex += [Ctl("lblFinanceNote_Ex", "Label", "conForm_Ex", "Label.Caption", "Full width", "", [("Text", '"Claims above " & Text(LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Finance, If(ddExpenseCurrency_Ex.Selected.Value = "IDR", "#,##0", "#,##0.00")) & " " & ddExpenseCurrency_Ex.Selected.Value & " are approved by Finance after your manager."'),
                                                                                                 ("Visible", "!IsBlank(ddExpenseCurrency_Ex.Selected.Value) && Value(txtExpenseAmount_Ex.Text) > LookUp(colThresholds, Code = ddExpenseCurrency_Ex.Selected.Value).Finance")]),
           Ctl("lblNoManager_Ex", "Label", "conForm_Ex", "Label.Error", "Full width", "Warning", [("Text", NO_MANAGER), ("Visible", "!varHasManager")]),
           err_label("lblExpenseError_Ex", "conForm_Ex", "varExpenseError"),
           Ctl("conButtons_Ex", "Horizontal container", "conForm_Ex", "Row", "LayoutWrap true, gap 8")]
    ex += action("ExpenseSubmit", s, "Send", "Submit claim", "@EXPENSE_SUBMIT", "conButtons_Ex", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    ex += action("ExpenseReset", s, "ArrowReset", "Clear form", 'Reset(ddExpenseCategory_Ex); Reset(txtExpenseAmount_Ex); Reset(ddExpenseCurrency_Ex); Reset(dpExpenseDate_Ex); Reset(txtExpenseNotes_Ex); Reset(attReceipt_Ex); Set(varExpenseError, "")', "conButtons_Ex", "Button.Secondary")
    screen(8, "scrExpense", "Expense claim", s, "Money", "Expense claim form with validation, duplicate detection, receipt rule, read-only directory approver and submission through the approval flow (manager, then Finance above the threshold).",
           lines('Set(varActiveScreen, "Expenses");', "Set(varToday, Today());", 'Set(varExpenseError, "");', "Reset(ddExpenseCategory_Ex);", "Reset(txtExpenseAmount_Ex);",
                 "Reset(ddExpenseCurrency_Ex);", "Reset(dpExpenseDate_Ex);", "Reset(txtExpenseNotes_Ex);", "Reset(attReceipt_Ex)"),
           "Fields stack one per row.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "Expense claim", "Money", "Expenses", ["Expenses", "New expense claim"], back_cmd(s), ex), "Expenses", "form")

    # ================================================================== 9. Onboarding pipeline
    s = "Ob"
    ob = view_bar(s, [("My new hire requests", "varIsManager"), ("All new hires", HRA), ("My onboarding tasks", "true"), ("All open tasks", HRA)],
                  'If(varIsHr || varIsAdministrator, "All new hires", varIsManager, "My new hire requests", "My onboarding tasks")')
    hires = 'If(%s, colOrgNewHires, colNewHires)' % view_is(s, "All new hires")
    hire_views = "(%s || %s)" % (view_is(s, "My new hire requests"), view_is(s, "All new hires"))
    ob += [card("conPipeline_Ob", "conContent_Ob", None, "", hire_views), heading("lblPipelineTitle_Ob", "conPipeline_Ob", '"Journey pipeline: approved new hires by phase"'),
           Ctl("galPhases_Ob", "Gallery (horizontal)", "conPipeline_Ob", "Gallery.Cards", "Height 112; one column per phase", "", [("Items", "[%s]" % ", ".join('"%s"' % p for p in PHASES)), ("Height", "112"),
               ("TemplateSize", "If(App.Width < varBreakpointPhone, 160, (Parent.Width - varSpacing.L) / %d)" % len(PHASES)), ("OnSelect", "Set(varChip_Ob, ThisItem.Value)")], aria="Journey phases"),
           Ctl("lblPhaseName_Ob", "Label", "galPhases_Ob", "Label.Caption", "template child", "", [("Text", "ThisItem.Value")]),
           Ctl("lblPhaseCount_Ob", "Label", "galPhases_Ob", "Label.Metric", "template child", "", [("Text", "Text(CountRows(Filter(%s As h, %s = ThisItem.Value)))" % (hires, phase("h")))]),
           Ctl("btnPhase_Ob", "Button", "galPhases_Ob", "Button.Subtle", "template child", "", [("Text", '"Show"'), ("OnSelect", "Select(Parent)")], aria="Show new hires in this phase")]
    row = action("Journey", s, "Open", "Open journey", "Set(varHire, ThisItem);\nNavigate(scrJourney, ScreenTransition.None)", "galGrid_Ob", "Button.Secondary", vis='ThisItem.Status = "Approved" || ThisItem.Status = "Completed"')
    row += action("SubmitDraftNewHire", s, "Send", "Submit draft", "@SUBMIT_DRAFT_NEWHIRE", "galGrid_Ob", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft" && ' + OWN)
    row += action("CancelNewHire", s, "DismissCircle", "Cancel request", "@CANCEL_NEWHIRE", "galGrid_Ob", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis="(%s) && %s" % (CANCEL_NEWHIRE_WHEN, OWN))
    ob += grid(s, "", "conContent_Ob", "New hires", hires,
               [("Reference", "ThisItem.Ref", "200"), ("New hire", "ThisItem.EmployeeName", "200"), ("Job title", "ThisItem.JobTitle", "180"), ("Department", "ThisItem.Department", "120"),
                ("Start date", "Text(ThisItem.StartDate, %s)" % DATE, "120"), ("Journey phase", phase("ThisItem"), "140")],
               [("All", "true"), ("Draft", 'row.Status = "Draft"'), ("Submitted", 'row.Status = "Submitted"'), ("Rejected", 'row.Status = "Rejected"')] +
               [(p, '%s = "%s"' % (phase("row"), p)) for p in PHASES] + [("Completed", 'row.Status = "Completed"')],
               [("Start date", "StartDate", True), ("Newest first", "ModifiedOn", False), ("Department", "Department", True), ("Reference", "Ref", True)],
               ["Ref", "EmployeeName", "JobTitle", "Department", "Status"], "ThisItem.Status", row_actions=row, open_formula=open_record("Onboarding"), vis=hire_views,
               empty=("No new hires match.", "Select New hire request to start a journey, or clear the filters."), search_words=("reference", "name", "job title", "department"))
    trow = [Ctl("ddTaskStatus_Ob", "Dropdown", "galGridTask_Ob", "Input.Compact", "template child", "", [("Items", '["Not Started", "In Progress", "Blocked", "Completed"]'), ("Default", "ThisItem.Status"),
                ("Visible", "ThisItem.AssignedTo = varUserEmail || %s" % HRA)], aria="Task status")]
    trow += action("SaveTask", s, "Checkmark", "Save status", "@SAVE_TASK", "galGridTask_Ob", "Button.Secondary", vis="ThisItem.AssignedTo = varUserEmail || %s" % HRA)
    open_tasks = '(%s || %s)' % (view_is(s, "My onboarding tasks"), view_is(s, "All open tasks"))
    ob += grid(s, "Task", "conContent_Ob", "Onboarding tasks", 'If(%s, Filter(colOrgTasks, Status <> "Completed" && Status <> "Cancelled"), colTasks)' % view_is(s, "All open tasks"),
               [("Task", "ThisItem.TaskName", "240"), ("New hire request", "ThisItem.RequestRef", "200"), ("Owner team", "ThisItem.Category", "120"), ("Assigned to", "ThisItem.AssignedTo", "220"),
                ("Due", 'If(IsBlank(ThisItem.DueDate), "", Text(ThisItem.DueDate, %s))' % DATE, "120")],
               chips_of("EelpTaskState") + [("Overdue", '!IsBlank(row.DueDate) && row.DueDate < varToday && row.Status <> "Completed" && row.Status <> "Cancelled"')],
               [("Due date", "DueDate", True), ("Owner team", "Category", True), ("New hire request", "RequestRef", True), ("Status", "Status", True)],
               ["TaskName", "RequestRef", "Category", "AssignedTo", "Status"], "ThisItem.Status", row_actions=trow,
               bulk=[("CompleteTasks", "Checkmark", "Mark selected complete", bulk_complete_tasks("ObTask"), "true")], select=("ThisItem.RequestRef", "ThisItem.AssignedTo"),
               open_formula=open_record("Task"), vis=open_tasks, panel=False, empty=("No onboarding tasks match.", "Tasks are created by EELP Onboarding Approval when a new hire is approved."),
               search_words=("task", "reference", "team", "assignee"))
    panel = detail_panel(s, "galGrid_Ob", "galGrid_Ob.Selected.EmployeeName", "galGrid_Ob.Selected.Status",
                         [("Reference", "galGrid_Ob.Selected.Ref"), ("Job title", 'galGrid_Ob.Selected.JobTitle & ", " & galGrid_Ob.Selected.Department'), ("Start date", "Text(galGrid_Ob.Selected.StartDate, %s)" % DATE),
                          ("Journey phase", phase("galGrid_Ob.Selected")), ("Hiring manager", "galGrid_Ob.Selected.Owner")],
                         [("PanelJourney", "Open", "Open journey", "Set(varHire, galGrid_Ob.Selected);\nNavigate(scrJourney, ScreenTransition.None)", "Button.Primary",
                           'galGrid_Ob.Selected.Status = "Approved" || galGrid_Ob.Selected.Status = "Completed"'),
                          ("PanelOpen", "DocumentBulletList", "Open record", open_record("Onboarding", "galGrid_Ob.Selected"))])
    screen(9, "scrOnboarding", "Onboarding", s, "PersonAdd", "Onboarding pipeline: new hire requests of the hiring manager and, for EELP HR, every new hire, with a journey pipeline by phase (preboarding to day 90); onboarding tasks of the user and, for Human Resources, every open task, with status update and bulk completion. Opens the journey detail and the record detail.",
           list_onvisible(s, "Onboarding", ("", "Task")), "Pipeline scrolls; rows stack.", "Pipeline in one row; grid; detail panel.", "Pipeline in one row; grid with header; detail panel.",
           shell(s, "Onboarding", "PersonAdd", "Onboarding", ["Onboarding"], nav_cmd("NewHire", s, "Add", "New hire request", "scrNewHire", vis="varIsManager"), ob, panel), "Onboarding", "list")

    # ================================================================== 10. New hire request form
    s = "Nh"
    nh = [card("conForm_Nh", "conContent_Nh"), heading("lblFormTitle_Nh", "conForm_Nh", '"New hire request"'),
          Ctl("conFields_Nh", "Horizontal container", "conForm_Nh", "Wrap", "LayoutWrap true, gap 16")]
    nh += field("Name", s, "New employee name", Ctl("txtNewHireName_Nh", "Text input", "conFldName_Nh", "Input", "", "", [("HintText", '"Full name as on the employment contract"'), ("MaxLength", "120")]), "conFields_Nh")
    nh += field("Email", s, "New employee email (if already issued)", Ctl("txtNewHireEmail_Nh", "Text input", "conFldEmail_Nh", "Input", "", "", [("HintText", '"name@company.example"'), ("MaxLength", "120")]), "conFields_Nh")
    nh += field("JobTitle", s, "Job title", Ctl("txtJobTitle_Nh", "Text input", "conFldJobTitle_Nh", "Input", "", "", [("MaxLength", "120")]), "conFields_Nh")
    nh += field("Department", s, "Department", Ctl("ddDepartment_Nh", "Dropdown", "conFldDepartment_Nh", "Input", "", "", [("Items", DEPTS), ("AllowEmptySelection", "true"), ("Default", '""')]), "conFields_Nh")
    nh += field("Start", s, "Start date", Ctl("dpHireStart_Nh", "Date picker", "conFldStart_Nh", "Input", "", "", [("DefaultDate", "DateAdd(varToday, 14, TimeUnit.Days)"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1")]), "conFields_Nh")
    nh += readonly("Approver", s, "Approver (your manager in the company directory)", 'If(varHasManager, varManagerName & " (" & varManagerEmail & ")", "Not recorded")', "conFields_Nh")
    nh += [Ctl("lblJourneyNote_Nh", "Label", "conForm_Nh", "Label.Caption", "Full width", "",
               [("Text", '"After approval, EELP Onboarding Approval creates the journey checklist for IT, Human Resources, Facilities and you, from preboarding to day 90."')]),
           err_label("lblNewHireError_Nh", "conForm_Nh", "varNewHireError"), Ctl("conButtons_Nh", "Horizontal container", "conForm_Nh", "Row", "LayoutWrap true, gap 8")]
    nh += action("NewHireSubmit", s, "Send", "Submit request", "@NEWHIRE_SUBMIT", "conButtons_Nh", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")])
    nh += action("NewHireReset", s, "ArrowReset", "Clear form", 'Reset(txtNewHireName_Nh); Reset(txtNewHireEmail_Nh); Reset(txtJobTitle_Nh); Reset(ddDepartment_Nh); Reset(dpHireStart_Nh); Set(varNewHireError, "")', "conButtons_Nh", "Button.Secondary")
    screen(10, "scrNewHire", "New hire request", s, "PersonAdd", "New hire request by the hiring manager: saved as a draft, submitted through the EELP Request Action flow and approved by the hiring manager's directory manager.",
           lines('If(!varIsManager, Navigate(scrHome, ScreenTransition.None));', 'Set(varActiveScreen, "Onboarding");', 'Set(varNewHireError, "")'),
           "Fields stack one per row.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "New hire request", "PersonAdd", "Onboarding", ["Onboarding", "New hire request"], back_cmd(s), nh), "Onboarding", "form")

    # ================================================================== 11. Onboarding journey detail
    s = "Jn"
    jn = [card("conHireCard_Jn", "conContent_Jn"),
          Ctl("conHireHead_Jn", "Horizontal container", "conHireCard_Jn", "Row", "Wraps"),
          img("icoHire_Jn", "conHireHead_Jn", "PersonAdd", "Icon.Card", "24 x 24"),
          Ctl("lblHireName_Jn", "Label", "conHireHead_Jn", "Label.Display", "", "", [("Text", "varHire.EmployeeName")]),
          pill("lblHireStatus_Jn", "conHireHead_Jn", "varHire.Status"),
          pill("lblHirePhase_Jn", "conHireHead_Jn", phase("varHire")),
          Ctl("lblHireMeta_Jn", "Label", "conHireCard_Jn", "Label.Body", "Full width", "", [("Text", 'varHire.JobTitle & ", " & varHire.Department & ". Starts " & Text(varHire.StartDate, %s) & ". Hiring manager " & varHire.Owner & ". Reference " & varHire.Ref & "."' % DATE)]),
          Ctl("lblHireProgress_Jn", "Label", "conHireCard_Jn", "Label.Strong", "Full width", "", [("Text", 'Text(CountRows(Filter(colJourneyTasks, Status = "Completed"))) & " of " & Text(CountRows(colJourneyTasks)) & " checklist tasks completed"')]),
          Ctl("lblVisibility_Jn", "Label", "conHireCard_Jn", "Label.Caption", "Full width", "", [("Text", '"Tasks owned by other teams are visible to Human Resources and EELP Administrators; you see the tasks assigned to you."'), ("Visible", "!(%s)" % HRA)]),
          card("conMilestones_Jn", "conContent_Jn"), heading("lblMilestonesTitle_Jn", "conMilestones_Jn", '"Milestones"'),
          Ctl("galMilestones_Jn", "Gallery (horizontal)", "conMilestones_Jn", "Gallery.Cards", "Height 104", "", [("Items", "[%s]" % ", ".join('"%s"' % p for p in TASK_PHASES)), ("Height", "104"),
              ("TemplateSize", "If(App.Width < varBreakpointPhone, 148, (Parent.Width - varSpacing.L) / %d)" % len(TASK_PHASES))], aria="Journey milestones"),
          Ctl("lblMilestone_Jn", "Label", "galMilestones_Jn", "Label.Caption", "template child", "", [("Text", "ThisItem.Value")]),
          Ctl("lblMilestoneCount_Jn", "Label", "galMilestones_Jn", "Label.Heading", "template child", "",
              [("Text", 'Text(CountRows(Filter(colJourneyTasks As t, %s = ThisItem.Value && t.Status = "Completed"))) & " / " & Text(CountRows(Filter(colJourneyTasks As t, %s = ThisItem.Value)))' % (task_phase("t", "varHire.StartDate"), task_phase("t", "varHire.StartDate")))]),
          card("conChecklist_Jn", "conContent_Jn"), heading("lblChecklistTitle_Jn", "conChecklist_Jn", '"Checklist by owner"'),
          Ctl("galOwners_Jn", "Gallery (vertical)", "conChecklist_Jn", "Gallery.List", "Height 720; one section per owner team", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpTaskCategory"]["c"])), ("TemplateSize", "320"), ("Height", "720")], aria="Checklist owners"),
          Ctl("lblOwner_Jn", "Label", "galOwners_Jn", "Label.Heading", "template child", "", [("Text", 'ThisItem.Value & " (" & Text(CountRows(Filter(colJourneyTasks, Category = ThisItem.Value && Status = "Completed"))) & " of " & Text(CountRows(Filter(colJourneyTasks, Category = ThisItem.Value))) & " done)"')]),
          Ctl("galOwnerTasks_Jn", "Gallery (vertical)", "galOwners_Jn", "Gallery.List", "Nested gallery, height 264", "", [("Items", 'SortByColumns(Filter(colJourneyTasks, Category = ThisItem.Value), "DueDate", SortOrder.Ascending)'), ("TemplateSize", "88"), ("Height", "264")], aria="Owner tasks"),
          Ctl("lblJourneyTask_Jn", "Label", "galOwnerTasks_Jn", "Label.Strong", "template child", "", [("Text", "ThisItem.TaskName")]),
          Ctl("lblJourneyTaskMeta_Jn", "Label", "galOwnerTasks_Jn", "Label.Caption", "template child", "", [("Text", '%s & " | due " & If(IsBlank(ThisItem.DueDate), "not set", Text(ThisItem.DueDate, %s)) & " | " & ThisItem.AssignedTo' % (task_phase("ThisItem", "varHire.StartDate"), DATE))]),
          pill("lblJourneyTaskStatus_Jn", "galOwnerTasks_Jn", "ThisItem.Status"),
          Ctl("ddJourneyTaskStatus_Jn", "Dropdown", "galOwnerTasks_Jn", "Input.Compact", "template child", "", [("Items", '["Not Started", "In Progress", "Blocked", "Completed"]'), ("Default", "ThisItem.Status"),
              ("Visible", "ThisItem.AssignedTo = varUserEmail || %s" % HRA)], aria="Task status")]
    jn += action("SaveJourneyTask", s, "Checkmark", "Save status", "@SAVE_JOURNEY_TASK", "galOwnerTasks_Jn", "Button.Secondary", vis="ThisItem.AssignedTo = varUserEmail || %s" % HRA)
    jn += [empty_label("lblChecklistEmpty_Jn", "conChecklist_Jn", "No checklist task is visible to you yet. EELP Onboarding Approval creates the tasks when the request is approved.", "CountRows(colJourneyTasks) = 0")]
    screen(11, "scrJourney", "Onboarding journey", s, "PersonAdd", "Journey detail of one approved new hire: phase, progress, milestones from preboarding to day 90 and the checklist grouped by owner team (IT, HR, Facilities, Manager) with status updates by the assignee or Human Resources.",
           lines('Set(varActiveScreen, "Onboarding");', "If(IsBlank(varHire), Navigate(scrOnboarding, ScreenTransition.None));",
                 'ClearCollect(colJourneyTasks, Filter(If(%s, colOrgTasks, colTasks), RequestRef = varHire.Ref))' % HRA),
           "Milestones scroll; owners stack.", "Milestones in one row.", "Milestones in one row; owners stack.",
           shell(s, "Onboarding journey", "PersonAdd", "Onboarding", ["Onboarding", "Journey"], back_cmd(s) + action("JourneyRecord", s, "History", "Open record and timeline", open_record("Onboarding", "varHire"), "conCommand_" + s, "Button.Command"), jn),
           "Onboarding", "detail")

    # ================================================================== 12. Assets
    s = "As"
    asx = view_bar(s, [("My assets", "true"), ("Asset register", HRA), ("Assignments", HRA)], 'If(%s, "Asset register", "My assets")' % HRA)
    asx += [card("conMine_As", "conContent_As", None, "", view_is(s, "My assets")), heading("lblMineTitle_As", "conMine_As", '"Assets assigned to you"'),
            Ctl("galMyAssets_As", "Gallery (vertical)", "conMine_As", "Gallery.List", "Height 320", "", [("Items", 'Filter(colMyAssets, Status = "Active")'), ("TemplateSize", "72"), ("WrapCount", WRAP2)], aria="Assets assigned to you"),
            Ctl("lblAssetName_As", "Label", "galMyAssets_As", "Label.Strong", "template child", "", [("Text", 'ThisItem.AssetName & " (" & ThisItem.AssetTag & ")"')]),
            Ctl("lblAssetDetail_As", "Label", "galMyAssets_As", "Label.Caption", "template child", "", [("Text", 'ThisItem.Category & " | Serial " & ThisItem.SerialNumber & " | Since " & Text(ThisItem.AssignedDate, %s)' % DATE)])]
    asx += action("OpenMine", s, "Open", "Open", open_record("Assignment"), "galMyAssets_As", "Button.Subtle", aria="Open record")
    asx += [empty_label("lblMineEmpty_As", "conMine_As", "No assets are assigned to you.", 'CountRows(Filter(colMyAssets, Status = "Active")) = 0')]
    reg_row = action("AssignRow", s, "PersonAdd", "Assign", 'Set(varAssetPrefill, ThisItem.AssetTag);\nNavigate(scrAssetForm, ScreenTransition.None)', "galGrid_As", "Button.Secondary", vis='varIsAdministrator && ThisItem.Status = "Available"')
    asx += grid(s, "", "conContent_As", "Asset register", "colAssets",
                [("Asset tag", "ThisItem.AssetTag", "160"), ("Name", "ThisItem.AssetName", "240"), ("Category", "ThisItem.Category", "120"), ("Serial number", 'Coalesce(ThisItem.SerialNumber, "")', "180")],
                chips_of("EelpAssetStatus"), [("Asset tag", "AssetTag", True), ("Name", "AssetName", True), ("Category", "Category", True), ("Newest first", "CreatedOn", False)],
                ["AssetTag", "AssetName", "Category", "SerialNumber", "Status"], "ThisItem.Status", row_actions=reg_row, open_formula=open_record("Asset"), vis=view_is(s, "Asset register"),
                bulk=[("EmailHolders", "Mail", "Email current holders", mail_selected("As", "EELP asset"), HRA)],
                select=("ThisItem.AssetTag", 'Coalesce(LookUp(colAssignments, AssetTag = ThisItem.AssetTag && Status = "Active").AssigneeEmail, "")'),
                empty=("No assets match.", "Clear the filters. EELP Administrators maintain the register in the Assets list."), search_words=("tag", "name", "category", "serial"))
    asg_row = [Ctl("txtReturnNote_As", "Text input", "galGridAsg_As", "Input.Compact", "template child", "", [("HintText", '"Condition on return"'), ("MaxLength", "500"), ("Visible", 'varIsAdministrator && ThisItem.Status = "Active"')], aria="Condition on return")]
    asg_row += action("ReturnAsset", s, "Checkmark", "Record return", "@RETURN_ASSET", "galGridAsg_As", "Button.Secondary", vis='varIsAdministrator && ThisItem.Status = "Active"')
    asg_row += action("LostAsset", s, "DismissCircle", "Report lost", "@LOST_ASSET", "galGridAsg_As", "Button.Danger", vis='varIsAdministrator && ThisItem.Status = "Active"')
    asx += grid(s, "Asg", "conContent_As", "Assignments", "colAssignments",
                [("Reference", "ThisItem.Ref", "200"), ("Asset tag", "ThisItem.AssetTag", "140"), ("Assignee", "ThisItem.AssigneeEmail", "240"), ("Assigned", "Text(ThisItem.AssignedDate, %s)" % DATE, "120"),
                 ("Returned", 'If(IsBlank(ThisItem.ReturnDate), "", Text(ThisItem.ReturnDate, %s))' % DATE, "120")],
                chips_of("EelpAssignmentStatus"), [("Newest first", "AssignedDate", False), ("Asset tag", "AssetTag", True), ("Assignee", "AssigneeEmail", True)],
                ["Ref", "AssetTag", "AssigneeEmail", "Status"], "ThisItem.Status", row_actions=asg_row,
                bulk=[("EmailAssignees", "Mail", "Email selected assignees", mail_selected("AsAsg", "EELP asset assignment"), HRA)], select=("ThisItem.Ref", "ThisItem.AssigneeEmail"), open_formula=open_record("Asset", "LookUp(colAssets, AssetTag = ThisItem.AssetTag)"),
                vis=view_is(s, "Assignments"), panel=False, empty=("No assignments match.", "Select Assign asset to record an assignment."), search_words=("reference", "tag", "assignee"))
    panel = detail_panel(s, "galGrid_As", 'galGrid_As.Selected.AssetName & " (" & galGrid_As.Selected.AssetTag & ")"', "galGrid_As.Selected.Status",
                         [("Category", "galGrid_As.Selected.Category"), ("Serial number", 'Coalesce(galGrid_As.Selected.SerialNumber, "Not recorded")'),
                          ("Current assignee", 'Coalesce(LookUp(colAssignments, AssetTag = galGrid_As.Selected.AssetTag && Status = "Active").AssigneeEmail, "None")')],
                         [("PanelOpen", "History", "Open record and history", open_record("Asset", "galGrid_As.Selected"), "Button.Primary")])
    screen(12, "scrAssets", "Assets", s, "Laptop", "Assets: the user's own assets; for EELP HR and EELP Administrators the asset register and the assignment history with search, chips by status, sort and record detail with the assignment timeline; for EELP Administrators assignment, return with condition notes and loss reporting. EELP Asset Status Sync updates the register.",
           list_onvisible(s, "Assets", ("", "Asg")), "Rows stack.", "Grid; detail panel.", "Grid with header; detail panel.",
           shell(s, "Assets", "Laptop", "Assets", ["Assets"], nav_cmd("AssignAsset", s, "Add", "Assign asset", "scrAssetForm", vis="varIsAdministrator"), asx, panel), "Assets", "list")

    # ================================================================== 13. Asset assignment form
    s = "Af"
    af = [card("conAssign_Af", "conContent_Af"), heading("lblAssignTitle_Af", "conAssign_Af", '"Assign an asset"'),
          Ctl("conAssignFields_Af", "Horizontal container", "conAssign_Af", "Wrap", "LayoutWrap true, gap 16")]
    af += field("Asset", s, "Available asset", Ctl("ddAsset_Af", "Dropdown", "conFldAsset_Af", "Input", "", "", [("Items", "SortByColumns(colAvailableAssets, \"AssetTag\", SortOrder.Ascending)"), ("Value", "AssetTag"), ("AllowEmptySelection", "true"), ("Default", "varAssetPrefill")]), "conAssignFields_Af")
    af += field("Assignee", s, "Employee", Ctl("cmbAssignee_Af", "Combo box", "conFldAssignee_Af", "Input", "Search the company directory", "", [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: true}).value"), ("SearchFields", '["DisplayName", "Mail"]'), ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true")]), "conAssignFields_Af")
    af += field("AssignDate", s, "Assigned date", Ctl("dpAssigned_Af", "Date picker", "conFldAssignDate_Af", "Input", "", "", [("DefaultDate", "varToday")]), "conAssignFields_Af")
    af += [err_label("lblAssignError_Af", "conAssign_Af", "varAssetError"), Ctl("conAssignButtons_Af", "Horizontal container", "conAssign_Af", "Row", "LayoutWrap true, gap 8")]
    af += action("AssignAsset", s, "Checkmark", "Record assignment", "@ASSIGN_ASSET", "conAssignButtons_Af", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    screen(13, "scrAssetForm", "Asset assignment", s, "Laptop", "Assignment of an available asset to an employee from the directory, for EELP Administrators. EELP Asset Status Sync sets the asset to Assigned and grants the assignee read access.",
           lines('If(!varIsAdministrator, Navigate(scrAssets, ScreenTransition.None));', 'Set(varActiveScreen, "Assets");', 'Set(varAssetError, "");', "Reset(ddAsset_Af)"),
           "Fields stack.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "Asset assignment", "Laptop", "Assets", ["Assets", "Assign asset"], back_cmd(s), af), "Assets", "form")

    # ================================================================== 14. Visitors console
    s = "Vs"
    REC = "(varIsHr || varIsAdministrator)"
    vs = view_bar(s, [("Today", "true"), ("Upcoming", "true"), ("My registrations", "true"), ("All recent", HRA)], '"Today"')
    vs += [Ctl("conKpi_Vs", "Horizontal container", "conContent_Vs", "Wrap", "LayoutWrap true, gap 16")]
    for k, ic, cap, val, view, chip in [("Expected", "People", "Expected today", 'CountRows(Filter(colVisitors, VisitDate = varToday && Status = "Expected"))', "Today", "Expected"),
                                        ("OnSite", "ArrowEnter", "On site now", 'CountRows(Filter(colVisitors, Status = "Checked In"))', "All recent", "Checked In"),
                                        ("Departed", "ArrowExit", "Departed today", 'CountRows(Filter(colVisitors, VisitDate = varToday && Status = "Checked Out"))', "Today", "Checked Out"),
                                        ("AwaitingHost", "Clock", "Awaiting host decision", 'CountRows(Filter(colVisitors, Status = "Submitted"))', "All recent", "Submitted")]:
        target = '"%s"' % view if view != "All recent" else 'If(%s, "All recent", "My registrations")' % REC
        vs += tile(s, k, "conKpi_Vs", ic, cap, val, 'Set(varView_Vs, %s); Reset(ddView_Vs); Set(varChip_Vs, "%s")' % (target, chip))
    src = ('Switch(ddView_Vs.Selected.Label, "Today", Filter(colVisitors, VisitDate = varToday), "Upcoming", Filter(colVisitors, VisitDate > varToday), '
           '"My registrations", Filter(colVisitors, RegisteredBy = varUserEmail || HostEmail = varUserEmail), colVisitors)')
    row = [Ctl("txtBadge_Vs", "Text input", "galGrid_Vs", "Input.Compact", "template child, reception only", "", [("HintText", '"Badge number"'), ("MaxLength", "20"), ("Visible", '%s && ThisItem.Status = "Expected"' % REC)], aria="Badge number")]
    row += action("Arrive", s, "ArrowEnter", "Check in", "@VISITOR_ARRIVE", "galGrid_Vs", "Button.Secondary", vis='%s && ThisItem.Status = "Expected"' % REC)
    row += action("Depart", s, "ArrowExit", "Check out", "@VISITOR_DEPART", "galGrid_Vs", "Button.Secondary", vis='%s && ThisItem.Status = "Checked In"' % REC)
    row += action("CancelVisit", s, "DismissCircle", "Cancel visit", "@CANCEL_VISIT", "galGrid_Vs", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CANCEL_VISIT_WHEN)
    vs += grid(s, "", "conContent_Vs", "Visitors", src,
               [("Visitor", "ThisItem.VisitorName", "200"), ("Company", 'Coalesce(ThisItem.Company, "")', "160"), ("Host", "ThisItem.HostEmail", "220"), ("Visit date", "Text(ThisItem.VisitDate, %s)" % DATE, "120"),
                ("Badge", 'Coalesce(ThisItem.BadgeNumber, "")', "100")],
               chips_of("EelpVisitorStatus"), [("Visit date", "VisitDate", True), ("Visitor", "VisitorName", True), ("Host", "HostEmail", True), ("Newest first", "CreatedOn", False)],
               ["VisitorName", "Company", "HostEmail", "Status", "BadgeNumber"], "ThisItem.Status", row_actions=row,
               bulk=[("CheckOutSelected", "ArrowExit", "Check out selected", bulk_checkout(), REC)], select=("ThisItem.VisitorName", "ThisItem.HostEmail"),
               open_formula=open_record("Visitor"), empty=("No visitors match.", "Select Pre-register visitor to register a visit, or choose another view."), search_words=("visitor", "company", "host", "badge"))
    panel = detail_panel(s, "galGrid_Vs", "galGrid_Vs.Selected.VisitorName", "galGrid_Vs.Selected.Status",
                         [("Company", 'Coalesce(galGrid_Vs.Selected.Company, "None")'), ("Host", "galGrid_Vs.Selected.HostEmail"), ("Visit date", "Text(galGrid_Vs.Selected.VisitDate, %s)" % DATE),
                          ("Purpose", 'Coalesce(galGrid_Vs.Selected.Purpose, "")'), ("Badge", 'Coalesce(galGrid_Vs.Selected.BadgeNumber, "Not issued")')],
                         [("PanelOpen", "History", "Open record and timeline", open_record("Visitor", "galGrid_Vs.Selected"), "Button.Primary")])
    screen(14, "scrVisitors", "Visitors", s, "People", "Visitor console: today's figures (expected, on site, departed, awaiting host), views Today, Upcoming, My registrations and, for reception (EELP HR and EELP Administrators), All recent; check in with badge number, check out, bulk check out, cancellation of the user's own registrations through EELP Request Action, record detail with the visit timeline.",
           list_onvisible(s, "Visitors"), "Tiles one per row; rows stack.", "Tiles in two columns; grid; detail panel.", "Tiles in four columns; grid with header; detail panel.",
           shell(s, "Visitors", "People", "Visitors", ["Visitors"], nav_cmd("PreRegister", s, "Add", "Pre-register visitor", "scrVisitorForm"), vs, panel), "Visitors", "list")

    # ================================================================== 15. Visitor pre-registration form
    s = "Vf"
    vf = [card("conForm_Vf", "conContent_Vf"), heading("lblFormTitle_Vf", "conForm_Vf", '"Pre-register a visitor"'),
          Ctl("conFields_Vf", "Horizontal container", "conForm_Vf", "Wrap", "LayoutWrap true, gap 16")]
    vf += field("Name", s, "Visitor name", Ctl("txtVisitorName_Vf", "Text input", "conFldName_Vf", "Input", "", "", [("MaxLength", "120")]), "conFields_Vf")
    vf += field("Company", s, "Company", Ctl("txtVisitorCompany_Vf", "Text input", "conFldCompany_Vf", "Input", "", "", [("MaxLength", "120")]), "conFields_Vf")
    vf += field("Date", s, "Visit date", Ctl("dpVisitDate_Vf", "Date picker", "conFldDate_Vf", "Input", "", "", [("DefaultDate", "varToday"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 1")]), "conFields_Vf")
    vf += field("Host", s, "Host (the person being visited)", Ctl("cmbVisitorHost_Vf", "Combo box", "conFldHost_Vf", "Input", "Search the company directory; defaults to you", "", [("Items", "Office365Users.SearchUserV2({searchTerm: Self.SearchText, top: 10, isSearchTermRequired: false}).value"), ("SearchFields", '["DisplayName", "Mail"]'), ("DisplayFields", '["DisplayName", "Mail"]'), ("SelectMultiple", "false"), ("IsSearchable", "true"), ("DefaultSelectedItems", "[Office365Users.MyProfileV2()]")]), "conFields_Vf")
    vf += field("Purpose", s, "Purpose of the visit", Ctl("txtVisitPurpose_Vf", "Text input", "conFldPurpose_Vf", "Input", "", "", [("MaxLength", "200")]), "conFields_Vf", "Parent.Width")
    vf += [Ctl("chkPrivacy_Vf", "Check box", "conForm_Vf", "Input.Check", "Full width", "", [("Text", '"The visitor has received the visitor privacy notice. Personal data is redacted " & Text(varVisitorRetentionDays) & " days after the visit."'), ("Default", "false")], aria="Visitor privacy notice received"),
           err_label("lblVisitorError_Vf", "conForm_Vf", "varVisitorError"), Ctl("conButtons_Vf", "Horizontal container", "conForm_Vf", "Row", "LayoutWrap true, gap 8")]
    vf += action("RegisterVisitor", s, "Send", "Register visitor", "@REGISTER_VISITOR", "conButtons_Vf", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    screen(15, "scrVisitorForm", "Visitor registration", s, "People", "Visitor pre-registration with privacy acknowledgement and host confirmation through the EELP Visitor Host Approval flow.",
           lines('Set(varActiveScreen, "Visitors");', 'Set(varVisitorError, "")'), "Fields stack.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "Visitor registration", "People", "Visitors", ["Visitors", "Pre-register visitor"], back_cmd(s), vf), "Visitors", "form")

    # ================================================================== 16. Documents register
    s = "Dc"
    dc = view_bar(s, [("My documents", "true"), ("All documents", HRA), ("Policies to acknowledge", "true")], 'If(%s, "All documents", "My documents")' % HRA)
    src = ('Switch(ddView_Dc.Selected.Label, "All documents", colOrgDocuments, "Policies to acknowledge", Filter(If(%s, colOrgDocuments, colDocuments), DocumentType = "Policy" && Status = "Approved" && (IsBlank(ExpiryDate) || ExpiryDate >= varToday)), colDocuments)' % HRA)
    acked = '!IsBlank(LookUp(colAcks, DocumentRef = ThisItem.Ref && Version = ThisItem.Version))'
    nextv = 'If(IsMatch(ThisItem.Version, "^\\d+\\.\\d+$"), First(Split(ThisItem.Version, ".")).Value & "." & Text(Value(Last(Split(ThisItem.Version, ".")).Value) + 1), ThisItem.Version & ".1")'
    row = action("Acknowledge", s, "DocumentCheckmark", "Acknowledge", "@ACKNOWLEDGE", "galGrid_Dc", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Approved" && !(%s)' % acked)
    row += action("NewVersion", s, "Add", "New version", 'Set(varDocPrefill, {Title: ThisItem.Title, DocumentType: ThisItem.DocumentType, Department: ThisItem.Department, Version: %s});\nNavigate(scrDocumentForm, ScreenTransition.None)' % nextv,
                  "galGrid_Dc", "Button.Subtle", vis='(%s || %s) && (ThisItem.Status = "Approved" || ThisItem.Status = "Rejected")' % (OWN, HRA))
    dc += grid(s, "", "conContent_Dc", "Documents", src,
               [("Title", "ThisItem.Title", "240"), ("Type", "ThisItem.DocumentType", "100"), ("Department", "ThisItem.Department", "120"), ("Version", "ThisItem.Version", "80"),
                ("Expiry", expiry("ThisItem") + ' & If(IsBlank(ThisItem.ExpiryDate), "", " " & Text(ThisItem.ExpiryDate, %s))' % DATE, "180"),
                ("Acknowledgement", 'If(ThisItem.Status <> "Approved", "", %s, "Acknowledged", "To acknowledge") & If(%s, " | " & Text(CountRows(Filter(colOrgAcks, DocumentRef = ThisItem.Ref && Version = ThisItem.Version))) & " recorded", "")' % (acked, HRA), "200")],
               [("All", "true"), ("Draft", 'row.Status = "Draft"'), ("Submitted", 'row.Status = "Submitted"'), ("Approved", 'row.Status = "Approved"'), ("Rejected", 'row.Status = "Rejected"'),
                ("Expiring", 'row.Status = "Approved" && !IsBlank(row.ExpiryDate) && row.ExpiryDate >= varToday && row.ExpiryDate <= DateAdd(varToday, 30, TimeUnit.Days)'),
                ("Expired", 'row.Status = "Approved" && !IsBlank(row.ExpiryDate) && row.ExpiryDate < varToday'),
                ("To acknowledge", 'row.Status = "Approved" && IsBlank(LookUp(colAcks, DocumentRef = row.Ref && Version = row.Version))')],
               [("Newest first", "ModifiedOn", False), ("Expiry date", "ExpiryDate", True), ("Title", "Title", True), ("Department", "Department", True)],
               ["Title", "Ref", "DocumentType", "Department", "Status", "Version"], "ThisItem.Status", row_actions=row,
               bulk=[("AckSelected", "DocumentCheckmark", "Acknowledge selected", bulk_acknowledge(), "true")], open_formula=open_record("Document"),
               empty=("No documents match.", "Select Submit document to send a document for approval, or choose another view."), search_words=("title", "reference", "type", "department"))
    panel = detail_panel(s, "galGrid_Dc", 'galGrid_Dc.Selected.Title & ", version " & galGrid_Dc.Selected.Version', "galGrid_Dc.Selected.Status",
                         [("Type and department", 'galGrid_Dc.Selected.DocumentType & ", " & galGrid_Dc.Selected.Department'), ("Expiry", expiry("galGrid_Dc.Selected")),
                          ("Approver", "galGrid_Dc.Selected.ApproverEmail"), ("Submitted by", "galGrid_Dc.Selected.Owner"),
                          ("Versions", 'Text(CountRows(Filter(If(%s, colOrgDocuments, colDocuments), Title = galGrid_Dc.Selected.Title)))' % HRA)],
                         [("PanelOpen", "History", "Open record, versions and timeline", open_record("Document", "galGrid_Dc.Selected"), "Button.Primary")])
    screen(16, "scrDocuments", "Documents", s, "Document", "Document register: own submissions, every document for EELP HR, and approved policies to acknowledge; version, expiry status (valid, expiring within 30 days, expired), read-and-acknowledge per version (Document Acknowledgements), new version from an approved or rejected document, bulk acknowledgement, record detail with versions and timeline.",
           list_onvisible(s, "Documents"), "Rows stack.", "Grid; detail panel.", "Grid with header; detail panel.",
           shell(s, "Documents", "Document", "Documents", ["Documents"], nav_cmd("SubmitDocument", s, "Add", "Submit document", "scrDocumentForm"), dc, panel), "Documents", "list")

    # ================================================================== 17. Document submission form
    s = "Df"
    df = [card("conForm_Df", "conContent_Df"), heading("lblFormTitle_Df", "conForm_Df", 'If(IsBlank(varDocPrefill), "Submit a document for approval", "Submit a new version of " & varDocPrefill.Title)'),
          Ctl("conFields_Df", "Horizontal container", "conForm_Df", "Wrap", "LayoutWrap true, gap 16")]
    df += field("Title", s, "Document title", Ctl("txtDocTitle_Df", "Text input", "conFldTitle_Df", "Input", "", "", [("MaxLength", "200"), ("Default", 'Coalesce(varDocPrefill.Title, "")')]), "conFields_Df")
    df += field("Type", s, "Document type", Ctl("ddDocType_Df", "Dropdown", "conFldType_Df", "Input", "", "", [("Items", "[%s]" % ", ".join('"%s"' % x for x in FIELDS["EelpDocumentType"]["c"])), ("AllowEmptySelection", "true"), ("Default", 'Coalesce(varDocPrefill.DocumentType, "")')]), "conFields_Df")
    df += field("Department", s, "Department", Ctl("ddDocDepartment_Df", "Dropdown", "conFldDepartment_Df", "Input", "", "", [("Items", DEPTS), ("AllowEmptySelection", "true"), ("Default", 'Coalesce(varDocPrefill.Department, "")')]), "conFields_Df")
    df += field("Version", s, "Version", Ctl("txtDocVersion_Df", "Text input", "conFldVersion_Df", "Input", "", "", [("Default", 'Coalesce(varDocPrefill.Version, "1.0")'), ("MaxLength", "10")]), "conFields_Df")
    df += field("Expiry", s, "Review or expiry date (optional)", Ctl("dpDocExpiry_Df", "Date picker", "conFldExpiry_Df", "Input", "", "", [("DefaultDate", "Blank()"), ("StartYear", "Year(varToday)"), ("EndYear", "Year(varToday) + 5")]), "conFields_Df")
    df += readonly("Approver", s, "Approver (from the Approval Matrix)", 'Coalesce(varDocApprover, "Select a document type and department")', "conFields_Df")
    df += field("File", s, "Document file: PDF, DOCX, XLSX or PPTX", Ctl("attDocument_Df", "Attachments (modern)", "conFldFile_Df", "Input.Attachment", "One file", "Document", [("MaxAttachments", "1")], aria="Document file"), "conFields_Df", "Parent.Width")
    df += [err_label("lblDocError_Df", "conForm_Df", "varDocError"), Ctl("conButtons_Df", "Horizontal container", "conForm_Df", "Row", "LayoutWrap true, gap 8")]
    df += action("DocSubmit", s, "Send", "Submit for approval", "@DOC_SUBMIT", "conButtons_Df", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")])
    for c in df:
        if c.name in ("ddDocType_Df", "ddDocDepartment_Df"):
            c.props.append(("OnChange", 'Set(varDocApprover, LookUp(colMatrix, DocumentType = ddDocType_Df.Selected.Value && Department = ddDocDepartment_Df.Selected.Value).ApproverEmail)'))
    screen(17, "scrDocumentForm", "Document submission", s, "Document", "Document submission and new versions: the file is stored in the department folder by the EELP Submit Document flow, the approver comes from the approval matrix (read-only), and the EELP Document Approval flow records the decision.",
           lines('Set(varActiveScreen, "Documents");', 'Set(varDocError, "");',
                 'Set(varDocApprover, If(IsBlank(varDocPrefill), "", LookUp(colMatrix, DocumentType = varDocPrefill.DocumentType && Department = varDocPrefill.Department).ApproverEmail));',
                 "Reset(txtDocTitle_Df); Reset(ddDocType_Df); Reset(ddDocDepartment_Df); Reset(txtDocVersion_Df)"),
           "Fields stack.", "Fields in two columns.", "Fields in two columns inside a card.",
           shell(s, "Document submission", "Document", "Documents", ["Documents", "Submit document"], back_cmd(s), df), "Documents", "form")

    # ================================================================== 18. Record detail (every module)
    s = "Rd"
    LIST_GO = "Switch(varRecord.ListScreen, %s)" % ", ".join('"%s", %s' % (k, GO(n)) for k, n in (("Le", "scrLeave"), ("Ec", "scrExpenses"), ("Ob", "scrOnboarding"), ("As", "scrAssets"),
                                                                                                   ("Vs", "scrVisitors"), ("Dc", "scrDocuments"), ("Ap", "scrManagerApprovals")))
    rd = [card("conRecHead_Rd", "conContent_Rd"),
          Ctl("conRecTitle_Rd", "Horizontal container", "conRecHead_Rd", "Row", "Wraps"),
          img("icoRecord_Rd", "conRecTitle_Rd", "DocumentBulletList", "Icon.Card", "24 x 24"),
          Ctl("lblRecModule_Rd", "Label", "conRecTitle_Rd", "Label.Caption", "", "", [("Text", 'Upper(varRecord.Module) & " | " & varRecord.Ref')]),
          pill("lblRecStatus_Rd", "conRecTitle_Rd", "varRecord.Status"),
          Ctl("lblRecTitle_Rd", "Label", "conRecHead_Rd", "Label.Display", "Full width", "", [("Text", "varRecord.Title")]),
          Ctl("lblRecSubtitle_Rd", "Label", "conRecHead_Rd", "Label.Body", "Full width", "", [("Text", "varRecord.Subtitle")]),
          Ctl("galTabs_Rd", "Gallery (horizontal)", "conContent_Rd", "Gallery.Tabs", "Height 44", "", [("Items", '["Overview", "Details", "Timeline", "Related"]'), ("Default", '{Value: varTab_Rd}'),
              ("OnSelect", "Set(varTab_Rd, ThisItem.Value)")], aria="Record tabs"),
          Ctl("lblTab_Rd", "Label", "galTabs_Rd", "Label.Strong", "template child, centred", "", [("Text", "ThisItem.Value"), ("Color", "If(ThisItem.Value = varTab_Rd, varTheme.Accent, varTheme.Text)"), ("Align", "Align.Center")]),
          card("conOverview_Rd", "conContent_Rd", None, "", 'varTab_Rd = "Overview"'),
          Ctl("lblNextTitle_Rd", "Label", "conOverview_Rd", "Label.Heading", "", "Info", [("Text", '"Next step"')]),
          Ctl("lblNextStep_Rd", "Label", "conOverview_Rd", "Label.Body", "Full width", "", [("Text", "varRecord.NextStep")]),
          Ctl("galKeyFacts_Rd", "Gallery (vertical)", "conOverview_Rd", "Gallery.Cards", "WrapCount 3 desktop, 2 tablet, 1 phone", "", [("Items", "FirstN(colRecordFields, 6)"), ("WrapCount", "If(App.Width >= varBreakpointTablet, 3, App.Width >= varBreakpointPhone, 2, 1)"), ("TemplateSize", "72"), ("Height", "240")], aria="Key facts"),
          Ctl("lblFactLabel_Rd", "Label", "galKeyFacts_Rd", "Label.Caption", "template child", "", [("Text", "ThisItem.Label")]),
          Ctl("lblFactValue_Rd", "Label", "galKeyFacts_Rd", "Label.Strong", "template child", "", [("Text", "ThisItem.Value")]),
          Ctl("lblLastEvent_Rd", "Label", "conOverview_Rd", "Label.Caption", "Full width", "History", [("Text", '"Latest event: " & If(CountRows(colTimeline) = 0, "none recorded", First(SortByColumns(colTimeline, "When", SortOrder.Descending)).Event & ", " & Text(First(SortByColumns(colTimeline, "When", SortOrder.Descending)).When, %s))' % DATETIME)]),
          card("conDetails_Rd", "conContent_Rd", None, "", 'varTab_Rd = "Details"'),
          Ctl("galFields_Rd", "Gallery (vertical)", "conDetails_Rd", "Gallery.List", "Height 560; two columns on desktop", "", [("Items", "colRecordFields"), ("WrapCount", WRAP2), ("TemplateSize", "64"), ("Height", "560")], aria="Record fields"),
          Ctl("lblFieldSection_Rd", "Label", "galFields_Rd", "Label.Caption", "template child", "", [("Text", 'Upper(ThisItem.Section) & " | " & ThisItem.Label')]),
          Ctl("lblFieldValue_Rd", "Label", "galFields_Rd", "Label.Body", "template child", "", [("Text", 'If(IsBlank(ThisItem.Value), "Not recorded", ThisItem.Value)')]),
          card("conTimeline_Rd", "conContent_Rd", None, "", 'varTab_Rd = "Timeline"'),
          Ctl("lblTimelineIntro_Rd", "Label", "conTimeline_Rd", "Label.Caption", "Full width", "",
              [("Text", '"Audit timeline, newest first: creation, approval tasks, decisions, reception and assignment events, and the processing notes written by the EELP flows. The complete change history is the version history of the item."')]),
          Ctl("galTimeline_Rd", "Gallery (vertical)", "conTimeline_Rd", "Gallery.Timeline", "Height 480", "", [("Items", 'SortByColumns(colTimeline, "When", SortOrder.Descending)')], aria="Audit timeline"),
          img("icoTimeline_Rd", "galTimeline_Rd", "History", "Icon.Action", "20 x 20, left rail"),
          Ctl("lblEventWhen_Rd", "Label", "galTimeline_Rd", "Label.Caption", "template child", "", [("Text", "Text(ThisItem.When, %s)" % DATETIME)]),
          Ctl("lblEvent_Rd", "Label", "galTimeline_Rd", "Label.Strong", "template child", "", [("Text", 'ThisItem.Event & If(IsBlank(ThisItem.Actor), "", " | " & ThisItem.Actor)')]),
          Ctl("lblEventDetail_Rd", "Label", "galTimeline_Rd", "Label.Caption", "template child", "", [("Text", "ThisItem.Detail")]),
          empty_label("lblTimelineEmpty_Rd", "conTimeline_Rd", "No event is recorded for this record yet.", "CountRows(colTimeline) = 0"),
          card("conRelated_Rd", "conContent_Rd", None, "", 'varTab_Rd = "Related"'),
          Ctl("galRelated_Rd", "Gallery (vertical)", "conRelated_Rd", "Gallery.List", "Height 480", "", [("Items", "colRelated"), ("TemplateSize", "72"), ("Height", "480")], aria="Related records"),
          Ctl("lblRelatedLabel_Rd", "Label", "galRelated_Rd", "Label.Strong", "template child", "", [("Text", "ThisItem.Label")]),
          Ctl("lblRelatedDetail_Rd", "Label", "galRelated_Rd", "Label.Caption", "template child", "", [("Text", "ThisItem.Detail")]),
          pill("lblRelatedStatus_Rd", "galRelated_Rd", "ThisItem.Status"),
          empty_label("lblRelatedEmpty_Rd", "conRelated_Rd", "No related record is visible to you.", "CountRows(colRelated) = 0")]
    screen(18, "scrRecord", "Record detail", s, "DocumentBulletList", "Record detail for every module (leave, expense, new hire, onboarding task, asset, assignment, visitor, document, approval task): header with status pill, tabs Overview (next step and key facts), Details (every field), Timeline (audit events) and Related (approval tasks, tasks, versions, assignments, balance transactions).",
           lines("If(IsBlank(varRecord), Navigate(scrHome, ScreenTransition.None));", 'Set(varActiveScreen, Switch(varRecord.ListScreen, "Le", "Leave", "Ec", "Expenses", "Ob", "Onboarding", "As", "Assets", "Vs", "Visitors", "Dc", "Documents", "Approvals"))'),
           "Tabs scroll; fields one column.", "Fields in two columns.", "Fields in two columns; key facts in three.",
           shell(s, "Record detail", "DocumentBulletList", None, ["Record detail"], back_cmd(s) + action("OpenList", s, "DocumentBulletList", "Open list", LIST_GO, "conCommand_" + s, "Button.Command"), rd),
           None, "detail")

    # ================================================================== 19. Administration diagnostics
    s = "Ad"
    src_text = sel("varDataSource", '"SharePoint Online"', '"Microsoft Dataverse"')
    ad = [Ctl("conDiagWrap_Ad", "Horizontal container", "conContent_Ad", "Wrap", "LayoutWrap true, gap 16"),
          card("conDiag_Ad", "conDiagWrap_Ad", COLS2), heading("lblDiagTitle_Ad", "conDiag_Ad", '"Environment"', "Database"),
          Ctl("lblDataSource_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Data source: " & %s' % src_text)]),
          Ctl("lblVersion_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Release: %s"' % SOLUTION_VERSION)]),
          Ctl("lblLastLoad_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Last load: " & If(IsBlank(varLastLoaded), "Not yet loaded", Text(varLastLoaded, "dd mmm yyyy hh:mm:ss") & " (" & Text(DateDiff(varLoadStarted, varLastLoaded, TimeUnit.Seconds)) & " s)")')]),
          Ctl("lblTheme_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Theme: " & If(varDark, "night", "day") & ". Screen width: " & Text(App.Width) & " px (" & If(App.Width < varBreakpointPhone, "phone", App.Width < varBreakpointTablet, "tablet", "desktop") & ")"')]),
          Ctl("lblApprovals_Ad", "Label", "conDiag_Ad", "Label.Body", "", "", [("Text", '"Approvals center: " & varApprovalsUrl')]),
          err_label("lblLoadError_Ad", "conDiag_Ad", "varLoadError"),
          card("conUser_Ad", "conDiagWrap_Ad", COLS2), heading("lblUserTitle_Ad", "conUser_Ad", '"Signed-in user"', "People"),
          Ctl("lblContext_Ad", "Label", "conUser_Ad", "Label.Body", "", "", [("Text", '"User context: " & If(varContextLoaded, "loaded from EELP Get User Context", "not available; role screens are hidden")')]),
          Ctl("lblManager_Ad", "Label", "conUser_Ad", "Label.Body", "", "", [("Text", '"Directory manager: " & If(varHasManager, varManagerEmail, "not recorded")')]),
          Ctl("lblRoles_Ad", "Label", "conUser_Ad", "Label.Body", "", "", [("Text", '"Groups: " & Concat(Filter(Table({N: "EELP HR", V: varIsHr}, {N: "EELP Finance", V: varIsFinance}, {N: "EELP Administrators", V: varIsAdministrator}, {N: "EELP Managers", V: varIsManager}), V), N, ", ")')]),
          Ctl("lblPersonaInfo_Ad", "Label", "conUser_Ad", "Label.Body", "", "", [("Text", '"Home page role: " & varPersona & ". Views available: " & Text(CountRows(colViews)) & ". Navigation items: " & Text(CountRows(colNavItems)) & "."')]),
          card("conCollections_Ad", "conContent_Ad"), heading("lblCollectionsTitle_Ad", "conCollections_Ad", '"Collections loaded"', "Database"),
          Ctl("lblCollectionsIntro_Ad", "Label", "conCollections_Ad", "Label.Caption", "Full width", "", [("Text", '"A collection that reaches the data row limit (2000) may be incomplete: narrow the loader filter in App.OnStart."')]),
          Ctl("galCollections_Ad", "Gallery (vertical)", "conCollections_Ad", "Gallery.List", "Height 480; two columns on desktop", "", [("Items", 'SortByColumns(colDiag, "Name", SortOrder.Ascending)'), ("WrapCount", WRAP2), ("TemplateSize", "56"), ("Height", "480")], aria="Collections loaded"),
          Ctl("lblCollectionName_Ad", "Label", "galCollections_Ad", "Label.Strong", "template child", "", [("Text", 'ThisItem.Name & ": " & Text(ThisItem.Rows) & " rows"')]),
          Ctl("lblCollectionAudience_Ad", "Label", "galCollections_Ad", "Label.Caption", "template child", "", [("Text", "ThisItem.Audience")]),
          pill("lblCollectionState_Ad", "galCollections_Ad", 'If(ThisItem.Rows >= 2000, "Limit reached", "Valid")')]
    diag = "ClearCollect(colDiag, Table(%s))" % ", ".join('{Name: "%s", Rows: CountRows(%s), Audience: "%s"}' % (n, n, aud) for n, _, _, _, _, aud in COLLECTIONS)
    screen(19, "scrAdminDiagnostics", "Administration", s, "Settings", "Diagnostics for EELP Administrators: data source, release, last load and its duration, theme and breakpoint, approvals center, user context, directory manager, group membership, home role, and the row count of every collection against the data row limit.",
           lines('If(!varIsAdministrator, Navigate(scrHome, ScreenTransition.None));', 'Set(varActiveScreen, "Administration");', diag),
           "Cards stack.", "Cards in two columns.", "Cards in two columns.", shell(s, "Administration", "Settings", "Administration", ["Administration"], [], ad), "Administration", "admin")


# My work: built on Home and My work OnVisible from the personal collections
MYWORK_BUILD = lines(
    "ClearCollect(colMyWork,",
    '  ForAll(colLeaveRequests As r, {Kind: "Request", Module: "Leave", Ref: r.Ref, Title: r.LeaveType & " leave, " & Text(r.Days) & " working days", Status: r.Status, Due: r.StartDate, ModifiedOn: r.ModifiedOn, Target: "Le", View: "My leave"}),',
    '  ForAll(colExpenseClaims As r, {Kind: "Request", Module: "Expense", Ref: r.Ref, Title: r.Category & ", " & ' + money("r.Amount", "r.CurrencyCode") + ', Status: r.Status, Due: r.ExpenseDate, ModifiedOn: r.ModifiedOn, Target: "Ec", View: "My claims"}),',
    '  ForAll(colNewHires As r, {Kind: "Request", Module: "Onboarding", Ref: r.Ref, Title: "New hire " & r.EmployeeName, Status: r.Status, Due: r.StartDate, ModifiedOn: r.ModifiedOn, Target: "Ob", View: "My new hire requests"}),',
    '  ForAll(colDocuments As r, {Kind: "Request", Module: "Document", Ref: r.Ref, Title: r.Title & ", version " & r.Version, Status: r.Status, Due: r.ExpiryDate, ModifiedOn: r.ModifiedOn, Target: "Dc", View: "My documents"}),',
    '  ForAll(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled") As r, {Kind: "Task", Module: "Onboarding", Ref: r.RequestRef, Title: r.TaskName, Status: r.Status, Due: r.DueDate, ModifiedOn: r.ModifiedOn, Target: "Ob", View: "My onboarding tasks"}),',
    '  ForAll(colApprovals As r, {Kind: "Approval", Module: r.Module, Ref: r.Ref, Title: r.Stage & " decision: " & r.Summary, Status: ' + sla("r") + ', Due: r.DueDate, ModifiedOn: r.CreatedOn, Target: "Ap", View: "Awaiting my decision"}),',
    '  ForAll(Filter(colVisitors, HostEmail = varUserEmail && VisitDate >= varToday && (Status = "Submitted" || Status = "Expected" || Status = "Checked In")) As r, {Kind: "Visitor", Module: "Visitor", Ref: r.VisitorName, Title: Coalesce(r.Company, "Visitor") & ", " & Coalesce(r.Purpose, ""), Status: r.Status, Due: r.VisitDate, ModifiedOn: r.ModifiedOn, Target: "Vs", View: "My registrations"}),',
    '  ForAll(Filter(colMyAssets, Status = "Active") As r, {Kind: "Asset", Module: "Asset", Ref: r.AssetTag, Title: r.AssetName, Status: r.Status, Due: r.ReturnDate, ModifiedOn: %s, Target: "As", View: "My assets"}),' % dt("r.AssignedDate"),
    '  ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgDocuments, colDocuments) As d, d.DocumentType = "Policy" && d.Status = "Approved" && (IsBlank(d.ExpiryDate) || d.ExpiryDate >= varToday) && IsBlank(LookUp(colAcks, DocumentRef = d.Ref && Version = d.Version))) As r, {Kind: "Acknowledgement", Module: "Document", Ref: r.Ref, Title: "Acknowledge " & r.Title & ", version " & r.Version, Status: "To acknowledge", Due: r.ExpiryDate, ModifiedOn: r.ModifiedOn, Target: "Dc", View: "Policies to acknowledge"})',
    ")")
