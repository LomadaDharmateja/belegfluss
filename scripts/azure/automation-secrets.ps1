# Writes the two keys for invoices by email into the environment's Key Vault (M6a, ADR-0030/0031).
#
#   automation-api-key   n8n sends it to the API (/automation/*). Generated here; nobody ever sees it.
#   mailgun-signing-key  Mailgun's "HTTP webhook signing key" (Mailgun → Settings → API Security).
#                        dev: a generated test key (dev never receives real mail; simulated emails are
#                        signed with it). prod: asked for with -SetMailgunKey; until then a generated
#                        placeholder, so every post is refused.
#
# No value is printed, passed on a command line or written to git: values go to a temporary file that
# is deleted at once. Run it yourself, in your own terminal. Safe to run again: existing keys stay
# unless you pass -RotateAutomationKey or -SetMailgunKey. Container Apps picks up new values within
# 30 minutes (or at the next deploy).
#
# Afterwards, once per environment: gh variable set AUTOMATION_ENABLED --env <env> --body true
# (and INBOUND_MAIL_DOMAIN when there is a mail domain), then deploy. See docs/runbooks/inbound-email.md.
# Needs: az login (owner of the subscription).

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$NameSuffix,
    [switch]$SetMailgunKey,
    [switch]$RotateAutomationKey
)

$ErrorActionPreference = "Stop"
$vault = "kv-belegfluss-$Environment-$NameSuffix"
$vaultId = az keyvault show --name $vault --query id --output tsv
if (-not $vaultId) { throw "Key Vault $vault not found: deploy once first (infra/environment/automation.tf)." }

# Writing secrets needs a data role on the vault. The owner grants it to themselves, on this vault only.
$me = az ad signed-in-user show --query id --output tsv
$hasRole = az role assignment list --assignee $me --scope $vaultId --role "Key Vault Secrets Officer" --query "length(@)" --output tsv
if ($hasRole -eq "0") {
    Write-Host "==> Granting you 'Key Vault Secrets Officer' on $vault (takes up to a few minutes to apply)" -ForegroundColor Cyan
    az role assignment create --assignee-object-id $me --assignee-principal-type User --scope $vaultId `
        --role "Key Vault Secrets Officer" --output none
}

function New-Key {
    $bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

function Test-Secret([string]$Name) {
    $found = az keyvault secret list --vault-name $vault --query "[?name=='$Name'] | length(@)" --output tsv
    return $found -ne "0"
}

function Set-Secret([string]$Name, [string]$Value) {
    $file = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($file, $Value, (New-Object System.Text.UTF8Encoding($false)))
        for ($attempt = 1; $attempt -le 10; $attempt++) { # a new role assignment takes a moment
            az keyvault secret set --vault-name $vault --name $Name --file $file --encoding utf-8 --output none 2>$null
            if ($LASTEXITCODE -eq 0) { return }
            Start-Sleep -Seconds 15
        }
        throw "Writing $Name failed. Check your role on $vault and run again."
    }
    finally {
        Remove-Item $file -Force -ErrorAction SilentlyContinue
    }
}

if ($RotateAutomationKey -or -not (Test-Secret "automation-api-key")) {
    Set-Secret "automation-api-key" (New-Key)
    Write-Host "==> automation-api-key: new key written" -ForegroundColor Cyan
} else {
    Write-Host "==> automation-api-key: kept"
}

if ($SetMailgunKey) {
    $secure = Read-Host "Mailgun HTTP webhook signing key (input hidden)" -AsSecureString
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
    if ($plain.Trim().Length -lt 24) { throw "That is too short for a Mailgun signing key. Nothing changed." }
    Set-Secret "mailgun-signing-key" $plain.Trim()
    Remove-Variable plain
    Write-Host "==> mailgun-signing-key: Mailgun's key written" -ForegroundColor Cyan
} elseif (-not (Test-Secret "mailgun-signing-key")) {
    Set-Secret "mailgun-signing-key" (New-Key)
    if ($Environment -eq "dev") {
        Write-Host "==> mailgun-signing-key: test key written (signs simulated emails on dev)" -ForegroundColor Cyan
    } else {
        Write-Host "==> mailgun-signing-key: placeholder written; every post is refused until you run this" `
            "again with -SetMailgunKey after creating the Mailgun account" -ForegroundColor Yellow
    }
} else {
    Write-Host "==> mailgun-signing-key: kept"
}

Write-Host ""
Write-Host "Next: gh variable set AUTOMATION_ENABLED --env $Environment --body true   (then deploy)"
