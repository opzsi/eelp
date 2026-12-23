"""Single source of truth for EELP. tools/build.py generates every deliverable from this file.

Rules that protect the deployed site (https://2s57pg.sharepoint.com/sites/EELP, example value):
- list titles, list URLs and existing column internal names never change;
- GUIDs are derived deterministically from names, so regenerated IDs match the deployed IDs;
- display names, choice values and new columns or lists may change; legacy values are migrated by
  scripts/Update-EELPRelease.ps1 using template/legacy-value-map.json.
Re-run `python3 tools/build.py` after any edit. Never edit generated files by hand."""
import uuid

NS_GUID = uuid.UUID("6f1d2c3e-0000-4000-8000-00000000e1f9")  # fixed namespace, synthetic

APP_NAME = "EELP"
SOLUTION_UNIQUE_NAME = "EELPCore"
SOLUTION_VERSION = "1.3.0.0"
PUBLISHER_PREFIX = "eelp"
OPTION_VALUE_PREFIX = 10000  # Dataverse choice values start at 100000000
SITE_URL_EXAMPLE = "https://2s57pg.sharepoint.com/sites/EELP"
LIVE_APP_ID = "bfcd97d9-68e8-4eea-a0e3-43d2a4d5515e"  # live canvas app EELP (release 1.2 build, six screens)
LIVE_ENVIRONMENT_ID = "Default-f036fafc-8f94-4bf2-be83-7358053ccf04"


def gid(name):
    return str(uuid.uuid5(NS_GUID, name))


def hex32(name):
    return gid(name).replace("-", "").upper()


# ------------------------------------------------------------------ lifecycle
LIFECYCLE = ["Draft", "Submitted", "Approved", "Rejected", "Completed", "Cancelled", "Error"]
LIFECYCLE_MEANING = {
    "Draft": "Saved by the requester and not yet sent for a decision. Attachments are added in this state.",
    "Submitted": "Sent for a decision. The approval flow owns the record until a decision is recorded.",
    "Approved": "A decision maker approved the request. Downstream processing (balance, payment, tasks) follows.",
    "Rejected": "A decision maker or a server-side rule declined the request. The reason is in Decision Comment (leave, expense), Approval Comment (onboarding, documents) or Audit Note.",
    "Completed": "All follow-up work is finished. Used where a request has work after approval (onboarding, tasks).",
    "Cancelled": "Withdrawn by the requester or closed by Human Resources before completion.",
    "Error": "Automated processing stopped. The Audit Note states the cause; the EELP Administrators group resolves it.",
}

# name -> dict(t=type, d=display name, c=choices, default=choice default, extra attributes)
F = dict
FIELDS = {
    "EelpNewHireEmail": F(t="Text", d="New Hire Email"),
    "EelpEmployeeName": F(t="Text", d="Employee Name"),
    "EelpJobTitle": F(t="Text", d="Job Title"),
    "EelpDepartment": F(t="Choice", d="Department", c=["HR", "IT", "Finance", "Operations", "Sales"]),
    "EelpHireStartDate": F(t="Date", d="Hire Start Date"),
    "EelpManagerEmail": F(t="Text", d="Manager Email"),
    "EelpRequestStatus": F(t="Choice", d="Request Status", c=LIFECYCLE, default="Draft"),
    "EelpApprovalComment": F(t="Note", d="Approval Comment"),  # was "Decision Comment", the display name of EelpManagerComment
    "EelpRequestRef": F(t="Text", d="Request Reference"),
    "EelpTaskCategory": F(t="Choice", d="Task Category", c=["IT", "HR", "Facilities", "Manager"]),
    "EelpAssignedToEmail": F(t="Text", d="Assigned To Email"),
    "EelpTaskState": F(t="Choice", d="Task Status", c=["Not Started", "In Progress", "Blocked", "Completed", "Cancelled"], default="Not Started"),
    "EelpDueDate": F(t="Date", d="Due Date"),
    "EelpEmployeeEmail": F(t="Text", d="Employee Email"),
    "EelpLeaveType": F(t="Choice", d="Leave Type", c=["Annual", "Sick", "Unpaid", "Maternity", "Other"]),
    "EelpLeaveStart": F(t="Date", d="Leave Start"),
    "EelpLeaveEnd": F(t="Date", d="Leave End"),
    "EelpDays": F(t="Number", d="Working Days"),
    "EelpReason": F(t="Note", d="Reason"),
    "EelpLeaveStatus": F(t="Choice", d="Leave Status", c=["Draft", "Submitted", "Approved", "Rejected", "Cancelled", "Error"], default="Draft"),
    "EelpManagerComment": F(t="Note", d="Decision Comment"),
    "EelpFlowStage": F(t="Choice", d="Processing Stage", c=["Not Started", "In Review", "Escalated", "Finance Review", "Finalized", "Closed"], default="Not Started"),
    "EelpBalanceYear": F(t="Integer", d="Balance Year", min=2000, max=2100),
    "EelpEntitledDays": F(t="Number", d="Entitled Days"),
    "EelpUsedDays": F(t="Number", d="Used Days"),
    "EelpRemainingDays": F(t="Number", d="Remaining Days"),
    "EelpAssetName": F(t="Text", d="Asset Name"),
    "EelpAssetCategory": F(t="Choice", d="Asset Category", c=["Laptop", "Phone", "Monitor", "Furniture", "Vehicle", "Other"]),
    "EelpSerialNumber": F(t="Text", d="Serial Number"),
    "EelpAssetStatus": F(t="Choice", d="Asset Status", c=["Available", "Assigned", "Maintenance", "Retired"], default="Available"),
    "EelpPurchaseDate": F(t="Date", d="Purchase Date"),
    "EelpPurchaseCost": F(t="Number", d="Purchase Cost"),
    "EelpAssetTag": F(t="Text", d="Asset Tag"),
    "EelpAssigneeEmail": F(t="Text", d="Assignee Email"),
    "EelpAssignedDate": F(t="Date", d="Assigned Date"),
    "EelpReturnDate": F(t="Date", d="Return Date"),
    "EelpAssignmentStatus": F(t="Choice", d="Assignment Status", c=["Active", "Returned", "Lost", "Error"], default="Active"),
    "EelpVisitorCompany": F(t="Text", d="Visitor Company"),
    "EelpHostEmail": F(t="Text", d="Host Email"),
    "EelpVisitDate": F(t="Date", d="Visit Date"),
    "EelpVisitPurpose": F(t="Text", d="Visit Purpose"),
    "EelpVisitorStatus": F(t="Choice", d="Visitor Status", c=["Submitted", "Expected", "Rejected", "Checked In", "Checked Out", "Cancelled", "Error"], default="Submitted"),
    "EelpBadgeNumber": F(t="Text", d="Badge Number"),
    "EelpExpenseCategory": F(t="Choice", d="Expense Category", c=["Travel", "Meals", "Accommodation", "Equipment", "Training", "Other"]),
    "EelpAmount": F(t="Number", d="Amount"),
    "EelpCurrencyCode": F(t="Choice", d="Currency Code", c=["IDR", "USD", "EUR", "SGD"]),
    "EelpExpenseDate": F(t="Date", d="Expense Date"),
    "EelpExpenseNotes": F(t="Note", d="Business Justification"),
    "EelpExpenseStatus": F(t="Choice", d="Expense Status", c=["Draft", "Submitted", "Approved", "Rejected", "Paid", "Cancelled", "Error"], default="Draft"),
    "EelpDocumentType": F(t="Choice", d="Document Type", c=["Policy", "Contract", "Invoice", "Report", "Other"]),
    "EelpDocumentUrl": F(t="URL", d="Document URL"),
    "EelpSubmitterEmail": F(t="Text", d="Submitter Email"),
    "EelpApproverEmail": F(t="Text", d="Approver Email"),
    "EelpApprovalStatus": F(t="Choice", d="Approval Status", c=["Draft", "Submitted", "Approved", "Rejected", "Cancelled", "Error"], default="Draft"),
    "EelpSubmittedDate": F(t="Date", d="Submitted Date"),
    "EelpDocumentCategory": F(t="Choice", d="Document Category", c=["Contract", "Policy", "Checklist", "Form", "Other"]),
    # ---- release 1.2 additions
    "EelpDecisionBy": F(t="Text", d="Decision By"),
    "EelpDecisionOn": F(t="DateTime", d="Decision On"),
    "EelpCorrelationId": F(t="Text", d="Correlation ID"),
    "EelpAuditNote": F(t="Note", d="Audit Note"),
    "EelpIdempotencyKey": F(t="Text", d="Idempotency Key", unique=True),  # unique and indexed on the list (Deploy-EELP.ps1); site columns cannot enforce uniqueness
    "EelpTransactionType": F(t="Choice", d="Transaction Type", c=["Deduction", "Reversal", "Adjustment"]),
    "EelpDaysDelta": F(t="Number", d="Days Change"),
    "EelpTransactionStatus": F(t="Choice", d="Transaction Status", c=["Submitted", "Posted", "Rejected", "Error"], default="Submitted"),
    "EelpRemainingAfter": F(t="Number", d="Remaining After"),
    "EelpAppliedKeys": F(t="Note", d="Applied Transaction Keys"),
    "EelpDocumentVersion": F(t="Text", d="Document Version"),
    "EelpExpiryDate": F(t="Date", d="Expiry Date"),
    "EelpMatrixActive": F(t="Boolean", d="Rule Active"),
    "EelpSourceModule": F(t="Choice", d="Source Module", c=["Onboarding", "Leave", "Expense", "Document", "Visitor", "Asset", "Approvals"]),
    "EelpApprovalStage": F(t="Choice", d="Approval Stage", c=["Manager", "Escalation", "Finance", "Host", "Document Approver"]),
    "EelpQueueStatus": F(t="Choice", d="Decision Status", c=["Submitted", "Approved", "Rejected", "Expired", "Cancelled"], default="Submitted"),
    "EelpQueueSummary": F(t="Note", d="Request Summary"),
    "EelpReminderSentOn": F(t="DateTime", d="Reminder Sent On"),
    "EelpCounterValue": F(t="Integer", d="Count", min=0, max=1000000),
    "EelpCounterAudience": F(t="Choice", d="Audience", c=["Human Resources", "Finance", "Administrators"]),
    "EelpRefreshedOn": F(t="DateTime", d="Refreshed On"),
    "EelpArrivalTime": F(t="DateTime", d="Arrival Time"),
    "EelpDepartureTime": F(t="DateTime", d="Departure Time"),
    "EelpPrivacyConsent": F(t="Boolean", d="Privacy Notice Acknowledged"),
    "EelpRetentionDate": F(t="Date", d="Personal Data Retention Date"),
    # ---- release 1.3 additions
    "EelpAcknowledgedOn": F(t="DateTime", d="Acknowledged On"),
    # in-app decisions: the app records the requested decision on the Approval Queue item; the approval flow validates and applies it
    "EelpRequestedDecision": F(t="Choice", d="Requested Decision", c=["Approve", "Reject", "Delegate", "Processed", "Refused"]),
    "EelpDelegateEmail": F(t="Text", d="Delegate Email"),
}
# Columns whose display name is not the internal name in words. Internal names never change after deployment
# (see the rules at the top), so the display name carries the business term; docs/naming-conventions.md section 7
# publishes this table and tests/validate.py fails when a column differs without an entry here.
NAME_EXCEPTIONS = {
    "EelpRequestRef": "Ref is the abbreviation used in internal names; the display name spells out Reference.",
    "EelpTaskState": "Deployed internal name, kept because internal names never change. TaskStatus is the built-in SharePoint task column, so the internal name uses State while users see the lifecycle word Status.",
    "EelpDays": "Deployed internal name; the display name states the unit (working days, weekends excluded).",
    "EelpManagerComment": "Internal name kept from deployment, when the column held the manager's comment. It holds the decision comment of the manager, the escalation manager or Finance on leave requests and expense claims, and the decision comment written in the app on Approval Queue items.",
    "EelpFlowStage": "Flow is a builder term; users see the processing stage of their request.",
    "EelpExpenseNotes": "Deployed internal name; the display name states what the text must contain.",
    "EelpDaysDelta": "Delta is a technical term; the display name says it is the signed change in working days (negative for a deduction).",
    "EelpAppliedKeys": "Short internal name for the idempotency keys of the transactions already applied to the balance.",
    "EelpMatrixActive": "The column belongs to an Approval Matrix rule; users see whether the rule is active.",
    "EelpQueueStatus": "Queue is the list's role; users see the status of the decision.",
    "EelpQueueSummary": "Queue is the list's role; the text summarises the request under decision.",
    "EelpCounterValue": "Shown on Operations Counters, where the value is a count.",
    "EelpCounterAudience": "Shown on Operations Counters, where the column names the audience of the counter.",
    "EelpPrivacyConsent": "The visitor acknowledges the privacy notice; the display name avoids implying consent as the legal basis.",
    "EelpRetentionDate": "The display name states which data the retention date applies to.",
}
LEGACY_VALUES = {  # value migration for the deployed site; consumed by scripts/Update-EELPRelease.ps1
    "EelpLeaveStatus": {"Pending": "Submitted"},
    "EelpApprovalStatus": {"Pending": "Submitted"},
    "EelpTaskState": {"Done": "Completed"},
    "EelpFlowStage": {"None": "Not Started", "ManagerNotified": "In Review"},
}
TYPE_CHANGES = {  # deployed type -> new type, handled by scripts/Update-EELPRelease.ps1 before the template is re-applied
    "EelpDocumentUrl": ("Text", "URL"),
    "EelpAmount": ("Currency", "Number"),
    "EelpPurchaseCost": ("Currency", "Number"),
    "EelpBalanceYear": ("Number", "Integer"),
}
AUDIT = [("EelpDecisionBy", False), ("EelpDecisionOn", False), ("EelpCorrelationId", False), ("EelpAuditNote", False)]

# ------------------------------------------------------------------ lists
# fields: (internal name, required). display: per-list display name override. views: business-language views.
# security: group -> permission level; item: "own" (read and edit own items only), "grant" (unique item
# permissions applied by a flow or by Set-EELPSecurity.ps1) or "none".
# unique_title: enforce unique values on Title. SharePoint refuses own-item settings (ReadSecurity/WriteSecurity 2) on a list
# with any column that enforces unique values ("A list for which users can only view their own items cannot have fields that
# enforce unique values", found live on 2026-12-22), so "own" lists never declare unique columns: their reference uniqueness
# is enforced by the app check and the duplicate reference check of the approval flows (docs/naming-conventions.md).
G_EMP, G_MGR, G_HR, G_FIN, G_ADM = "EELP Employees", "EELP Managers", "EELP HR", "EELP Finance", "EELP Administrators"
GROUPS = [
    (G_EMP, "All employees who use EELP. Submit and read their own requests."),
    (G_MGR, "People managers. Raise new hire requests and receive approval tasks for their direct reports."),
    (G_HR, "Human Resources. Manage onboarding, leave balances, visitors and document approvals."),
    (G_FIN, "Finance. Review high-value expense claims, record payment and read operations counters."),
    (G_ADM, "EELP platform administrators and the flow service account. Maintain configuration and resolve errors."),
]
P_SUBMIT, P_RECORDS = "EELP Submit Own", "EELP Records Manager"
PERMISSION_LEVELS = {
    P_SUBMIT: ("Create items and read own items in personal lists. No edit right: after creation only the flows and the records managers change an item.",
               ["ViewListItems", "AddListItems", "OpenItems", "ViewVersions", "ViewFormPages", "ViewPages", "Open", "BrowseUserInfo", "UseRemoteAPIs"]),
    P_RECORDS: ("Read and maintain all items in a personal list, including items created by other users.",
                ["ViewListItems", "AddListItems", "EditListItems", "OpenItems", "ViewVersions", "CancelCheckout", "ViewFormPages", "ViewPages", "Open", "BrowseUserInfo", "UseRemoteAPIs"]),
}
SITE_ROLES = {G_EMP: "Read", G_MGR: "Read", G_HR: "Read", G_FIN: "Read", G_ADM: "Full Control"}


def V(name, fields, where=None, order=(("Modified", False),), default=False, url=None):
    return dict(name=name, fields=fields, where=where, order=order, default=default, url=url)


def eqc(field, value):
    return ("Eq", field, "Choice", value)


def inc(field, values):
    return ("In", field, "Choice", values)


LISTS = [
    dict(title="New Hire Requests", url="Lists/NewHireRequests", module="Employee Onboarding", singular="EELP New Hire Request",
         title_display="Request Reference", status="EelpRequestStatus", prefix="NH", attachments=False, unique_title=False,
         display={"EelpManagerEmail": "Hiring Manager Email"},
         fields=[("EelpEmployeeName", True), ("EelpNewHireEmail", False), ("EelpJobTitle", True), ("EelpDepartment", True),
                 ("EelpHireStartDate", True), ("EelpManagerEmail", True), ("EelpApproverEmail", True), ("EelpRequestStatus", True),
                 ("EelpFlowStage", False), ("EelpApprovalComment", False)] + AUDIT,
         views=[V("All Requests", ["LinkTitle", "EelpEmployeeName", "EelpJobTitle", "EelpDepartment", "EelpHireStartDate", "EelpRequestStatus"], default=True),
                V("Awaiting Decision", ["LinkTitle", "EelpEmployeeName", "EelpDepartment", "EelpHireStartDate", "EelpApproverEmail"], where=eqc("EelpRequestStatus", "Submitted")),
                V("Starting Soon", ["LinkTitle", "EelpEmployeeName", "EelpDepartment", "EelpHireStartDate"], where=eqc("EelpRequestStatus", "Approved"), order=(("EelpHireStartDate", True),)),
                V("Needs Attention", ["LinkTitle", "EelpEmployeeName", "EelpRequestStatus", "EelpAuditNote"], where=eqc("EelpRequestStatus", "Error"))],
         security={G_MGR: P_SUBMIT, G_HR: P_RECORDS, G_ADM: "Full Control"}, item="own"),
    dict(title="Onboarding Tasks", url="Lists/OnboardingTasks", module="Employee Onboarding", singular="EELP Onboarding Task",
         title_display="Task Name", status="EelpTaskState", prefix=None, attachments=False, unique_title=False,
         fields=[("EelpRequestRef", True), ("EelpTaskCategory", True), ("EelpAssignedToEmail", True), ("EelpTaskState", True), ("EelpDueDate", False),
                 ("EelpAuditNote", False)],
         views=[V("All Tasks", ["LinkTitle", "EelpRequestRef", "EelpTaskCategory", "EelpAssignedToEmail", "EelpTaskState", "EelpDueDate"], default=True),
                V("Open Tasks", ["LinkTitle", "EelpRequestRef", "EelpTaskCategory", "EelpAssignedToEmail", "EelpDueDate"], where=inc("EelpTaskState", ["Not Started", "In Progress", "Blocked"]), order=(("EelpDueDate", True),)),
                V("Blocked Tasks", ["LinkTitle", "EelpRequestRef", "EelpAssignedToEmail", "EelpAuditNote"], where=eqc("EelpTaskState", "Blocked"))],
         security={G_HR: P_RECORDS, G_ADM: "Full Control"}, item="grant"),
    dict(title="Leave Requests", url="Lists/LeaveRequests", module="Leave Management", singular="EELP Leave Request",
         title_display="Request Reference", status="EelpLeaveStatus", prefix="LV", attachments=True, unique_title=False,
         fields=[("EelpEmployeeEmail", True), ("EelpLeaveType", True), ("EelpLeaveStart", True), ("EelpLeaveEnd", True), ("EelpDays", True),
                 ("EelpReason", False), ("EelpLeaveStatus", True), ("EelpManagerEmail", True), ("EelpManagerComment", False), ("EelpFlowStage", False)] + AUDIT,
         views=[V("All Requests", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpLeaveStart", "EelpLeaveEnd", "EelpDays", "EelpLeaveStatus"], default=True),
                V("Awaiting Decision", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpLeaveStart", "EelpDays", "EelpManagerEmail"], where=eqc("EelpLeaveStatus", "Submitted"), order=(("EelpLeaveStart", True),)),
                V("Approved Leave", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpLeaveStart", "EelpLeaveEnd", "EelpDays"], where=eqc("EelpLeaveStatus", "Approved"), order=(("EelpLeaveStart", True),)),
                V("Needs Attention", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveStatus", "EelpAuditNote"], where=eqc("EelpLeaveStatus", "Error"))],
         security={G_EMP: P_SUBMIT, G_HR: P_RECORDS, G_ADM: "Full Control"}, item="own"),
    dict(title="Leave Balances", url="Lists/LeaveBalances", module="Leave Management", singular="EELP Leave Balance",
         title_display="Balance Key", status=None, prefix=None, attachments=False, unique_title=True,
         fields=[("EelpEmployeeEmail", True), ("EelpLeaveType", True), ("EelpBalanceYear", True), ("EelpEntitledDays", True),
                 ("EelpUsedDays", True), ("EelpRemainingDays", True), ("EelpAppliedKeys", False)],
         views=[V("Balance Overview", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpBalanceYear", "EelpEntitledDays", "EelpUsedDays", "EelpRemainingDays"],
                  order=(("EelpBalanceYear", False), ("EelpEmployeeEmail", True)), default=True),
                V("Low Balances", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpBalanceYear", "EelpRemainingDays"],
                  where=("Leq", "EelpRemainingDays", "Number", "2"), order=(("EelpBalanceYear", False), ("EelpRemainingDays", True)))],
         security={G_HR: P_RECORDS, G_ADM: "Full Control"}, item="grant"),
    dict(title="Assets", url="Lists/Assets", module="Asset Management", singular="EELP Asset",
         title_display="Asset Tag", status="EelpAssetStatus", prefix=None, attachments=False, unique_title=True,
         fields=[("EelpAssetName", True), ("EelpAssetCategory", True), ("EelpSerialNumber", False), ("EelpAssetStatus", True),
                 ("EelpPurchaseDate", False), ("EelpPurchaseCost", False), ("EelpCurrencyCode", False)],
         views=[V("Asset Register", ["LinkTitle", "EelpAssetName", "EelpAssetCategory", "EelpSerialNumber", "EelpAssetStatus"], default=True, order=(("Title", True),)),
                V("Available Assets", ["LinkTitle", "EelpAssetName", "EelpAssetCategory", "EelpSerialNumber"], where=eqc("EelpAssetStatus", "Available"), order=(("Title", True),)),
                V("In Maintenance", ["LinkTitle", "EelpAssetName", "EelpAssetCategory", "EelpSerialNumber"], where=eqc("EelpAssetStatus", "Maintenance"))],
         security={G_EMP: "Read", G_HR: "Read", G_FIN: "Read", G_ADM: "Full Control"}, item="none"),
    dict(title="Asset Assignments", url="Lists/AssetAssignments", module="Asset Management", singular="EELP Asset Assignment",
         title_display="Assignment Reference", status="EelpAssignmentStatus", prefix="AS", attachments=False, unique_title=True,
         fields=[("EelpAssetTag", True), ("EelpAssigneeEmail", True), ("EelpAssignedDate", True), ("EelpReturnDate", False), ("EelpAssignmentStatus", True),
                 ("EelpAuditNote", False), ("EelpCorrelationId", False)],
         views=[V("All Assignments", ["LinkTitle", "EelpAssetTag", "EelpAssigneeEmail", "EelpAssignedDate", "EelpReturnDate", "EelpAssignmentStatus"], default=True),
                V("Currently Assigned", ["LinkTitle", "EelpAssetTag", "EelpAssigneeEmail", "EelpAssignedDate"], where=eqc("EelpAssignmentStatus", "Active"), order=(("EelpAssignedDate", True),)),
                V("Needs Attention", ["LinkTitle", "EelpAssetTag", "EelpAssigneeEmail", "EelpAuditNote"], where=inc("EelpAssignmentStatus", ["Lost", "Error"]))],
         security={G_HR: "Read", G_ADM: "Full Control"}, item="grant"),
    dict(title="Visitors", url="Lists/Visitors", module="Visitor Management", singular="EELP Visitor",
         title_display="Visitor Name", status="EelpVisitorStatus", prefix=None, attachments=False, unique_title=False,
         fields=[("EelpVisitorCompany", False), ("EelpHostEmail", True), ("EelpVisitDate", True), ("EelpVisitPurpose", False),
                 ("EelpVisitorStatus", True), ("EelpBadgeNumber", False), ("EelpArrivalTime", False), ("EelpDepartureTime", False),
                 ("EelpPrivacyConsent", True), ("EelpRetentionDate", False), ("EelpRequestRef", False), ("EelpFlowStage", False)] + AUDIT,
         views=[V("All Visits", ["LinkTitle", "EelpVisitorCompany", "EelpHostEmail", "EelpVisitDate", "EelpVisitorStatus"], default=True, order=(("EelpVisitDate", False),)),
                V("Awaiting Host Decision", ["LinkTitle", "EelpVisitorCompany", "EelpHostEmail", "EelpVisitDate"], where=eqc("EelpVisitorStatus", "Submitted"), order=(("EelpVisitDate", True),)),
                V("Expected Visitors", ["LinkTitle", "EelpVisitorCompany", "EelpHostEmail", "EelpVisitDate", "EelpVisitPurpose"], where=eqc("EelpVisitorStatus", "Expected"), order=(("EelpVisitDate", True),)),
                V("On Site", ["LinkTitle", "EelpVisitorCompany", "EelpHostEmail", "EelpBadgeNumber", "EelpArrivalTime"], where=eqc("EelpVisitorStatus", "Checked In"))],
         security={G_EMP: P_SUBMIT, G_HR: P_RECORDS, G_ADM: "Full Control"}, item="own"),
    dict(title="Expense Claims", url="Lists/ExpenseClaims", module="Expense Claim", singular="EELP Expense Claim",
         title_display="Claim Reference", status="EelpExpenseStatus", prefix="EX", attachments=True, unique_title=False,
         fields=[("EelpEmployeeEmail", True), ("EelpExpenseCategory", True), ("EelpAmount", True), ("EelpCurrencyCode", True),
                 ("EelpExpenseDate", True), ("EelpExpenseNotes", True), ("EelpExpenseStatus", True), ("EelpManagerEmail", True),
                 ("EelpManagerComment", False), ("EelpFlowStage", False)] + AUDIT,
         views=[V("All Claims", ["LinkTitle", "EelpEmployeeEmail", "EelpExpenseCategory", "EelpAmount", "EelpCurrencyCode", "EelpExpenseDate", "EelpExpenseStatus"], default=True),
                V("Awaiting Decision", ["LinkTitle", "EelpEmployeeEmail", "EelpAmount", "EelpCurrencyCode", "EelpFlowStage"], where=eqc("EelpExpenseStatus", "Submitted")),
                V("Awaiting Payment", ["LinkTitle", "EelpEmployeeEmail", "EelpAmount", "EelpCurrencyCode", "EelpDecisionOn"], where=eqc("EelpExpenseStatus", "Approved"), order=(("EelpDecisionOn", True),)),
                V("Needs Attention", ["LinkTitle", "EelpEmployeeEmail", "EelpExpenseStatus", "EelpAuditNote"], where=eqc("EelpExpenseStatus", "Error"))],
         security={G_EMP: P_SUBMIT, G_FIN: P_RECORDS, G_ADM: "Full Control"}, item="own"),
    dict(title="Document Approvals", url="Lists/DocumentApprovals", module="Document Approval", singular="EELP Document Approval",
         title_display="Document Title", status="EelpApprovalStatus", prefix="DA", attachments=False, unique_title=False,
         fields=[("EelpDocumentType", True), ("EelpDepartment", True), ("EelpDocumentVersion", True), ("EelpExpiryDate", False),
                 ("EelpDocumentUrl", False), ("EelpSubmitterEmail", True), ("EelpApproverEmail", True), ("EelpApprovalStatus", True),
                 ("EelpApprovalComment", False), ("EelpSubmittedDate", False), ("EelpRequestRef", True), ("EelpFlowStage", False)] + AUDIT,
         views=[V("All Documents", ["LinkTitle", "EelpDocumentType", "EelpDepartment", "EelpDocumentVersion", "EelpApprovalStatus"], default=True),
                V("Awaiting Decision", ["LinkTitle", "EelpDocumentType", "EelpDepartment", "EelpApproverEmail", "EelpSubmittedDate"], where=eqc("EelpApprovalStatus", "Submitted")),
                V("Expiring Documents", ["LinkTitle", "EelpDocumentType", "EelpDepartment", "EelpExpiryDate"], where=eqc("EelpApprovalStatus", "Approved"), order=(("EelpExpiryDate", True),)),
                V("Needs Attention", ["LinkTitle", "EelpApprovalStatus", "EelpAuditNote"], where=eqc("EelpApprovalStatus", "Error"))],
         security={G_EMP: P_SUBMIT, G_HR: P_RECORDS, G_ADM: "Full Control"}, item="own"),
    # ---- release 1.2 lists
    dict(title="Leave Balance Transactions", url="Lists/LeaveBalanceTransactions", module="Leave Management", singular="EELP Leave Balance Transaction",
         title_display="Transaction Reference", status="EelpTransactionStatus", prefix=None, attachments=False, unique_title=False,
         fields=[("EelpIdempotencyKey", True), ("EelpRequestRef", True), ("EelpEmployeeEmail", True), ("EelpLeaveType", True), ("EelpBalanceYear", True),
                 ("EelpTransactionType", True), ("EelpDaysDelta", True), ("EelpTransactionStatus", True), ("EelpRemainingAfter", False),
                 ("EelpCorrelationId", False), ("EelpAuditNote", False)],
         views=[V("All Transactions", ["LinkTitle", "EelpEmployeeEmail", "EelpLeaveType", "EelpBalanceYear", "EelpTransactionType", "EelpDaysDelta", "EelpTransactionStatus"], default=True),
                V("Awaiting Posting", ["LinkTitle", "EelpEmployeeEmail", "EelpTransactionType", "EelpDaysDelta"], where=eqc("EelpTransactionStatus", "Submitted")),
                V("Needs Attention", ["LinkTitle", "EelpEmployeeEmail", "EelpTransactionStatus", "EelpAuditNote"], where=inc("EelpTransactionStatus", ["Rejected", "Error"]))],
         security={G_HR: P_RECORDS, G_ADM: "Full Control"}, item="none"),
    dict(title="Approval Matrix", url="Lists/ApprovalMatrix", module="Document Approval", singular="EELP Approval Rule",
         title_display="Rule Name", status=None, prefix=None, attachments=False, unique_title=True,
         fields=[("EelpDocumentType", True), ("EelpDepartment", True), ("EelpApproverEmail", True), ("EelpMatrixActive", True)],
         views=[V("All Rules", ["LinkTitle", "EelpDocumentType", "EelpDepartment", "EelpApproverEmail", "EelpMatrixActive"], default=True, order=(("EelpDocumentType", True), ("EelpDepartment", True)))],
         security={G_EMP: "Read", G_HR: "Contribute", G_ADM: "Full Control"}, item="none"),
    dict(title="Approval Queue", url="Lists/ApprovalQueue", module="Approvals", singular="EELP Approval Task",
         title_display="Queue Reference", status="EelpQueueStatus", prefix=None, attachments=False, unique_title=False,
         fields=[("EelpSourceModule", True), ("EelpRequestRef", True), ("EelpSubmitterEmail", True), ("EelpApproverEmail", True),
                 ("EelpApprovalStage", True), ("EelpQueueStatus", True), ("EelpQueueSummary", False), ("EelpDueDate", False), ("EelpCorrelationId", False),
                 ("EelpReminderSentOn", False), ("EelpRequestedDecision", False), ("EelpManagerComment", False), ("EelpDelegateEmail", False),
                 ("EelpDecisionBy", False), ("EelpDecisionOn", False), ("EelpAuditNote", False)],
         views=[V("All Approval Tasks", ["LinkTitle", "EelpSourceModule", "EelpRequestRef", "EelpApproverEmail", "EelpApprovalStage", "EelpQueueStatus"], default=True),
                V("Awaiting Decision", ["LinkTitle", "EelpSourceModule", "EelpApproverEmail", "EelpApprovalStage", "EelpDueDate"], where=eqc("EelpQueueStatus", "Submitted"), order=(("EelpDueDate", True),)),
                V("Expired Approvals", ["LinkTitle", "EelpSourceModule", "EelpRequestRef", "EelpApproverEmail"], where=eqc("EelpQueueStatus", "Expired")),
                V("Decisions Refused", ["LinkTitle", "EelpSourceModule", "EelpRequestRef", "EelpApproverEmail", "EelpAuditNote"], where=eqc("EelpRequestedDecision", "Refused"))],
         security={G_HR: P_RECORDS, G_ADM: "Full Control"}, item="grant"),
    dict(title="Operations Counters", url="Lists/OperationsCounters", module="Operations Overview", singular="EELP Operations Counter",
         title_display="Counter Name", status=None, prefix=None, attachments=False, unique_title=True,
         fields=[("EelpSourceModule", True), ("EelpCounterValue", True), ("EelpCounterAudience", True), ("EelpRefreshedOn", True)],
         views=[V("All Counters", ["LinkTitle", "EelpSourceModule", "EelpCounterValue", "EelpCounterAudience", "EelpRefreshedOn"], default=True, order=(("EelpSourceModule", True),))],
         security={G_HR: "Read", G_FIN: "Read", G_ADM: "Full Control"}, item="none"),
    # ---- release 1.3 list: read-and-acknowledge record per user and document version (written by the app, no flow)
    dict(title="Document Acknowledgements", url="Lists/DocumentAcknowledgements", module="Document Approval", singular="EELP Document Acknowledgement",
         title_display="Acknowledgement Reference", status=None, prefix="AK", attachments=False, unique_title=False,
         fields=[("EelpRequestRef", True), ("EelpDocumentVersion", True), ("EelpEmployeeEmail", True), ("EelpAcknowledgedOn", True)],
         views=[V("All Acknowledgements", ["LinkTitle", "EelpRequestRef", "EelpDocumentVersion", "EelpEmployeeEmail", "EelpAcknowledgedOn"], default=True, order=(("EelpAcknowledgedOn", False),))],
         security={G_EMP: P_SUBMIT, G_HR: P_RECORDS, G_ADM: "Full Control"}, item="own", flows=False),
]
ORIGINAL_LISTS = ["New Hire Requests", "Onboarding Tasks", "Leave Requests", "Leave Balances", "Assets", "Asset Assignments", "Visitors",
                  "Expense Claims", "Document Approvals"]
LIBRARY = dict(title="Onboarding Documents", url="OnboardingDocuments", module="Employee Onboarding", singular="EELP Onboarding Document",
               fields=[("EelpDepartment", False), ("EelpDocumentCategory", False), ("EelpDocumentVersion", False), ("EelpExpiryDate", False),
                       ("EelpApprovalStatus", False), ("EelpRequestRef", False)],
               folders=["HR", "IT", "Finance", "Operations", "Sales"],
               views=[V("All Documents", ["DocIcon", "LinkFilename", "EelpDepartment", "EelpDocumentCategory", "EelpDocumentVersion", "EelpApprovalStatus", "Modified"], default=True),
                      V("By Department", ["DocIcon", "LinkFilename", "EelpDepartment", "EelpDocumentCategory", "EelpExpiryDate"], order=(("EelpDepartment", True),)),
                      V("Expiring Documents", ["DocIcon", "LinkFilename", "EelpDepartment", "EelpExpiryDate"], where=eqc("EelpApprovalStatus", "Approved"), order=(("EelpExpiryDate", True),))],
               security={G_MGR: "Read", G_HR: "Contribute", G_ADM: "Full Control"},
               folder_security={"*": {G_MGR: "Read", G_HR: "Contribute", G_ADM: "Full Control"}, "Finance": {G_FIN: "Read"}},
               restricted_category="Contract")

TITLE_FIELD_ID = "fa564e0f-0c70-4ab9-b863-0177e6ddd247"
BUILTIN_CLASH = {"JobTitle", "Department", "StartDate", "TaskStatus", "Status", "Company", "Description", "Manager", "DueDate", "Priority"}

# Item-level grants performed by flows (documented in docs/security-model.md, enforced by the validator).
ITEM_GRANTS = [
    ("Approval Queue", "Approver of the task, and the delegate after a delegation (records the decision in the app)", "Contribute", "Every approval flow, actions Grant_<stage>_Approver_Access and Grant_<stage>_Delegate_Access"),
    ("Onboarding Tasks", "Hiring manager (Manager category tasks)", "Contribute", "EELP Onboarding Approval, action Grant_Manager_Task_Access"),
    ("Leave Balances", "Employee who owns the balance", "Read", "EELP Leave Balance Access, action Grant_Employee_Access (backfill for existing rows: Set-EELPSecurity.ps1 -GrantBalanceReaders)"),
    ("Asset Assignments", "Assignee of the asset", "Read", "EELP Asset Status Sync, action Grant_Assignee_Access"),
    ("Onboarding Documents", "Contract files: Human Resources and Administrators only", "Contribute", "EELP Submit Document, actions Restrict_Contract_File and Grant_Contract_*"),
    ("Onboarding Documents", "Document approver (Read on the file under review)", "Read", "EELP Document Approval, action Grant_File_Approver_Access"),
]

# ------------------------------------------------------------------ environment variables (single source)
ENV_VARS = [  # schema name, display, type, default, description, scope (both | sharepoint | dataverse)
    ("eelp_SiteUrl", "EELP Site URL", "String", SITE_URL_EXAMPLE, "Target EELP site. Example value; set per environment.", "sharepoint"),
    ("eelp_AdministratorEmail", "EELP Administrator Mailbox", "String", "eelp-administrators@example.com", "Receives failure notifications and Error items.", "both"),
    ("eelp_HumanResourcesMailbox", "EELP Human Resources Mailbox", "String", "human-resources@example.com", "Receives manager mismatch, missing manager and balance notices. Shown to users when no manager is recorded.", "both"),
    ("eelp_FinanceMailbox", "EELP Finance Mailbox", "String", "finance-operations@example.com", "Receives payment requests for approved claims.", "both"),
    ("eelp_FinanceApprovers", "EELP Finance Approvers", "String", "finance.approver@example.com", "Semicolon-separated user accounts that receive the Finance approval stage (first to respond decides).", "both"),
    ("eelp_ItServiceMailbox", "EELP IT Service Mailbox", "String", "it-service@example.com", "Assignee of IT onboarding tasks.", "both"),
    ("eelp_FacilitiesMailbox", "EELP Facilities Mailbox", "String", "facilities@example.com", "Assignee of Facilities onboarding tasks.", "both"),
    ("eelp_ApplicationUrl", "EELP App URL", "String", "https://apps.powerapps.com/", "Deep link to the published EELP app.", "both"),
    ("eelp_ApprovalsCenterUrl", "EELP Approvals Center URL", "String", "https://make.powerautomate.com/approvals/received", "Microsoft Approvals center link shown on Administration. Since release 1.3 decisions are recorded in EELP on the Approval Queue, not in Microsoft Approvals.", "both"),
    ("eelp_ExpenseThresholds", "EELP Expense Thresholds", "String", "IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300",
     "Per currency: code, receipt threshold, Finance approval threshold (code:receipt:finance; separated by semicolons). Every currency of the Currency Code column must be present.", "both"),

    ("eelp_VisitorRetentionDays", "EELP Visitor Retention Days", "Decimal", 30, "Days after the visit date before visitor personal data is redacted.", "both"),
    ("eelp_MaxAttachmentMegabytes", "EELP Maximum Attachment Size (MB)", "Decimal", 10, "Largest accepted attachment.", "both"),
]
for _l in LISTS:
    if not _l.get("flows", True):
        continue  # written and read by the app only: no flow parameter, so the deployed flow definitions stay unchanged
    ENV_VARS.append(("eelp_List" + _l["title"].replace(" ", ""), "EELP List " + _l["title"], "String", _l["title"], "Title of the SharePoint list %s." % _l["title"], "sharepoint"))
ENV_VARS.append(("eelp_LibraryOnboardingDocuments", "EELP Library Onboarding Documents", "String", LIBRARY["title"], "Title of the onboarding document library.", "sharepoint"))

RECEIPT_TYPES = ["pdf", "jpg", "jpeg", "png"]
CONNECTION_REFERENCES = [  # logical name, connector, display, variants
    ("eelp_SharePointOnline", "shared_sharepointonline", "EELP SharePoint", "sharepoint"),
    ("eelp_Dataverse", "shared_commondataserviceforapps", "EELP Dataverse", "dataverse"),
    ("eelp_Office365Outlook", "shared_office365", "EELP Office 365 Outlook", "both"),
    ("eelp_Office365Users", "shared_office365users", "EELP Office 365 Users", "both"),
]

# ------------------------------------------------------------------ Dataverse extras
DV_ROLES = {  # role -> table logical base -> (create, read, write, delete, append, appendto) level
    # levels: None, Basic (user), Local (business unit), Global (organisation)
}
DV_ROLE_NAMES = ["EELP Employee", "EELP Manager", "EELP HR", "EELP Finance", "EELP Administrator"]
DV_ALTERNATE_KEYS = {  # list title -> [(key name, [fields])]
    "New Hire Requests": [("Request Reference", ["Title"])],
    "Leave Requests": [("Request Reference", ["Title"])],
    "Expense Claims": [("Claim Reference", ["Title"])],
    "Leave Balances": [("Employee Leave Year", ["EelpEmployeeEmail", "EelpLeaveType", "EelpBalanceYear"])],
    "Leave Balance Transactions": [("Idempotency Key", ["EelpIdempotencyKey"])],
    "Assets": [("Asset Tag", ["Title"])],
    "Approval Matrix": [("Document Type and Department", ["EelpDocumentType", "EelpDepartment"])],
    "Operations Counters": [("Counter Name", ["Title"])],
}
DV_FILE_COLUMNS = {  # list title -> (logical suffix, display, max kb)
    "Leave Requests": ("supportingdocument", "Supporting Document", 10240),
    "Expense Claims": ("receipt", "Receipt", 10240),
    "Document Approvals": ("documentfile", "Document File", 10240),
}
BUSINESS_RULES = [
    ("Leave Requests", "Leave end follows leave start", "Leave End is earlier than Leave Start", "Show error on Leave End: The leave end date must not precede the start date."),
    ("Leave Requests", "Working days are positive", "Working Days is less than 0.5", "Show error on Working Days: Working days must be at least 0.5."),
    ("Expense Claims", "Amount is positive", "Amount is less than or equal to 0", "Show error on Amount: The amount must be greater than zero."),
    ("Leave Balances", "Remaining days never negative", "Remaining Days is less than 0", "Set Remaining Days to 0 and show a recommendation to Human Resources."),
    ("Visitors", "Privacy notice is acknowledged", "Privacy Notice Acknowledged equals No", "Show error on Privacy Notice Acknowledged: The visitor must acknowledge the privacy notice."),
    ("Document Approvals", "Expiry follows submission", "Expiry Date is earlier than Submitted Date", "Show error on Expiry Date: The expiry date must follow the submission date."),
]


def L(title):
    for l in LISTS:
        if l["title"] == title:
            return l
    raise KeyError(title)


def field_names(title):
    return [f for f, _ in L(title)["fields"]]


def display(title, field):
    if field == "Title":
        return L(title)["title_display"]
    return L(title).get("display", {}).get(field, FIELDS[field]["d"])


def dv_entity(title):
    return "eelp_" + L(title)["singular"].replace("EELP ", "").replace(" ", "").lower()


def dv_entityset(title):
    e = dv_entity(title)
    return e[:-1] + "ies" if e.endswith("y") and not e.endswith("ey") else e + "s"


def dv_logical(field):
    return "eelp_" + field[4:].lower()


def option_value(field, label):
    return OPTION_VALUE_PREFIX * 10000 + FIELDS[field]["c"].index(label)


# ---- name helpers used by the app-spec generator
def sp_list(title):
    L(title); return "'%s'" % title


def sp_col(title, field):
    if field == "Title":
        return "Title"
    assert field in field_names(title), (title, field)
    return field


def dv_table(title):
    return "'EELP %s'" % title


def dv_id(title):
    return "'%s'" % L(title)["singular"]


def dv_col(title, field):
    assert field == "Title" or field in field_names(title), (title, field)
    return "'%s'" % display(title, field)


def required_columns(title):
    """Title and every required column of list `title`; SharePoint PostItem and PatchItem must carry all of them."""
    return ["Title"] + [f for f, req in L(title)["fields"] if req]


def is_blank(value):
    """True when a seed value would leave a column empty: missing, None, or a string that is empty or only whitespace."""
    return value is None or (isinstance(value, str) and not value.strip())


def seed_row_problems(title, row):
    """Problems of one seed row for list `title` (dict column -> value): every required column (Title included) must hold a
    non-blank value and every choice column a declared choice. SharePoint CSOM (Add-PnPListItem) does not enforce required
    columns, so a blank seed value reaches the list and breaks the GetItems response schema of the flows (live defect:
    an Assets row without EelpAssetName). Returns (column, message) pairs; empty when the row is valid."""
    out = []
    required = required_columns(title) if any(l["title"] == title for l in LISTS) else []  # the library has no required column
    for f in required:
        if is_blank(row.get(f)):
            out.append((f, "required field %s is %s" % (f, "missing" if f not in row else "null" if row[f] is None else "empty (%r)" % (row[f],))))
    for f, v in row.items():
        d = FIELDS.get(f)
        if d and d["t"] == "Choice" and not is_blank(v) and v not in d["c"]:
            out.append((f, "field %s has %r, which is not a choice (%s)" % (f, v, ", ".join(d["c"]))))
    return out


def unique_columns(l):
    """List-level unique columns (EnforceUniqueValues) for list l; read by the plan and the flow test scenarios."""
    return (["Title"] if l["unique_title"] else []) + [f for f, _ in l["fields"] if FIELDS[f].get("unique")]


for _l in LISTS:  # generator guard: an own-item list with a unique column cannot be secured in SharePoint
    if _l["item"] == "own" and unique_columns(_l):
        raise ValueError("List %s uses own-item security and must not enforce unique columns %s." % (_l["title"], unique_columns(_l)))
