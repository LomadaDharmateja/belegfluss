# OWASP ASVS 5.0, Level 1: Belegfluss

- **Checked:** 2026-12-11 (M9a), against [ASVS 5.0.0](https://github.com/OWASP/ASVS/tree/master/5.0): all 70 Level 1
  requirements, from the official CSV.
- **Scope:** the web app, the API, the worker and their Azure setup (dev, as deployed, plus the code).
- **Evidence:** tests, files and checks named per row. The ZAP baseline scans are [below](#dast-owasp-zap-baseline).

| Result | Count |
|---|---:|
| ✅ pass | 43 |
| 🔧 fixed (M9a) | 5 |
| ⚠️ accepted | 3 |
| — n/a | 19 |
| **Total** | **70** |

**Accepted** (with reasons in the rows below and in [ADR-0039](../decisions/0039-network-exposure-accepted-until-paying-users.md)):
- the database's public endpoint and the validator's environment-wide reach (ADR-0039; ASVS Level 2 territory)
- the web app's content policy doesn't yet restrict scripts and connections (nonces needed; V3.4.3 is Level 2)


## V1 Encoding and Sanitization

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V1.2.1 | Output encoding for an HTTP response, HTML document, or XML document is relevant for the context required, such as encoding the relevant … | ✅ pass | No server-side HTML: the API returns JSON (Pydantic); React escapes everything it renders |
| V1.2.2 | When dynamically building URLs, untrusted data is encoded according to its context (e.g., URL encoding or base64url encoding for query … | ✅ pass | API URLs are built by `openapi-fetch` from path parameters; no user-supplied URL is rendered as a link |
| V1.2.3 | Output encoding or escaping is used when dynamically building JavaScript content (including JSON), to avoid changing the message or … | ✅ pass | JSON is serialised by Pydantic/FastAPI; no JavaScript is built from strings |
| V1.2.4 | Data selection or database queries (e.g., SQL, HQL, NoSQL, Cypher) use parameterized queries, ORMs, entity frameworks, or are otherwise … | ✅ pass | SQLAlchemy ORM and `text()` with bound parameters only; the RLS scope is a bound parameter too (`db.py`) |
| V1.2.5 | The application protects against OS command injection and that operating system calls use parameterized OS queries or use contextual … | ✅ pass | The app runs no OS commands (no `subprocess`/`os.system` in `apps/api/src`) |
| V1.3.1 | All untrusted HTML input from WYSIWYG editors or similar is sanitized using a well-known and secure HTML sanitization library or … | — n/a | No rich-text or HTML input |
| V1.3.2 | The application avoids the use of eval() or other dynamic code execution features such as Spring Expression Language (SpEL). Where there … | ✅ pass | No `eval`/`exec` in the API or the web app |
| V1.5.1 | The application configures XML parsers to use a restrictive configuration and that unsafe features such as resolving external entities … | 🔧 fixed (M9a) | Every XML parse uses `RESTRICTIVE_PARSER` (no entities, no DTD, no network). `reading/xr.py` used lxml's default (expands internal entities): `test_the_xr_intermediate_is_parsed_without_expanding_entities` |

## V2 Validation and Business Logic

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V2.1.1 | The application's documentation defines input validation rules for how to check the validity of data items against an expected … | ✅ pass | Input rules: Pydantic schemas (`schemas.py`, the OpenAPI contract), upload limits and file types (ARCHITECTURE §7) |
| V2.2.1 | Input is validated to enforce business or functional expectations for that input. This should either use positive validation against an … | ✅ pass | Allow-listed media types by magic bytes, size and page limits, typed and bounded fields (Pydantic) |
| V2.2.2 | The application is designed to enforce input validation at a trusted service layer. While client-side validation improves usability and … | ✅ pass | All validation in the API; the web's checks are only for usability |
| V2.3.1 | The application will only process business logic flows for the same user in the expected sequential step order and without skipping steps. | ✅ pass | Review → approve → export is enforced in the API (only approved documents are exported; `test_review_export.py`) |

## V3 Web Frontend Security

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V3.2.1 | Security controls are in place to prevent browsers from rendering content or functionality in HTTP responses in an incorrect context … | 🔧 fixed (M9a) | API: `X-Content-Type-Options: nosniff` and, for JSON, `default-src 'none'; frame-ancestors 'none'` (`test_security_headers.py`); files only as ZIP attachments |
| V3.2.2 | Content intended to be displayed as text, rather than rendered as HTML, is handled using safe rendering functions (such as … | ✅ pass | React text rendering; no `dangerouslySetInnerHTML` |
| V3.3.1 | Cookies have the 'Secure' attribute set, and if the '\__Host-' prefix is not used for the cookie name, the '__Secure-' prefix must be … | — n/a | No cookies (checked on dev); tokens live in `sessionStorage` |
| V3.4.1 | A Strict-Transport-Security header field is included on all responses to enforce an HTTP Strict Transport Security (HSTS) policy. A … | 🔧 fixed (M9a) | HSTS `max-age=31536000` on the web app and every API response; checked by `smoke-http.sh` after each deploy |
| V3.4.2 | The Cross-Origin Resource Sharing (CORS) Access-Control-Allow-Origin header field is a fixed value by the application, or if the Origin … | ✅ pass | CORS allows exactly the web app's origin (`BELEGFLUSS_CORS_ORIGINS`; checked by the smoke test) |
| V3.5.1 | Verify that, if the application does not rely on the CORS preflight mechanism to prevent disallowed cross-origin requests to use … | ✅ pass | Not cookie-based: every API call needs an `Authorization: Bearer` header, which a cross-site request can't add |
| V3.5.2 | Verify that, if the application relies on the CORS preflight mechanism to prevent disallowed cross-origin use of sensitive … | ✅ pass | The bearer header always triggers a CORS preflight; without it the API answers 401 |
| V3.5.3 | HTTP requests to sensitive functionality use appropriate HTTP methods such as POST, PUT, PATCH, or DELETE, and not methods defined by … | ✅ pass | Reads are GET; every change is POST/PUT/PATCH/DELETE (OpenAPI schema) |

## V4 API and Web Service

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V4.1.1 | Every HTTP response with a message body contains a Content-Type header field that matches the actual content of the response, including … | ✅ pass | `application/json` (UTF-8 by definition), `text/html; charset=utf-8`, `application/zip` (checked on dev) |
| V4.4.1 | WebSocket over TLS (WSS) is used for all WebSocket connections. | — n/a | No WebSockets |

## V5 File Handling

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V5.2.1 | The application will only accept files of a size which it can process without causing a loss of performance or a denial of service attack. | ✅ pass | 20 MiB per upload, 50 PDF pages, 3 pages to the AI, daily caps for email intake (`settings.py`) |
| V5.2.2 | When the application accepts a file, either on its own or within an archive such as a zip file, it checks if the file extension matches … | ✅ pass | The type comes from the file's first bytes (`uploads.detect_media_type`), not its name |
| V5.3.1 | Files uploaded or generated by untrusted input and stored in a public folder, are not executed as server-side program code when accessed … | ✅ pass | Originals live in Blob storage and are only ever sent as ZIP attachments |
| V5.3.2 | When the application creates file paths for file operations, instead of user-submitted filenames, it uses internally generated or … | ✅ pass | Blob names come from the organisation ID and the SHA-256 (`storage.original_name`); export file names are sanitised (path-traversal test in `test_review_export.py`) |

## V6 Authentication

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V6.1.1 | Application documentation defines how controls such as rate limiting, anti-automation, and adaptive response, are used to defend against … | ✅ pass | Sign-in is delegated to Microsoft Entra External ID with email one-time codes (`scripts/azure/entra-signin.ps1`); its throttling is Microsoft's |
| V6.2.1 | User set passwords are at least 8 characters in length although a minimum of 15 characters is strongly recommended. | — n/a | No passwords: email one-time codes (Entra External ID) |
| V6.2.2 | Users can change their password. | — n/a | No passwords |
| V6.2.3 | Password change functionality requires the user's current and new password. | — n/a | No passwords |
| V6.2.4 | Passwords submitted during account registration or password change are checked against an available set of, at least, the top 3000 … | — n/a | No passwords |
| V6.2.5 | Passwords of any composition can be used, without rules limiting the type of characters permitted. There must be no requirement for a … | — n/a | No passwords |
| V6.2.6 | Password input fields use type=password to mask the entry. Applications may allow the user to temporarily view the entire masked … | — n/a | No password fields |
| V6.2.7 | "paste" functionality, browser password helpers, and external password managers are permitted. | — n/a | No passwords |
| V6.2.8 | The application verifies the user's password exactly as received from the user, without any modifications such as truncation or case … | — n/a | No passwords |
| V6.3.1 | Controls to prevent attacks such as credential stuffing and password brute force are implemented according to the application's security … | ⚠️ accepted | Brute-force protection of the one-time codes is Entra External ID's own; not tested by us |
| V6.3.2 | Default user accounts (e.g., "root", "admin", or "sa") are not present in the application or are disabled. | ✅ pass | No default accounts: database password sign-in off, no AKS local accounts, no admin user in the app |
| V6.4.1 | System generated initial passwords or activation codes are securely randomly generated, follow the existing password policy, and expire … | — n/a | One-time codes are Entra's; the app issues no initial passwords |
| V6.4.2 | Password hints or knowledge-based authentication (so-called "secret questions") are not present. | — n/a | No hints or secret questions |

## V7 Session Management

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V7.2.1 | The application performs all session token verification using a trusted, backend service. | ✅ pass | Every request's token is verified in the API (`auth.TokenVerifier`) |
| V7.2.2 | The application uses either self-contained or reference tokens that are dynamically generated for session management, i.e. not using … | ✅ pass | Entra-issued tokens per sign-in; no static user keys (the n8n key is service-to-service) |
| V7.2.3 | If reference tokens are used to represent user sessions, they are unique and generated using a cryptographically secure pseudo-random … | — n/a | Self-contained tokens; the app's own link tokens have 128 random bits (`secrets.token_urlsafe(16)`) |
| V7.2.4 | The application generates a new session token on user authentication, including re-authentication, and terminates the current session token. | ✅ pass | MSAL gets fresh tokens at every sign-in; sign-out ends the Entra session |
| V7.4.1 | When session termination is triggered (such as logout or expiration), the application disallows any further use of the session. For … | ⚠️ accepted | Sign-out clears the browser's tokens (`logoutRedirect`, `sessionStorage`), but an issued access token stays valid until it expires (Entra's default lifetime); there is no revocation list for self-contained tokens |
| V7.4.2 | The application terminates all active sessions when a user account is disabled or deleted (such as an employee leaving the company). | ⚠️ accepted | Deleting an account deletes its data at once and queues the Entra account for deletion (owner's script, within 30 days). Until the token expires it could only create a new, empty account |

## V8 Authorization

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V8.1.1 | Authorization documentation defines rules for restricting function-level and data-specific access based on consumer permissions and … | ✅ pass | [ADR-0013](../decisions/0013-tenancy-org-scoped-routes.md) (membership, 404) and [ADR-0038](../decisions/0038-row-level-security-fail-closed.md) (row-level security) |
| V8.2.1 | The application ensures that function-level access is restricted to consumers with explicit permissions. | ✅ pass | `require_membership` on every organisation route; `test_every_organisation_route_answers_404_to_a_non_member` reads all routes from the schema |
| V8.2.2 | The application ensures that data-specific access is restricted to consumers with explicit permissions to specific data items to … | ✅ pass | Membership plus forced row-level security: another organisation's rows don't exist for the request (`test_rls.py`, `test_tenant_isolation.py`) |
| V8.3.1 | The application enforces authorization rules at a trusted service layer and doesn't rely on controls that an untrusted consumer could … | ✅ pass | Enforced in the API and in the database, never in the browser |

## V9 Self-contained Tokens

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V9.1.1 | Self-contained tokens are validated using their digital signature or MAC to protect against tampering before accepting the token's contents. | ✅ pass | RS256 signature checked against the tenant's keys (`auth.py`) |
| V9.1.2 | Only algorithms on an allowlist can be used to create and verify self-contained tokens, for a given context. The allowlist must include … | ✅ pass | `ALGORITHMS = ["RS256"]`; `none` and HMAC aren't accepted |
| V9.1.3 | Key material that is used to validate self-contained tokens is from trusted pre-configured sources for the token issuer, preventing … | ✅ pass | Keys only from the configured JWKS URL of the tenant; `jku`/`x5u`/`jwk` headers are ignored |
| V9.2.1 | Verify that, if a validity time span is present in the token data, the token and its content are accepted only if the verification time … | ✅ pass | `exp` is required and checked (PyJWT `require`), as are issuer and audience |

## V10 OAuth and OIDC

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V10.4.1 | The authorization server validates redirect URIs based on a client-specific allowlist of pre-registered URIs using exact string comparison. | ✅ pass | Entra checks redirect addresses against the registered list (exact URIs set by `entra-signin.ps1`) |
| V10.4.2 | Verify that, if the authorization server returns the authorization code in the authorization response, it can be used only once for a … | — n/a | Authorization-server behaviour: Entra External ID |
| V10.4.3 | The authorization code is short-lived. The maximum lifetime can be up to 10 minutes for L1 and L2 applications and up to 1 minute for L3 … | — n/a | Authorization-server behaviour: Entra External ID |
| V10.4.4 | For a given client, the authorization server only allows the usage of grants that this client needs to use. Note that the grants 'token' … | ✅ pass | The web app may only use the authorization code flow with PKCE; implicit grant off (`entra-signin.ps1`) |
| V10.4.5 | The authorization server mitigates refresh token replay attacks for public clients, preferably using sender-constrained refresh tokens, … | — n/a | Authorization-server behaviour: Entra External ID |

## V11 Cryptography

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V11.3.1 | Insecure block modes (e.g., ECB) and weak padding schemes (e.g., PKCS#1 v1.5) are not used. | — n/a | No own encryption; Azure encrypts storage and the database at rest, TLS in transit |
| V11.3.2 | Only approved ciphers and modes such as AES with GCM are used. | — n/a | No own encryption |
| V11.4.1 | Only approved hash functions are used for general cryptographic use cases, including digital signatures, HMAC, KDF, and random bit … | ✅ pass | SHA-256 for file identity and stored token hashes; no MD5 or SHA-1 |

## V12 Secure Communication

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V12.1.1 | Only the latest recommended versions of the TLS protocol are enabled, such as TLS 1.2 and TLS 1.3. The latest version of the TLS … | ✅ pass | TLS 1.2 and 1.3 only: 1.0 and 1.1 refused (checked on dev with `openssl s_client`) |
| V12.2.1 | TLS is used for all connectivity between a client and external facing, HTTP-based services, and does not fall back to insecure or … | ✅ pass | HTTPS only: plain HTTP answers 301 to HTTPS (dev); the database requires TLS |
| V12.2.2 | External facing services use publicly trusted TLS certificates. | ✅ pass | Azure-managed, publicly trusted certificates |

## V13 Configuration

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V13.4.1 | The application is deployed either without any source control metadata, including the .git or .svn folders, or in a way that these … | ✅ pass | No `.git` in any image: `.dockerignore` for the web, explicit `COPY` lists for the API and the validator |

## V14 Data Protection

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V14.2.1 | Sensitive data is only sent to the server in the HTTP message body or header fields, and that the URL and query string do not contain … | ✅ pass | Tokens in the `Authorization` header; link tokens in the URL fragment, POSTed in the body (ADR-0032) |
| V14.3.1 | Authenticated data is cleared from client storage, such as the browser DOM, after the client or session is terminated. The … | ✅ pass | Tokens in `sessionStorage`, cleared on sign-out and when the tab closes |

## V15 Secure Coding and Architecture

| ID | Requirement (shortened) | Result | Evidence |
|---|---|---|---|
| V15.1.1 | Application documentation defines risk based remediation time frames for 3rd party component versions with vulnerabilities and for … | 🔧 fixed (M9a) | Remediation time frames in [SECURITY.md](../../SECURITY.md) |
| V15.2.1 | The application only contains components which have not breached the documented update and remediation time frames. | 🔧 fixed (M9a) | Dependabot's backlog applied or closed with reasons; Trivy blocks releases with fixable HIGH/CRITICAL |
| V15.3.1 | The application only returns the required subset of fields from a data object. For example, it should not return an entire data object, … | ✅ pass | Pydantic response models return declared fields only; the OpenAPI contract test |

## DAST: OWASP ZAP baseline

`.github/workflows/dast.yml`: passive scans of dev's web app and API, weekly and by hand (pinned image).

| Run | Result |
|---|---|
| 48828853017 (2026-12-11, before the M9a fixes were deployed) | **No FAIL.** Web: no CSP (Medium), no HSTS, cross-origin isolation headers (Low). API: every Medium was on `/docs` (no CSP, no anti-framing header, Swagger UI from a CDN without integrity), plus no HSTS and no `nosniff` |
| AFTER_RUN | AFTER_RESULT |

**What M9a changed because of it:**
- HSTS and `nosniff` everywhere
- the API docs off outside local development
- `Cache-Control: no-store` on API answers
- a first web content policy

**Left as Low or informational:** the cross-origin isolation headers (COOP/COEP/CORP), which belong to Level 2 and
need a browser check.

