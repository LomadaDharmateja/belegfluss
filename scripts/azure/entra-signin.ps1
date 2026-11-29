# Sets up Belegfluss sign-in in an Entra External ID tenant (ADR-0003), the same way the portal steps in
# docs/setup/entra-external-id.md (steps 4-6) set up dev:
# - belegfluss-api: scope access_as_user (admin consent only), version-2 access tokens
# - belegfluss-web: single-page app, no secret, sign-in redirects only to -RedirectUris
# - admin consent for the web app (customers can't consent themselves in external tenants)
# - user flow SignUpSignIn: email one-time code, collects the display name only, linked to belegfluss-web
# Safe to run again: existing objects are found by name and brought to this state (run it again with the
# prod address once it exists). Needs: az login as the tenant's creator; the CLI then gets a Microsoft Graph
# token for the external tenant without another sign-in. Prints only public IDs.

param(
    [Parameter(Mandatory = $true)][string]$TenantId,
    [string[]]$RedirectUris = @()   # e.g. https://web.<default domain>; none until the address exists
)

$ErrorActionPreference = "Stop"
$graph = "https://graph.microsoft.com/v1.0"
$graphAppId = "00000003-0000-0000-c000-000000000000"   # Microsoft Graph
$userRead = "e1fe6dd8-ba31-4d61-89e7-88639da4683d"     # Graph User.Read, the portal's default (as in dev)

$token = az account get-access-token --tenant $TenantId --resource-type ms-graph --query accessToken -o tsv
if ($LASTEXITCODE -ne 0 -or -not $token) { throw "No Graph token for the tenant: az login --tenant $TenantId --allow-no-subscriptions" }
$headers = @{ Authorization = "Bearer $token" }

function Invoke-Graph([string]$Method, [string]$Path, $Body = $null) {
    $request = @{ Method = $Method; Uri = "$graph/$Path"; Headers = $headers }
    if ($null -ne $Body) {
        $request.Body = [Text.Encoding]::UTF8.GetBytes(($Body | ConvertTo-Json -Depth 10 -Compress))
        $request.ContentType = "application/json"
    }
    Invoke-RestMethod @request
}

function Find-First([string]$Path) {
    $found = Invoke-Graph GET $Path
    if ($found.value.Count -gt 1) { throw "More than one match for $Path" }
    return $found.value | Select-Object -First 1
}

function Get-Application([string]$Name) {
    $app = Find-First "applications?`$filter=displayName eq '$Name'"
    if (-not $app) {
        Write-Host "==> Registering $Name" -ForegroundColor Cyan
        $app = Invoke-Graph POST "applications" @{ displayName = $Name; signInAudience = "AzureADMyOrg" }
    }
    return $app
}

function Get-ServicePrincipal([string]$AppId) {
    $sp = Find-First "servicePrincipals?`$filter=appId eq '$AppId'"
    if (-not $sp) { $sp = Invoke-Graph POST "servicePrincipals" @{ appId = $AppId } }
    return $sp
}

function Set-AdminConsent([string]$ClientId, [string]$ResourceId, [string]$Scope) {
    $grant = Find-First "oauth2PermissionGrants?`$filter=clientId eq '$ClientId' and resourceId eq '$ResourceId'"
    if (-not $grant) {
        Invoke-Graph POST "oauth2PermissionGrants" @{
            clientId = $ClientId; consentType = "AllPrincipals"; resourceId = $ResourceId; scope = $Scope
        } | Out-Null
    } elseif ($grant.scope.Trim() -ne $Scope) {
        Invoke-Graph PATCH "oauth2PermissionGrants/$($grant.id)" @{ scope = $Scope } | Out-Null
    }
}

# --- The API ---
$api = Get-Application "belegfluss-api"
$scope = $api.api.oauth2PermissionScopes | Where-Object { $_.value -eq "access_as_user" }
$scopeId = if ($scope) { $scope.id } else { [guid]::NewGuid().ToString() }
Write-Host "==> belegfluss-api: scope access_as_user, version-2 tokens" -ForegroundColor Cyan
Invoke-Graph PATCH "applications/$($api.id)" @{
    identifierUris = @("api://$($api.appId)")
    api            = @{
        requestedAccessTokenVersion = 2
        oauth2PermissionScopes      = @(@{
                id                      = $scopeId
                value                   = "access_as_user"
                type                    = "Admin"
                isEnabled               = $true
                adminConsentDisplayName = "Access Belegfluss"
                adminConsentDescription = "Allows the Belegfluss web app to call the Belegfluss API for the signed-in user."
            })
    }
} | Out-Null
$apiSp = Get-ServicePrincipal $api.appId

# --- The web app: authorization code with PKCE, no secret, no implicit grant ---
$web = Get-Application "belegfluss-web"
Write-Host "==> belegfluss-web: single-page app, redirects: $(if ($RedirectUris) { $RedirectUris -join ', ' } else { 'none yet' })" -ForegroundColor Cyan
Invoke-Graph PATCH "applications/$($web.id)" @{
    spa                    = @{ redirectUris = @($RedirectUris) }
    web                    = @{ implicitGrantSettings = @{ enableAccessTokenIssuance = $false; enableIdTokenIssuance = $false } }
    api                    = @{ requestedAccessTokenVersion = 2 }
    requiredResourceAccess = @(
        @{ resourceAppId = $api.appId; resourceAccess = @(@{ id = $scopeId; type = "Scope" }) },
        @{ resourceAppId = $graphAppId; resourceAccess = @(@{ id = $userRead; type = "Scope" }) }
    )
} | Out-Null
$webSp = Get-ServicePrincipal $web.appId
$graphSp = Find-First "servicePrincipals?`$filter=appId eq '$graphAppId'"

Write-Host "==> Admin consent for belegfluss-web" -ForegroundColor Cyan
Set-AdminConsent $webSp.id $apiSp.id "access_as_user"
Set-AdminConsent $webSp.id $graphSp.id "User.Read"

# --- User flow: sign-up and sign-in with an email one-time code ---
$flow = (Invoke-Graph GET "identity/authenticationEventsFlows").value | Where-Object { $_.displayName -eq "SignUpSignIn" }
if (-not $flow) {
    Write-Host "==> User flow SignUpSignIn (email one-time code, display name only)" -ForegroundColor Cyan
    $flow = Invoke-Graph POST "identity/authenticationEventsFlows" @{
        "@odata.type"                   = "#microsoft.graph.externalUsersSelfServiceSignUpEventsFlow"
        displayName                     = "SignUpSignIn"
        onInteractiveAuthFlowStart      = @{
            "@odata.type"   = "#microsoft.graph.onInteractiveAuthFlowStartExternalUsersSelfServiceSignUp"
            isSignUpAllowed = $true
        }
        onAuthenticationMethodLoadStart = @{
            "@odata.type"     = "#microsoft.graph.onAuthenticationMethodLoadStartExternalUsersSelfServiceSignUp"
            identityProviders = @(@{ id = "EmailOtpSignup-OAUTH" })
        }
        onAttributeCollection           = @{
            "@odata.type"           = "#microsoft.graph.onAttributeCollectionExternalUsersSelfServiceSignUp"
            attributes              = @(
                @{ id = "email"; displayName = "Email Address"; userFlowAttributeType = "builtIn"; dataType = "string" },
                @{ id = "displayName"; displayName = "Display Name"; userFlowAttributeType = "builtIn"; dataType = "string" }
            )
            attributeCollectionPage = @{
                views = @(@{
                        inputs = @(
                            @{ attribute = "email"; label = "Email Address"; inputType = "text"; hidden = $true; editable = $false; writeToDirectory = $true; required = $true },
                            @{ attribute = "displayName"; label = "Display Name"; inputType = "text"; hidden = $false; editable = $true; writeToDirectory = $true; required = $false }
                        )
                    })
            }
        }
    }
}
$linked = (Invoke-Graph GET "identity/authenticationEventsFlows/$($flow.id)/conditions/applications/includeApplications").value
if (-not ($linked | Where-Object { $_.appId -eq $web.appId })) {
    Write-Host "==> Linking belegfluss-web to SignUpSignIn" -ForegroundColor Cyan
    Invoke-Graph POST "identity/authenticationEventsFlows/$($flow.id)/conditions/applications/includeApplications" @{
        "@odata.type" = "#microsoft.graph.authenticationConditionApplication"
        appId         = $web.appId
    } | Out-Null
}

Write-Host "Sign-in is set up." -ForegroundColor Green
[ordered]@{ tenantId = $TenantId; apiClientId = $api.appId; webClientId = $web.appId; userFlow = $flow.displayName } | ConvertTo-Json
