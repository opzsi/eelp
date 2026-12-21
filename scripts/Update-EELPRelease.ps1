<#
.SYNOPSIS
    Prepares a site that runs EELP release 1.0 for release 1.2. Run it before Deploy-EELP.ps1.

.DESCRIPTION
    Release 1.2 keeps every list title, list URL and column internal name. It changes some column types,
    choice values and view names. This script, driven by template/eelp-plan.json:
      1. backs up every affected item to CSV files in -BackupPath (every field value converted to text);
      2. converts columns whose type changed (Document URL becomes a hyperlink; amounts and costs become
         numbers with a currency code; Balance Year becomes a whole number) by recreating the column with the
         same internal name and ID from the template definition, then restoring the values;
      3. replaces retired choice values (Pending to Submitted, Done to Completed, None to Not Started,
         ManagerNotified to In Review);
      4. marks decisions made before release 1.2 so the integrity check does not flag them;
      5. removes the retired technical views and renames the default view.
    Each step checks the current state first, so a second run reports that nothing is left to change.
    No secret is read or stored; sign-in is delegated and interactive.

.PARAMETER SiteUrl
    Target site, for example https://2s57pg.sharepoint.com/sites/EELP (example value).

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used by PnP.PowerShell.

.PARAMETER BackupPath
    Folder for the CSV backups. Defaults to ./eelp-backup-<timestamp>.

.PARAMETER DryRun
    Prints the migration plan without connecting to the tenant.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^https://[a-zA-Z0-9-]+\.sharepoint\.com/(sites|teams)/[^/\s]+/?$')]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$ClientId,

    [string]$BackupPath = (Join-Path (Get-Location) ("eelp-backup-{0}" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))),

    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$planPath = Join-Path (Join-Path $PSScriptRoot '..') (Join-Path 'template' 'eelp-plan.json')
$plan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json

# CSV backup rows. FieldValues holds complex CSOM objects (lookup, user, URL, taxonomy and content type values) and $null;
# casting it directly to [pscustomobject] and piping it to Export-Csv fails with "Object reference not set to an instance
# of an object" (found live on 2026-12-22). Every value is therefore converted to a string first.
function ConvertTo-EELPBackupValue($value) {
    if ($null -eq $value) { return '' }
    if ($value -is [string]) { return $value }
    if ($value -is [datetime]) { return $value.ToString('o') }
    if ($value -is [bool] -or $value -is [int] -or $value -is [long] -or $value -is [double] -or $value -is [decimal] -or $value -is [guid]) {
        return [string]::Format([System.Globalization.CultureInfo]::InvariantCulture, '{0}', $value)
    }
    if ($value -is [System.Collections.IEnumerable]) {
        return (@($value | ForEach-Object { ConvertTo-EELPBackupValue $_ }) -join '; ')
    }
    $names = @($value.PSObject.Properties | ForEach-Object { $_.Name })
    if ($names -contains 'Url') { return ('{0}, {1}' -f $value.Url, $value.Description) }
    if ($names -contains 'Email' -and -not [string]::IsNullOrEmpty([string]$value.Email)) { return [string]$value.Email }
    if ($names -contains 'LookupValue') { return ('{0};#{1}' -f $value.LookupId, $value.LookupValue) }
    if ($names -contains 'Label') { return [string]$value.Label }
    if ($names -contains 'StringValue') { return [string]$value.StringValue }
    try { return [string]$value } catch { return '' }
}

function ConvertTo-EELPBackupRow($item) {
    $row = [ordered]@{}
    foreach ($key in @($item.FieldValues.Keys)) {
        try { $row[$key] = ConvertTo-EELPBackupValue $item.FieldValues[$key] }
        catch { $row[$key] = '' }
    }
    return [pscustomobject]$row
}

Write-Host "EELP release update plan: release 1.0 to $($plan.release) on $SiteUrl"
Write-Host "Backup folder: $BackupPath"
Write-Host 'Column type changes (column recreated with the same internal name and ID, values restored):'
foreach ($p in $plan.typeChanges.PSObject.Properties) { Write-Host "  - $($p.Name): $($p.Value.deployedType) to $($p.Value.newType)" }
Write-Host 'Choice value changes:'
foreach ($p in $plan.legacyValues.PSObject.Properties) {
    foreach ($v in $p.Value.PSObject.Properties) { Write-Host "  - $($p.Name): '$($v.Name)' to '$($v.Value)'" }
}
Write-Host 'View changes:'
foreach ($p in $plan.legacyViews.PSObject.Properties) {
    $remove = if ($p.Value.remove.Count -gt 0) { $p.Value.remove -join ', ' } else { 'none' }
    Write-Host "  - $($p.Name): remove $remove; rename '$($p.Value.renameDefault.fromName)' to '$($p.Value.renameDefault.toName)'"
}
Write-Host 'Next: ./Deploy-EELP.ps1, then ./Set-EELPSecurity.ps1.'

if ($DryRun) {
    Write-Host 'Dry run complete. No connection was made and no change was applied.' -ForegroundColor Green
    return
}

Import-Module PnP.PowerShell
Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
New-Item -ItemType Directory -Path $BackupPath -Force | Out-Null
$changes = 0
try {
    $existingLists = @(Get-PnPList | ForEach-Object { $_.Title })
    foreach ($l in ($plan.lists | Where-Object { $_.originalRelease })) {
        if ($existingLists -notcontains $l.title) { continue }
        $items = @(Get-PnPListItem -List $l.title -PageSize 500)
        $file = Join-Path $BackupPath (($l.title -replace '\s', '') + '.csv')
        $rows = @($items | ForEach-Object { ConvertTo-EELPBackupRow $_ })
        if ($rows.Count -gt 0) { $rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding utf8 }
        else { Set-Content -LiteralPath $file -Value '' -Encoding utf8 }
        Write-Host "Backed up $($items.Count) item(s) of $($l.title) to $file"
    }

    # 1. Column type changes. Order matters: content types reference the site column, so the field is removed from the
    #    site content types (which updates the list content types) before it can be deleted, and added back afterwards.
    $contentTypes = @(Get-PnPContentType | Where-Object { $_.Group -eq 'EELP Content Types' })
    foreach ($p in $plan.typeChanges.PSObject.Properties) {
        $name = $p.Name
        $field = Get-PnPField -Identity $name -ErrorAction SilentlyContinue
        if ($null -eq $field) { continue }
        $targetType = if ($p.Value.newType -eq 'Integer') { 'Number' } else { $p.Value.newType }
        if ($field.TypeAsString -eq $targetType -and ($p.Value.newType -ne 'Integer' -or $field.SchemaXml -match 'Decimals="0"')) { continue }
        $usage = @()
        foreach ($l in ($plan.lists | Where-Object { $_.originalRelease })) {
            if ($existingLists -notcontains $l.title) { continue }
            $listField = Get-PnPField -List $l.title -Identity $name -ErrorAction SilentlyContinue
            if ($null -ne $listField) {
                $values = @{}
                foreach ($item in (Get-PnPListItem -List $l.title -PageSize 500 -Fields $name)) { $values[$item.Id] = $item[$name] }
                $usage += [pscustomobject]@{ List = $l.title; Values = $values }
            }
        }
        $usedBy = @($contentTypes | Where-Object { @(Get-PnPProperty -ClientObject $_ -Property Fields | ForEach-Object { $_.InternalName }) -contains $name })
        try {
            foreach ($ct in $usedBy) { Remove-PnPFieldFromContentType -Field $name -ContentType $ct.Name }
            foreach ($u in $usage) {
                if ($null -ne (Get-PnPField -List $u.List -Identity $name -ErrorAction SilentlyContinue)) { Remove-PnPField -List $u.List -Identity $name -Force }
            }
            Remove-PnPField -Identity $name -Force
            Add-PnPFieldFromXml -FieldXml $p.Value.fieldXml | Out-Null
            foreach ($ct in $usedBy) { Add-PnPFieldToContentType -Field $name -ContentType $ct.Name }
            foreach ($u in $usage) {
                if ($null -eq (Get-PnPField -List $u.List -Identity $name -ErrorAction SilentlyContinue)) { Add-PnPField -List $u.List -Field $name | Out-Null }
                foreach ($id in $u.Values.Keys) {
                    $v = $u.Values[$id]
                    if ($null -eq $v) { continue }
                    if ($targetType -eq 'URL') { $v = "$v, $v" }
                    Set-PnPListItem -List $u.List -Identity $id -Values @{ $name = $v } -UpdateType SystemUpdate | Out-Null
                }
            }
        }
        catch {
            Write-Warning "Conversion of $name stopped: $($_.Exception.Message). Values are in $BackupPath; restore them before running again."
            throw
        }
        Write-Host "Converted $name to $($p.Value.newType) and restored its values"
        $changes++
    }

    # 2. Choice values
    foreach ($p in $plan.legacyValues.PSObject.Properties) {
        $column = $p.Name
        foreach ($l in ($plan.lists | Where-Object { $_.originalRelease })) {
            $listField = Get-PnPField -List $l.title -Identity $column -ErrorAction SilentlyContinue
            if ($null -eq $listField) { continue }
            foreach ($v in $p.Value.PSObject.Properties) {
                $query = "<View><Query><Where><Eq><FieldRef Name='$column' /><Value Type='Choice'>$($v.Name)</Value></Eq></Where></Query></View>"
                foreach ($item in @(Get-PnPListItem -List $l.title -Query $query)) {
                    Set-PnPListItem -List $l.title -Identity $item.Id -Values @{ $column = $v.Value } -UpdateType SystemUpdate | Out-Null
                    $changes++
                }
            }
        }
    }

    # 3. Decisions recorded before release 1.2 carry no Decision By; mark them so that the integrity check of
    #    EELP Operations Maintenance does not treat them as approvals set outside the approval process.
    $statusColumns = @{ 'Leave Requests' = 'EelpLeaveStatus'; 'Expense Claims' = 'EelpExpenseStatus'; 'New Hire Requests' = 'EelpRequestStatus'; 'Document Approvals' = 'EelpApprovalStatus' }
    foreach ($listTitle in $statusColumns.Keys) {
        if ($existingLists -notcontains $listTitle) { continue }
        if ($null -eq (Get-PnPField -List $listTitle -Identity 'EelpDecisionBy' -ErrorAction SilentlyContinue)) { continue }
        $query = "<View><Query><Where><And><Eq><FieldRef Name='$($statusColumns[$listTitle])' /><Value Type='Choice'>Approved</Value></Eq><IsNull><FieldRef Name='EelpDecisionBy' /></IsNull></And></Where></Query></View>"
        foreach ($item in @(Get-PnPListItem -List $listTitle -Query $query)) {
            Set-PnPListItem -List $listTitle -Identity $item.Id -Values @{ EelpDecisionBy = 'recorded before release 1.2'; EelpAuditNote = 'Decision recorded before release 1.2; approver not captured.' } -UpdateType SystemUpdate | Out-Null
            $changes++
        }
    }

    # 4. Views
    foreach ($p in $plan.legacyViews.PSObject.Properties) {
        if ($existingLists -notcontains $p.Name) { continue }
        foreach ($viewName in $p.Value.remove) {
            if ($null -ne (Get-PnPView -List $p.Name -Identity $viewName -ErrorAction SilentlyContinue)) {
                Remove-PnPView -List $p.Name -Identity $viewName -Force
                Write-Host "$($p.Name): removed view $viewName"
                $changes++
            }
        }
        $default = Get-PnPView -List $p.Name -Identity $p.Value.renameDefault.fromName -ErrorAction SilentlyContinue
        if ($null -ne $default) {
            Set-PnPView -List $p.Name -Identity $p.Value.renameDefault.fromName -Values @{ Title = $p.Value.renameDefault.toName } | Out-Null
            Write-Host "$($p.Name): renamed the default view to $($p.Value.renameDefault.toName)"
            $changes++
        }
    }
    Write-Host "Release update finished. Changes made: $changes. Backups: $BackupPath" -ForegroundColor Green
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
