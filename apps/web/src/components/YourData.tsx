"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import type { ActionOutcome } from "@/api/client";
import { errorMessageKey } from "./errorMessage";
import { saveFile } from "./saveFile";

type Download = { ok: true; zip: Blob } | { ok: false; code: string };

/**
 * Settings → "Your data" (GDPR Art. 15, 17, 20; ADR-0027): download everything, the optional
 * research consent, and deleting the account, which needs the confirmation word typed in.
 */
export function YourData({
  researchConsent,
  onDownload,
  onConsentChange,
  onDelete,
}: {
  researchConsent: boolean;
  onDownload: () => Promise<Download>;
  onConsentChange: (granted: boolean) => Promise<ActionOutcome>;
  onDelete: () => Promise<ActionOutcome>;
}) {
  const t = useTranslations("yourData");
  const tAll = useTranslations();
  const [consent, setConsent] = useState(researchConsent);
  const [typed, setTyped] = useState("");
  const [working, setWorking] = useState<"download" | "consent" | "delete" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const word = t("deleteWord");

  function fail(code: string) {
    setError(tAll(errorMessageKey(code, (k) => tAll.has(k as never)) as never));
  }

  async function download() {
    setWorking("download");
    setError(null);
    const result = await onDownload();
    setWorking(null);
    if (result.ok) saveFile(result.zip, `belegfluss-my-data-${new Date().toISOString().slice(0, 10)}.zip`);
    else fail(result.code);
  }

  async function changeConsent(granted: boolean) {
    setWorking("consent");
    setError(null);
    const result = await onConsentChange(granted);
    setWorking(null);
    if (result.ok) setConsent(granted);
    else fail(result.code);
  }

  async function remove() {
    setWorking("delete");
    setError(null);
    const result = await onDelete();
    setWorking(null);
    if (!result.ok) fail(result.code);
  }

  return (
    <section className="space-y-6">
      <h2 className="text-lg font-semibold text-slate-900">{t("title")}</h2>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      <div className="space-y-2">
        <h3 className="font-medium text-slate-800">{t("downloadTitle")}</h3>
        <p className="text-sm text-slate-600">{t("downloadHint")}</p>
        <button
          type="button"
          disabled={working !== null}
          onClick={() => void download()}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50"
        >
          {working === "download" ? t("downloading") : t("download")}
        </button>
      </div>

      <div className="space-y-2">
        <h3 className="font-medium text-slate-800">{t("researchTitle")}</h3>
        <label className="flex items-start gap-3 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={consent}
            disabled={working !== null}
            onChange={(event) => void changeConsent(event.target.checked)}
            className="mt-1"
          />
          <span>{t("research")}</span>
        </label>
      </div>

      <div className="space-y-2 rounded-md border border-red-200 bg-red-50/40 p-4">
        <h3 className="font-medium text-red-900">{t("deleteTitle")}</h3>
        <p className="text-sm text-slate-700">{t("deleteHint")}</p>
        <p className="text-sm text-slate-700">{t("retentionHint")}</p>
        <label className="block text-sm text-slate-700">
          {t("deleteConfirm", { word })}
          <input
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            className="mt-1 block rounded border border-slate-300 px-2 py-1"
            autoComplete="off"
          />
        </label>
        <button
          type="button"
          disabled={typed.trim() !== word || working !== null}
          onClick={() => void remove()}
          className="rounded-md bg-red-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-800 disabled:opacity-50"
        >
          {working === "delete" ? t("deleting") : t("delete")}
        </button>
      </div>
    </section>
  );
}
