"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import type { UploadOutcome } from "@/api/client";

/**
 * The two sample invoices in public/samples (ADR-0028). They are uploaded byte for byte, so the
 * pilot report recognises them by SHA-256 and leaves them out.
 */
export const SAMPLES = [
  {
    path: "/samples/xrechnung.xml",
    type: "application/xml",
    name: { de: "beispiel-xrechnung.xml", en: "sample-xrechnung.xml" },
  },
  {
    path: "/samples/rechnung.pdf",
    type: "application/pdf",
    name: { de: "beispiel-rechnung.pdf", en: "sample-invoice.pdf" },
  },
] as const;

type Props = {
  upload: (file: File) => Promise<UploadOutcome>;
  onDone: () => void;
  /** Loads a sample's bytes; tests pass their own. */
  load?: (path: string) => Promise<Blob>;
};

async function loadSample(path: string): Promise<Blob> {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`sample ${response.status}`);
  return response.blob();
}

/** Offered in an empty inbox: try Belegfluss before uploading anything real. */
export function SampleInvoices({ upload, onDone, load = loadSample }: Props) {
  const t = useTranslations("inbox.samples");
  const locale = useLocale() === "en" ? "en" : "de";
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function trySamples() {
    setBusy(true);
    setFailed(false);
    try {
      for (const sample of SAMPLES) {
        const file = new File([await load(sample.path)], sample.name[locale], { type: sample.type });
        const outcome = await upload(file);
        if (outcome.kind === "error") throw new Error(outcome.code);
      }
    } catch {
      setFailed(true);
    }
    setBusy(false);
    onDone();
  }

  return (
    <div className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50/60 p-4 text-sm">
      <h2 className="font-medium text-slate-800">{t("title")}</h2>
      <p className="text-slate-700">{t("text")}</p>
      <button
        type="button"
        disabled={busy}
        onClick={() => void trySamples()}
        className="rounded-md border border-slate-300 bg-white px-3 py-1.5 hover:bg-slate-100 disabled:opacity-50"
      >
        {busy ? t("adding") : t("button")}
      </button>
      {failed && (
        <p role="alert" className="text-red-800">
          {t("failed")}
        </p>
      )}
    </div>
  );
}
