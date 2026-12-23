"""Write formulas of the app specification (Patch, flow calls) and App.OnStart."""
import app_context as appctx
from app_controls import *


# when a requester may cancel; the same expression drives the button visibility and the guard in the formula.
# EELP Request Action enforces the same transitions on the server (tools/flows_app.py REQUEST_ACTIONS).
CANCEL_LEAVE_WHEN = 'ThisItem.Status = "Draft" || ThisItem.Status = "Submitted" || (ThisItem.Status = "Approved" && ThisItem.StartDate > varToday)'
CANCEL_CLAIM_WHEN = 'ThisItem.Status = "Draft" || ThisItem.Status = "Submitted"'
CANCEL_NEWHIRE_WHEN = 'ThisItem.Status = "Draft" || ThisItem.Status = "Submitted"'
CANCEL_VISIT_WHEN = 'ThisItem.RegisteredBy = varUserEmail && (ThisItem.Status = "Submitted" || ThisItem.Status = "Expected")'


def leave_submit():
    pairs = lambda status: [("Title", "varRef", "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpLeaveType", "ddLeaveType_Lv.Selected.Value", "c"),
                            ("EelpLeaveStart", "dpLeaveStart_Lv.SelectedDate", "v"), ("EelpLeaveEnd", "dpLeaveEnd_Lv.SelectedDate", "v"), ("EelpDays", "varLeaveDays", "v"),
                            ("EelpReason", "Trim(txtLeaveReason_Lv.Text)", "v"), ("EelpLeaveStatus", status, "c"), ("EelpManagerEmail", "varManagerEmail", "v"),
                            ("EelpFlowStage", '"Not Started"', "c")]
    T = "Leave Requests"
    create = per_source(lambda s: lines(
        "If(%s, Set(varRef, varRef & \"-\" & Text(RandBetween(10, 99))));" % Src(T, s).ref_taken("varRef"),
        "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs('"Draft"')))))
    row = lambda status: ('{ItemId: varSavedId, Ref: varRef, LeaveType: ddLeaveType_Lv.Selected.Value, StartDate: dpLeaveStart_Lv.SelectedDate, EndDate: dpLeaveEnd_Lv.SelectedDate, Days: varLeaveDays, '
                          'Reason: Trim(txtLeaveReason_Lv.Text), Status: "%s", Stage: "Not Started", ManagerEmail: varManagerEmail, DecisionComment: "", DecisionBy: "", AuditNote: "", ModifiedOn: Now()}' % status)
    keep_draft = "Collect(colLeaveRequests, %s)" % row("Draft")
    after_ok = lines(request_action(T, "varSavedId", "Submit") + ";",
                     'If(varActionResult.status <> "Completed",',
                     "  " + keep_draft + ";",
                     '  Notify("Leave request " & varRef & " was saved as a draft but not submitted: " & varActionResult.message & " Your entries are kept. Open the Leave register and select Submit draft to try again.", NotificationType.Warning),',
                     "  Collect(colLeaveRequests, %s);" % row("Submitted"),
                     '  Notify("Leave request " & varRef & " was sent to " & varManagerName & " for approval." & If(IsBlank(varAttachResult.filename), "", " Attached file: " & varAttachResult.filename & "."), NotificationType.Success);',
                     "  Navigate(scrLeave, ScreenTransition.None))")
    return lines(
        "Select(btnLeaveRecalc_Lv);",
        "Set(varLeaveError, If(",
        "  !varHasManager, " + NO_MANAGER + ",",
        '  IsBlank(ddLeaveType_Lv.Selected.Value), "Select a leave type.",',
        '  IsBlank(dpLeaveStart_Lv.SelectedDate) || IsBlank(dpLeaveEnd_Lv.SelectedDate), "Select a start date and an end date.",',
        '  dpLeaveEnd_Lv.SelectedDate < dpLeaveStart_Lv.SelectedDate, "The end date must not be earlier than the start date.",',
        '  dpLeaveStart_Lv.SelectedDate < varToday, "The start date must not be in the past.",',
        '  varLeaveDays < 1, "The selected period contains no working days.",',
        '  varLeaveOverlap, "The selected period overlaps another leave request that is a draft, submitted or approved. Submit or cancel the unsent draft in the Leave register.",',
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
        "    " + indent(attach_and_submit(T, "attLeave_Lv", "varSavedId", after_ok, "Leave request", keep_draft), 4) + ",",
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
    row = lambda status: ('{ItemId: varSavedId, Ref: varRef, Category: ddExpenseCategory_Ex.Selected.Value, Amount: Value(txtExpenseAmount_Ex.Text), CurrencyCode: ddExpenseCurrency_Ex.Selected.Value, '
                          'ExpenseDate: dpExpenseDate_Ex.SelectedDate, Notes: Trim(txtExpenseNotes_Ex.Text), Status: "%s", Stage: "Not Started", ManagerEmail: varManagerEmail, DecisionComment: "", AuditNote: "", ModifiedOn: Now()}' % status)
    keep_draft = "Collect(colExpenseClaims, %s)" % row("Draft")
    after_ok = lines(request_action(T, "varSavedId", "Submit") + ";",
                     'If(varActionResult.status <> "Completed",',
                     "  " + keep_draft + ";",
                     '  Notify("Expense claim " & varRef & " was saved as a draft but not submitted: " & varActionResult.message & " Your entries are kept. Open the Expense register and select Submit draft to try again.", NotificationType.Warning),',
                     "  Collect(colExpenseClaims, %s);" % row("Submitted"),
                     '  Notify("Expense claim " & varRef & " was sent to " & varManagerName & " for approval." & If(IsBlank(varAttachResult.filename), "", " Attached receipt: " & varAttachResult.filename & "."), NotificationType.Success);',
                     "  Navigate(scrExpenses, ScreenTransition.None))")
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
        '  CountRows(Filter(colExpenseClaims, Category = ddExpenseCategory_Ex.Selected.Value && Amount = Value(txtExpenseAmount_Ex.Text) && ExpenseDate = dpExpenseDate_Ex.SelectedDate && Status <> "Rejected" && Status <> "Cancelled")) > 0, "A claim with the same category, amount and date already exists. If it is an unsent draft, submit or cancel it in the Expense register.",',
        '  ""));',
        "If(",
        "  !IsBlank(varExpenseError),",
        "  Notify(varExpenseError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "EX-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    " + indent(attach_and_submit(T, "attReceipt_Ex", "varSavedId", after_ok, "Expense claim", keep_draft), 4) + ",",
        '    Notify("The expense claim could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def cancel(T, allowed_expr, coll, label, approved_note="", upd='{Status: "Cancelled", ModifiedOn: Now()}', subject=None):
    """Requesters cannot edit their items; the EELP Request Action flow checks ownership and the transition."""
    return lines(
        "If(",
        "  !(%s)," % allowed_expr,
        '  Notify("This %s can no longer be cancelled. Current status: " & ThisItem.Status & ".", NotificationType.Warning),' % label,
        "  Set(varSubmitting, true);",
        "  " + request_action(T, "ThisItem.ItemId", "Cancel") + ";",
        "  If(",
        '    varActionResult.status = "Completed",',
        *["    UpdateIf(%s, ItemId = ThisItem.ItemId, %s);" % (c_, upd) for c_ in ([coll] if isinstance(coll, str) else coll)],
        '    Notify(%s & " was cancelled.%s", NotificationType.Success),' % (subject or '"%s " & ThisItem.Ref' % (label[0].upper() + label[1:]), approved_note),
        '    Notify("The %s was not cancelled: " & varActionResult.message, NotificationType.Warning)' % label,
        "  );",
        "  Set(varSubmitting, false)",
        ")")


DRAFT_CHECKS = {  # checks of the form that still apply when a saved draft is submitted again (the flows check the rest)
    "Leave Requests": [('ThisItem.StartDate < varToday', '"The start date of this draft is in the past. Cancel the draft and enter a new request."'),
                       ('CountRows(Filter(colLeaveRequests, ItemId <> ThisItem.ItemId && (Status = "Submitted" || Status = "Approved") && StartDate <= ThisItem.EndDate && EndDate >= ThisItem.StartDate)) > 0',
                        '"This draft overlaps another leave request that is submitted or approved. Cancel the draft or the other request."')],
    "Expense Claims": [('ThisItem.ExpenseDate < DateAdd(varToday, -90, TimeUnit.Days)', '"Claims older than 90 days cannot be submitted. Contact Finance for an exception."')],
    "New Hire Requests": [('ThisItem.StartDate < DateAdd(varToday, 5, TimeUnit.Days)', '"The start date of this draft is less than 5 days ahead. Cancel the draft and enter a new request with a later start date."')],
}


def submit_draft(T, coll, label, upd):
    """A draft whose submission failed is submitted again from its list, without retyping. Repeats the form checks that
    still apply; the approval flows repeat the manager, balance, receipt and reference checks on the server."""
    return lines(
        "If(",
        '  ThisItem.Status <> "Draft",',
        '  Notify("Only a draft %s can be submitted. Current status: " & ThisItem.Status & ".", NotificationType.Warning),' % label,
        "  !varHasManager,",
        "  Notify(" + NO_MANAGER + ", NotificationType.Warning),",
        *["  %s,\n  Notify(%s, NotificationType.Warning)," % (c, m) for c, m in DRAFT_CHECKS[T]],
        "  Set(varSubmitting, true);",
        "  " + request_action(T, "ThisItem.ItemId", "Submit") + ";",
        "  If(",
        '    varActionResult.status = "Completed",',
        *["    UpdateIf(%s, ItemId = ThisItem.ItemId, %s);" % (c_, upd) for c_ in ([coll] if isinstance(coll, str) else coll)],
        '    Notify("%s " & ThisItem.Ref & " was sent to " & varManagerName & " for approval.", NotificationType.Success),' % (label[0].upper() + label[1:]),
        '    Notify("%s " & ThisItem.Ref & " was not submitted and stays a draft: " & varActionResult.message, NotificationType.Warning)' % (label[0].upper() + label[1:]),
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def newhire_submit():
    T = "New Hire Requests"
    pairs = [("Title", "varRef", "v"), ("EelpEmployeeName", "Trim(txtNewHireName_Nh.Text)", "v"), ("EelpNewHireEmail", "Lower(Trim(txtNewHireEmail_Nh.Text))", "v"),
             ("EelpJobTitle", "Trim(txtJobTitle_Nh.Text)", "v"), ("EelpDepartment", "ddDepartment_Nh.Selected.Value", "c"), ("EelpHireStartDate", "dpHireStart_Nh.SelectedDate", "v"),
             ("EelpManagerEmail", "varUserEmail", "v"), ("EelpApproverEmail", "varManagerEmail", "v"), ("EelpRequestStatus", '"Draft"', "c"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: lines("If(%s, Set(varRef, varRef & \"-\" & Text(RandBetween(10, 99))));" % Src(T, s).ref_taken("varRef"), "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs))))
    row = lambda status: ('{ItemId: varSavedId, Ref: varRef, EmployeeName: Trim(txtNewHireName_Nh.Text), JobTitle: Trim(txtJobTitle_Nh.Text), Department: ddDepartment_Nh.Selected.Value, '
                          'StartDate: dpHireStart_Nh.SelectedDate, ApproverEmail: varManagerEmail, Status: "%s", DecisionComment: "", ModifiedOn: Now()}' % status)
    return lines(
        "Set(varNewHireError, If(",
        "  !varHasManager, " + NO_MANAGER + ",",
        '  Len(Trim(txtNewHireName_Nh.Text)) < 3, "Enter the full name of the new employee.",',
        '  !IsBlank(txtNewHireEmail_Nh.Text) && !IsMatch(Trim(txtNewHireEmail_Nh.Text), Match.Email), "Enter a valid email address or leave it empty.",',
        '  Len(Trim(txtJobTitle_Nh.Text)) < 2, "Enter the job title.",',
        '  IsBlank(ddDepartment_Nh.Selected.Value), "Select the department.",',
        '  dpHireStart_Nh.SelectedDate < DateAdd(varToday, 5, TimeUnit.Days), "The start date must be at least 5 days ahead so that IT, Human Resources and Facilities can prepare.",',
        '  CountRows(Filter(colNewHires, Status = "Draft" && Lower(EmployeeName) = Lower(Trim(txtNewHireName_Nh.Text)))) > 0, "An unsent draft for this employee exists. Submit or cancel it in the Onboarding register, view My new hire requests.",',
        '  ""));',
        "If(",
        "  !IsBlank(varNewHireError),",
        "  Notify(varNewHireError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "NH-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    " + request_action(T, "varSavedId", "Submit") + ";",
        "    If(",
        '      varActionResult.status = "Completed",',
        "      Collect(colNewHires, %s);" % row("Submitted"),
        '      Notify("New hire request " & varRef & " was sent to " & varManagerName & " for approval.", NotificationType.Success);',
        "      Reset(txtNewHireName_Nh); Reset(txtNewHireEmail_Nh); Reset(txtJobTitle_Nh); Reset(ddDepartment_Nh); Reset(dpHireStart_Nh);",
        "      Navigate(scrOnboarding, ScreenTransition.None),",
        "      Collect(colNewHires, %s);" % row("Draft"),
        '      Notify("New hire request " & varRef & " was saved as a draft but not submitted: " & varActionResult.message & " Your entries are kept. Select Submit draft in the Onboarding register to try again.", NotificationType.Warning)',
        "    ),",
        '    Notify("The new hire request could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def save_task(dd, colls):
    """Task status update by the assignee or Human Resources; dd is the status dropdown in the task row."""
    T = "Onboarding Tasks"
    write = per_source(lambda s: Src(T, s).upd("ThisItem.ItemId", [("EelpTaskState", "%s.Selected.Value" % dd, "c"),
                                                                     ("EelpAuditNote", '"Status set to " & %s.Selected.Value & " by " & varUserEmail & " on " & Text(Now(), "yyyy-mm-dd hh:mm")' % dd, "v")]))
    return lines("IfError(", "  " + indent(write, 2) + ";",
                 *["  UpdateIf(%s, ItemId = ThisItem.ItemId, {Status: %s.Selected.Value, ModifiedOn: Now()});" % (c, dd) for c in colls],
                 '  Notify("Task " & ThisItem.TaskName & " is now " & %s.Selected.Value & ".", NotificationType.Success),' % dd,
                 '  Notify("The task status could not be saved. " & ' + ERR_TAIL + ', NotificationType.Error)', ")")


def bulk_complete_tasks(scope):
    """Marks every selected task Completed; each write is checked, failures are counted and reported."""
    T = "Onboarding Tasks"
    write = per_source(lambda s: Src(T, s).upd("x.ItemId", [("EelpTaskState", '"Completed"', "c"),
                                                              ("EelpAuditNote", '"Status set to Completed by " & varUserEmail & " on " & Text(Now(), "yyyy-mm-dd hh:mm") & " (bulk action)"', "v")]))
    n = 'CountRows(Filter(colSelected, Screen = "%s"))' % scope
    return lines(
        "Set(varSubmitting, true);",
        "Clear(colBulkFailed);",
        'ForAll(Filter(colSelected, Screen = "%s") As x,' % scope,
        "  IfError(",
        "    " + indent(write, 4) + ";",
        '    UpdateIf(colTasks, ItemId = x.ItemId, {Status: "Completed", ModifiedOn: Now()});',
        '    UpdateIf(colOrgTasks, ItemId = x.ItemId, {Status: "Completed", ModifiedOn: Now()}),',
        "    Collect(colBulkFailed, {ItemId: x.ItemId})",
        "  )",
        ");",
        'Notify(If(CountRows(colBulkFailed) = 0, Text(%s) & " tasks are now Completed.", Text(CountRows(colBulkFailed)) & " of " & Text(%s) & " tasks could not be saved. Refresh and try the remaining tasks again. If the problem continues, contact the EELP Administrators group."), If(CountRows(colBulkFailed) = 0, NotificationType.Success, NotificationType.Warning));' % (n, n),
        'RemoveIf(colSelected, Screen = "%s");' % scope,
        "Set(varSubmitting, false)")


def assign_asset():
    T = "Asset Assignments"
    pairs = [("Title", "varRef", "v"), ("EelpAssetTag", "ddAsset_Af.Selected.AssetTag", "v"), ("EelpAssigneeEmail", "Lower(cmbAssignee_Af.Selected.Mail)", "v"),
             ("EelpAssignedDate", "dpAssigned_Af.SelectedDate", "v"), ("EelpAssignmentStatus", '"Active"', "c")]
    create = per_source(lambda s: Src(T, s).new(pairs))
    return lines(
        "Set(varAssetError, If(",
        '  IsBlank(ddAsset_Af.Selected.AssetTag), "Select an available asset.",',
        '  IsBlank(cmbAssignee_Af.Selected.Mail), "Select the employee from the directory.",',
        '  dpAssigned_Af.SelectedDate > varToday, "The assignment date must not be in the future.",',
        '  ""));',
        "If(!IsBlank(varAssetError), Notify(varAssetError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "AS-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    RemoveIf(colAvailableAssets, AssetTag = ddAsset_Af.Selected.AssetTag);",
        '    Collect(colAssignments, {ItemId: "", Ref: varRef, AssetTag: ddAsset_Af.Selected.AssetTag, AssigneeEmail: Lower(cmbAssignee_Af.Selected.Mail), AssignedDate: dpAssigned_Af.SelectedDate, ReturnDate: Blank(), Status: "Active", AuditNote: "", CreatedOn: Now(), ModifiedOn: Now()});',
        '    UpdateIf(colAssets, AssetTag = ddAsset_Af.Selected.AssetTag, {Status: "Assigned"});',
        '    Notify("Asset " & ddAsset_Af.Selected.AssetTag & " is recorded as assigned to " & cmbAssignee_Af.Selected.DisplayName & ". The asset register will be updated within a few minutes.", NotificationType.Success);',
        "    Set(varAssetPrefill, \"\"); Reset(ddAsset_Af); Reset(cmbAssignee_Af);",
        "    Navigate(scrAssets, ScreenTransition.None),",
        '    Notify("The assignment could not be recorded. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def close_assignment(status, note_expr, label, what):
    T = "Asset Assignments"
    write = per_source(lambda s: Src(T, s).upd("ThisItem.ItemId", [("EelpAssignmentStatus", '"%s"' % status, "c"), ("EelpReturnDate", "varToday", "v"), ("EelpAuditNote", note_expr, "v")]))
    return lines("IfError(", "  " + indent(write, 2) + ";", '  UpdateIf(colAssignments, ItemId = ThisItem.ItemId, {Status: "%s", ReturnDate: varToday, ModifiedOn: Now()});' % status,
                 '  Notify("Asset " & ThisItem.AssetTag & " is recorded as %s." , NotificationType.Success),' % label,
                 '  Notify("The %s could not be recorded. " & %s, NotificationType.Error)' % (what, ERR_TAIL), ")")


def register_visitor():
    T = "Visitors"
    pairs = [("Title", "Trim(txtVisitorName_Vf.Text)", "v"), ("EelpVisitorCompany", "Trim(txtVisitorCompany_Vf.Text)", "v"), ("EelpHostEmail", "Lower(cmbVisitorHost_Vf.Selected.Mail)", "v"),
             ("EelpVisitDate", "dpVisitDate_Vf.SelectedDate", "v"), ("EelpVisitPurpose", "Trim(txtVisitPurpose_Vf.Text)", "v"), ("EelpPrivacyConsent", "chkPrivacy_Vf.Value", "v"),
             ("EelpVisitorStatus", '"Submitted"', "c"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs)))
    return lines(
        "Set(varVisitorError, If(",
        '  Len(Trim(txtVisitorName_Vf.Text)) < 3, "Enter the visitor\'s full name.",',
        '  IsBlank(cmbVisitorHost_Vf.Selected.Mail), "Select the host from the directory.",',
        '  dpVisitDate_Vf.SelectedDate < varToday, "The visit date must not be in the past.",',
        '  Len(Trim(txtVisitPurpose_Vf.Text)) < 5, "Describe the purpose of the visit.",',
        '  !chkPrivacy_Vf.Value, "Confirm that the visitor has received the privacy notice.",',
        '  ""));',
        "If(!IsBlank(varVisitorError), Notify(varVisitorError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        "  IfError(",
        "    " + indent(create, 4) + ";",
        '    Collect(colVisitors, {ItemId: varSavedId, VisitorName: Trim(txtVisitorName_Vf.Text), Company: Trim(txtVisitorCompany_Vf.Text), HostEmail: Lower(cmbVisitorHost_Vf.Selected.Mail), VisitDate: dpVisitDate_Vf.SelectedDate, Purpose: Trim(txtVisitPurpose_Vf.Text), Status: "Submitted", BadgeNumber: "", ArrivalTime: Blank(), DepartureTime: Blank(), RegisteredBy: varUserEmail});',
        '    Notify(If(Lower(cmbVisitorHost_Vf.Selected.Mail) = varUserEmail, "The visit is registered and confirmed.", "The visit is registered. " & cmbVisitorHost_Vf.Selected.DisplayName & " has been asked to confirm the visit."), NotificationType.Success);',
        "    Reset(txtVisitorName_Vf); Reset(txtVisitorCompany_Vf); Reset(txtVisitPurpose_Vf); Reset(chkPrivacy_Vf);",
        "    Navigate(scrVisitors, ScreenTransition.None),",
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
    pairs = [("Title", "Trim(txtDocTitle_Df.Text)", "v"), ("EelpDocumentType", "ddDocType_Df.Selected.Value", "c"), ("EelpDepartment", "ddDocDepartment_Df.Selected.Value", "c"),
             ("EelpDocumentVersion", "Trim(txtDocVersion_Df.Text)", "v"), ("EelpExpiryDate", "dpDocExpiry_Df.SelectedDate", "v"), ("EelpSubmitterEmail", "varUserEmail", "v"),
             ("EelpApproverEmail", "varDocApprover", "v"), ("EelpApprovalStatus", '"Draft"', "c"), ("EelpRequestRef", "varRef", "v"), ("EelpFlowStage", '"Not Started"', "c")]
    create = per_source(lambda s: "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs)))
    return lines(
        "Set(varDocError, If(",
        '  Len(Trim(txtDocTitle_Df.Text)) < 3, "Enter the document title.",',
        '  IsBlank(ddDocType_Df.Selected.Value) || IsBlank(ddDocDepartment_Df.Selected.Value), "Select the document type and the department.",',
        '  IsBlank(varDocApprover), "No approver is defined for this document type and department. Ask Human Resources to add a rule to the Approval Matrix.",',
        '  varDocApprover = varUserEmail, "You are the approver for this document type and department. Ask Human Resources to name another approver; self-approval is not permitted.",',
        '  !IsMatch(Trim(txtDocVersion_Df.Text), "^\\d+(\\.\\d+){0,2}$"), "Enter the version as a number such as 1.0 or 2.1.",',
        '  !IsBlank(dpDocExpiry_Df.SelectedDate) && dpDocExpiry_Df.SelectedDate <= varToday, "The expiry date must be in the future.",',
        '  CountRows(attDocument_Df.Attachments) = 0, "Attach the document file.",',
        '  !(Lower(Last(Split(First(attDocument_Df.Attachments).Name, ".")).Value) in ["pdf", "docx", "xlsx", "pptx"]), "Attach the document as a PDF, DOCX, XLSX or PPTX file.",',
        '  ""));',
        "If(!IsBlank(varDocError), Notify(varDocError, NotificationType.Warning),",
        "  Set(varSubmitting, true);",
        '  Set(varRef, "DA-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    " + run_flow("varDocResult", "EELPSubmitDocument.Run(varSavedId, {file: {contentBytes: First(attDocument_Df.Attachments).Value, name: First(attDocument_Df.Attachments).Name}})", ', filename: ""') + ";",
        "    If(",
        '      varDocResult.status = "Submitted",',
        '      Collect(colDocuments, {ItemId: varSavedId, Title: Trim(txtDocTitle_Df.Text), Ref: varRef, DocumentType: ddDocType_Df.Selected.Value, Department: ddDocDepartment_Df.Selected.Value, Version: Trim(txtDocVersion_Df.Text), ExpiryDate: dpDocExpiry_Df.SelectedDate, ApproverEmail: varDocApprover, Status: "Submitted", DecisionComment: "", ModifiedOn: Now()});',
        '      Notify("The document was stored in the " & ddDocDepartment_Df.Selected.Value & " folder as " & varDocResult.filename & " and sent to " & varDocApprover & " for approval.", NotificationType.Success);',
        "      Set(varDocPrefill, Blank()); Reset(txtDocTitle_Df); Reset(ddDocType_Df); Reset(ddDocDepartment_Df); Reset(txtDocVersion_Df); Reset(dpDocExpiry_Df); Reset(attDocument_Df); Set(varDocApprover, \"\");",
        "      Navigate(scrDocuments, ScreenTransition.None),",
        '      Notify("The document was saved as a draft and not sent: " & varDocResult.message & " Your entries are kept; correct them and submit again.", NotificationType.Warning)',
        "    ),",
        '    Notify("The document could not be submitted. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")



def bulk_checkout():
    """Reception: records the departure of every selected visitor who is checked in; other selected rows are skipped and counted."""
    T = "Visitors"
    write = per_source(lambda s: Src(T, s).upd("x.ItemId", [("EelpVisitorStatus", '"Checked Out"', "c"), ("EelpDepartureTime", "Now()", "v")]))
    sel_in = 'Filter(colSelected As sx, sx.Screen = "Vs" && !IsBlank(LookUp(colVisitors, ItemId = sx.ItemId && Status = "Checked In")))'
    return lines(
        "Set(varSubmitting, true);",
        "Clear(colBulkFailed);",
        "ClearCollect(colBulkVisitors, %s);" % sel_in,
        'Set(varBulkSkipped, CountRows(Filter(colSelected, Screen = "Vs")) - CountRows(colBulkVisitors));',
        "ForAll(colBulkVisitors As x,",
        "  IfError(",
        "    " + indent(write, 4) + ";",
        '    UpdateIf(colVisitors, ItemId = x.ItemId, {Status: "Checked Out", DepartureTime: Now()}),',
        "    Collect(colBulkFailed, {ItemId: x.ItemId})",
        "  )",
        ");",
        'Notify("Departures recorded. Not checked in, so skipped: " & Text(varBulkSkipped) & ". Failed: " & Text(CountRows(colBulkFailed)) & If(CountRows(colBulkFailed) > 0, ". Refresh and record the failed departures again.", "."), If(CountRows(colBulkFailed) = 0, NotificationType.Success, NotificationType.Warning));',
        'RemoveIf(colSelected, Screen = "Vs");',
        "Set(varSubmitting, false)")


def acknowledge(row="ThisItem"):
    """Read-and-acknowledge of one approved document version; one Document Acknowledgements item per user and version."""
    T = "Document Acknowledgements"
    pairs = [("Title", "varRef", "v"), ("EelpRequestRef", "%s.Ref" % row, "v"), ("EelpDocumentVersion", "%s.Version" % row, "v"), ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpAcknowledgedOn", "Now()", "v")]
    create = per_source(lambda s: "Set(varSavedId, %s)" % Src(T, s).saved_id(Src(T, s).new(pairs)))
    return lines(
        "If(",
        '  %s.Status <> "Approved",' % row,
        '  Notify("Only an approved document can be acknowledged. Current status: " & %s.Status & ".", NotificationType.Warning),' % row,
        "  !IsBlank(LookUp(colAcks, DocumentRef = %s.Ref && Version = %s.Version))," % (row, row),
        '  Notify("You already acknowledged version " & %s.Version & " of " & %s.Title & ".", NotificationType.Information),' % (row, row),
        "  Set(varSubmitting, true);",
        '  Set(varRef, "AK-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999)));',
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    Collect(colAcks, {ItemId: varSavedId, Ref: varRef, DocumentRef: %s.Ref, Version: %s.Version, EmployeeEmail: varUserEmail, AcknowledgedOn: Now()});" % (row, row),
        '    Notify("You acknowledged " & %s.Title & ", version " & %s.Version & ".", NotificationType.Success),' % (row, row),
        '    Notify("The acknowledgement could not be recorded. " & ' + ERR_TAIL + ', NotificationType.Error)',
        "  );",
        "  Set(varSubmitting, false)",
        ")")


def bulk_acknowledge():
    T = "Document Acknowledgements"
    pairs = [("Title", '"AK-" & Text(Now(), "yyyymmdd-hhmmss") & "-" & Text(RandBetween(1000, 9999))', "v"), ("EelpRequestRef", "d.Ref", "v"), ("EelpDocumentVersion", "d.Version", "v"),
             ("EelpEmployeeEmail", "varUserEmail", "v"), ("EelpAcknowledgedOn", "Now()", "v")]
    create = per_source(lambda s: Src(T, s).new(pairs))
    pending = ('Filter(If(varIsHr || varIsAdministrator, colOrgDocuments, colDocuments) As dd, dd.Status = "Approved" && !IsBlank(LookUp(colSelected, Screen = "Dc" && ItemId = dd.ItemId)) '
            '&& IsBlank(LookUp(colAcks, DocumentRef = dd.Ref && Version = dd.Version)))')
    return lines(
        "Set(varSubmitting, true);",
        "Clear(colBulkFailed);",
        "ClearCollect(colBulkDocuments, %s);" % pending,
        "ForAll(colBulkDocuments As d,",
        "  IfError(",
        "    " + indent(create, 4) + ";",
        "    Collect(colAcks, {ItemId: \"\", Ref: \"\", DocumentRef: d.Ref, Version: d.Version, EmployeeEmail: varUserEmail, AcknowledgedOn: Now()}),",
        "    Collect(colBulkFailed, {ItemId: d.ItemId})",
        "  )",
        ");",
        'Notify(If(CountRows(colBulkFailed) = 0, Text(CountRows(colBulkDocuments)) & " documents are acknowledged. Documents that are not approved or already acknowledged were skipped.", Text(CountRows(colBulkFailed)) & " acknowledgements could not be recorded. Refresh and try again."), If(CountRows(colBulkFailed) = 0, NotificationType.Success, NotificationType.Warning));',
        'RemoveIf(colSelected, Screen = "Dc");',
        "Set(varSubmitting, false)")


def mail_selected(scope, subject):
    return ('Launch("mailto:" & Concat(Distinct(Filter(colSelected, Screen = "%s" && !IsBlank(Email)), Email), Value, ";") & "?subject=" & EncodeUrl("%s " & '
            'Concat(Filter(colSelected, Screen = "%s"), Ref, ", ")))' % (scope, subject, scope))


# ------------------------------------------------------------------ derived values used by grids, panels and the record detail
def dt(d):
    """Date to date-time at midnight, so the timeline sorts dates and date-times together."""
    return "DateTime(Year(%s), Month(%s), Day(%s), 0, 0, 0)" % (d, d, d)


PENDING = '["Approve", "Reject", "Delegate"]'  # Requested Decision values the approval flow has not applied yet


def sla(r):
    return ('If(%s.Status <> "Submitted", %s.Status, %s.RequestedDecision in %s, "Decision pending", %s.DueDate < varToday, "Overdue", %s.DueDate = varToday, "Due today", '
            '%s.DueDate <= DateAdd(varToday, 2, TimeUnit.Days), "Due soon", "On track")' % (r, r, r, PENDING, r, r, r))


# ------------------------------------------------------------------ in-app decisions on the Approval Queue
CAN_DECIDE = '(%s.Status = "Submitted" && !(%s.RequestedDecision in %s) && (Lower(%s.ApproverEmail) = varUserEmail || varIsHr || varIsAdministrator))'
DECISION_TEXT = {"Approve": "approval", "Reject": "rejection", "Delegate": "delegation"}


def _queue_write(s, outcome, reason, delegate, idexpr):
    T = "Approval Queue"
    pairs = [("EelpRequestedDecision", '"%s"' % outcome, "c"), ("EelpManagerComment", reason, "v")]
    if delegate:
        pairs.append(("EelpDelegateEmail", delegate, "v"))
    return Src(T, s).upd(idexpr, pairs)


def _guard(s, fresh_id):
    """Fresh read of the queue item and the checks every decision repeats: available, authorised, still open, nothing pending."""
    T = "Approval Queue"
    f = Src(T, s, "fresh")
    return (f.lookup(fresh_id), [
        ("IsBlank(fresh)", '"This approval task is no longer available to you. Select Refresh."'),
        ("!(Lower(%s) = varUserEmail || varIsHr || varIsAdministrator)" % f.r("EelpApproverEmail"),
         '"Only the assigned approver or delegate, EELP HR or EELP Administrators can decide on this task."'),
        ('%s <> "Submitted"' % f.ch("EelpQueueStatus"), '"This task is already decided. Current status: " & %s & "."' % f.ch("EelpQueueStatus")),
        ("%s in %s" % (f.ch("EelpRequestedDecision"), PENDING), '"A decision on this task is already recorded and is being applied. Select Refresh in a few minutes."'),
    ], f)


def queue_decision(outcome, row="galGrid_Ap.Selected"):
    """Approve, reject (reason required) or delegate (to a colleague from the directory) one approval task. The app writes the
    request on the Approval Queue item; the approval flow checks who wrote it and applies it at its next poll (15 minutes)."""
    reason = "Trim(txtReason_Ap.Text)"
    delegate = "Lower(cmbDelegate_Ap.Selected.Mail)" if outcome == "Delegate" else None

    def body(s):
        look, checks, f = _guard(s, "%s.ItemId" % row)
        checks = list(checks)
        if outcome == "Reject":
            checks.append(("Len(Trim(txtReason_Ap.Text)) < 5", '"Enter the reason for the rejection in Decision comment (at least 5 characters). The requester receives it."'))
        if outcome == "Delegate":
            checks.append(("IsBlank(cmbDelegate_Ap.Selected.Mail)", '"Select the colleague who decides instead of you."'))
            checks.append(("Lower(cmbDelegate_Ap.Selected.Mail) = varUserEmail || Lower(cmbDelegate_Ap.Selected.Mail) = Lower(%s)" % f.r("EelpSubmitterEmail"),
                           '"Delegate to a colleague other than yourself and the submitter, so nobody decides on their own request."'))
        lines_ = ["With({fresh: %s}," % look, "  If("]
        for c_, m_ in checks:
            lines_ += ["    %s," % c_, "    Notify(%s, NotificationType.Warning)," % m_]
        upd = "{RequestedDecision: \"%s\", DecisionComment: %s%s}" % (outcome, reason, ", DelegateEmail: %s" % delegate if delegate else "")
        lines_ += ["    Set(varSubmitting, true);",
                   "    IfError(",
                   "      " + _queue_write(s, outcome, reason, delegate, "%s.ItemId" % row) + ";",
                   "      UpdateIf(colApprovals, ItemId = %s.ItemId, %s);" % (row, upd),
                   "      UpdateIf(colQueueAll, ItemId = %s.ItemId, %s);" % (row, upd),
                   '      Notify("Your %s of " & %s.Ref & " is recorded. EELP applies it within 15 minutes and informs the requester%s.", NotificationType.Success);' % (
                       DECISION_TEXT[outcome], row, " and the delegate" if outcome == "Delegate" else ""),
                   "      Reset(txtReason_Ap)%s," % ("; Reset(cmbDelegate_Ap)" if outcome == "Delegate" else ""),
                   '      Notify("The decision could not be recorded. " & ' + ERR_TAIL + ', NotificationType.Error)',
                   "    );",
                   "    Set(varSubmitting, false)",
                   "  )",
                   ")"]
        return "\n".join(lines_)
    return per_source(body)


def bulk_decision(outcome):
    """Approve, reject or delegate every selected approval task. Each row repeats the fresh-read checks; rows that are decided, pending,
    not the user's or (delegation) submitted by the chosen delegate are skipped and counted; failed writes are counted. Rejection needs
    one reason, which is sent to every requester; delegation needs one colleague from the directory other than the user."""
    reason = "Trim(txtBulkReason_Ap.Text)"
    delegate = "Lower(cmbBulkDelegate_Ap.Selected.Mail)" if outcome == "Delegate" else None

    def body(s):
        look, checks, f = _guard(s, "x.ItemId")
        skip = " || ".join(c_ for c_, _ in checks)
        if delegate:
            skip += " || Lower(%s) = %s" % (f.r("EelpSubmitterEmail"), delegate)
        upd = '{RequestedDecision: "%s", DecisionComment: %s%s}' % (outcome, reason, ", DelegateEmail: %s" % delegate if delegate else "")
        return "\n".join([
            "ForAll(Filter(colSelected, Screen = \"Ap\") As x,",
            "  With({fresh: %s}," % look,
            "    If(",
            "      %s," % skip,
            "      Collect(colBulkSkipped, {ItemId: x.ItemId}),",
            "      IfError(",
            "        " + _queue_write(s, outcome, reason, delegate, "x.ItemId") + ";",
            "        UpdateIf(colApprovals, ItemId = x.ItemId, %s);" % upd,
            "        UpdateIf(colQueueAll, ItemId = x.ItemId, %s)," % upd,
            "        Collect(colBulkFailed, {ItemId: x.ItemId})",
            "      )",
            "    )",
            "  )",
            ")"])
    n = 'CountRows(Filter(colSelected, Screen = "Ap"))'
    word = {"Approve": "approvals", "Reject": "rejections", "Delegate": "delegations"}[outcome]
    run = lines("Set(varSubmitting, true);", "Clear(colBulkFailed);", "Clear(colBulkSkipped);",
                per_source(body) + ";",
                'Notify(Text(%s - CountRows(colBulkSkipped) - CountRows(colBulkFailed)) & " %s recorded; EELP applies them within 15 minutes. Skipped (already decided, decision pending, not assigned to you%s): " & Text(CountRows(colBulkSkipped)) & ". Failed: " & Text(CountRows(colBulkFailed)) & If(CountRows(colBulkFailed) > 0, ". Refresh and decide the failed tasks again.", "."), If(CountRows(colBulkFailed) = 0, NotificationType.Success, NotificationType.Warning));' % (
                    n, word, " or submitted by the delegate" if delegate else ""),
                'RemoveIf(colSelected, Screen = "Ap");', "Reset(txtBulkReason_Ap);" + (" Reset(cmbBulkDelegate_Ap);" if delegate else ""), "Set(varSubmitting, false)")
    if outcome == "Reject":
        return lines("If(", "  Len(Trim(txtBulkReason_Ap.Text)) < 5,",
                     '  Notify("Enter the reason for the rejection (at least 5 characters). Every selected requester receives it.", NotificationType.Warning),',
                     "  " + indent(run, 2), ")")
    if outcome == "Delegate":
        return lines("If(", "  IsBlank(cmbBulkDelegate_Ap.Selected.Mail),",
                     '  Notify("Select the colleague who decides the selected tasks instead of you.", NotificationType.Warning),',
                     "  Lower(cmbBulkDelegate_Ap.Selected.Mail) = varUserEmail,",
                     '  Notify("Delegate to a colleague other than yourself.", NotificationType.Warning),',
                     "  " + indent(run, 2), ")")
    return run


def mail_self(scope, subject):
    """Emails the references of the selected rows to the signed-in user (a work list to keep or forward)."""
    return ('Launch("mailto:" & varUserEmail & "?subject=" & EncodeUrl("%s") & "&body=" & EncodeUrl(Concat(Filter(colSelected, Screen = "%s"), Ref, Char(10))))' % (subject, scope))


def expiry(r):
    return ('If(IsBlank(%s.ExpiryDate), "No expiry", %s.ExpiryDate < varToday, "Expired", %s.ExpiryDate <= DateAdd(varToday, 30, TimeUnit.Days), "Expiring", "Valid")' % ((r,) * 3))


PHASES = ["Preboarding", "Day 1", "Week 1", "First 30 days", "Days 31 to 90"]


def phase(r):
    """Journey phase of a new hire: approval states, then preboarding until the start date, then the first 90 days."""
    d = "DateDiff(%s.StartDate, varToday, TimeUnit.Days)" % r
    return ('If(%s.Status = "Completed", "Completed", %s.Status <> "Approved", %s.Status, %s.StartDate > varToday, "Preboarding", %s = 0, "Day 1", %s < 7, "Week 1", '
            '%s < 30, "First 30 days", %s < 90, "Days 31 to 90", "Beyond 90 days")' % (r, r, r, r, d, d, d, d))


TASK_PHASES = ["Preboarding", "Day 1", "Week 1", "First 30 days", "Days 31 to 60", "Days 61 to 90"]


def task_phase(t, start):
    d = "DateDiff(%s, %s.DueDate, TimeUnit.Days)" % (start, t)
    return ('If(IsBlank(%s.DueDate), "Preboarding", %s < 0, "Preboarding", %s = 0, "Day 1", %s < 7, "Week 1", %s < 30, "First 30 days", %s < 60, "Days 31 to 60", "Days 61 to 90")' % (t, d, d, d, d, d))


QUEUE_OF = 'If(varIsHr || varIsAdministrator, Filter(colQueueAll, Ref = rec.Ref), Filter(colApprovals, Ref = rec.Ref))'
QUEUE_EVENTS = ('ForAll(%s As q, {When: q.CreatedOn, Event: q.Stage & " approval requested", Actor: q.ApproverEmail, Detail: "Due " & Text(q.DueDate, %s) & ". " & q.Summary}), '
                'ForAll(Filter(%s, !IsBlank(DecisionOn)) As q, {When: q.DecisionOn, Event: q.Stage & " decision: " & q.Status, Actor: q.DecisionBy, Detail: Coalesce(q.DecisionComment, "")})' % (QUEUE_OF, DATE, QUEUE_OF))
QUEUE_RELATED = 'ForAll(%s As q, {Label: q.Stage & " approval task " & q.QueueRef, Detail: "Approver " & q.ApproverEmail & ", due " & Text(q.DueDate, %s), Status: q.Status})' % (QUEUE_OF, DATE)
AUDIT_EVENTS = ('ForAll(Filter(Split(Coalesce(rec.AuditNote, ""), ". "), !IsBlank(Trim(ThisRecord.Value))) As n, {When: rec.ModifiedOn, Event: "Processing note", Actor: "EELP automation", Detail: n.Value})')


def _event(when, event, actor, detail):
    return "{When: %s, Event: %s, Actor: %s, Detail: %s}" % (when, event, actor, detail)


def _fields(rows):
    return "Table(%s)" % ", ".join('{Section: "%s", Label: "%s", Value: %s}' % (sec, lab, val) for sec, lab, val in rows)


def open_record(module, row="ThisItem"):
    """Record detail: varRecord (header), colRecordFields (Details tab), colTimeline (audit timeline), colRelated (Related tab).
    Every module opens the same screen scrRecord; Back returns to the list."""
    R = RECORDS[module]
    ev = ["Filter(Table(%s), !IsBlank(When))" % ", ".join(_event(*e) for e in R["events"])] + R.get("more_events", [])
    return lines(
        "With({rec: %s}," % row,
        '  Set(varRecord, {Module: "%s", Ref: %s, Title: %s, Subtitle: %s, Status: %s, NextStep: %s, ListScreen: "%s"});' % (module, R["ref"], R["title"], R["subtitle"], R["status"], R["next"], R["list"]),
        "  ClearCollect(colRecordFields, %s);" % _fields(R["fields"]),
        "  ClearCollect(colTimeline, %s);" % ", ".join(ev),
        "  ClearCollect(colRelated, %s)" % (", ".join(R["related"]) if R["related"] else 'Table({Label: "No related records", Detail: "", Status: ""})'),
        ");",
        'Set(varTab_Rd, "Overview");',
        "Navigate(scrRecord, ScreenTransition.None)")


T_ = lambda x: 'Coalesce(Text(%s), "")' % x
D_ = lambda x: 'If(IsBlank(%s), "", Text(%s, %s))' % (x, x, DATE)
DT_ = lambda x: 'If(IsBlank(%s), "", Text(%s, %s))' % (x, x, DATETIME)
NEXT_REQUEST = ('Switch(rec.Status, "Draft", "Submit the draft or cancel it from the register.", "Submitted", "Waiting for a decision. The approver decides on the EELP Approvals screen.", '
                '"Approved", "Approved. Follow-up processing is done by EELP.", "Rejected", "Not approved. The decision comment states the reason.", '
                '"Error", "Processing stopped. The audit note states the cause; the EELP Administrators group resolves it.", "No action is needed.")')
RECORDS = {
    "Leave": dict(list="Le", ref="rec.Ref", title='rec.LeaveType & " leave"', subtitle='Text(rec.StartDate, %s) & " to " & Text(rec.EndDate, %s) & ", " & Text(rec.Days) & " working days"' % (DATE, DATE),
                  status="rec.Status", next=NEXT_REQUEST,
                  fields=[("Request", "Reference", "rec.Ref"), ("Request", "Employee", "rec.Owner"), ("Request", "Leave type", "rec.LeaveType"), ("Request", "Start date", D_("rec.StartDate")),
                          ("Request", "End date", D_("rec.EndDate")), ("Request", "Working days", T_("rec.Days")), ("Request", "Reason", T_("rec.Reason")),
                          ("Decision", "Approver", T_("rec.ManagerEmail")), ("Decision", "Status", "rec.Status"), ("Decision", "Processing stage", T_("rec.Stage")),
                          ("Decision", "Decision by", T_("rec.DecisionBy")), ("Decision", "Decision on", DT_("rec.DecisionOn")), ("Decision", "Decision comment", T_("rec.DecisionComment")),
                          ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn")), ("Audit", "Audit note", T_("rec.AuditNote"))],
                  events=[("rec.CreatedOn", '"Request created"', "rec.Owner", '"Draft saved by the employee"'),
                          ("rec.DecisionOn", '"Decision: " & rec.Status', "rec.DecisionBy", 'Coalesce(rec.DecisionComment, "")'),
                          ("rec.ModifiedOn", '"Last change"', '""', '"Status " & rec.Status & ", stage " & rec.Stage')],
                  more_events=[QUEUE_EVENTS, AUDIT_EVENTS],
                  related=[QUEUE_RELATED, 'ForAll(Filter(colBalanceExceptions, RequestRef = rec.Ref) As b, {Label: "Balance transaction " & b.Ref, Detail: b.TransactionType & " of " & Text(b.Days) & " days. " & b.AuditNote, Status: b.Status})']),
    "Expense": dict(list="Ec", ref="rec.Ref", title='rec.Category & " expense, " & ' + money("rec.Amount", "rec.CurrencyCode"), subtitle='"Expense date " & Text(rec.ExpenseDate, %s)' % DATE,
                    status="rec.Status", next=NEXT_REQUEST,
                    fields=[("Claim", "Reference", "rec.Ref"), ("Claim", "Employee", "rec.Owner"), ("Claim", "Category", "rec.Category"), ("Claim", "Amount", money("rec.Amount", "rec.CurrencyCode")),
                            ("Claim", "Expense date", D_("rec.ExpenseDate")), ("Claim", "Business justification", T_("rec.Notes")), ("Decision", "Approver", T_("rec.ManagerEmail")),
                            ("Decision", "Status", "rec.Status"), ("Decision", "Processing stage", T_("rec.Stage")), ("Decision", "Decision by", T_("rec.DecisionBy")),
                            ("Decision", "Decision on", DT_("rec.DecisionOn")), ("Decision", "Decision comment", T_("rec.DecisionComment")),
                            ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn")), ("Audit", "Audit note", T_("rec.AuditNote"))],
                    events=[("rec.CreatedOn", '"Claim created"', "rec.Owner", '"Draft saved by the employee"'),
                            ("rec.DecisionOn", '"Decision: " & rec.Status', "rec.DecisionBy", 'Coalesce(rec.DecisionComment, "")'),
                            ("rec.ModifiedOn", '"Last change"', '""', '"Status " & rec.Status & ", stage " & rec.Stage')],
                    more_events=[QUEUE_EVENTS, AUDIT_EVENTS], related=[QUEUE_RELATED]),
    "Onboarding": dict(list="Ob", ref="rec.Ref", title="rec.EmployeeName", subtitle='rec.JobTitle & ", " & rec.Department & ", starts " & Text(rec.StartDate, %s)' % DATE,
                       status="rec.Status", next=NEXT_REQUEST,
                       fields=[("New hire", "Reference", "rec.Ref"), ("New hire", "Employee name", "rec.EmployeeName"), ("New hire", "Email", T_("rec.NewHireEmail")),
                               ("New hire", "Job title", "rec.JobTitle"), ("New hire", "Department", "rec.Department"), ("New hire", "Start date", D_("rec.StartDate")),
                               ("New hire", "Journey phase", phase("rec")), ("Decision", "Hiring manager", "rec.Owner"), ("Decision", "Approver", T_("rec.ApproverEmail")),
                               ("Decision", "Status", "rec.Status"), ("Decision", "Decision by", T_("rec.DecisionBy")), ("Decision", "Decision on", DT_("rec.DecisionOn")),
                               ("Decision", "Approval comment", T_("rec.DecisionComment")), ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn"))],
                       events=[("rec.CreatedOn", '"Request created"', "rec.Owner", '"Draft saved by the hiring manager"'),
                               ("rec.DecisionOn", '"Decision: " & rec.Status', "rec.DecisionBy", 'Coalesce(rec.DecisionComment, "")'),
                               (dt("rec.StartDate"), '"Start date"', "rec.EmployeeName", 'rec.JobTitle & ", " & rec.Department')],
                       more_events=[QUEUE_EVENTS, AUDIT_EVENTS,
                                    'ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgTasks, colTasks), RequestRef = rec.Ref && Status = "Completed") As t, {When: t.ModifiedOn, Event: "Task completed: " & t.TaskName, Actor: t.AssignedTo, Detail: t.Category})'],
                       related=['ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgTasks, colTasks), RequestRef = rec.Ref) As t, {Label: t.TaskName, Detail: t.Category & ", " & t.AssignedTo & ", due " & Text(t.DueDate, %s), Status: t.Status})' % DATE, QUEUE_RELATED]),
    "Task": dict(list="Ob", ref="rec.RequestRef", title="rec.TaskName", subtitle='rec.Category & " task for " & rec.RequestRef', status="rec.Status",
                 next='Switch(rec.Status, "Blocked", "Blocked. State the cause in the task and contact Human Resources.", "Completed", "Completed.", "Cancelled", "Cancelled.", "Update the status when the work is done.")',
                 fields=[("Task", "Task", "rec.TaskName"), ("Task", "New hire request", "rec.RequestRef"), ("Task", "Owner team", "rec.Category"), ("Task", "Assigned to", "rec.AssignedTo"),
                         ("Task", "Due date", D_("rec.DueDate")), ("Task", "Status", "rec.Status"), ("Audit", "Last changed", DT_("rec.ModifiedOn")), ("Audit", "Audit note", T_("rec.AuditNote"))],
                 events=[("rec.ModifiedOn", '"Last change"', "rec.AssignedTo", '"Status " & rec.Status')], more_events=[AUDIT_EVENTS],
                 related=['ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgNewHires, colNewHires), Ref = rec.RequestRef) As h, {Label: h.EmployeeName & ", " & h.JobTitle, Detail: "Starts " & Text(h.StartDate, %s), Status: h.Status})' % DATE]),
    "Asset": dict(list="As", ref="rec.AssetTag", title='rec.AssetName & " (" & rec.AssetTag & ")"', subtitle='rec.Category & ", serial " & Coalesce(rec.SerialNumber, "not recorded")', status="rec.Status",
                  next='Switch(rec.Status, "Available", "Available for assignment.", "Assigned", "Assigned. Record the return when the asset comes back.", "Maintenance", "In maintenance.", "Retired.")',
                  fields=[("Asset", "Asset tag", "rec.AssetTag"), ("Asset", "Name", "rec.AssetName"), ("Asset", "Category", "rec.Category"), ("Asset", "Serial number", T_("rec.SerialNumber")),
                          ("Asset", "Status", "rec.Status"), ("Purchase", "Purchase date", D_("rec.PurchaseDate")),
                          ("Purchase", "Purchase cost", 'If(IsBlank(rec.PurchaseCost), "", %s)' % money("rec.PurchaseCost", "rec.CurrencyCode")),
                          ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn"))],
                  events=[("rec.CreatedOn", '"Asset registered"', '""', 'rec.Category'), ("rec.ModifiedOn", '"Last change"', '""', '"Status " & rec.Status')],
                  more_events=['ForAll(Filter(colAssignments, AssetTag = rec.AssetTag) As a, {When: %s, Event: "Assigned to " & a.AssigneeEmail, Actor: "EELP Administrators", Detail: a.Ref})' % dt("a.AssignedDate"),
                               'ForAll(Filter(colAssignments, AssetTag = rec.AssetTag && !IsBlank(ReturnDate)) As a, {When: %s, Event: a.Status & " by " & a.AssigneeEmail, Actor: "EELP Administrators", Detail: Coalesce(a.AuditNote, "")})' % dt("a.ReturnDate")],
                  related=['ForAll(Filter(colAssignments, AssetTag = rec.AssetTag) As a, {Label: a.Ref & ", " & a.AssigneeEmail, Detail: Text(a.AssignedDate, %s) & If(IsBlank(a.ReturnDate), " to today", " to " & Text(a.ReturnDate, %s)), Status: a.Status})' % (DATE, DATE)]),
    "Assignment": dict(list="As", ref="rec.AssetTag", title='rec.AssetName & " (" & rec.AssetTag & ")"', subtitle='rec.Category & ", serial " & Coalesce(rec.SerialNumber, "not recorded")', status="rec.Status",
                       next='If(rec.Status = "Active", "Assigned to you. Return it to IT when you no longer need it.", "Closed.")',
                       fields=[("Assignment", "Asset tag", "rec.AssetTag"), ("Assignment", "Name", "rec.AssetName"), ("Assignment", "Category", "rec.Category"),
                               ("Assignment", "Serial number", T_("rec.SerialNumber")), ("Assignment", "Assigned date", D_("rec.AssignedDate")), ("Assignment", "Return date", D_("rec.ReturnDate")),
                               ("Assignment", "Status", "rec.Status")],
                       events=[(dt("rec.AssignedDate"), '"Assigned to you"', '"EELP Administrators"', "rec.AssetTag")],
                       more_events=['Filter(Table({When: If(IsBlank(rec.ReturnDate), Blank(), %s), Event: rec.Status, Actor: "EELP Administrators", Detail: rec.AssetTag}), !IsBlank(When))' % dt("rec.ReturnDate")],
                       related=[]),
    "Visitor": dict(list="Vs", ref="rec.ItemId", title="rec.VisitorName", subtitle='Coalesce(rec.Company, "No company") & ", " & Text(rec.VisitDate, %s)' % DATE, status="rec.Status",
                    next='Switch(rec.Status, "Submitted", "Waiting for the host to confirm the visit.", "Expected", "Expected. Reception records the arrival with a badge number.", "Checked In", "On site. Reception records the departure.", "No action is needed.")',
                    fields=[("Visit", "Visitor", "rec.VisitorName"), ("Visit", "Company", T_("rec.Company")), ("Visit", "Host", "rec.HostEmail"), ("Visit", "Visit date", D_("rec.VisitDate")),
                            ("Visit", "Purpose", T_("rec.Purpose")), ("Visit", "Status", "rec.Status"), ("Reception", "Badge number", T_("rec.BadgeNumber")),
                            ("Reception", "Arrival", DT_("rec.ArrivalTime")), ("Reception", "Departure", DT_("rec.DepartureTime")), ("Audit", "Registered by", "rec.RegisteredBy"),
                            ("Audit", "Host decision by", T_("rec.DecisionBy")), ("Audit", "Host decision on", DT_("rec.DecisionOn")), ("Audit", "Created on", DT_("rec.CreatedOn"))],
                    events=[("rec.CreatedOn", '"Visit registered"', "rec.RegisteredBy", 'rec.Purpose'), ("rec.DecisionOn", '"Host decision"', "rec.DecisionBy", "rec.Status"),
                            ("rec.ArrivalTime", '"Arrived"', '"Reception"', '"Badge " & rec.BadgeNumber'), ("rec.DepartureTime", '"Departed"', '"Reception"', '""')],
                    more_events=[AUDIT_EVENTS], related=[]),
    "Document": dict(list="Dc", ref="rec.Ref", title="rec.Title", subtitle='rec.DocumentType & ", " & rec.Department & ", version " & rec.Version', status="rec.Status",
                     next='Switch(rec.Status, "Submitted", "Waiting for the decision of " & rec.ApproverEmail & ".", "Approved", If(%s = "Valid" || %s = "No expiry", "Approved and in force.", "Approved; review is due. Submit a new version."), "Rejected", "Not approved. Submit a corrected version.", "No action is needed.")' % (expiry("rec"), expiry("rec")),
                     fields=[("Document", "Reference", "rec.Ref"), ("Document", "Title", "rec.Title"), ("Document", "Document type", "rec.DocumentType"), ("Document", "Department", "rec.Department"),
                             ("Document", "Version", "rec.Version"), ("Document", "Expiry date", D_("rec.ExpiryDate")), ("Document", "Expiry status", expiry("rec")),
                             ("Decision", "Submitted by", "rec.Owner"), ("Decision", "Approver", T_("rec.ApproverEmail")), ("Decision", "Status", "rec.Status"),
                             ("Decision", "Decision by", T_("rec.DecisionBy")), ("Decision", "Decision on", DT_("rec.DecisionOn")), ("Decision", "Approval comment", T_("rec.DecisionComment")),
                             ("Acknowledgement", "Your acknowledgement", 'If(IsBlank(LookUp(colAcks, DocumentRef = rec.Ref && Version = rec.Version)), "Not acknowledged", "Acknowledged on " & Text(LookUp(colAcks, DocumentRef = rec.Ref && Version = rec.Version).AcknowledgedOn, %s))' % DATETIME),
                             ("Acknowledgement", "Acknowledgements recorded", 'If(varIsHr || varIsAdministrator, Text(CountRows(Filter(colOrgAcks, DocumentRef = rec.Ref && Version = rec.Version))), "Visible to Human Resources")'),
                             ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn"))],
                     events=[("rec.CreatedOn", '"Document created"', "rec.Owner", '"Version " & rec.Version'),
                             ("If(IsBlank(rec.SubmittedDate), Blank(), %s)" % dt("rec.SubmittedDate"), '"Submitted for approval"', "rec.Owner", "rec.ApproverEmail"),
                             ("rec.DecisionOn", '"Decision: " & rec.Status', "rec.DecisionBy", 'Coalesce(rec.DecisionComment, "")')],
                     more_events=[QUEUE_EVENTS, AUDIT_EVENTS,
                                  'ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgAcks, colAcks), DocumentRef = rec.Ref) As k, {When: k.AcknowledgedOn, Event: "Acknowledged version " & k.Version, Actor: k.EmployeeEmail, Detail: k.Ref})'],
                     related=['ForAll(Filter(If(varIsHr || varIsAdministrator, colOrgDocuments, colDocuments), Title = rec.Title) As v, {Label: "Version " & v.Version & ", " & v.Ref, Detail: "Changed " & Text(v.ModifiedOn, %s) & ", expiry " & If(IsBlank(v.ExpiryDate), "none", Text(v.ExpiryDate, %s)), Status: v.Status})' % (DATE, DATE)]),
    "Approval": dict(list="Ap", ref="rec.Ref", title='rec.Module & " " & rec.Ref', subtitle='rec.Stage & " decision for " & rec.SubmitterEmail', status=sla("rec"),
                     next='If(rec.Status <> "Submitted", "Closed: " & rec.Status & ".", rec.RequestedDecision in ["Approve", "Reject", "Delegate"], "A " & Lower(rec.RequestedDecision) & " decision is recorded; EELP applies it within 15 minutes.", "Decide on the Approvals screen: approve, reject with a reason, or delegate to a colleague.")',
                     fields=[("Task", "Request reference", "rec.Ref"), ("Task", "Module", "rec.Module"), ("Task", "Stage", "rec.Stage"), ("Task", "Submitted by", "rec.SubmitterEmail"),
                             ("Task", "Approver", "rec.ApproverEmail"), ("Task", "Summary", T_("rec.Summary")), ("Service level", "Escalates on", D_("rec.DueDate")), ("Service level", "Service level", sla("rec")),
                             ("Service level", "Status", "rec.Status"), ("Decision", "Requested decision", T_("rec.RequestedDecision")), ("Decision", "Decision comment", T_("rec.DecisionComment")),
                             ("Decision", "Delegate", T_("rec.DelegateEmail")), ("Decision", "Decision by", T_("rec.DecisionBy")), ("Decision", "Decision on", DT_("rec.DecisionOn")),
                             ("Audit", "Created on", DT_("rec.CreatedOn")), ("Audit", "Last changed", DT_("rec.ModifiedOn")), ("Audit", "Audit note", T_("rec.AuditNote"))],
                     events=[("rec.CreatedOn", 'rec.Stage & " approval requested"', "rec.SubmitterEmail", "rec.Summary"),
                             ("rec.DecisionOn", '"Decision: " & rec.Status', "rec.DecisionBy", 'Coalesce(rec.DecisionComment, "")'),
                             ("rec.ModifiedOn", '"Last change"', '""', '"Status " & rec.Status & If(IsBlank(rec.RequestedDecision), "", ", requested decision " & rec.RequestedDecision)')],
                     more_events=[AUDIT_EVENTS], related=[QUEUE_RELATED]),
}


def nav_table():
    rows, prev = [], None
    for k, l, ic, _, v, p, sec in NAV:
        m = ICONS[ic][0]
        rows.append('  {Key: "%s", Label: "%s", Section: "%s", SectionStart: %s, Icon: %s, IconDark: %s, Primary: %s, Show: %s}' % (
            k, l, sec, "true" if sec != prev else "false", m, dark(m), "true" if p else "false", v))
        prev = sec
    return "ClearCollect(colNavItems, Filter(Table(\n%s\n), Show))" % ",\n".join(rows)


def views_table():
    rows = ['  {Screen: "%s", Label: "%s", Show: %s}' % (s, lab, gate) for s, vs in VIEWS.items() for lab, gate in vs]
    return "ClearCollect(colViews, Filter(Table(\n%s\n), Show))" % ",\n".join(rows)


def persona_block():
    return lines('ClearCollect(colPersonas, Filter(Table({Value: "Employee", Show: true}, {Value: "Manager", Show: varIsManager}, {Value: "Human Resources", Show: varIsHr}), Show));',
                 'Set(varPersona, If(varIsHr, "Human Resources", varIsManager, "Manager", "Employee"))')


CONTEXT_ERROR = ('"EELP could not confirm your group membership, so the screens for managers, Human Resources, Finance and administrators are hidden and default settings are in use. '
                 'Select Refresh to try again. If the problem continues, contact the EELP Administrators group and quote this detail: " & '
                 'Coalesce(varContext.message, "EELP Get User Context did not respond.")')


def context_block():
    """EELP Get User Context: configuration and EELP group membership. Run by App.OnStart and, while the roles are
    unconfirmed, by Refresh. On an error or an empty result no role is granted and Home shows varContextError."""
    return lines(
        "Set(varContext, IfError(EELPGetUserContext.Run(), Blank()));",
        'Set(varContextLoaded, !IsBlank(varContext) && varContext.status = "Loaded");',
        'Set(varContextError, If(varContextLoaded, "", %s));' % CONTEXT_ERROR,
        'Set(varHrMailbox, Coalesce(varContext.hrmailbox, "the Human Resources service desk"));',
        'Set(varApprovalsUrl, Coalesce(varContext.approvalscenterurl, "https://make.powerautomate.com/approvals/received"));',
        'Set(varThresholdText, Coalesce(varContext.expensethresholds, "IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300"));',
        'ClearCollect(colThresholds, ForAll(Split(varThresholdText, ";") As t, With({p: Split(t.Value, ":")}, {Code: Index(p, 1).Value, Receipt: Value(Index(p, 2).Value), Finance: Value(Index(p, 3).Value)})));',
        'Set(varMaxAttachmentMb, Value(Coalesce(varContext.maxattachmentmegabytes, "10")));',
        'Set(varIsHr, varContextLoaded && varContext.ishr = "true");', 'Set(varIsFinance, varContextLoaded && varContext.isfinance = "true");',
        'Set(varIsAdministrator, varContextLoaded && varContext.isadministrator = "true");', 'Set(varIsManager, varContextLoaded && (varContext.ismanager = "true" || varIsHr));',
        "Set(varCanViewOperations, varIsHr || varIsFinance || varIsAdministrator)")


def reload_formula():
    """Refresh: retries EELP Get User Context while the roles are unconfirmed, rebuilds navigation, views and personas, then reloads the collections."""
    return lines("Set(varToday, Today());",
                 "If(", "  !varContextLoaded,", "  " + indent(context_block(), 2) + ";", "  " + indent(nav_table(), 2) + ";", "  " + indent(views_table(), 2) + ";",
                 "  " + indent(persona_block(), 2), ");",
                 load_block() + ";",
                 'If(IsBlank(varLoadError), Notify(If(varContextLoaded, "Your data is up to date.", "Your data is up to date, but your EELP roles are still unconfirmed."), If(varContextLoaded, NotificationType.Success, NotificationType.Warning)))')


def onstart():
    first = ['// 1. Data source switch. Single configuration point: "SharePoint" (default) or "Dataverse".', 'Set(varDataSource, "SharePoint");'] if appctx.MODE == "ALL" else \
            ["// 1. Data source: %s. This build has no data source switch." % sel("", "SharePoint Online", "Microsoft Dataverse")]
    return lines(*first,
                 "// 2. Responsive breakpoints (pixels).", "Set(varBreakpointPhone, %d);" % BP_PHONE, "Set(varBreakpointTablet, %d);" % BP_TABLET,
                 "// 3. Fluent design tokens (app/theme/fluent-tokens.json): 4 px spacing grid, day and night themes.",
                 "Set(varSpacing, {%s});" % ", ".join("%s: %d" % x for x in SPACING),
                 "Set(varThemeLight, %s);" % theme_record(LIGHT),
                 "Set(varThemeDark, %s);" % theme_record(DARKT),
                 "Set(varDark, false);",
                 "Set(varTheme, varThemeLight);",
                 "// 4. Signed-in user and directory manager (read-only approver; never typed by the user).",
                 "Set(varUserEmail, Lower(User().Email));", "Set(varUserName, User().FullName);", "Set(varToday, Today());",
                 'Set(varManager, IfError(Office365Users.ManagerV2(varUserEmail), Blank()));',
                 'Set(varManagerEmail, Lower(Coalesce(varManager.mail, varManager.userPrincipalName, "")));',
                 'Set(varManagerName, Coalesce(varManager.displayName, varManagerEmail));',
                 "Set(varHasManager, !IsBlank(varManagerEmail) && varManagerEmail <> varUserEmail);",
                 "// 5. Configuration and group membership from the EELP Get User Context flow (environment variables, EELP groups).",
                 "//    An error or an empty result grants no role; Home shows varContextError and Refresh retries the flow.",
                 context_block() + ";",
                 "Set(varVisitorRetentionDays, 30);",
                 'Set(varActiveScreen, "Home");', "Set(varSubmitting, false);", "Set(varPanelOpen, false);", "Set(varDrill, Blank());",
                 'Set(varLeaveError, ""); Set(varExpenseError, ""); Set(varNewHireError, ""); Set(varAssetError, ""); Set(varVisitorError, ""); Set(varDocError, "");',
                 'Set(varAssetPrefill, ""); Set(varDocPrefill, Blank()); Set(varHire, Blank()); Set(varRecord, Blank());',
                 "Clear(colSelected);",
                 "// 6. Navigation, saved views and role-based home: screens and views a user may not use are not listed.",
                 nav_table() + ";",
                 views_table() + ";",
                 persona_block() + ";",
                 "// 7. Load collections (identical to the Refresh action).",
                 load_block())
