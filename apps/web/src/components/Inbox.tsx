"use client";

import { useMsal } from "@azure/msal-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import {
  acceptTerms,
  downloadExport,
  fetchOrganisation,
  setResearchConsent,
  uploadDocument,
  type ApiClient,
  type DocumentOut,
  type ErrorBody,
  type Organisation,
} from "@/api/client";
import { useApiClient } from "@/auth/useApiClient";
import { DocumentList } from "./DocumentList";
import { ExportBox } from "./ExportBox";
import { SampleInvoices } from "./SampleInvoices";
import { TermsGate } from "./TermsGate";
import { UploadDropzone } from "./UploadDropzone";

// Same limit as the API default (BELEGFLUSS_MAX_UPLOAD_BYTES); the API enforces it in any case.
const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
// While documents are being processed, the list refreshes itself (polling, ARCHITECTURE §10.9).
const POLL_MS = 2000;

export function isPending(documents: DocumentOut[]): boolean {
  return documents.some((d) => d.status === "received" || d.status === "processing");
}

type State =
  | { status: "loading" }
  | { status: "error" }
  | { status: "terms"; version: string } // the current terms aren't accepted yet (ADR-0027)
  | { status: "ready"; orgId: string; documents: DocumentOut[] };

type Documents = { status: "loading" } | { status: "error" } | { status: "ready"; documents: DocumentOut[] };

/** The document list; "terms" if the terms changed while the page was open. */
async function fetchDocuments(api: ApiClient, orgId: string): Promise<Documents | "terms"> {
  try {
    const { data, error } = await api.GET("/orgs/{org_id}/documents", {
      params: { path: { org_id: orgId } },
    });
    if (data) return { status: "ready", documents: data };
    return (error as ErrorBody | undefined)?.code === "terms.required" ? "terms" : { status: "error" };
  } catch {
    return { status: "error" };
  }
}

function inboxState(org: Organisation | null, documents: Documents): State {
  if (org === null) return { status: "loading" };
  if (org.kind === "error") return { status: "error" };
  if (org.kind === "terms") return { status: "terms", version: org.version };
  if (documents.status !== "ready") return documents;
  return { status: "ready", orgId: org.orgId, documents: documents.documents };
}

export function Inbox() {
  const api = useApiClient();
  const { instance } = useMsal();
  const t = useTranslations();
  const locale = useLocale() === "en" ? "en" : "de";
  // Who is signed in is asked once (and again after accepting the terms); polling then asks only
  // for the documents (M5c).
  const [org, setOrg] = useState<Organisation | null>(null);
  const [orgVersion, setOrgVersion] = useState(0);
  const [documents, setDocuments] = useState<Documents>({ status: "loading" });
  const [version, setVersion] = useState(0); // bumped after uploads and while polling

  useEffect(() => {
    let active = true;
    void fetchOrganisation(api).then((next) => {
      if (active) setOrg(next);
    });
    return () => {
      active = false;
    };
  }, [api, orgVersion]);

  const orgId = org?.kind === "org" ? org.orgId : null;
  useEffect(() => {
    if (!orgId) return;
    let active = true;
    void fetchDocuments(api, orgId).then((next) => {
      if (!active) return;
      if (next === "terms") setOrgVersion((v) => v + 1);
      else setDocuments(next);
    });
    return () => {
      active = false;
    };
  }, [api, orgId, version]);

  const state = inboxState(org, documents);
  const pending = state.status === "ready" && isPending(state.documents);
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => setVersion((v) => v + 1), POLL_MS);
    return () => clearTimeout(timer);
  }, [pending, version]);

  if (state.status === "terms") {
    const termsVersion = state.version;
    return (
      <TermsGate
        onAccept={async (research) => {
          const accepted = await acceptTerms(api, termsVersion);
          if (!accepted.ok) return accepted;
          if (research) {
            const consent = await setResearchConsent(api, true, termsVersion);
            if (!consent.ok) return consent;
          }
          setOrgVersion((v) => v + 1);
          return accepted;
        }}
        onDecline={() => void instance.logoutRedirect()}
      />
    );
  }

  return (
    <section className="space-y-8">
      <div className="flex items-baseline justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">{t("inbox.title")}</h1>
        {state.status === "ready" && (
          <span className="text-sm text-slate-500">
            {t("inbox.count", { count: state.documents.length })}
          </span>
        )}
      </div>
      {state.status === "loading" && <p className="text-slate-500">{t("app.loading")}</p>}
      {state.status === "error" && (
        <p role="alert" className="rounded-md bg-red-50 p-3 text-red-800">
          {t("inbox.loadError")}
        </p>
      )}
      {state.status === "ready" && (
        <>
          <div>
            <h2 className="mb-3 text-lg font-medium text-slate-800">{t("upload.title")}</h2>
            <UploadDropzone
              maxBytes={MAX_UPLOAD_BYTES}
              upload={(file) => uploadDocument(api, state.orgId, file)}
              onUploaded={() => setVersion((v) => v + 1)}
            />
          </div>
          {state.documents.length === 0 && (
            <SampleInvoices
              upload={(file) => uploadDocument(api, state.orgId, file)}
              onDone={() => setVersion((v) => v + 1)}
            />
          )}
          <DocumentList documents={state.documents} />
          <ExportBox
            onExport={async (period) => {
              const result = await downloadExport(api, state.orgId, period, locale);
              return result.ok ? { zip: result.zip } : { code: result.code };
            }}
          />
        </>
      )}
    </section>
  );
}
