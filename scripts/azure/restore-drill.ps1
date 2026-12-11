<#
Backup and restore drill (M9b): can we get the data back, and how long does it take?

1. Database: count the rows of the main tables in belegfluss_<env> (read-only, all organisations:
   SET app.scope = 'system', ADR-0038), restore the shared PostgreSQL server to that moment as a
   temporary new server (point-in-time restore, 7 days of backups), count again there, compare,
   and delete the temporary server.
2. Files: in a separate container 'restore-drill' (never the invoices), write a small file, delete
   it, restore it from soft delete (7 days), and compare its content. The owner gets a data role on
   that container only, for the drill, and loses it again at the end.

Run by the owner (az login with the MFA tenant, Docker for psql). Prints counts and timings only.
Cost: the temporary B1ms server for about an hour (the free 750 hours a month cover it) and its
storage for that hour: about one cent.

Usage: scripts/azure/restore-drill.ps1 -NameSuffix <sfx> [-Environment dev] [-SkipDatabase]
#>
param(
    [Parameter(Mandatory)] [string] $NameSuffix,
    [string] $Environment = "dev",
    [string] $ResourceGroup = "rg-belegfluss-shared",
    [switch] $SkipDatabase  # only the file part (the database part takes about 10 minutes)
)

$ErrorActionPreference = "Stop"
$database = "belegfluss_$Environment"
$tables = "organizations", "users", "documents", "invoices", "findings", "audit_events"
$countSql = "SET app.scope = 'system';`n" + (($tables | ForEach-Object { "SELECT '$_', count(*) FROM $_;" }) -join "`n")

$server = (az postgres flexible-server list -g $ResourceGroup --query "[?starts_with(name, 'psql-belegfluss-$NameSuffix')].name | [0]" -o tsv)
$admin = (az ad signed-in-user show --query userPrincipalName -o tsv)
if (-not $server -or -not $admin) { throw "Server or signed-in user not found. Run 'az login' first." }
$admin = $admin.Substring(0, [Math]::Min(63, $admin.Length))
$ownerId = (az ad signed-in-user show --query id -o tsv)
$clientIp = (Invoke-RestMethod -Uri "https://api.ipify.org").Trim()
$drill = "psql-belegfluss-$NameSuffix-drill-" + (Get-Date -Format "MMddHHmm")
$rule = "owner-drill-" + (Get-Date -Format "yyyyMMddHHmmss")

function Get-Counts([string] $serverName) {
    $fqdn = (az postgres flexible-server show -g $ResourceGroup -n $serverName --query fullyQualifiedDomainName -o tsv)
    az postgres flexible-server firewall-rule create -g $ResourceGroup --server-name $serverName --name $rule `
        --start-ip-address $clientIp --end-ip-address $clientIp --output none
    $env:PGPASSWORD = (az account get-access-token --resource-type oss-rdbms --query accessToken -o tsv)
    $env:PGOPTIONS = "-c default_transaction_read_only=on"
    try {
        $out = $countSql | docker run --rm -i -e PGPASSWORD -e PGOPTIONS postgres:18-alpine psql `
            "host=$fqdn port=5432 dbname=$database user='$admin' sslmode=require" -v ON_ERROR_STOP=1 -q -t -A -F "=" -f -
        if ($LASTEXITCODE -ne 0) { throw "Counting failed on $serverName" }
        return ($out | Where-Object { $_ -match "=" })
    }
    finally {
        Remove-Item Env:\PGPASSWORD, Env:\PGOPTIONS -ErrorAction SilentlyContinue
        az postgres flexible-server firewall-rule delete -g $ResourceGroup --server-name $serverName --name $rule --yes --output none
    }
}

# --- 1. The database ---
if (-not $SkipDatabase) {
Write-Host "==> Counting rows on the live server ($database)" -ForegroundColor Cyan
$before = Get-Counts $server
$restorePoint = (Get-Date).ToUniversalTime().AddSeconds(30)
Start-Sleep -Seconds 60  # the restore point must lie in the past
$started = Get-Date
Write-Host "==> Point-in-time restore to $($restorePoint.ToString('u')) as a temporary server" -ForegroundColor Cyan
try {
    az postgres flexible-server restore -g $ResourceGroup --name $drill --source-server $server `
        --restore-time $restorePoint.ToString("yyyy-MM-ddTHH:mm:ssZ") --output none
    $restoreMinutes = [Math]::Round(((Get-Date) - $started).TotalMinutes, 1)
    Write-Host "    restored in $restoreMinutes min"
    $after = Get-Counts $drill
}
finally {
    Write-Host "==> Deleting the temporary server" -ForegroundColor Cyan
    az postgres flexible-server delete -g $ResourceGroup --name $drill --yes --output none 2>$null
}
Write-Host "table=live at the restore point / restored copy"
$same = $true
foreach ($line in $before) {
    $table = $line.Split("=")[0]
    $restored = ($after | Where-Object { $_.StartsWith("$table=") }) -replace "^[^=]+=", ""
    $live = $line -replace "^[^=]+=", ""
    if ($live -ne $restored) { $same = $false }
    Write-Host "  $table=$live / $restored"
}
Write-Host "database: restore $restoreMinutes min, counts equal: $same"
}

# --- 2. Files (soft delete) ---
$account = "stbelegfluss$Environment$NameSuffix"
$storageId = (az storage account show -g "rg-belegfluss-$Environment" -n $account --query id -o tsv)
$container = "restore-drill"
az storage container create --account-name $account --name $container --auth-mode login --only-show-errors --output none
$scope = "$storageId/blobServices/default/containers/$container"
az role assignment create --assignee-object-id $ownerId --assignee-principal-type User `
    --role "Storage Blob Data Contributor" --scope $scope --output none
try {
    # az writes progress to stderr, which PowerShell 5.1 would stop on: --no-progress, --only-show-errors.
    # A new role assignment takes a while to apply (90 s weren't enough on 2026-12-11): try until it works.
    $ErrorActionPreference = "Continue"
    $ready = $false
    foreach ($attempt in 1..30) {
        az storage blob list --account-name $account -c $container --auth-mode login --num-results 1 --output none 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) { $ready = $true; break }
        Start-Sleep -Seconds 10
    }
    $ErrorActionPreference = "Stop"
    if (-not $ready) { throw "The data role didn't apply within 5 minutes" }
    $name = "drill-" + (Get-Date -Format "yyyyMMddHHmmss") + ".txt"
    $content = "restore drill " + [guid]::NewGuid()
    $file = New-TemporaryFile
    Set-Content -Path $file -Value $content -NoNewline -Encoding ascii
    az storage blob upload --account-name $account -c $container -n $name -f $file --auth-mode login --no-progress --only-show-errors --output none
    az storage blob delete --account-name $account -c $container -n $name --auth-mode login --only-show-errors --output none
    $deleted = (az storage blob list --account-name $account -c $container --include d --auth-mode login --query "[?name=='$name'].deleted | [0]" -o tsv)
    $t0 = Get-Date
    az storage blob undelete --account-name $account -c $container -n $name --auth-mode login --only-show-errors --output none
    $back = New-TemporaryFile
    az storage blob download --account-name $account -c $container -n $name -f $back --auth-mode login --no-progress --only-show-errors --output none
    $restoredContent = Get-Content -Raw $back
    $seconds = [Math]::Round(((Get-Date) - $t0).TotalSeconds, 1)
    Write-Host "files: deleted=$deleted, restored in $seconds s, content equal: $($restoredContent -eq $content)"
    az storage blob delete --account-name $account -c $container -n $name --auth-mode login --only-show-errors --output none
    Remove-Item $file, $back
}
finally {
    az role assignment delete --assignee $ownerId --role "Storage Blob Data Contributor" --scope $scope --output none
}
