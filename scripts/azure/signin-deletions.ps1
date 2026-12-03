# Deletes the sign-in accounts of users who deleted their Belegfluss account (ADR-0027).
#
# When someone deletes their account, the app deletes all their data at once, but their sign-in account
# (email address, display name) lives in the Entra External ID tenant, where the app has no rights. The
# app leaves a row in signin_deletions instead. This script reads those rows, deletes each sign-in
# account in the tenant, also from its recycle bin, and then removes the row. The privacy policy
# promises this within 30 days: run it at least every two weeks while the pilot runs
# (docs/runbooks/data-requests.md).
#
# The database is reached through a temporary firewall rule for your public IP, removed at the end (also
# on errors), as in db-roles.ps1. psql runs in the postgres:18-alpine image. Prints object IDs only.
# Needs: az login (owner, the server's Entra admin), az login --tenant <sign-in tenant>
# --allow-no-subscriptions, Docker.

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$NameSuffix,
    [Parameter(Mandatory = $true)][string]$SigninTenantId,
    [string]$ResourceGroup = "rg-belegfluss-shared",
    [string]$ClientIp = "",
    [switch]$ListOnly
)

$ErrorActionPreference = "Stop"
$guid = '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
$database = "belegfluss_$Environment"

# --- Microsoft Graph in the sign-in tenant (checked first, before the firewall opens) ---
$token = az account get-access-token --tenant $SigninTenantId --resource-type ms-graph --query accessToken -o tsv
if ($LASTEXITCODE -ne 0 -or -not $token) {
    throw "No Graph token for the sign-in tenant: az login --tenant $SigninTenantId --allow-no-subscriptions"
}
$headers = @{ Authorization = "Bearer $token" }

function Remove-GraphObject([string]$Path) {
    # Deleting something that is already gone is fine (404).
    try { Invoke-RestMethod -Method Delete -Uri "https://graph.microsoft.com/v1.0/$Path" -Headers $headers | Out-Null }
    catch { if ($_.Exception.Response.StatusCode.value__ -ne 404) { throw } }
}

# --- Database ---
$server = (az postgres flexible-server list -g $ResourceGroup --query "[?starts_with(name, 'psql-belegfluss-$NameSuffix')].name | [0]" -o tsv)
$fqdn = (az postgres flexible-server show -g $ResourceGroup -n $server --query fullyQualifiedDomainName -o tsv)
$admin = (az ad signed-in-user show --query userPrincipalName -o tsv)
if ($admin) { $admin = $admin.Substring(0, [Math]::Min(63, $admin.Length)) }
if (-not $fqdn -or -not $admin) { throw "Server or signed-in user not found. Run 'az login' first." }
if (-not $ClientIp) { $ClientIp = (Invoke-RestMethod -Uri "https://api.ipify.org").Trim() }
$rule = "owner-signin-" + (Get-Date -Format "yyyyMMddHHmmss")

function Invoke-Sql([string]$Sql) {
    $env:PGPASSWORD = (az account get-access-token --resource-type oss-rdbms --query accessToken -o tsv)
    $conn = "host=$fqdn port=5432 dbname=$database user='$admin' sslmode=require"
    $out = $Sql | docker run --rm -i -e PGPASSWORD postgres:18-alpine psql $conn -v ON_ERROR_STOP=1 -q -A -t -F "," -f -
    $code = $LASTEXITCODE
    Remove-Item Env:\PGPASSWORD
    if ($code -ne 0) { throw "SQL on $database failed" }
    return $out
}

Write-Host "==> Temporary firewall rule $rule for $ClientIp" -ForegroundColor Cyan
az postgres flexible-server firewall-rule create -g $ResourceGroup --server-name $server --name $rule `
    --start-ip-address $ClientIp --end-ip-address $ClientIp --output none
try {
    $rows = @(Invoke-Sql "SELECT idp_tenant_id, idp_object_id, requested_at::date FROM signin_deletions ORDER BY requested_at;" |
        Where-Object { $_ })
    Write-Host "==> $Environment : $($rows.Count) open request(s)" -ForegroundColor Cyan
    $done = 0
    foreach ($row in $rows) {
        $tenant, $objectId, $requested = $row.Split(",")
        if ($tenant -ne $SigninTenantId -or $objectId -notmatch $guid) {
            Write-Warning "Skipped a request for another tenant or with an unexpected ID ($objectId)."
            continue
        }
        Write-Host "Sign-in account $objectId (account deleted on $requested)"
        if ($ListOnly) { continue }
        if ((Read-Host "Delete it for good? (y/N)") -ne "y") { continue }
        Remove-GraphObject "users/$objectId"                     # to the tenant's recycle bin
        Remove-GraphObject "directory/deletedItems/$objectId"    # and out of it, for good
        Invoke-Sql "DELETE FROM signin_deletions WHERE idp_object_id = '$objectId';" | Out-Null
        $done++
    }
    Write-Host "Deleted $done sign-in account(s)."
}
finally {
    Write-Host "==> Removing firewall rule $rule" -ForegroundColor Cyan
    az postgres flexible-server firewall-rule delete -g $ResourceGroup --server-name $server --name $rule --yes --output none
}
