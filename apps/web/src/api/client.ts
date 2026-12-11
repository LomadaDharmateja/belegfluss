import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

// Types generated from the API's OpenAPI contract (ADR-0011). Regenerate with `pnpm gen:api`.
export type DocumentOut = components["schemas"]["DocumentOut"];
export type DocumentDetailOut = components["schemas"]["DocumentDetailOut"];
export type InvoiceOut = components["schemas"]["InvoiceOut"];
export type InvoiceModel = components["schemas"]["InvoiceModel"];
export type FindingOut = components["schemas"]["FindingOut"];
export type InvoiceCorrection = components["schemas"]["InvoiceCorrection"];
export type UploadResult = components["schemas"]["UploadResult"];
export type ErrorBody = components["schemas"]["ErrorBody"];
export type MeOut = components["schemas"]["MeOut"];
export type InboundStatusOut = components["schemas"]["InboundStatusOut"];
export type EmailStatusOut = components["schemas"]["EmailStatusOut"];
export type ExportLinkInfoOut = components["schemas"]["ExportLinkInfoOut"];
export type RetentionOut = components["schemas"]["RetentionOut"];
export type ActivityOut = components["schemas"]["ActivityOut"];
export type ActivityEventOut = components["schemas"]["ActivityEventOut"];
export type EmailKind = "notes" | "accountant";
export type ApiClient = ReturnType<typeof createClient<paths>>;

export function createApiClient(baseUrl: string, getAccessToken: () => Promise<string>): ApiClient {
  const client = createClient<paths>({ baseUrl });
  const auth: Middleware = {
    async onRequest({ request }) {
      request.headers.set("Authorization", `Bearer ${await getAccessToken()}`);
      return request;
    },
  };
  client.use(auth);
  return client;
}

export type UploadOutcome =
  | { kind: "added"; document: DocumentOut }
  | { kind: "duplicate"; document: DocumentOut }
  | { kind: "error"; code: string };

export async function uploadDocument(
  client: ApiClient,
  orgId: string,
  file: File,
): Promise<UploadOutcome> {
  try {
    const { data, error } = await client.POST("/orgs/{org_id}/documents", {
      params: { path: { org_id: orgId } },
      // The contract types a binary part as string; the serializer sends the real File.
      body: { file: file as unknown as string },
      bodySerializer: () => {
        const form = new FormData();
        form.append("file", file);
        return form;
      },
    });
    if (data) {
      return data.duplicate
        ? { kind: "duplicate", document: data.document }
        : { kind: "added", document: data.document };
    }
    return { kind: "error", code: (error as ErrorBody | undefined)?.code ?? "generic" };
  } catch {
    return { kind: "error", code: "network" };
  }
}

/** Result of a change to a document: the new detail, or a stable error code to translate. */
export type DetailOutcome = { ok: true; detail: DocumentDetailOut } | { ok: false; code: string };

function errorCode(error: unknown): string {
  const code = (error as ErrorBody | undefined)?.code;
  return typeof code === "string" ? code : "generic";
}

export async function correctInvoice(
  client: ApiClient,
  orgId: string,
  documentId: string,
  correction: InvoiceCorrection,
): Promise<DetailOutcome> {
  try {
    const { data, error } = await client.PATCH("/orgs/{org_id}/documents/{document_id}/invoice", {
      params: { path: { org_id: orgId, document_id: documentId } },
      body: correction,
    });
    return data ? { ok: true, detail: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

export async function approveDocument(
  client: ApiClient,
  orgId: string,
  documentId: string,
  acknowledgeErrors: boolean,
): Promise<DetailOutcome> {
  try {
    const { data, error } = await client.POST("/orgs/{org_id}/documents/{document_id}/approve", {
      params: { path: { org_id: orgId, document_id: documentId } },
      body: { acknowledge_errors: acknowledgeErrors },
    });
    return data ? { ok: true, detail: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

export async function reopenDocument(
  client: ApiClient,
  orgId: string,
  documentId: string,
): Promise<DetailOutcome> {
  try {
    const { data, error } = await client.POST("/orgs/{org_id}/documents/{document_id}/reopen", {
      params: { path: { org_id: orgId, document_id: documentId } },
    });
    return data ? { ok: true, detail: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

export async function downloadExport(
  client: ApiClient,
  orgId: string,
  period: { from?: string; to?: string },
  lang: "de" | "en",
): Promise<{ ok: true; zip: Blob } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.GET("/orgs/{org_id}/export", {
      params: {
        path: { org_id: orgId },
        query: { from: period.from || undefined, to: period.to || undefined, lang },
      },
      parseAs: "blob",
    });
    return data ? { ok: true, zip: data as Blob } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Result of an account action: done, or a stable error code to translate (M5b). */
export type ActionOutcome = { ok: true } | { ok: false; code: string };

async function outcome(call: Promise<{ error?: unknown; response: Response }>): Promise<ActionOutcome> {
  try {
    const { error, response } = await call;
    return response.ok ? { ok: true } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

export function acceptTerms(client: ApiClient, version: string): Promise<ActionOutcome> {
  return outcome(client.POST("/me/terms", { body: { version } }));
}

export function setResearchConsent(
  client: ApiClient,
  granted: boolean,
  version: string,
): Promise<ActionOutcome> {
  return outcome(client.PUT("/me/research-consent", { body: { granted, version } }));
}

export async function downloadMyData(
  client: ApiClient,
): Promise<{ ok: true; zip: Blob } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.GET("/me/export", { parseAs: "blob" });
    return data ? { ok: true, zip: data as Blob } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Deletes the account and all its data, at once and for good. */
export function deleteMyAccount(client: ApiClient): Promise<ActionOutcome> {
  return outcome(client.DELETE("/me", { body: { confirm: "DELETE" } }));
}

/** Deletes one document and its file, at once and for good (M5c, ADR-0028). */
export function deleteDocument(client: ApiClient, orgId: string, documentId: string): Promise<ActionOutcome> {
  return outcome(
    client.DELETE("/orgs/{org_id}/documents/{document_id}", {
      params: { path: { org_id: orgId, document_id: documentId } },
    }),
  );
}

/** The organisation's email inbox (M6a, ADR-0031): on or off, and the last emails' counts. */
export async function fetchInbound(
  client: ApiClient,
  orgId: string,
): Promise<{ ok: true; status: InboundStatusOut } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.GET("/orgs/{org_id}/inbound", { params: { path: { org_id: orgId } } });
    return data ? { ok: true, status: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Turns the inbox on with a new address, or replaces it. The address is returned only here. */
export async function issueInboundAddress(
  client: ApiClient,
  orgId: string,
): Promise<{ ok: true; address: string } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.POST("/orgs/{org_id}/inbound/address", {
      params: { path: { org_id: orgId } },
    });
    return data ? { ok: true, address: data.address } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Turns the inbox off: the address stops working at once. */
export function turnOffInbound(client: ApiClient, orgId: string): Promise<ActionOutcome> {
  return outcome(client.DELETE("/orgs/{org_id}/inbound/address", { params: { path: { org_id: orgId } } }));
}

/** Settings → Email notifications and Accountant (M6b, ADR-0032). */
export async function fetchEmailStatus(
  client: ApiClient,
  orgId: string,
): Promise<{ ok: true; status: EmailStatusOut } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.GET("/orgs/{org_id}/email", { params: { path: { org_id: orgId } } });
    return data ? { ok: true, status: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Sets or changes an address; the server sends it a confirmation link (double opt-in). */
export function setEmailAddress(
  client: ApiClient,
  orgId: string,
  kind: EmailKind,
  address: string,
  language: "de" | "en",
): Promise<ActionOutcome> {
  return outcome(
    client.PUT("/orgs/{org_id}/email/{kind}", {
      params: { path: { org_id: orgId, kind } },
      body: { address, language },
    }),
  );
}

/** Stops these emails; for the accountant, open download links stop working at once. */
export function turnOffEmail(client: ApiClient, orgId: string, kind: EmailKind): Promise<ActionOutcome> {
  return outcome(client.DELETE("/orgs/{org_id}/email/{kind}", { params: { path: { org_id: orgId, kind } } }));
}

// --- Pages behind links in emails: no sign-in; the token is the key (M6b, ADR-0032) ---

/** A client without sign-in, for the pages that links in Belegfluss emails open. */
export function createPublicClient(baseUrl: string): ApiClient {
  return createClient<paths>({ baseUrl });
}

/**
 * The token from a link's fragment ("#..."). Browsers never send the fragment to a server, and the
 * token goes to the API in a request body, so it doesn't appear in any request log.
 */
export function tokenFromHash(hash: string): string | null {
  const token = hash.replace(/^#/, "");
  return /^[A-Za-z0-9_-]{16,64}$/.test(token) ? token : null;
}

export function confirmEmail(client: ApiClient, token: string): Promise<ActionOutcome> {
  return outcome(client.POST("/public/email/confirm", { body: { token } }));
}

export function stopEmails(client: ApiClient, token: string): Promise<ActionOutcome> {
  return outcome(client.POST("/public/email/stop", { body: { token } }));
}

export async function fetchExportLink(
  client: ApiClient,
  token: string,
): Promise<{ ok: true; info: ExportLinkInfoOut } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.POST("/public/exports/info", { body: { token } });
    return data ? { ok: true, info: data } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

export async function downloadByLink(
  client: ApiClient,
  token: string,
): Promise<{ ok: true; zip: Blob } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.POST("/public/exports/download", { body: { token }, parseAs: "blob" });
    return data ? { ok: true, zip: data as Blob } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** The signed-in user's organisation, or that they must accept the current terms first (M5b). */
export type Organisation = { kind: "org"; orgId: string } | { kind: "terms"; version: string } | { kind: "error" };

/** Asked once per page; polling then asks only for the documents (M5c). */
export async function fetchOrganisation(client: ApiClient): Promise<Organisation> {
  try {
    const { data } = await client.GET("/me");
    if (!data) return { kind: "error" };
    if (!data.terms_accepted) return { kind: "terms", version: data.terms_version };
    const orgId = data.organizations[0]?.id;
    return orgId ? { kind: "org", orgId } : { kind: "error" };
  } catch {
    return { kind: "error" };
  }
}

// --- The organisation's settings and record (M9b) ---

export async function fetchRetention(
  client: ApiClient,
  orgId: string,
): Promise<{ ok: true; months: number | null } | { ok: false; code: string }> {
  try {
    const { data, error } = await client.GET("/orgs/{org_id}/retention", { params: { path: { org_id: orgId } } });
    return data ? { ok: true, months: data.months } : { ok: false, code: errorCode(error) };
  } catch {
    return { ok: false, code: "network" };
  }
}

/** Off (null), or 3, 6, 12 or 24 months: older documents are then deleted by the sweep. */
export function saveRetention(client: ApiClient, orgId: string, months: 3 | 6 | 12 | 24 | null): Promise<ActionOutcome> {
  return outcome(
    client.PUT("/orgs/{org_id}/retention", { params: { path: { org_id: orgId } }, body: { months } }),
  );
}

/** The organisation's audit events, newest first; `before` is the previous page's `next_before`. */
export async function fetchActivity(client: ApiClient, orgId: string, before?: string): Promise<ActivityOut | null> {
  try {
    const { data } = await client.GET("/orgs/{org_id}/activity", {
      params: { path: { org_id: orgId }, query: before ? { before } : {} },
    });
    return data ?? null;
  } catch {
    return null;
  }
}

