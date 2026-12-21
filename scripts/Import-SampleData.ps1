<#
.SYNOPSIS
    Imports synthetic EELP sample data into the lists created by Deploy-EELP.ps1.

.DESCRIPTION
    All records are fictitious. Addresses use the reserved domain example.com unless -DemoUserEmail or
    -DemoManagerEmail are supplied, which lets a tester see the data in the canvas app. Existing items
    with the same Title are skipped, so the script can be re-run safely.

.PARAMETER SiteUrl
    Target site collection URL (example: https://2s57pg.sharepoint.com/sites/EELP).

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used for interactive sign-in.

.PARAMETER DemoUserEmail
    Lowercase email address that owns the employee-side sample records.

.PARAMETER DemoManagerEmail
    Lowercase email address that acts as manager for the sample approval records.

.PARAMETER DryRun
    Lists the records that would be created without connecting to the tenant.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^https://[a-zA-Z0-9-]+\.sharepoint\.com/(sites|teams)/[^/\s]+/?$')]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$ClientId,

    [ValidatePattern('^[^@\s]+@[^@\s]+$')]
    [string]$DemoUserEmail = 'employee.demo@example.com',

    [ValidatePattern('^[^@\s]+@[^@\s]+$')]
    [string]$DemoManagerEmail = 'manager.demo@example.com',

    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$user = $DemoUserEmail.ToLowerInvariant()
$mgr = $DemoManagerEmail.ToLowerInvariant()
$today = (Get-Date).Date
$year = $today.Year

# Each entry: list title -> array of hashtables. Keys are SharePoint internal names (Title included).
$data = [ordered]@{
    'New Hire Requests' = @(
        @{ Title = 'NH-2025-001'; EelpEmployeeName = 'Alya Prameswari'; EelpNewHireEmail = 'alya.prameswari@example.com'; EelpJobTitle = 'Financial Analyst'; EelpDepartment = 'Finance'; EelpHireStartDate = $today.AddDays(21); EelpManagerEmail = $mgr; EelpRequestStatus = 'Submitted' },
        @{ Title = 'NH-2025-002'; EelpEmployeeName = 'Bima Santoso'; EelpNewHireEmail = 'bima.santoso@example.com'; EelpJobTitle = 'Systems Engineer'; EelpDepartment = 'IT'; EelpHireStartDate = $today.AddDays(35); EelpManagerEmail = $mgr; EelpRequestStatus = 'Draft' },
        @{ Title = 'NH-2025-003'; EelpEmployeeName = 'Citra Wulandari'; EelpNewHireEmail = 'citra.wulandari@example.com'; EelpJobTitle = 'Human Resources Partner'; EelpDepartment = 'HR'; EelpHireStartDate = $today.AddDays(-14); EelpManagerEmail = $mgr; EelpRequestStatus = 'Completed' }
    )
    'Onboarding Tasks' = @(
        @{ Title = 'Identity and access provisioning'; EelpRequestRef = 'NH-2025-003'; EelpTaskCategory = 'IT'; EelpAssignedToEmail = $user; EelpTaskState = 'Done'; EelpDueDate = $today.AddDays(-14) },
        @{ Title = 'Workstation and equipment preparation'; EelpRequestRef = 'NH-2025-003'; EelpTaskCategory = 'IT'; EelpAssignedToEmail = $user; EelpTaskState = 'In Progress'; EelpDueDate = $today.AddDays(3) },
        @{ Title = 'Role orientation plan'; EelpRequestRef = 'NH-2025-003'; EelpTaskCategory = 'Manager'; EelpAssignedToEmail = $mgr; EelpTaskState = 'Not Started'; EelpDueDate = $today.AddDays(7) }
    )
    'Leave Requests' = @(
        @{ Title = 'LV-SEED-001'; EelpEmployeeEmail = $user; EelpLeaveType = 'Annual'; EelpLeaveStart = $today.AddDays(30); EelpLeaveEnd = $today.AddDays(34); EelpDays = 5; EelpReason = 'Planned annual leave.'; EelpLeaveStatus = 'Pending'; EelpManagerEmail = $mgr; EelpFlowStage = 'None' },
        @{ Title = 'LV-SEED-002'; EelpEmployeeEmail = $user; EelpLeaveType = 'Sick'; EelpLeaveStart = $today.AddDays(-20); EelpLeaveEnd = $today.AddDays(-19); EelpDays = 2; EelpReason = 'Medical appointment and recovery.'; EelpLeaveStatus = 'Approved'; EelpManagerEmail = $mgr; EelpManagerComment = 'Approved. Recover well.'; EelpFlowStage = 'Finalized' },
        @{ Title = 'LV-SEED-003'; EelpEmployeeEmail = 'dewi.lestari@example.com'; EelpLeaveType = 'Annual'; EelpLeaveStart = $today.AddDays(14); EelpLeaveEnd = $today.AddDays(16); EelpDays = 3; EelpReason = 'Family event.'; EelpLeaveStatus = 'Pending'; EelpManagerEmail = $user; EelpFlowStage = 'None' }
    )
    'Leave Balances' = @(
        @{ Title = "LB-$year-annual"; EelpEmployeeEmail = $user; EelpLeaveType = 'Annual'; EelpBalanceYear = $year; EelpEntitledDays = 18; EelpUsedDays = 4; EelpRemainingDays = 14 },
        @{ Title = "LB-$year-sick"; EelpEmployeeEmail = $user; EelpLeaveType = 'Sick'; EelpBalanceYear = $year; EelpEntitledDays = 12; EelpUsedDays = 2; EelpRemainingDays = 10 },
        @{ Title = "LB-$year-annual-dewi"; EelpEmployeeEmail = 'dewi.lestari@example.com'; EelpLeaveType = 'Annual'; EelpBalanceYear = $year; EelpEntitledDays = 18; EelpUsedDays = 6; EelpRemainingDays = 12 }
    )
    'Assets' = @(
        @{ Title = 'AST-0001'; EelpAssetName = 'Business laptop 14 inch'; EelpAssetCategory = 'Laptop'; EelpSerialNumber = 'SN-SYN-000101'; EelpAssetStatus = 'Assigned'; EelpPurchaseDate = $today.AddDays(-400); EelpPurchaseCost = 1450 },
        @{ Title = 'AST-0002'; EelpAssetName = 'Monitor 27 inch'; EelpAssetCategory = 'Monitor'; EelpSerialNumber = 'SN-SYN-000202'; EelpAssetStatus = 'Assigned'; EelpPurchaseDate = $today.AddDays(-300); EelpPurchaseCost = 320 },
        @{ Title = 'AST-0003'; EelpAssetName = 'Mobile phone'; EelpAssetCategory = 'Phone'; EelpSerialNumber = 'SN-SYN-000303'; EelpAssetStatus = 'Available'; EelpPurchaseDate = $today.AddDays(-90); EelpPurchaseCost = 780 }
    )
    'Asset Assignments' = @(
        @{ Title = 'ASG-0001'; EelpAssetTag = 'AST-0001'; EelpAssigneeEmail = $user; EelpAssignedDate = $today.AddDays(-380); EelpAssignmentStatus = 'Active' },
        @{ Title = 'ASG-0002'; EelpAssetTag = 'AST-0002'; EelpAssigneeEmail = $user; EelpAssignedDate = $today.AddDays(-280); EelpAssignmentStatus = 'Active' }
    )
    'Visitors' = @(
        @{ Title = 'Eka Kurniawan'; EelpVisitorCompany = 'Northwind Supplies'; EelpHostEmail = $user; EelpVisitDate = $today.AddDays(2); EelpVisitPurpose = 'Quarterly supplier review'; EelpVisitorStatus = 'Expected'; EelpBadgeNumber = 'V-101' },
        @{ Title = 'Farah Nugraha'; EelpVisitorCompany = 'Contoso Advisory'; EelpHostEmail = $user; EelpVisitDate = $today.AddDays(5); EelpVisitPurpose = 'Audit preparation workshop'; EelpVisitorStatus = 'Expected'; EelpBadgeNumber = 'V-102' }
    )
    'Expense Claims' = @(
        @{ Title = 'EX-SEED-001'; EelpEmployeeEmail = $user; EelpExpenseCategory = 'Travel'; EelpAmount = 245.50; EelpCurrencyCode = 'USD'; EelpExpenseDate = $today.AddDays(-10); EelpExpenseNotes = 'Client site visit, return rail travel.'; EelpExpenseStatus = 'Submitted'; EelpManagerEmail = $mgr; EelpFlowStage = 'None' },
        @{ Title = 'EX-SEED-002'; EelpEmployeeEmail = $user; EelpExpenseCategory = 'Training'; EelpAmount = 1200; EelpCurrencyCode = 'USD'; EelpExpenseDate = $today.AddDays(-30); EelpExpenseNotes = 'Certification examination fee.'; EelpExpenseStatus = 'Approved'; EelpManagerEmail = $mgr; EelpManagerComment = 'Approved under the training budget.'; EelpFlowStage = 'Finalized' },
        @{ Title = 'EX-SEED-003'; EelpEmployeeEmail = 'gunawan.hadi@example.com'; EelpExpenseCategory = 'Meals'; EelpAmount = 86; EelpCurrencyCode = 'USD'; EelpExpenseDate = $today.AddDays(-5); EelpExpenseNotes = 'Working lunch with external auditors.'; EelpExpenseStatus = 'Submitted'; EelpManagerEmail = $user; EelpFlowStage = 'None' }
    )
    'Document Approvals' = @(
        @{ Title = 'Remote Work Policy v2'; EelpDocumentType = 'Policy'; EelpDocumentUrl = 'https://example.com/documents/remote-work-policy-v2'; EelpSubmitterEmail = $mgr; EelpApproverEmail = $user; EelpApprovalStatus = 'Pending'; EelpSubmittedDate = $today.AddDays(-2) },
        @{ Title = 'Facilities Services Agreement'; EelpDocumentType = 'Contract'; EelpDocumentUrl = 'https://example.com/documents/facilities-services-agreement'; EelpSubmitterEmail = $user; EelpApproverEmail = $mgr; EelpApprovalStatus = 'Approved'; EelpApprovalComment = 'Approved by legal review.'; EelpSubmittedDate = $today.AddDays(-12) }
    )
}

# Validate every column against the template before doing anything else.
$templatePath = Join-Path (Join-Path $PSScriptRoot '..') (Join-Path 'template' 'eelp.pnp.xml')
[xml]$xml = Get-Content -LiteralPath $templatePath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
$ns.AddNamespace('pnp', 'http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema')
foreach ($listTitle in $data.Keys) {
    $listNode = $xml.SelectSingleNode("//pnp:Lists/pnp:ListInstance[@Title='$listTitle']", $ns)
    if ($null -eq $listNode) { throw "List '$listTitle' is not defined in the template." }
    $known = @($listNode.SelectNodes('pnp:FieldRefs/pnp:FieldRef', $ns) | ForEach-Object { $_.GetAttribute('Name') })
    foreach ($row in $data[$listTitle]) {
        foreach ($key in $row.Keys) {
            if ($known -notcontains $key) { throw "Column '$key' is not defined for list '$listTitle'." }
        }
    }
}

Write-Host "Target site : $SiteUrl"
foreach ($listTitle in $data.Keys) {
    Write-Host ("  {0}: {1} record(s)" -f $listTitle, @($data[$listTitle]).Count)
}

if ($DryRun) {
    Write-Host 'Dry run complete. No connection was made and no record was created.' -ForegroundColor Green
    return
}

Import-Module PnP.PowerShell
Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
try {
    foreach ($listTitle in $data.Keys) {
        $existing = @(Get-PnPListItem -List $listTitle -Fields 'Title' -PageSize 500 | ForEach-Object { $_['Title'] })
        foreach ($row in $data[$listTitle]) {
            if ($existing -contains $row.Title) {
                Write-Host "Skipped (exists): $listTitle / $($row.Title)"
                continue
            }
            Add-PnPListItem -List $listTitle -Values $row | Out-Null
            Write-Host "Created: $listTitle / $($row.Title)" -ForegroundColor Green
        }
    }
    Write-Host 'Sample data import completed.' -ForegroundColor Green
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
