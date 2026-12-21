<#
.SYNOPSIS
    Applies the EELP provisioning template to a SharePoint Online site and completes the settings the template cannot carry.

.DESCRIPTION
    1. Validates template/eelp.pnp.xml offline: schema element names (pnp:Security uses pnp:Permissions; the element
       name pnp:SiteSecurityPermissions is rejected by PnP), FieldRef rules and content type ID structure
       (item child 0x0100 + 32 hexadecimal digits, document child 0x010100 + 32 hexadecimal digits).
    2. Parses the template with Read-PnPSiteTemplate (PnP schema validation). Every release must pass this gate before
       it is deployed; without -DryRun the script stops when PnP.PowerShell is missing or the template is rejected.
    3. Prints the deployment plan from template/eelp-plan.json.
    4. Unless -DryRun is set: connects interactively, applies the template, enforces unique and indexed
       columns (never on lists with own-item security, which SharePoint forbids), and verifies every list.
    On a site that already runs release 1.0, run scripts/Update-EELPRelease.ps1 first.
    Permission level names (Read, Contribute, Full Control) are the English names; run on an English-language site.
    No secret is read or stored; sign-in is delegated and interactive.

.PARAMETER SiteUrl
    Target site, for example https://2s57pg.sharepoint.com/sites/EELP (example value).

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used by PnP.PowerShell.

.PARAMETER DryRun
    Validates and prints the plan without connecting to the tenant.

.EXAMPLE
    ./Deploy-EELP.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId 00000000-0000-0000-0000-000000000000 -DryRun
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^https://[a-zA-Z0-9-]+\.sharepoint\.com/(sites|teams)/[^/\s]+/?$')]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$ClientId,

    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$root = Join-Path $PSScriptRoot '..'
$templatePath = Join-Path $root (Join-Path 'template' 'eelp.pnp.xml')
$planPath = Join-Path $root (Join-Path 'template' 'eelp-plan.json')
foreach ($p in @($templatePath, $planPath)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "Required file not found: $p" }
}

# ---- offline validation
[xml]$xml = Get-Content -LiteralPath $templatePath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
$ns.AddNamespace('pnp', 'http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema')
$lists = $xml.SelectNodes('//pnp:Lists/pnp:ListInstance', $ns)
$siteFields = $xml.SelectNodes('//pnp:SiteFields/*', $ns)
$missingDisplayName = $xml.SelectNodes('//pnp:Lists//pnp:FieldRefs/pnp:FieldRef[not(@DisplayName)]', $ns)
$contentTypeDisplayName = $xml.SelectNodes('//pnp:ContentTypes//pnp:FieldRef[@DisplayName]', $ns)
if ($missingDisplayName.Count -gt 0) { throw "Template defect: $($missingDisplayName.Count) list FieldRef element(s) lack DisplayName." }
if ($contentTypeDisplayName.Count -gt 0) { throw "Template defect: $($contentTypeDisplayName.Count) content type FieldRef element(s) carry DisplayName." }
if ($xml.SelectNodes('//pnp:SiteSecurityPermissions', $ns).Count -gt 0) { throw 'Template defect: pnp:SiteSecurityPermissions is not a valid element; pnp:Security must contain pnp:Permissions.' }
if ($xml.SelectNodes('//pnp:ProvisioningTemplate/pnp:Security/pnp:Permissions', $ns).Count -ne 1) { throw 'Template defect: pnp:Security must contain exactly one pnp:Permissions element.' }

$contentTypes = $xml.SelectNodes('//pnp:ContentTypes/pnp:ContentType', $ns)
$seen = @{}
foreach ($ct in $contentTypes) {
    $id = $ct.GetAttribute('ID')
    $isItem = $id -cmatch '^0x0100[0-9A-F]{32}$'
    $isDocument = $id -cmatch '^0x010100[0-9A-F]{32}$'
    if (-not ($isItem -or $isDocument)) { throw "Template defect: content type '$($ct.GetAttribute('Name'))' has an invalid ID $id." }
    if ($seen.ContainsKey($id)) { throw "Template defect: duplicate content type ID $id." }
    $seen[$id] = $true
}

$plan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
foreach ($l in $plan.lists) {
    if ($l.itemSecurity -eq 'own' -and $l.uniqueColumns.Count -gt 0) {
        throw "Plan defect: $($l.title) uses own-item security and must not enforce unique columns ($($l.uniqueColumns -join ', '))."
    }
}

# ---- PnP schema gate: Read-PnPSiteTemplate parses and validates the template without connecting to a tenant
$schemaGate = 'not run'
if (Get-Module -ListAvailable -Name 'PnP.PowerShell') {
    Import-Module PnP.PowerShell
    try {
        Read-PnPSiteTemplate -Path $templatePath -ErrorAction Stop | Out-Null
        $schemaGate = 'passed'
    }
    catch { throw "Template rejected by Read-PnPSiteTemplate: $($_.Exception.Message)" }
}
elseif (-not $DryRun) {
    throw 'PnP.PowerShell is not installed. Run: Install-Module PnP.PowerShell -Scope CurrentUser'
}
else {
    $schemaGate = 'skipped (PnP.PowerShell not installed; required before deployment)'
}

Write-Host "EELP deployment plan (release $($plan.release))"
Write-Host "Template      : $templatePath"
Write-Host "Target site   : $SiteUrl"
Write-Host "Site columns  : $($siteFields.Count)"
Write-Host "Content types : $($contentTypes.Count) (IDs validated)"
Write-Host "PnP schema    : Read-PnPSiteTemplate $schemaGate"
Write-Host "Lists/library : $($lists.Count)"
foreach ($l in $plan.lists) {
    $unique = if ($l.uniqueColumns.Count -gt 0) { ($l.uniqueColumns -join ', ') } else { 'none' }
    Write-Host ("  - {0}: attachments {1}, item security {2}, unique columns {3}, views {4}" -f $l.title, $l.attachments, $l.itemSecurity, $unique, ($l.views -join ', '))
}
Write-Host "  - $($plan.library.title): folders $(($plan.library.folders | ForEach-Object { $_.name }) -join ', ')"
Write-Host 'After the template: unique columns are enforced and filter columns indexed. Run Set-EELPSecurity.ps1 next.'

if ($DryRun) {
    Write-Host 'Dry run complete. No connection was made and no change was applied.' -ForegroundColor Green
    return
}

Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
try {
    Invoke-PnPSiteTemplate -Path $templatePath -ErrorAction Stop

    # Title is indexed on every list: the app and the duplicate reference check of the approval flows look references up by Title.
    $indexed = @('Title', 'EelpEmployeeEmail', 'EelpManagerEmail', 'EelpApproverEmail', 'EelpSubmitterEmail', 'EelpAssigneeEmail', 'EelpAssignedToEmail', 'EelpRequestRef',
        'EelpLeaveStatus', 'EelpExpenseStatus', 'EelpApprovalStatus', 'EelpRequestStatus', 'EelpQueueStatus', 'EelpTransactionStatus', 'EelpVisitDate')
    foreach ($l in $plan.lists) {
        $list = Get-PnPList -Identity $l.title -ErrorAction SilentlyContinue
        if ($null -eq $list) { throw "Post-deployment check failed: list '$($l.title)' was not created." }
        foreach ($column in $l.uniqueColumns) {
            if ($l.itemSecurity -eq 'own') { throw "Refusing to enforce unique values on $($l.title): the list uses own-item security." }
            $field = Get-PnPField -List $l.title -Identity $column
            if ($field.EnforceUniqueValues) { continue }
            # Uniqueness needs an index first, and fails while duplicates exist: check, then index, then enforce.
            $values = @(Get-PnPListItem -List $l.title -Fields $column -PageSize 500 | ForEach-Object { [string]$_[$column] } | Where-Object { $_ -ne '' })
            $duplicates = @($values | Group-Object | Where-Object { $_.Count -gt 1 } | ForEach-Object { $_.Name })
            if ($duplicates.Count -gt 0) { throw "Cannot enforce unique values on $($l.title) / ${column}: duplicate values $($duplicates -join ', '). Resolve them and run again." }
            Set-PnPField -List $l.title -Identity $column -Values @{ Indexed = $true } | Out-Null
            Set-PnPField -List $l.title -Identity $column -Values @{ EnforceUniqueValues = $true } | Out-Null
            Write-Host "Unique and indexed: $($l.title) / $column"
        }
        $fieldNames = @(Get-PnPField -List $l.title | ForEach-Object { $_.InternalName })
        foreach ($column in $indexed) {
            if ($fieldNames -contains $column) {
                Set-PnPField -List $l.title -Identity $column -Values @{ Indexed = $true } | Out-Null
            }
        }
        $attachments = [bool]$list.EnableAttachments
        if ($attachments -ne [bool]$l.attachments) { throw "Post-deployment check failed: attachments on '$($l.title)' are $attachments, expected $($l.attachments)." }
        Write-Host "Verified: $($l.title)" -ForegroundColor Green
    }
    $library = Get-PnPList -Identity $plan.library.title -ErrorAction SilentlyContinue
    if ($null -eq $library) { throw "Post-deployment check failed: library '$($plan.library.title)' was not created." }
    Write-Host 'EELP template applied. Next: ./Set-EELPSecurity.ps1 with the same parameters.' -ForegroundColor Green
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
