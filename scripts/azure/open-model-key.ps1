# Writes the API key of the open model's vLLM server into the environment's Key Vault (M7, ADR-0033).
#
#   open-model-api-key   vLLM answers only requests with this key. Generated here; never printed.
#
# No value is printed, passed on a command line or written to git: the value goes to a temporary file
# that is deleted at once. Safe to run again: the key stays unless you pass -Rotate.
# The evaluation reads it into an environment variable without showing it (docs/runbooks/open-model.md).
#
# Afterwards: gh variable set GPU_ENABLED --env dev --body true (plus OPEN_MODEL and OPEN_MODEL_REVISION),
# then deploy.
# Needs: az login (owner of the subscription).

param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "prod")][string]$Environment,
    [Parameter(Mandatory = $true)][string]$NameSuffix,
    [switch]$Rotate
)

$ErrorActionPreference = "Stop"
$vault = "kv-belegfluss-$Environment-$NameSuffix"
$vaultId = az keyvault show --name $vault --query id --output tsv
if ($LASTEXITCODE -ne 0 -or -not $vaultId) { throw "Key Vault $vault not found: deploy once first." }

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

# Retries while a new role assignment takes effect. Only here may az fail quietly (see automation-secrets.ps1).
function Invoke-WithRetry([scriptblock]$Call, [string]$Failure) {
    $ErrorActionPreference = "Continue"
    for ($attempt = 1; $attempt -le 20; $attempt++) {
        $output = & $Call 2>$null
        if ($LASTEXITCODE -eq 0) { return $output }
        Start-Sleep -Seconds 15
    }
    throw $Failure
}

$existing = @(Invoke-WithRetry { az keyvault secret list --vault-name $vault --query "[].name" --output tsv } `
        "Reading $vault failed for 5 minutes. Check your role on it and run again.")
if (-not $Rotate -and $existing -contains "open-model-api-key") {
    Write-Host "==> open-model-api-key: kept"
    exit 0
}

$bytes = New-Object byte[] 48
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
$file = [System.IO.Path]::GetTempFileName()
try {
    $key = [Convert]::ToBase64String($bytes).TrimEnd("=").Replace("+", "-").Replace("/", "_")
    [System.IO.File]::WriteAllText($file, $key, (New-Object System.Text.UTF8Encoding($false)))
    Remove-Variable key
    Invoke-WithRetry { az keyvault secret set --vault-name $vault --name "open-model-api-key" --file $file --encoding utf-8 --output none } `
        "Writing open-model-api-key failed. Check your role on $vault and run again." | Out-Null
}
finally {
    Remove-Item $file -Force -ErrorAction SilentlyContinue
}
Write-Host "==> open-model-api-key: new key written" -ForegroundColor Cyan
