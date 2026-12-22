"""Screens and controls of the app specification (build_screens)."""
import app_context as appctx
from app_formulas import *


# ================================================================== Home (My workload)
def build_screens():
    del SCREENS[:]
    hm = [Ctl("lblGreeting_Hm", "Label", "conContent_Hm", "Label.Heading", "Full width", "", [("Text", '"Good " & If(Hour(Now()) < 12, "morning", Hour(Now()) < 17, "afternoon", "evening") & ", " & varUserName')]),
          Ctl("lblWorkloadIntro_Hm", "Label", "conContent_Hm", "Label.Body", "Full width", "", [("Text", '"My workload shows what needs your attention today. Operations figures for Human Resources, Finance and administrators are on the Operations overview screen."')]),
          err_label("lblLoadError_Hm", "conContent_Hm", "varLoadError"),
          err_label("lblContextError_Hm", "conContent_Hm", "varContextError"),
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
        'Set(varLeaveOverlap, CountRows(Filter(colLeaveRequests, (Status = "Draft" || Status = "Submitted" || Status = "Approved") && StartDate <= dpLeaveEnd_Lv.SelectedDate && EndDate >= dpLeaveStart_Lv.SelectedDate)) > 0)'))]))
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
    rq += action("SubmitDraftLeave", "Rq", "Send", "Submit draft", "@SUBMIT_DRAFT_LEAVE", "galLeave_Rq", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft"')
    rq += action("CancelLeave", "Rq", "CalendarCancel", "Cancel request", "@CANCEL_LEAVE", "galLeave_Rq", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CANCEL_LEAVE_WHEN)
    rq += [empty_label("lblLeaveEmpty_Rq", "conLeave_Rq", "You have no leave requests.", "CountRows(colLeaveRequests) = 0"),
           card("conExpense_Rq", "conContent_Rq", None, "", 'rdoType_Rq.Selected.Value = "Expense claims"'), heading("lblExpenseTitle_Rq", "conExpense_Rq", '"Expense claims"'),
           Ctl("galExpense_Rq", "Gallery (vertical)", "conExpense_Rq", "Gallery.List", "Height 440", "", [("Items", 'SortByColumns(colExpenseClaims, "ExpenseDate", SortOrder.Descending)'), ("TemplateSize", "112"), ("WrapCount", WRAP2)]),
           Ctl("lblExpenseRef_Rq", "Label", "galExpense_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.Category')]),
           Ctl("lblExpenseDetail_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", money("ThisItem.Amount", "ThisItem.CurrencyCode") + ' & " | " & Text(ThisItem.ExpenseDate, %s)' % DATE)]),
           Ctl("lblExpenseStatus_Rq", "Label", "galExpense_Rq", "Label.Status", "template child", "", [("Text", 'ThisItem.Status & If(ThisItem.Stage = "Finance Review", " (Finance Review)", "")'), ("Color", STATUS_COLOR)]),
           Ctl("lblExpenseComment_Rq", "Label", "galExpense_Rq", "Label.Caption", "template child", "", [("Text", 'If(IsBlank(ThisItem.DecisionComment), If(IsBlank(ThisItem.AuditNote), "", ThisItem.AuditNote), "Decision Comment: " & ThisItem.DecisionComment)')])]
    rq += action("SubmitDraftClaim", "Rq", "Send", "Submit draft", "@SUBMIT_DRAFT_CLAIM", "galExpense_Rq", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft"')
    rq += action("CancelClaim", "Rq", "DismissCircle", "Cancel claim", "@CANCEL_CLAIM", "galExpense_Rq", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CANCEL_CLAIM_WHEN)
    rq += [empty_label("lblExpenseEmpty_Rq", "conExpense_Rq", "You have no expense claims.", "CountRows(colExpenseClaims) = 0"),
           card("conDocuments_Rq", "conContent_Rq", None, "", 'rdoType_Rq.Selected.Value = "Documents"'), heading("lblDocumentsTitle_Rq", "conDocuments_Rq", '"Documents"'),
           Ctl("galDocuments_Rq", "Gallery (vertical)", "conDocuments_Rq", "Gallery.List", "Height 440", "", [("Items", 'SortByColumns(colDocuments, "ModifiedOn", SortOrder.Descending)'), ("TemplateSize", "88"), ("WrapCount", WRAP2)]),
           Ctl("lblDocumentRef_Rq", "Label", "galDocuments_Rq", "Label.Body", "template child", "", [("Text", 'ThisItem.Title & ", version " & ThisItem.Version')]),
           Ctl("lblDocumentStatus_Rq", "Label", "galDocuments_Rq", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)]),
           empty_label("lblDocumentsEmpty_Rq", "conDocuments_Rq", "You have not submitted any documents.", "CountRows(colDocuments) = 0")]
    screen(4, "scrMyRequests", "My requests", "Rq", "DocumentBulletList", "The user's own leave requests, expense claims and documents with status, decision comment or audit note; submission of drafts and cancellation of leave and claims through the EELP Request Action flow where the lifecycle allows it.",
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
           Ctl("galNewHires_Ob", "Gallery (vertical)", "conRequests_Ob", "Gallery.List", "Height 360", "", [("Items", 'SortByColumns(colNewHires, "StartDate", SortOrder.Descending)'), ("TemplateSize", "112"), ("WrapCount", WRAP2)]),
           Ctl("lblNewHireRef_Ob", "Label", "galNewHires_Ob", "Label.Body", "template child", "", [("Text", 'ThisItem.Ref & " | " & ThisItem.EmployeeName & ", " & ThisItem.JobTitle')]),
           Ctl("lblNewHireStatus_Ob", "Label", "galNewHires_Ob", "Label.Status", "template child", "", [("Text", "ThisItem.Status"), ("Color", STATUS_COLOR)])]
    ob += action("SubmitDraftNewHire", "Ob", "Send", "Submit draft", "@SUBMIT_DRAFT_NEWHIRE", "galNewHires_Ob", "Button.Primary", extra=[("DisplayMode", "If(varSubmitting || !varHasManager, DisplayMode.Disabled, DisplayMode.Edit)")], vis='ThisItem.Status = "Draft"')
    ob += action("CancelNewHire", "Ob", "DismissCircle", "Cancel request", "@CANCEL_NEWHIRE", "galNewHires_Ob", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CANCEL_NEWHIRE_WHEN)
    ob += [empty_label("lblNewHiresEmpty_Ob", "conRequests_Ob", "You have no new hire requests.", "CountRows(colNewHires) = 0"),
           card("conTasks_Ob", "conContent_Ob"), heading("lblTasksTitle_Ob", "conTasks_Ob", '"Onboarding tasks assigned to you"'),
           Ctl("galTasks_Ob", "Gallery (vertical)", "conTasks_Ob", "Gallery.List", "Height 360", "", [("Items", 'SortByColumns(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled"), "DueDate", SortOrder.Ascending)'), ("TemplateSize", "120"), ("WrapCount", WRAP2)]),
           Ctl("lblTaskName_Ob", "Label", "galTasks_Ob", "Label.Body", "template child", "", [("Text", 'ThisItem.TaskName & " | " & ThisItem.RequestRef')]),
           Ctl("lblTaskDue_Ob", "Label", "galTasks_Ob", "Label.Caption", "template child", "", [("Text", '"Due " & Text(ThisItem.DueDate, %s) & " | " & ThisItem.Status' % DATE)]),
           Ctl("ddTaskStatus_Ob", "Dropdown", "galTasks_Ob", "Input", "template child", "", [("Items", '["Not Started", "In Progress", "Blocked", "Completed"]'), ("Default", "ThisItem.Status")])]
    ob += action("SaveTask", "Ob", "Checkmark", "Save status", "@SAVE_TASK", "galTasks_Ob", "Button.Secondary")
    ob.append(empty_label("lblTasksEmpty_Ob", "conTasks_Ob", "No onboarding tasks are assigned to you.", 'CountRows(Filter(colTasks, Status <> "Completed" && Status <> "Cancelled")) = 0'))
    screen(7, "scrOnboarding", "Onboarding", "Ob", "PersonAdd", "New hire request by the hiring manager (saved as a draft, submitted through the EELP Request Action flow, approved by the hiring manager's directory manager), submission of drafts and cancellation of own requests, and status updates on onboarding tasks assigned to the user.",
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
    vs += [card("conList_Vs", "conContent_Vs"), heading("lblListTitle_Vs", "conList_Vs", 'If(varIsHr || varIsAdministrator, "Visitors today and your registrations", "Your visitor registrations")'),
           Ctl("galVisitors_Vs", "Gallery (vertical)", "conList_Vs", "Gallery.List", "Height 400", "", [("Items", 'SortByColumns(If(varIsHr || varIsAdministrator, Filter(colVisitors, VisitDate = varToday || RegisteredBy = varUserEmail), colVisitors), "VisitDate", SortOrder.Descending)'), ("TemplateSize", "136"), ("WrapCount", WRAP2)]),
           Ctl("lblVisitorName_Vs", "Label", "galVisitors_Vs", "Label.Body", "template child", "", [("Text", 'ThisItem.VisitorName & ", " & ThisItem.Company')]),
           Ctl("lblVisitorDetail_Vs", "Label", "galVisitors_Vs", "Label.Caption", "template child", "", [("Text", 'Text(ThisItem.VisitDate, %s) & " | Host " & ThisItem.HostEmail & " | " & ThisItem.Status' % DATE)]),
           Ctl("txtBadge_Vs", "Text input", "galVisitors_Vs", "Input", "template child, reception only", "", [("HintText", '"Badge number"'), ("MaxLength", "20"), ("Visible", '(varIsHr || varIsAdministrator) && ThisItem.Status = "Expected"')])]
    vs += action("Arrive", "Vs", "Checkmark", "Record arrival", "@VISITOR_ARRIVE", "galVisitors_Vs", "Button.Secondary", vis='(varIsHr || varIsAdministrator) && ThisItem.Status = "Expected"')
    vs += action("Depart", "Vs", "ArrowReset", "Record departure", "@VISITOR_DEPART", "galVisitors_Vs", "Button.Secondary", vis='(varIsHr || varIsAdministrator) && ThisItem.Status = "Checked In"')
    vs += action("CancelVisit", "Vs", "DismissCircle", "Cancel visit", "@CANCEL_VISIT", "galVisitors_Vs", "Button.Secondary", extra=[("DisplayMode", "If(varSubmitting, DisplayMode.Disabled, DisplayMode.Edit)")], vis=CANCEL_VISIT_WHEN)
    vs.append(empty_label("lblVisitorsEmpty_Vs", "conList_Vs", "No visitors to show.", "CountRows(colVisitors) = 0"))
    screen(9, "scrVisitors", "Visitors", "Vs", "People", "Visitor registration with privacy acknowledgement and host confirmation through the EELP Visitor Host Approval flow; cancellation of the user's own registrations through the EELP Request Action flow; for reception (EELP HR and EELP Administrators), arrival with badge number and departure.",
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
