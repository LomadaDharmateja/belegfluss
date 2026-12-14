# Shows and verifies the own sender domain for emails out (M10b, ADR-0032, ADR-0040).
#
# Terraform creates the domain in the Email service once the GitHub variable MAIL_DOMAIN is set and a
# release has run (infra/environment/email.tf). This script then:
#   1. prints the DNS records to add at the registrar (ownership TXT, SPF TXT, DKIM and DKIM2 CNAMEs)
#   2. with -Verify: asks Azure to check each record, and waits until each is Verified or failed
#
# When Domain, SPF, DKIM and DKIM2 are Verified:
#   gh variable set MAIL_DOMAIN_VERIFIED --env <env> --body true   (and EMAIL_OUT_ENABLED), then release.
# REST API: Microsoft.Communication emailServices/domains, initiateVerification (api-version 2025-09-01).
# Needs: az login (owner of the subscription).

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$NameSuffix,
    [Parameter(Mandatory = $true)][string]$Domain,   # e.g. mail.invoklar.de
    [switch]$Verify
)

$ErrorActionPreference = "Stop"
# Every az call checks $LASTEXITCODE. Queries contain no ( ) or |, and request bodies go through a file:
# az is a .cmd file on Windows, and cmd.exe misreads both.
$subscription = az account show --query id --only-show-errors --output tsv
if ($LASTEXITCODE -ne 0 -or -not $subscription) { throw "Not signed in: az login" }
$api = "api-version=2025-09-01"
$domainUrl = "https://management.azure.com/subscriptions/$subscription/resourceGroups/rg-belegfluss-$Environment" +
    "/providers/Microsoft.Communication/emailServices/ecs-belegfluss-$Environment-$NameSuffix/domains/$Domain"

function Get-MailDomain {
    $json = az rest --method get --url "$domainUrl`?$api" --only-show-errors --output json
    if ($LASTEXITCODE -ne 0) { throw "The domain $Domain was not found: set MAIL_DOMAIN and release first." }
    return $json | ConvertFrom-Json
}

$types = @("Domain", "SPF", "DKIM", "DKIM2")
$domainResource = Get-MailDomain
Write-Host ""
Write-Host "DNS records for $Domain (full names; at the registrar, drop the zone's own name from the end):" -ForegroundColor Cyan
foreach ($type in $types) {
    $record = $domainResource.properties.verificationRecords.$type
    # Azure gives Domain and SPF with the full name, but DKIM relative to $Domain (selector1-…._domainkey).
    $name = if ($record.name -eq $Domain -or $record.name.EndsWith(".$Domain")) { $record.name } else { "$($record.name).$Domain" }
    Write-Host ("  {0,-6}  Type {1,-5}  Name {2}  Value {3}" -f $type, $record.type, $name, $record.value)
}
Write-Host ""
if (-not $Verify) {
    Write-Host "When the records are in place (15-30 minutes), run this again with -Verify." -ForegroundColor Cyan
    exit 0
}

$body = New-TemporaryFile
try {
    foreach ($type in $types) {
        Set-Content -Path $body -Value "{`"verificationType`": `"$type`"}" -Encoding ascii
        az rest --method post --url "$domainUrl/initiateVerification`?$api" --body "@$body" --only-show-errors --output none
        if ($LASTEXITCODE -ne 0) { throw "Starting the $type check failed." }
    }
} finally {
    Remove-Item $body -Force
}
Write-Host "==> Azure is checking the records" -ForegroundColor Cyan

$open = @("NotStarted", "VerificationRequested", "VerificationInProgress")
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Seconds 15
    $states = (Get-MailDomain).properties.verificationStates
    $line = ($types | ForEach-Object { "$_=$($states.$_.status)" }) -join "  "
    Write-Host "  $line"
    $pending = $types | Where-Object { $open -contains $states.$_.status }
    if (-not $pending) { break }
}

$failed = $types | Where-Object { $states.$_.status -ne "Verified" }
if ($failed) { throw "Not verified: $($failed -join ', '). Check those records, then run with -Verify again." }
Write-Host ""
Write-Host "All verified. Next: gh variable set MAIL_DOMAIN_VERIFIED --env $Environment --body true" -ForegroundColor Cyan
