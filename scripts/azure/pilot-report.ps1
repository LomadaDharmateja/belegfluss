# Prints the pilot report (M5c, ADR-0028): aggregate numbers from the database, read-only.
#
# Runs scripts/pilot/report.sql, which never prints names, email addresses, file names, amounts or a
# row about one organisation, and leaves out the sample invoices. Pass your own sign-in object IDs
# with -ExcludeObjectIds so your accounts don't count as pilot users (Entra admin center of the
# sign-in tenant → Users → your account → Object ID).
#
# The session is read-only (default_transaction_read_only), so the report can't change anything.
# The database is reached through a temporary firewall rule for your public IP, removed at the end
# (also on errors), as in db-roles.ps1. psql runs in the postgres:18-alpine image.
# Needs: az login (owner, the server's Entra admin), Docker.
# The weekly routine is in docs/runbooks/pilot-weekly.md.

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$NameSuffix,
    [string[]]$ExcludeObjectIds = @(),
    [string]$ResourceGroup = "rg-belegfluss-shared",
    [string]$ClientIp = ""
)

$ErrorActionPreference = "Stop"
$guid = '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
foreach ($id in $ExcludeObjectIds) {
    if ($id -notmatch $guid) { throw "Not an object ID: $id" }
}
$database = "belegfluss_$Environment"
$sql = Get-Content -Raw -Encoding utf8 (Join-Path $PSScriptRoot "..\pilot\report.sql")

$server = (az postgres flexible-server list -g $ResourceGroup --query "[?starts_with(name, 'psql-belegfluss-$NameSuffix')].name | [0]" -o tsv)
$fqdn = (az postgres flexible-server show -g $ResourceGroup -n $server --query fullyQualifiedDomainName -o tsv)
$admin = (az ad signed-in-user show --query userPrincipalName -o tsv)
if ($admin) { $admin = $admin.Substring(0, [Math]::Min(63, $admin.Length)) }
if (-not $fqdn -or -not $admin) { throw "Server or signed-in user not found. Run 'az login' first." }
if (-not $ClientIp) { $ClientIp = (Invoke-RestMethod -Uri "https://api.ipify.org").Trim() }
$rule = "owner-report-" + (Get-Date -Format "yyyyMMddHHmmss")

Write-Host "==> Temporary firewall rule $rule for $ClientIp" -ForegroundColor Cyan
az postgres flexible-server firewall-rule create -g $ResourceGroup --server-name $server --name $rule `
    --start-ip-address $ClientIp --end-ip-address $ClientIp --output none
try {
    $env:PGPASSWORD = (az account get-access-token --resource-type oss-rdbms --query accessToken -o tsv)
    $env:PGOPTIONS = "-c default_transaction_read_only=on"
    $conn = "host=$fqdn port=5432 dbname=$database user='$admin' sslmode=require"
    Write-Host "Pilot report, $Environment, $((Get-Date).ToUniversalTime().ToString('yyyy-MM-dd HH:mm')) UTC," `
        "$($ExcludeObjectIds.Count) account(s) left out"
    $sql | docker run --rm -i -e PGPASSWORD -e PGOPTIONS postgres:18-alpine psql $conn `
        -v ON_ERROR_STOP=1 -v "exclude_oids=$($ExcludeObjectIds -join ',')" -q -f -
    if ($LASTEXITCODE -ne 0) { throw "The report failed on $database" }
}
finally {
    Remove-Item Env:\PGPASSWORD, Env:\PGOPTIONS -ErrorAction SilentlyContinue
    Write-Host "==> Removing firewall rule $rule" -ForegroundColor Cyan
    az postgres flexible-server firewall-rule delete -g $ResourceGroup --server-name $server --name $rule --yes --output none
}
