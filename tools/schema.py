"""Single source of truth for EELP lists/columns. Used by tools/build.py to emit
template/eelp.pnp.xml and dataverse/*. Re-run `python3 tools/build.py` after edits."""
import uuid

NS_GUID = uuid.UUID("6f1d2c3e-0000-4000-8000-00000000e1f9")  # fixed namespace, synthetic


def gid(name):
    return str(uuid.uuid5(NS_GUID, name))


# name -> (type, display name, choices|None, extra)
FIELDS = {
    "EelpNewHireEmail": ("Text", "New Hire Email", None),
    "EelpEmployeeName": ("Text", "Employee Name", None),
    "EelpJobTitle": ("Text", "Job Title", None),
    "EelpDepartment": ("Choice", "Department", ["HR", "IT", "Finance", "Operations", "Sales"]),
    "EelpHireStartDate": ("Date", "Hire Start Date", None),
    "EelpManagerEmail": ("Text", "Manager Email", None),
    "EelpRequestStatus": ("Choice", "Request Status", ["Draft", "Submitted", "Approved", "Rejected", "Completed", "Error"]),
    "EelpApprovalComment": ("Note", "Approval Comment", None),
    "EelpRequestRef": ("Text", "Request Reference", None),
    "EelpTaskCategory": ("Choice", "Task Category", ["IT", "HR", "Facilities", "Manager"]),
    "EelpAssignedToEmail": ("Text", "Assigned To Email", None),
    "EelpTaskState": ("Choice", "Task State", ["Not Started", "In Progress", "Done", "Blocked"]),
    "EelpDueDate": ("Date", "Due Date", None),
    "EelpEmployeeEmail": ("Text", "Employee Email", None),
    "EelpLeaveType": ("Choice", "Leave Type", ["Annual", "Sick", "Unpaid", "Maternity", "Other"]),
    "EelpLeaveStart": ("Date", "Leave Start", None),
    "EelpLeaveEnd": ("Date", "Leave End", None),
    "EelpDays": ("Number", "Days", None),
    "EelpReason": ("Note", "Reason", None),
    "EelpLeaveStatus": ("Choice", "Leave Status", ["Draft", "Pending", "Approved", "Rejected", "Cancelled", "Error"]),
    "EelpManagerComment": ("Note", "Manager Comment", None),
    "EelpFlowStage": ("Choice", "Flow Stage", ["None", "ManagerNotified", "Finalized"]),
    "EelpBalanceYear": ("Number", "Balance Year", None),
    "EelpEntitledDays": ("Number", "Entitled Days", None),
    "EelpUsedDays": ("Number", "Used Days", None),
    "EelpRemainingDays": ("Number", "Remaining Days", None),
    "EelpAssetName": ("Text", "Asset Name", None),
    "EelpAssetCategory": ("Choice", "Asset Category", ["Laptop", "Phone", "Monitor", "Furniture", "Vehicle", "Other"]),
    "EelpSerialNumber": ("Text", "Serial Number", None),
    "EelpAssetStatus": ("Choice", "Asset Status", ["Available", "Assigned", "Maintenance", "Retired"]),
    "EelpPurchaseDate": ("Date", "Purchase Date", None),
    "EelpPurchaseCost": ("Currency", "Purchase Cost", None),
    "EelpAssetTag": ("Text", "Asset Tag", None),
    "EelpAssigneeEmail": ("Text", "Assignee Email", None),
    "EelpAssignedDate": ("Date", "Assigned Date", None),
    "EelpReturnDate": ("Date", "Return Date", None),
    "EelpAssignmentStatus": ("Choice", "Assignment Status", ["Active", "Returned", "Lost"]),
    "EelpVisitorCompany": ("Text", "Visitor Company", None),
    "EelpHostEmail": ("Text", "Host Email", None),
    "EelpVisitDate": ("Date", "Visit Date", None),
    "EelpVisitPurpose": ("Text", "Visit Purpose", None),
    "EelpVisitorStatus": ("Choice", "Visitor Status", ["Expected", "Checked In", "Checked Out", "Cancelled"]),
    "EelpBadgeNumber": ("Text", "Badge Number", None),
    "EelpExpenseCategory": ("Choice", "Expense Category", ["Travel", "Meals", "Accommodation", "Equipment", "Training", "Other"]),
    "EelpAmount": ("Currency", "Amount", None),
    "EelpCurrencyCode": ("Choice", "Currency Code", ["USD", "IDR", "EUR", "SGD"]),
    "EelpExpenseDate": ("Date", "Expense Date", None),
    "EelpExpenseNotes": ("Note", "Expense Notes", None),
    "EelpExpenseStatus": ("Choice", "Expense Status", ["Draft", "Submitted", "Approved", "Rejected", "Paid", "Error"]),
    "EelpDocumentType": ("Choice", "Document Type", ["Policy", "Contract", "Invoice", "Report", "Other"]),
    "EelpDocumentUrl": ("Text", "Document Url", None),
    "EelpSubmitterEmail": ("Text", "Submitter Email", None),
    "EelpApproverEmail": ("Text", "Approver Email", None),
    "EelpApprovalStatus": ("Choice", "Approval Status", ["Pending", "Approved", "Rejected", "Error"]),
    "EelpSubmittedDate": ("Date", "Submitted Date", None),
    "EelpDocumentCategory": ("Choice", "Document Category", ["Contract", "Policy", "Checklist", "Form", "Other"]),
}

# Lists: key fields are (name, required). title_display renames built-in Title.
LISTS = [
    dict(title="New Hire Requests", url="Lists/NewHireRequests", module="Employee Onboarding", singular="EELP New Hire Request",
         title_display="Request Reference", status="EelpRequestStatus",
         fields=[("EelpEmployeeName", True), ("EelpNewHireEmail", False), ("EelpJobTitle", True), ("EelpDepartment", True),
                 ("EelpHireStartDate", True), ("EelpManagerEmail", True), ("EelpRequestStatus", True), ("EelpApprovalComment", False)]),
    dict(title="Onboarding Tasks", url="Lists/OnboardingTasks", module="Employee Onboarding", singular="EELP Onboarding Task",
         title_display="Task Name", status="EelpTaskState",
         fields=[("EelpRequestRef", True), ("EelpTaskCategory", True), ("EelpAssignedToEmail", True), ("EelpTaskState", True), ("EelpDueDate", False)]),
    dict(title="Leave Requests", url="Lists/LeaveRequests", module="Leave Management", singular="EELP Leave Request",
         title_display="Request Reference", status="EelpLeaveStatus",
         fields=[("EelpEmployeeEmail", True), ("EelpLeaveType", True), ("EelpLeaveStart", True), ("EelpLeaveEnd", True), ("EelpDays", True),
                 ("EelpReason", False), ("EelpLeaveStatus", True), ("EelpManagerEmail", True), ("EelpManagerComment", False), ("EelpFlowStage", False)]),
    dict(title="Leave Balances", url="Lists/LeaveBalances", module="Leave Management", singular="EELP Leave Balance",
         title_display="Balance Key", status=None,
         fields=[("EelpEmployeeEmail", True), ("EelpLeaveType", True), ("EelpBalanceYear", True), ("EelpEntitledDays", True),
                 ("EelpUsedDays", True), ("EelpRemainingDays", True)]),
    dict(title="Assets", url="Lists/Assets", module="Asset Management", singular="EELP Asset",
         title_display="Asset Tag", status="EelpAssetStatus",
         fields=[("EelpAssetName", True), ("EelpAssetCategory", True), ("EelpSerialNumber", False), ("EelpAssetStatus", True),
                 ("EelpPurchaseDate", False), ("EelpPurchaseCost", False)]),
    dict(title="Asset Assignments", url="Lists/AssetAssignments", module="Asset Management", singular="EELP Asset Assignment",
         title_display="Assignment Reference", status="EelpAssignmentStatus",
         fields=[("EelpAssetTag", True), ("EelpAssigneeEmail", True), ("EelpAssignedDate", True), ("EelpReturnDate", False), ("EelpAssignmentStatus", True)]),
    dict(title="Visitors", url="Lists/Visitors", module="Visitor Management", singular="EELP Visitor",
         title_display="Visitor Name", status="EelpVisitorStatus",
         fields=[("EelpVisitorCompany", False), ("EelpHostEmail", True), ("EelpVisitDate", True), ("EelpVisitPurpose", False),
                 ("EelpVisitorStatus", True), ("EelpBadgeNumber", False)]),
    dict(title="Expense Claims", url="Lists/ExpenseClaims", module="Expense Claim", singular="EELP Expense Claim",
         title_display="Claim Reference", status="EelpExpenseStatus",
         fields=[("EelpEmployeeEmail", True), ("EelpExpenseCategory", True), ("EelpAmount", True), ("EelpCurrencyCode", True),
                 ("EelpExpenseDate", True), ("EelpExpenseNotes", False), ("EelpExpenseStatus", True), ("EelpManagerEmail", True),
                 ("EelpManagerComment", False), ("EelpFlowStage", False)]),
    dict(title="Document Approvals", url="Lists/DocumentApprovals", module="Document Approval", singular="EELP Document Approval",
         title_display="Document Title", status="EelpApprovalStatus",
         fields=[("EelpDocumentType", True), ("EelpDocumentUrl", False), ("EelpSubmitterEmail", True), ("EelpApproverEmail", True),
                 ("EelpApprovalStatus", True), ("EelpApprovalComment", False), ("EelpSubmittedDate", False)]),
]
LIBRARY = dict(title="Onboarding Documents", url="OnboardingDocuments", module="Employee Onboarding",
               fields=[("EelpDepartment", False), ("EelpDocumentCategory", False)],
               folders=["HR", "IT", "Finance", "Operations", "Sales"])

TITLE_FIELD_ID = "fa564e0f-0c70-4ab9-b863-0177e6ddd247"
BUILTIN_CLASH = {"JobTitle", "Department", "StartDate", "TaskStatus", "Status", "Company", "Description", "Manager", "DueDate", "Priority"}


def L(title):
    for l in LISTS:
        if l["title"] == title:
            return l
    raise KeyError(title)


# ---- name helpers used by the app-spec generator ----
def sp_list(title):  # quoted Power Fx SharePoint data source name
    L(title); return "'%s'" % title


def sp_col(title, field):
    if field == "Title":
        return "Title"
    assert field in [f for f, _ in L(title)["fields"]], (title, field)
    return field


def dv_table(title):
    return "'EELP %s'" % title


def dv_id(title):
    return "'%s'" % L(title)["singular"]


def dv_col(title, field):
    if field == "Title":
        return "'%s'" % L(title)["title_display"]
    assert field in [f for f, _ in L(title)["fields"]], (title, field)
    return "'%s'" % FIELDS[field][1]


def dv_logical(field):
    return "eelp_" + field[4:].lower()


def dv_logical_title():
    return "eelp_name"
