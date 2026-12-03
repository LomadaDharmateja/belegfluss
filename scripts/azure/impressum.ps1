# Sets the provider's details for the Impressum (§ 5 DDG) as GitHub environment secrets (ADR-0027).
# The web app shows them publicly, but they are never in git: the deploy pipeline passes them to
# Terraform (sensitive variables, masked in the public logs), which puts them into the web app's
# settings. Run it yourself, in your own terminal: it asks for the values, so they appear neither in
# chat nor in a command line you share. Safe to run again (it overwrites).
# Needs: gh auth login (repository admin).

param(
    [string[]]$Environments = @("dev", "prod")
)

$ErrorActionPreference = "Stop"

Write-Host "Impressum details (public on the website, never in git)." -ForegroundColor Cyan
$name = (Read-Host "Full name").Trim()
$address = (Read-Host "Postal address, lines separated by | (example: Musterstrasse 1 | 12345 Musterstadt)").Trim()
$email = (Read-Host "Email address (Impressum, privacy contact and feedback)").Trim()
if (-not $name -or -not $address -or -not $email) { throw "All three values are needed." }
if ($email -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { throw "That doesn't look like an email address." }

Write-Host ""
Write-Host "The Impressum will show:"
Write-Host "  $name"
foreach ($line in $address.Split("|")) { Write-Host "  $($line.Trim())" }
Write-Host "  $email"
if ((Read-Host "Set these for $($Environments -join ', ')? (y/N)") -ne "y") { throw "Nothing changed." }

function Set-Secret([string]$Environment, [string]$Name, [string]$Value) {
    # --body, not a pipe: Windows PowerShell 5.1 adds a byte-order mark to piped text.
    gh secret set $Name --env $Environment --body $Value
    if ($LASTEXITCODE -ne 0) { throw "Setting $Name for $Environment failed." }
}

foreach ($environment in $Environments) {
    Set-Secret $environment "IMPRESSUM_NAME" $name
    Set-Secret $environment "IMPRESSUM_ADDRESS" $address
    Set-Secret $environment "IMPRESSUM_EMAIL" $email
    Write-Host "==> $environment : set" -ForegroundColor Cyan
}
Write-Host "Done. The next deploy shows them; until then the page says 'not configured'."
