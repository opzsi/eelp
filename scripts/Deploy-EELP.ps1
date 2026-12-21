<#
.SYNOPSIS
    Applies the EELP provisioning template to a SharePoint Online site using PnP.PowerShell.

.DESCRIPTION
    Validates template/eelp.pnp.xml, then (unless -DryRun is set) connects interactively with an
    Entra ID app registration and applies the template. No secrets are read or stored. Authentication
    is delegated and interactive, using the supplied application (client) identifier.

.PARAMETER SiteUrl
    Target site collection URL, for example https://2s57pg.sharepoint.com/sites/EELP (example value).

.PARAMETER ClientId
    Application (client) identifier of an Entra ID app registration permitted to use PnP.PowerShell.

.PARAMETER DryRun
    Validates the template and prints the deployment plan without connecting to the tenant.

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

$templatePath = Join-Path (Join-Path $PSScriptRoot '..') (Join-Path 'template' 'eelp.pnp.xml')
if (-not (Test-Path -LiteralPath $templatePath)) {
    throw "Template not found: $templatePath"
}

# Static validation of the template.
[xml]$xml = Get-Content -LiteralPath $templatePath -Raw
$ns = New-Object System.Xml.XmlNamespaceManager($xml.NameTable)
$ns.AddNamespace('pnp', 'http://schemas.dev.office.com/PnP/2022/09/ProvisioningSchema')
$lists = $xml.SelectNodes('//pnp:Lists/pnp:ListInstance', $ns)
$siteFields = $xml.SelectNodes('//pnp:SiteFields/*', $ns)
$missingDisplayName = $xml.SelectNodes('//pnp:Lists//pnp:FieldRef[not(@DisplayName)]', $ns)
$contentTypeDisplayName = $xml.SelectNodes('//pnp:ContentTypes//pnp:FieldRef[@DisplayName]', $ns)

if ($missingDisplayName.Count -gt 0) { throw "Template defect: $($missingDisplayName.Count) list FieldRef element(s) lack DisplayName." }
if ($contentTypeDisplayName.Count -gt 0) { throw "Template defect: $($contentTypeDisplayName.Count) content type FieldRef element(s) carry DisplayName." }

Write-Host "Template      : $templatePath"
Write-Host "Target site   : $SiteUrl"
Write-Host "Site columns  : $($siteFields.Count)"
Write-Host "Lists/library : $($lists.Count)"
foreach ($l in $lists) {
    Write-Host ("  - {0} ({1} field references, {2} views)" -f $l.Title, $l.SelectNodes('pnp:FieldRefs/pnp:FieldRef', $ns).Count, $l.SelectNodes('pnp:Views/*', $ns).Count)
}

if ($DryRun) {
    Write-Host 'Dry run complete. No connection was made and no change was applied.' -ForegroundColor Green
    return
}

if (-not (Get-Module -ListAvailable -Name 'PnP.PowerShell')) {
    throw 'PnP.PowerShell is not installed. Run: Install-Module PnP.PowerShell -Scope CurrentUser'
}
Import-Module PnP.PowerShell

Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
try {
    Invoke-PnPSiteTemplate -Path $templatePath -ErrorAction Stop
    foreach ($l in $lists) {
        $found = Get-PnPList -Identity $l.Title -ErrorAction SilentlyContinue
        if ($null -eq $found) { throw "Post-deployment check failed: list '$($l.Title)' was not created." }
        Write-Host "Verified: $($l.Title)" -ForegroundColor Green
    }
    Write-Host 'EELP template applied successfully.' -ForegroundColor Green
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
