# Gives the web app its own address with a free managed certificate (M10b, ADR-0040).
#
#   Without -Bind: prints the two DNS records to add at the registrar (a CNAME and a TXT "asuid").
#   With -Bind:    checks that both records resolve, adds the hostname, and lets Azure issue and bind a
#                  free managed certificate (validated by the CNAME; renewed by Azure).
#
# Afterwards: gh variable set WEB_DOMAIN --env <env> --body <domain>, then release (email links and the
# API's allowed origins follow; the default address keeps working). See docs/runbooks/launch-domain.md.
# Steps from https://learn.microsoft.com/azure/container-apps/custom-domains-managed-certificates
# Needs: az login (owner of the subscription), the containerapp CLI extension.

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$Domain,   # e.g. app.invoklar.de
    [switch]$Bind
)

$ErrorActionPreference = "Stop"
# Every az call checks $LASTEXITCODE: a failed call prints an error but doesn't stop the script.
# Queries contain no ( ) or |: az is a .cmd file on Windows, and cmd.exe misreads them.
$rg = "rg-belegfluss-$Environment"
$fqdn = az containerapp show --name web --resource-group $rg --query properties.configuration.ingress.fqdn --only-show-errors --output tsv
if ($LASTEXITCODE -ne 0 -or -not $fqdn) { throw "The web app in $rg was not found." }
$verification = az containerapp show --name web --resource-group $rg --query properties.customDomainVerificationId --only-show-errors --output tsv
if ($LASTEXITCODE -ne 0 -or -not $verification) { throw "Could not read the domain verification ID." }

$hostLabel = $Domain.Split(".")[0]   # app.invoklar.de -> app (the name inside the zone invoklar.de)
Write-Host ""
Write-Host "DNS records for $Domain (add them at the registrar):" -ForegroundColor Cyan
Write-Host "  Type CNAME  Host $hostLabel        Value $fqdn"
Write-Host "  Type TXT    Host asuid.$hostLabel  Value $verification"
Write-Host "  The CNAME must point straight at the value (no proxy in between), or the certificate fails."
Write-Host ""
if (-not $Bind) {
    Write-Host "When both records resolve (usually 5-15 minutes), run this again with -Bind." -ForegroundColor Cyan
    exit 0
}

# Both records must be visible to the public DNS before Azure can validate.
$cname = Resolve-DnsName -Name $Domain -Type CNAME -Server 1.1.1.1 -DnsOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.Type -eq "CNAME" } | Select-Object -First 1
if (-not $cname -or $cname.NameHost.TrimEnd(".") -ne $fqdn) {
    throw "The CNAME of $Domain doesn't point at $fqdn yet. Wait a few minutes and try again."
}
$txt = Resolve-DnsName -Name "asuid.$Domain" -Type TXT -Server 1.1.1.1 -DnsOnly -ErrorAction SilentlyContinue |
    Where-Object { $_.Type -eq "TXT" -and ($_.Strings -contains $verification) }
if (-not $txt) { throw "The TXT record asuid.$Domain doesn't hold the verification ID yet." }
Write-Host "==> Both records resolve." -ForegroundColor Cyan

$environmentId = az containerapp show --name web --resource-group $rg --query properties.managedEnvironmentId --only-show-errors --output tsv
if ($LASTEXITCODE -ne 0 -or -not $environmentId) { throw "Could not read the Container Apps environment." }

Write-Host "==> Adding $Domain to the web app" -ForegroundColor Cyan
az containerapp hostname add --hostname $Domain --resource-group $rg --name web --only-show-errors --output none
if ($LASTEXITCODE -ne 0) { throw "Adding the hostname failed." }

Write-Host "==> Issuing and binding a free managed certificate (can take several minutes)" -ForegroundColor Cyan
az containerapp hostname bind --hostname $Domain --resource-group $rg --name web `
    --environment $environmentId --validation-method CNAME --only-show-errors --output none
if ($LASTEXITCODE -ne 0) { throw "Binding the certificate failed. Check the records, then run with -Bind again." }

az containerapp hostname list --name web --resource-group $rg --only-show-errors --output table
Write-Host ""
Write-Host "Done. Next: the sign-in redirect, then gh variable set WEB_DOMAIN --env $Environment --body $Domain" -ForegroundColor Cyan
