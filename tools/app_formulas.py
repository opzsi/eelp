"""Write formulas of the app specification (Patch, flow calls) and App.OnStart."""
import app_context as appctx
from app_controls import *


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
    first = ['// 1. Data source switch. Single configuration point: "SharePoint" (default) or "Dataverse".', 'Set(varDataSource, "SharePoint");'] if appctx.MODE == "ALL" else \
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
