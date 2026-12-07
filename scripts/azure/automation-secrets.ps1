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
# Every az call checks $LASTEXITCODE: a failed call prints an error but doesn't stop the script.
# Queries contain no ( ) or |: az is a .cmd file on Windows, and cmd.exe misreads them.
$vault = "kv-belegfluss-$Environment-$NameSuffix"
$vaultId = az keyvault show --name $vault --query id --output tsv
if ($LASTEXITCODE -ne 0 -or -not $vaultId) {
    throw "Key Vault $vault not found: deploy once first (infra/environment/automation.tf)."
}

# Writing secrets needs a data role on the vault. The owner grants it to themselves, on this vault only.
$me = az ad signed-in-user show --query id --output tsv
if ($LASTEXITCODE -ne 0 -or -not $me) { throw "Could not read your user ID (az ad signed-in-user show)." }
$roles = az role assignment list --assignee $me --scope $vaultId --role "Key Vault Secrets Officer" --query "[].id" --output tsv
if ($LASTEXITCODE -ne 0) { throw "Could not read your roles on $vault." }
if (-not $roles) {
    Write-Host "==> Granting you 'Key Vault Secrets Officer' on $vault (takes up to a few minutes to apply)" -ForegroundColor Cyan
    az role assignment create --assignee-object-id $me --assignee-principal-type User --scope $vaultId `
        --role "Key Vault Secrets Officer" --output none
    if ($LASTEXITCODE -ne 0) { throw "Granting the role on $vault failed." }
}

function New-Key {
    $bytes = New-Object byte[] 48
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

# Retries while a new role assignment takes effect (a few minutes). Only here may az fail quietly:
# with "Stop", Windows PowerShell 5.1 stops at the first line az writes to stderr, even with 2>$null.
function Invoke-WithRetry([scriptblock]$Call, [string]$Failure) {
    $ErrorActionPreference = "Continue"
    for ($attempt = 1; $attempt -le 20; $attempt++) {
        $output = & $Call 2>$null
        if ($LASTEXITCODE -eq 0) { return $output }
        Start-Sleep -Seconds 15
    }
    throw $Failure
}

# The names of the secrets that exist (names only, never values).
$existing = @(Invoke-WithRetry { az keyvault secret list --vault-name $vault --query "[].name" --output tsv } `
        "Reading $vault failed for 5 minutes. Check your role on it and run again.")

function Set-Secret([string]$Name, [string]$Value) {
    $file = [System.IO.Path]::GetTempFileName()
    try {
        [System.IO.File]::WriteAllText($file, $Value, (New-Object System.Text.UTF8Encoding($false)))
        Invoke-WithRetry { az keyvault secret set --vault-name $vault --name $Name --file $file --encoding utf-8 --output none } `
            "Writing $Name failed. Check your role on $vault and run again." | Out-Null
    }
    finally {
        Remove-Item $file -Force -ErrorAction SilentlyContinue
    }
}

if ($RotateAutomationKey -or $existing -notcontains "automation-api-key") {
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
} elseif ($existing -notcontains "mailgun-signing-key") {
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
