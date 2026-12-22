<#
.SYNOPSIS
    Imports synthetic EELP sample data into the lists created by Deploy-EELP.ps1.

.DESCRIPTION
    All records are fictitious. Addresses use the reserved domain example.com unless -DemoUserEmail,
    -DemoManagerEmail or -DemoDirectorEmail are supplied, which lets a tester see the data in EELP.
    The manager address must be the demo user's manager in Microsoft Entra ID, otherwise the approval flows
    stop the sample requests with a manager mismatch, as designed.
    Existing items with the same Title are skipped, so the script can be re-run safely.
    Leave balances are written once at load time; afterwards only the EELP Leave Balance Posting flow changes them.

.PARAMETER SiteUrl
    Target site (example: https://2s57pg.sharepoint.com/sites/EELP).

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used for interactive sign-in.

.PARAMETER DemoUserEmail
    Lowercase address that owns the employee-side sample records.

.PARAMETER DemoManagerEmail
    Lowercase address of the demo user's directory manager.

.PARAMETER DemoDirectorEmail
    Lowercase address of the demo manager's directory manager (approver of new hire requests).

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

    [ValidatePattern('^[^@\s]+@[^@\s]+$')]
    [string]$DemoDirectorEmail = 'director.demo@example.com',

    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$user = $DemoUserEmail.ToLowerInvariant()
$mgr = $DemoManagerEmail.ToLowerInvariant()
$dir = $DemoDirectorEmail.ToLowerInvariant()
$today = (Get-Date).Date
$year = $today.Year
$stamp = $today.ToString('yyyyMMdd')

# Each entry: list title -> array of hashtables. Keys are SharePoint internal names (Title included).
$data = [ordered]@{
    'New Hire Requests' = @(
        @{ Title = "NH-$stamp-000000-1001"; EelpEmployeeName = 'Alya Prameswari'; EelpNewHireEmail = 'alya.prameswari@example.com'; EelpJobTitle = 'Financial Analyst'; EelpDepartment = 'Finance'; EelpHireStartDate = $today.AddDays(21); EelpManagerEmail = $mgr; EelpApproverEmail = $dir; EelpRequestStatus = 'Draft'; EelpFlowStage = 'Not Started' },
        @{ Title = "NH-$stamp-000000-1002"; EelpEmployeeName = 'Citra Wulandari'; EelpNewHireEmail = 'citra.wulandari@example.com'; EelpJobTitle = 'Human Resources Partner'; EelpDepartment = 'HR'; EelpHireStartDate = $today.AddDays(-14); EelpManagerEmail = $mgr; EelpApproverEmail = $dir; EelpRequestStatus = 'Completed'; EelpFlowStage = 'Finalized'; EelpDecisionBy = $dir; EelpAuditNote = 'Sample record: onboarding completed.' }
    )
    'Onboarding Tasks' = @(
        @{ Title = 'Identity and access provisioning'; EelpRequestRef = "NH-$stamp-000000-1002"; EelpTaskCategory = 'IT'; EelpAssignedToEmail = 'it-service@example.com'; EelpTaskState = 'Completed'; EelpDueDate = $today.AddDays(-14) },
        @{ Title = 'Workstation and equipment preparation'; EelpRequestRef = "NH-$stamp-000000-1002"; EelpTaskCategory = 'IT'; EelpAssignedToEmail = 'it-service@example.com'; EelpTaskState = 'Completed'; EelpDueDate = $today.AddDays(-14) },
        @{ Title = 'Role orientation plan'; EelpRequestRef = "NH-$stamp-000000-1002"; EelpTaskCategory = 'Manager'; EelpAssignedToEmail = $mgr; EelpTaskState = 'In Progress'; EelpDueDate = $today.AddDays(3) }
    )
    'Leave Requests' = @(
        @{ Title = "LV-$stamp-000000-2001"; EelpEmployeeEmail = $user; EelpLeaveType = 'Annual'; EelpLeaveStart = $today.AddDays(30); EelpLeaveEnd = $today.AddDays(34); EelpDays = 5; EelpReason = 'Planned annual leave.'; EelpLeaveStatus = 'Draft'; EelpManagerEmail = $mgr; EelpFlowStage = 'Not Started' },
        @{ Title = "LV-$stamp-000000-2002"; EelpEmployeeEmail = $user; EelpLeaveType = 'Sick'; EelpLeaveStart = $today.AddDays(-20); EelpLeaveEnd = $today.AddDays(-19); EelpDays = 2; EelpReason = 'Medical appointment and recovery.'; EelpLeaveStatus = 'Approved'; EelpManagerEmail = $mgr; EelpManagerComment = 'Approved. Recover well.'; EelpFlowStage = 'Finalized'; EelpDecisionBy = $mgr; EelpAuditNote = 'Sample record.' }
    )
    'Leave Balances' = @(
        @{ Title = "LB-$year-ANNUAL-$user"; EelpEmployeeEmail = $user; EelpLeaveType = 'Annual'; EelpBalanceYear = $year; EelpEntitledDays = 18; EelpUsedDays = 4; EelpRemainingDays = 14; EelpAppliedKeys = '' },
        @{ Title = "LB-$year-SICK-$user"; EelpEmployeeEmail = $user; EelpLeaveType = 'Sick'; EelpBalanceYear = $year; EelpEntitledDays = 12; EelpUsedDays = 2; EelpRemainingDays = 10; EelpAppliedKeys = "|LV-$stamp-000000-2002|Deduction|" }
    )
    'Leave Balance Transactions' = @(
        @{ Title = "LV-$stamp-000000-2002|Deduction"; EelpIdempotencyKey = "LV-$stamp-000000-2002|Deduction"; EelpRequestRef = "LV-$stamp-000000-2002"; EelpEmployeeEmail = $user; EelpLeaveType = 'Sick'; EelpBalanceYear = $year; EelpTransactionType = 'Deduction'; EelpDaysDelta = -2; EelpTransactionStatus = 'Posted'; EelpRemainingAfter = 10; EelpAuditNote = 'Sample record.' }
    )
    'Assets' = @(
        @{ Title = 'AST-0001'; EelpAssetName = 'Business laptop 14 inch'; EelpAssetCategory = 'Laptop'; EelpSerialNumber = 'SN-SYN-000101'; EelpAssetStatus = 'Assigned'; EelpPurchaseDate = $today.AddDays(-400); EelpPurchaseCost = 21750000; EelpCurrencyCode = 'IDR' },
        @{ Title = 'AST-0002'; EelpAssetName = 'Monitor 27 inch'; EelpAssetCategory = 'Monitor'; EelpSerialNumber = 'SN-SYN-000202'; EelpAssetStatus = 'Assigned'; EelpPurchaseDate = $today.AddDays(-300); EelpPurchaseCost = 320; EelpCurrencyCode = 'USD' },
        @{ Title = 'AST-0003'; EelpAssetName = 'Mobile phone'; EelpAssetCategory = 'Phone'; EelpSerialNumber = 'SN-SYN-000303'; EelpAssetStatus = 'Available'; EelpPurchaseDate = $today.AddDays(-90); EelpPurchaseCost = 780; EelpCurrencyCode = 'USD' }
    )
    'Asset Assignments' = @(
        @{ Title = "AS-$stamp-000000-3001"; EelpAssetTag = 'AST-0001'; EelpAssigneeEmail = $user; EelpAssignedDate = $today.AddDays(-380); EelpAssignmentStatus = 'Active'; EelpCorrelationId = 'sample-load' },
        @{ Title = "AS-$stamp-000000-3002"; EelpAssetTag = 'AST-0002'; EelpAssigneeEmail = $user; EelpAssignedDate = $today.AddDays(-280); EelpAssignmentStatus = 'Active'; EelpCorrelationId = 'sample-load' }
    )
    'Visitors' = @(
        @{ Title = 'Eka Kurniawan'; EelpVisitorCompany = 'Northwind Supplies'; EelpHostEmail = $user; EelpVisitDate = $today.AddDays(2); EelpVisitPurpose = 'Quarterly supplier review'; EelpVisitorStatus = 'Expected'; EelpPrivacyConsent = $true; EelpRetentionDate = $today.AddDays(32); EelpFlowStage = 'Finalized' },
        @{ Title = 'Farah Nugraha'; EelpVisitorCompany = 'Contoso Advisory'; EelpHostEmail = $user; EelpVisitDate = $today.AddDays(5); EelpVisitPurpose = 'Audit preparation workshop'; EelpVisitorStatus = 'Expected'; EelpPrivacyConsent = $true; EelpRetentionDate = $today.AddDays(35); EelpFlowStage = 'Finalized' }
    )
    'Expense Claims' = @(
        @{ Title = "EX-$stamp-000000-4001"; EelpEmployeeEmail = $user; EelpExpenseCategory = 'Travel'; EelpAmount = 1250000; EelpCurrencyCode = 'IDR'; EelpExpenseDate = $today.AddDays(-10); EelpExpenseNotes = 'Client site visit, return rail travel.'; EelpExpenseStatus = 'Draft'; EelpManagerEmail = $mgr; EelpFlowStage = 'Not Started' },
        @{ Title = "EX-$stamp-000000-4002"; EelpEmployeeEmail = $user; EelpExpenseCategory = 'Training'; EelpAmount = 245.5; EelpCurrencyCode = 'USD'; EelpExpenseDate = $today.AddDays(-30); EelpExpenseNotes = 'Certification examination fee.'; EelpExpenseStatus = 'Approved'; EelpManagerEmail = $mgr; EelpManagerComment = 'Approved under the training budget.'; EelpFlowStage = 'Finalized'; EelpDecisionBy = $mgr; EelpAuditNote = 'Sample record.' }
    )
    'Document Approvals' = @(
        @{ Title = 'Remote Work Policy'; EelpDocumentType = 'Policy'; EelpDepartment = 'HR'; EelpDocumentVersion = '2.0'; EelpExpiryDate = $today.AddDays(365); EelpSubmitterEmail = $user; EelpApproverEmail = $mgr; EelpApprovalStatus = 'Draft'; EelpRequestRef = "DA-$stamp-000000-5001"; EelpFlowStage = 'Not Started' },
        @{ Title = 'Facilities Services Agreement'; EelpDocumentType = 'Contract'; EelpDepartment = 'Operations'; EelpDocumentVersion = '1.0'; EelpExpiryDate = $today.AddDays(700); EelpSubmitterEmail = $user; EelpApproverEmail = $mgr; EelpApprovalStatus = 'Approved'; EelpApprovalComment = 'Approved after legal review.'; EelpSubmittedDate = $today.AddDays(-12); EelpRequestRef = "DA-$stamp-000000-5002"; EelpFlowStage = 'Finalized'; EelpDecisionBy = $mgr }
    )
    'Approval Matrix' = @(
        @{ Title = 'Policy HR'; EelpDocumentType = 'Policy'; EelpDepartment = 'HR'; EelpApproverEmail = $mgr; EelpMatrixActive = $true },
        @{ Title = 'Contract Operations'; EelpDocumentType = 'Contract'; EelpDepartment = 'Operations'; EelpApproverEmail = $mgr; EelpMatrixActive = $true },
        @{ Title = 'Invoice Finance'; EelpDocumentType = 'Invoice'; EelpDepartment = 'Finance'; EelpApproverEmail = $dir; EelpMatrixActive = $true }
    )
}

# Every required column of the list (Required="true" in the template) must hold a non-blank value.
# Add-PnPListItem does not enforce required columns, so a blank value would reach the list and break the
# GetItems response schema of the flows (live defect: an Assets row without EelpAssetName).
function Assert-EELPSeedRow {
    param([string]$ListTitle, [int]$RowNumber, [hashtable]$Row, [string[]]$Required)
    foreach ($column in $Required) {
        $value = if ($Row.ContainsKey($column)) { $Row[$column] } else { $null }
        if ($null -eq $value -or ($value -is [string] -and [string]::IsNullOrWhiteSpace($value))) {
            throw "Sample data: list '$ListTitle' row $RowNumber (Title '$($Row['Title'])'): required field $column is missing or empty."
        }
    }
}

# Validate every column against the template before doing anything else.
$templatePath = Join-Path (Join-Path $PSScriptRoot '..') (Join-Path 'template' 'eelp.pnp.xml')
[xml]$xml = Get-Content -LiteralPath $templatePath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
$ns.AddNamespace('pnp', 'http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema')
foreach ($listTitle in $data.Keys) {
    $listNode = $xml.SelectSingleNode("//pnp:Lists/pnp:ListInstance[@Title='$listTitle']", $ns)
    if ($null -eq $listNode) { throw "List '$listTitle' is not defined in the template." }
    $fieldRefs = @($listNode.SelectNodes('pnp:FieldRefs/pnp:FieldRef', $ns))
    $known = @($fieldRefs | ForEach-Object { $_.GetAttribute('Name') })
    $required = @($fieldRefs | Where-Object { $_.GetAttribute('Required') -eq 'true' } | ForEach-Object { $_.GetAttribute('Name') })
    $rowNumber = 0
    foreach ($row in $data[$listTitle]) {
        $rowNumber++
        foreach ($key in $row.Keys) {
            if ($known -notcontains $key) { throw "Column '$key' is not defined for list '$listTitle'." }
        }
        Assert-EELPSeedRow -ListTitle $listTitle -RowNumber $rowNumber -Row $row -Required $required
    }
}

Write-Host "Sample data plan for $SiteUrl"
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
    Write-Host 'Sample data import completed. Draft requests can be submitted from EELP to exercise the approval flows.' -ForegroundColor Green
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
