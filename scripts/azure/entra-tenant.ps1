# Creates an Entra External ID tenant (Belegfluss's user directory for one environment) linked to the subscription,
# with the same settings the portal used for dev: geography Europe, country Germany (cannot be changed later),
# billing by monthly active users (the first 50,000 are free). ADR-0003, ADR-0022.
# Needs: az login as the owner (a user: the API refuses app-only tokens). Safe to run again: an existing tenant is
# only read. Prints the tenant ID and domain, which are public sign-in identifiers.
# Terraform's azurerm provider has no resource for this type, so it is created with one ARM call:
# https://learn.microsoft.com/en-us/rest/api/activedirectory/ciam-tenants/create?view=rest-activedirectory-2023-05-17-preview

param(
    [Parameter(Mandatory = $true)][string]$Name,         # initial domain prefix: letters and digits, max 26
    [Parameter(Mandatory = $true)][string]$DisplayName,
    [string]$ResourceGroup = "rg-belegfluss-identity",
    [string]$CountryCode = "DE",
    [string]$Geography = "Europe"
)

$ErrorActionPreference = "Stop"
$apiVersion = "2023-05-17-preview"
$scratch = Join-Path ([IO.Path]::GetTempPath()) "belegfluss-entra-tenant.json"

if ($Name -notmatch "^[a-zA-Z0-9]{1,26}$") { throw "Name must be 1-26 letters or digits: $Name" }
$sub = az account show --query id -o tsv
if ($LASTEXITCODE -ne 0) { throw "az login first" }
$base = "https://management.azure.com/subscriptions/$sub/resourceGroups/$ResourceGroup/providers/" +
    "Microsoft.AzureActiveDirectory/ciamDirectories"
# Created and read under the domain prefix. Dev's tenant, made in the portal, is named after its full domain,
# so that name is tried too.
$createUrl = "$base/$Name`?api-version=$apiVersion"
$readUrls = @($createUrl, "$base/$Name.onmicrosoft.com?api-version=$apiVersion")

function Get-Tenant {
    $ErrorActionPreference = "Continue"   # "not found" on stderr is an expected answer here, not a failure
    foreach ($url in $readUrls) {
        $json = az rest --method get --url $url -o json 2>$null
        if ($LASTEXITCODE -eq 0) { return $json | ConvertFrom-Json }
    }
    return $null
}

$tenant = Get-Tenant
if (-not $tenant) {
    $check = @{ name = $Name; countryCode = $CountryCode } | ConvertTo-Json -Compress
    Set-Content -Path $scratch -Value $check -Encoding ascii
    $availability = az rest --method post --headers "Content-Type=application/json" --body "@$scratch" -o json `
        --url "https://management.azure.com/subscriptions/$sub/providers/Microsoft.AzureActiveDirectory/checkNameAvailability?api-version=$apiVersion" |
        ConvertFrom-Json
    if (-not $availability.nameAvailable) { throw "$Name.onmicrosoft.com is not available: $($availability.message)" }

    $body = @{
        location   = $Geography
        sku        = @{ name = "Base"; tier = "A0" }   # what the portal created for dev
        properties = @{ createTenantProperties = @{ displayName = $DisplayName; countryCode = $CountryCode } }
    } | ConvertTo-Json -Depth 5 -Compress
    Set-Content -Path $scratch -Value $body -Encoding ascii
    Write-Host "==> Creating $Name.onmicrosoft.com ('$DisplayName', $CountryCode, $Geography); the portal says up to 30 minutes, prod's took about one" -ForegroundColor Cyan
    az rest --method put --url $createUrl --headers "Content-Type=application/json" --body "@$scratch" -o none
    if ($LASTEXITCODE -ne 0) { throw "Creating the tenant failed" }
}

$deadline = (Get-Date).AddMinutes(60)
do {
    if ((Get-Date) -gt $deadline) { throw "Still not ready after 60 minutes; check Notifications in the portal" }
    $tenant = Get-Tenant
    $state = if ($tenant) { $tenant.properties.provisioningState } else { "Provisioning" }
    Write-Host "provisioningState: $state"
    if ($state -eq "Failed" -or $state -eq "Canceled") { throw "Tenant creation ended with $state" }
    if ($state -ne "Succeeded") { Start-Sleep -Seconds 30 }
} while ($state -ne "Succeeded")

Remove-Item $scratch -ErrorAction SilentlyContinue
Write-Host "Tenant ready." -ForegroundColor Green
[ordered]@{
    domain    = $tenant.properties.domainName
    tenantId  = $tenant.properties.tenantId
    country   = $tenant.properties.createTenantProperties.countryCode
    geography = $tenant.location
    billing   = $tenant.properties.billingConfig.billingType
} | ConvertTo-Json
