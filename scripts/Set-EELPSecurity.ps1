<#
.SYNOPSIS
    Applies and verifies the EELP SharePoint security model: groups, permission levels, list permissions,
    own-item settings, department folder permissions and, optionally, leave balance read grants.

.DESCRIPTION
    Reads template/eelp-plan.json (generated from tools/schema.py; see docs/security-model.md). Every step
    checks the current state first, so the script can run repeatedly: a second run changes nothing and
    reports the site as compliant. The final Verification section lists every remaining difference.
    SharePoint refuses own-item settings on a list with a column that enforces unique values, so the script first
    turns off unique enforcement (the index stays) on every own-item list. Department folder principals that the
    plan does not name are removed with -Group for SharePoint groups and -User for users and security groups; a
    principal that cannot be removed is reported and does not stop the run. Site collection administrators
    (normally the site owner who ran the scripts) are kept on the folders and listed as accepted exceptions.
    No secret is read or stored; sign-in is delegated and interactive.

.PARAMETER SiteUrl
    Target site, for example https://2s57pg.sharepoint.com/sites/EELP (example value).

.PARAMETER ClientId
    Application (client) identifier of the Entra ID app registration used by PnP.PowerShell.

.PARAMETER GrantBalanceReaders
    Also gives each employee Read on their own Leave Balances items (unique item permissions). Run after the annual balance load.

.PARAMETER DryRun
    Prints the plan without connecting to the tenant.

.EXAMPLE
    ./Set-EELPSecurity.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId 00000000-0000-0000-0000-000000000000 -DryRun
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern('^https://[a-zA-Z0-9-]+\.sharepoint\.com/(sites|teams)/[^/\s]+/?$')]
    [string]$SiteUrl,

    [Parameter(Mandatory = $true)]
    [ValidatePattern('^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$')]
    [string]$ClientId,

    [switch]$GrantBalanceReaders,

    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$planPath = Join-Path (Join-Path $PSScriptRoot '..') (Join-Path 'template' 'eelp-plan.json')
if (-not (Test-Path -LiteralPath $planPath)) { throw "Plan not found: $planPath" }
$plan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json

function Get-PlanPermissions($node) {
    $result = [ordered]@{}
    foreach ($p in $node.PSObject.Properties) { $result[$p.Name] = [string]$p.Value }
    return $result
}

Write-Host "EELP security plan (release $($plan.release)) for $SiteUrl"
Write-Host 'Groups:'
foreach ($g in $plan.groups) { Write-Host "  - $($g.name): $($g.description)" }
Write-Host 'Permission levels:'
foreach ($r in $plan.permissionLevels) { Write-Host "  - $($r.name): $($r.permissions -join ', ')" }
Write-Host 'Site permissions:'
foreach ($p in $plan.siteRoles.PSObject.Properties) { Write-Host "  - $($p.Name): $($p.Value)" }
Write-Host 'List permissions (inheritance broken, site owners keep Full Control):'
foreach ($l in $plan.lists) {
    $perm = Get-PlanPermissions $l.permissions
    $text = ($perm.Keys | ForEach-Object { "$_ = $($perm[$_])" }) -join '; '
    Write-Host ("  - {0} [{1}]: {2}" -f $l.title, $l.itemSecurity, $text)
}
Write-Host "Library $($plan.library.title):"
foreach ($f in $plan.library.folders) {
    $perm = Get-PlanPermissions $f.permissions
    Write-Host ("  - folder {0}: {1}" -f $f.name, (($perm.Keys | ForEach-Object { "$_ = $($perm[$_])" }) -join '; '))
}
Write-Host '  Other folder principals are removed (-Group for SharePoint groups, -User otherwise); site collection administrators are kept and reported.'
Write-Host 'Own-item settings (ReadSecurity 2, WriteSecurity 2; requesters create and read, status changes go through EELP Request Action):'
foreach ($l in ($plan.lists | Where-Object { $_.itemSecurity -eq 'own' })) { Write-Host "  - $($l.title) (unique value enforcement turned off first; SharePoint forbids it on own-item lists)" }
Write-Host 'Item grants applied by flows:'
foreach ($g in $plan.itemGrants) { Write-Host "  - $($g.list): $($g.principal), $($g.role) ($($g.appliedBy))" }
if ($GrantBalanceReaders) { Write-Host 'Leave balance read grants: each employee receives Read on own Leave Balances items.' }

if ($DryRun) {
    Write-Host 'Dry run complete. No connection was made and no change was applied.' -ForegroundColor Green
    return
}

Import-Module PnP.PowerShell
Connect-PnPOnline -Url $SiteUrl -ClientId $ClientId -Interactive
$changes = 0
$differences = New-Object System.Collections.Generic.List[string]
$folderExceptions = New-Object System.Collections.Generic.List[string]
try {
    # 1. Groups
    foreach ($g in $plan.groups) {
        $existing = Get-PnPGroup -Identity $g.name -ErrorAction SilentlyContinue
        if ($null -eq $existing) {
            New-PnPGroup -Title $g.name -Description $g.description | Out-Null
            Write-Host "Created group $($g.name)"
            $changes++
        }
    }
    # 2. Permission levels
    foreach ($r in $plan.permissionLevels) {
        $existing = Get-PnPRoleDefinition -Identity $r.name -ErrorAction SilentlyContinue
        if ($null -eq $existing) {
            $include = [Microsoft.SharePoint.Client.PermissionKind[]]@($r.permissions)
            Add-PnPRoleDefinition -RoleName $r.name -Include $include -Description $r.description | Out-Null
            Write-Host "Created permission level $($r.name)"
            $changes++
        }
    }
    # 3. Site permissions
    foreach ($p in $plan.siteRoles.PSObject.Properties) {
        $roles = @(Get-PnPGroupPermissions -Identity $p.Name -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
        if ($roles -notcontains $p.Value) {
            Set-PnPGroupPermissions -Identity $p.Name -AddRole $p.Value | Out-Null
            Write-Host "Site: $($p.Name) gets $($p.Value)"
            $changes++
        }
    }
    # 4. Lists
    $ctx = Get-PnPContext
    foreach ($l in $plan.lists) {
        $list = Get-PnPList -Identity $l.title -Includes HasUniqueRoleAssignments, ReadSecurity, WriteSecurity
        if (-not $list.HasUniqueRoleAssignments) {
            Set-PnPList -Identity $l.title -BreakRoleInheritance -CopyRoleAssignments:$false | Out-Null
            Write-Host "Broke inheritance on $($l.title)"
            $changes++
        }
        $perm = Get-PlanPermissions $l.permissions
        foreach ($groupName in $perm.Keys) {
            $assignment = Get-PnPListPermissions -Identity $l.title -PrincipalId (Get-PnPGroup -Identity $groupName).Id -ErrorAction SilentlyContinue
            $current = @($assignment | ForEach-Object { $_.Name })
            if ($current -notcontains $perm[$groupName]) {
                Set-PnPListPermission -Identity $l.title -Group $groupName -AddRole $perm[$groupName] | Out-Null
                Write-Host "$($l.title): $groupName gets $($perm[$groupName])"
                $changes++
            }
        }
        if ($l.itemSecurity -eq 'own') {
            # Must run before ReadSecurity and WriteSecurity: "A list for which users can only view their own items cannot
            # have fields that enforce unique values." Uniqueness of references on these lists is checked by the app and the flows.
            foreach ($field in @(Get-PnPField -List $l.title | Where-Object { $_.EnforceUniqueValues })) {
                Set-PnPField -List $l.title -Identity $field.InternalName -Values @{ EnforceUniqueValues = $false } | Out-Null
                Write-Host "$($l.title): unique values no longer enforced on $($field.InternalName) (own-item list; index kept)"
                $changes++
            }
        }
        if ($l.itemSecurity -eq 'own' -and ($list.ReadSecurity -ne 2 -or $list.WriteSecurity -ne 2)) {
            $list.ReadSecurity = 2
            $list.WriteSecurity = 2
            $list.Update()
            $ctx.ExecuteQuery()
            Write-Host "$($l.title): users read and edit only their own items"
            $changes++
        }
    }
    # 5. Department folders: add missing assignments, remove principals that the plan does not name.
    #    A role assignment member can be a SharePoint group, a user or an Entra ID security group; -Group only resolves
    #    SharePoint groups ("Group cannot be found" for a user), so the parameter follows the principal type.
    $siteAdmins = @()
    try { $siteAdmins = @(Get-PnPSiteCollectionAdmin -ErrorAction Stop | ForEach-Object { $_.LoginName }) }
    catch { Write-Warning "Site collection administrators could not be read ($($_.Exception.Message)); every unplanned folder principal is treated as removable." }
    foreach ($f in $plan.library.folders) {
        $folderPath = "$($plan.library.url)/$($f.name)"
        $folder = Get-PnPFolder -Url $folderPath -Includes ListItemAllFields.HasUniqueRoleAssignments
        $perm = Get-PlanPermissions $f.permissions
        if (-not $folder.ListItemAllFields.HasUniqueRoleAssignments) {
            $folder.ListItemAllFields.BreakRoleInheritance($false, $true)
            $ctx.ExecuteQuery()
            $changes++
        }
        $item = $folder.ListItemAllFields
        $ctx.Load($item.RoleAssignments)
        $ctx.ExecuteQuery()
        $current = @{}
        foreach ($ra in $item.RoleAssignments) {
            $ctx.Load($ra.Member)
            $ctx.Load($ra.RoleDefinitionBindings)
        }
        $ctx.ExecuteQuery()
        $members = @{}
        foreach ($ra in $item.RoleAssignments) {
            $current[$ra.Member.Title] = @($ra.RoleDefinitionBindings | ForEach-Object { $_.Name })
            $members[$ra.Member.Title] = $ra.Member
        }
        $owners = (Get-PnPGroup -AssociatedOwnerGroup).Title
        foreach ($principal in @($current.Keys)) {
            if ($principal -eq $owners -or $perm.Contains($principal)) { continue }
            $member = $members[$principal]
            $type = [string]$member.PrincipalType
            $roles = @($current[$principal] | Where-Object { $_ -ne 'Limited Access' })
            if ($type -eq 'User' -and $siteAdmins -contains $member.LoginName) {
                $folderExceptions.Add("Folder $($f.name): $principal ($($member.LoginName)) keeps $($roles -join ', '); site collection administrator, accepted")
                continue
            }
            $failed = @()
            foreach ($role in $roles) {
                try {
                    if ($type -eq 'SharePointGroup') {
                        Set-PnPFolderPermission -List $plan.library.title -Identity $folderPath -Group $principal -RemoveRole $role -ErrorAction Stop | Out-Null
                    }
                    else {
                        Set-PnPFolderPermission -List $plan.library.title -Identity $folderPath -User $member.LoginName -RemoveRole $role -ErrorAction Stop | Out-Null
                    }
                }
                catch { $failed += "$role ($($_.Exception.Message))" }
            }
            if ($failed.Count -gt 0) {
                $message = "Folder $($f.name): could not remove $type $principal ($($member.LoginName)): $($failed -join '; ')"
                Write-Warning $message
                $folderExceptions.Add($message)
                $differences.Add($message)
            }
            elseif ($roles.Count -gt 0) {
                Write-Host "Folder $($f.name): removed $type $principal"
                $changes++
            }
        }
        foreach ($groupName in $perm.Keys) {
            if (-not $current.ContainsKey($groupName) -or $current[$groupName] -notcontains $perm[$groupName]) {
                Set-PnPFolderPermission -List $plan.library.title -Identity $folderPath -Group $groupName -AddRole $perm[$groupName] | Out-Null
                Write-Host "Folder $($f.name): $groupName gets $($perm[$groupName])"
                $changes++
            }
        }
    }
    # 6. Optional balance read grants
    if ($GrantBalanceReaders) {
        $items = Get-PnPListItem -List 'Leave Balances' -PageSize 500 -Fields 'EelpEmployeeEmail'
        foreach ($item in $items) {
            $email = [string]$item['EelpEmployeeEmail']
            if ([string]::IsNullOrWhiteSpace($email)) { continue }
            Set-PnPListItemPermission -List 'Leave Balances' -Identity $item.Id -User $email -AddRole 'Read' | Out-Null
        }
        Write-Host "Leave balance read grants confirmed for $(@($items).Count) item(s)"
    }

    # 7. Verification
    Write-Host 'Verification'
    foreach ($l in $plan.lists) {
        $list = Get-PnPList -Identity $l.title -Includes HasUniqueRoleAssignments, ReadSecurity, WriteSecurity
        if (-not $list.HasUniqueRoleAssignments) { $differences.Add("$($l.title): inheritance not broken") }
        if ($l.itemSecurity -eq 'own' -and $list.ReadSecurity -ne 2) { $differences.Add("$($l.title): ReadSecurity is $($list.ReadSecurity)") }
        if ($l.itemSecurity -eq 'own' -and $list.WriteSecurity -ne 2) { $differences.Add("$($l.title): WriteSecurity is $($list.WriteSecurity)") }
        if ($l.itemSecurity -eq 'own') {
            foreach ($field in @(Get-PnPField -List $l.title | Where-Object { $_.EnforceUniqueValues })) { $differences.Add("$($l.title): $($field.InternalName) enforces unique values on an own-item list") }
        }
        $perm = Get-PlanPermissions $l.permissions
        foreach ($groupName in $perm.Keys) {
            $current = @(Get-PnPListPermissions -Identity $l.title -PrincipalId (Get-PnPGroup -Identity $groupName).Id -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })
            if ($current -notcontains $perm[$groupName]) { $differences.Add("$($l.title): $groupName lacks $($perm[$groupName])") }
        }
    }
    if ($folderExceptions.Count -gt 0) {
        Write-Host 'Department folder principals not named in the plan (reported, not hidden):'
        foreach ($e in $folderExceptions) { Write-Host "  - $e" -ForegroundColor Yellow }
    }
    if ($differences.Count -eq 0) {
        Write-Host "Site is compliant with the EELP security plan. Changes made in this run: $changes" -ForegroundColor Green
    }
    else {
        foreach ($d in $differences) { Write-Warning $d }
        throw "$($differences.Count) difference(s) remain. Review docs/security-model.md."
    }
}
finally {
    Disconnect-PnPOnline -ErrorAction SilentlyContinue
}
