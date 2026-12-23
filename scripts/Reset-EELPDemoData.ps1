<#
.SYNOPSIS
    Resets the EELP demo data on a DEMO site: backs up every EELP list to CSV, then moves the items to the recycle bin.

.DESCRIPTION
    For demo, development and test sites only. Normally started by tools/demo_reset.py, which checks the deployment
    settings, prints the plan and asks for the typed confirmation first (docs/packaging-demo.md section 5).

    Dry run is the default: without -Apply the script checks the site name, prints what it would do and exits before it
    connects. With -Apply it still refuses unless
      - the site name (the part after /sites/ or /teams/) contains one of the demo words and none of the production words
        below (the same rule as tools/demo_reset.py; tests/test_demo_reset.py keeps both lists equal), and
      - -ConfirmSiteName equals that site name exactly, and
      - after sign-in, the site title contains no production word and the site holds the EELP Approval Queue list.

    What -Apply does, per list in $ResetLists and for the files of the Onboarding Documents library:
      1. exports every item to <BackupFolder>/<list>.csv (values converted to strings, as in Update-EELPRelease.ps1);
      2. moves every item to the site recycle bin (Remove-PnPListItem -Recycle). Folders of Onboarding Documents are kept,
         because they carry the department folder permissions set by Set-EELPSecurity.ps1.
    Lists, columns, views, groups and permissions are not touched. Items stay restorable from the recycle bin for the
    retention period of the tenant (93 days by default). Reseed afterwards with Import-SampleData.ps1.

    Never run against a tenant in the authoring environment: PowerShell and PnP.PowerShell were not available there.

.PARAMETER SiteUrl
    Demo site, for example https://<tenant>.sharepoint.com/sites/EELP-Demo.

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used for interactive sign-in.

.PARAMETER BackupFolder
    Folder for the CSV backups and the summary; created when missing. Keep it outside the repository.

.PARAMETER ConfirmSiteName
    Required with -Apply: the site name of -SiteUrl, typed exactly.

.PARAMETER Apply
    Performs the backup and the deletion. Without it the script is a dry run and never connects.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^https://[a-zA-Z0-9-]+\.sharepoint\.com/(sites|teams)/[^/\s]+/?$')]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$ClientId,

    [Parameter(Mandatory = $true)]
    [string]$BackupFolder,

    [string]$ConfirmSiteName = '',

    [switch]$Apply
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# Name rule, identical to tools/demo_reset.py (DEMO_TOKENS, PRODUCTION_FRAGMENTS).
$DemoTokens = @('demo', 'dev', 'development', 'test', 'testing', 'sandbox')
$ProductionFragments = @('prod', 'live', 'prd')

# Every EELP list (tools/schema.py LISTS) and the library; the library keeps its folders.
$ResetLists = @('New Hire Requests', 'Onboarding Tasks', 'Leave Requests', 'Leave Balances', 'Assets', 'Asset Assignments', 'Visitors',
    'Expense Claims', 'Document Approvals', 'Leave Balance Transactions', 'Approval Matrix', 'Approval Queue', 'Operations Counters',
    'Document Acknowledgements')
$ResetLibrary = 'Onboarding Documents'

function Get-EELPNameClass([string]$Name) {
    $flat = ($Name.ToLowerInvariant() -replace '[^a-z0-9]', '')
    foreach ($f in $ProductionFragments) { if ($flat.Contains($f)) { return 'production' } }
    $spaced = [regex]::Replace($Name, '([a-z0-9])([A-Z])', '$1 $2')
    $spaced = [regex]::Replace($spaced, '([A-Z]+)([A-Z][a-z])', '$1 $2')
    $tokens = @(($spaced.ToLowerInvariant() -split '[^a-z0-9]+') | Where-Object { $_ -ne '' })
    foreach ($t in $tokens) { if ($DemoTokens -contains $t) { return 'demo' } }
    return 'ambiguous'
}

$siteName = ($SiteUrl.TrimEnd('/') -split '/')[-1]
$class = Get-EELPNameClass $siteName
Write-Host "EELP demo data reset for $SiteUrl (site name '$siteName': $class)"
if ($class -ne 'demo') {
    throw "Refused: site name '$siteName' is $class. A demo reset runs only on a site whose name contains one of: $($DemoTokens -join ', '), and none of: $($ProductionFragments -join ', ')."
}
Write-Host "Backup folder: $BackupFolder"
foreach ($l in $ResetLists) { Write-Host "  $l : export to CSV, then move every item to the recycle bin" }
Write-Host "  $ResetLibrary : export to CSV, then move every file to the recycle bin (folders kept)"
Write-Host 'Lists, columns, views, groups and permissions are not changed.'

if (-not $Apply) {
    Write-Host 'Dry run complete. No connection was made and nothing was deleted. Run tools/demo_reset.py with --apply to reset.' -ForegroundColor Green
    return
}
if ($ConfirmSiteName -cne $siteName) {
    throw "Refused: -ConfirmSiteName '$ConfirmSiteName' does not equal the site name '$siteName' (case-sensitive). Nothing was changed."
}

# CSV backup rows: every value converted to a string first (complex FieldValues break Export-Csv; see Update-EELPRelease.ps1).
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

Import-Module PnP.PowerShell
Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
New-Item -ItemType Directory -Path $BackupFolder -Force | Out-Null
$summary = [ordered]@{}
try {
    $title = (Get-PnPWeb).Title
    if ((Get-EELPNameClass $title) -eq 'production') {
        throw "Refused: the site title '$title' contains a production word. Nothing was changed."
    }
    $existing = @(Get-PnPList | ForEach-Object { $_.Title })
    if ($existing -notcontains 'Approval Queue') {
        throw "Refused: $SiteUrl has no Approval Queue list, so it is not an EELP release 1.3 site. Nothing was changed."
    }
    # Back up everything first, delete afterwards: a failed export stops the run before any item is removed.
    $targets = @()
    foreach ($l in ($ResetLists + $ResetLibrary)) {
        if ($existing -notcontains $l) { Write-Host "Skipped (list not found): $l" -ForegroundColor Yellow; continue }
        $items = @(Get-PnPListItem -List $l -PageSize 500)
        if ($l -eq $ResetLibrary) { $items = @($items | Where-Object { $_.FileSystemObjectType -eq 'File' }) }
        $file = Join-Path $BackupFolder (($l -replace '\s', '') + '.csv')
        $rows = @($items | ForEach-Object { ConvertTo-EELPBackupRow $_ })
        if ($rows.Count -gt 0) { $rows | Export-Csv -LiteralPath $file -NoTypeInformation -Encoding utf8 }
        else { Set-Content -LiteralPath $file -Value '' -Encoding utf8 }
        Write-Host "Backed up $($items.Count) item(s) of $l to $file"
        $targets += , @($l, $items)
    }
    foreach ($t in $targets) {
        $l = $t[0]; $removed = 0
        foreach ($item in $t[1]) {
            Remove-PnPListItem -List $l -Identity $item.Id -Recycle -Force | Out-Null
            $removed++
        }
        $summary[$l] = $removed
        Write-Host "Moved $removed item(s) of $l to the recycle bin" -ForegroundColor Green
    }
}
finally {
    $summary | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $BackupFolder 'reset-summary.json') -Encoding utf8
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
Write-Host 'Demo reset completed. Next: Import-SampleData.ps1, then Set-EELPSecurity.ps1 -GrantBalanceReaders (docs/packaging-demo.md section 5).' -ForegroundColor Green
