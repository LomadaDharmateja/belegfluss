"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import type { ActionOutcome } from "@/api/client";
import { errorMessageKey } from "./errorMessage";

type Props = {
  /** Deletes the document; the page leaves for the inbox on success. */
  onDelete: () => Promise<ActionOutcome>;
};

/** "Delete document": asks once more in the page itself (no browser dialog), then deletes for good. */
export function DeleteDocument({ onDelete }: Props) {
  const t = useTranslations();
  const [asking, setAsking] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function remove() {
    setWorking(true);
    setError(null);
    const result = await onDelete();
    setWorking(false);
    if (!result.ok) setError(errorMessageKey(result.code, (key) => t.has(key as never)));
  }

  return (
    <section className="space-y-2 rounded-md border border-red-200 bg-red-50/40 p-4 text-sm">
      <h2 className="font-medium text-red-900">{t("detail.delete.title")}</h2>
      <p className="text-slate-700">{t("detail.delete.text")}</p>
      {!asking ? (
        <button
          type="button"
          onClick={() => setAsking(true)}
          className="rounded-md border border-red-300 bg-white px-3 py-1.5 text-red-800 hover:bg-red-50"
        >
          {t("detail.delete.button")}
        </button>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium text-red-900">{t("detail.delete.confirm")}</span>
          <button
            type="button"
            disabled={working}
            onClick={() => void remove()}
            className="rounded-md bg-red-700 px-3 py-1.5 font-medium text-white hover:bg-red-800 disabled:opacity-50"
          >
            {t("detail.delete.yes")}
          </button>
          <button
            type="button"
            disabled={working}
            onClick={() => setAsking(false)}
            className="rounded-md border border-slate-300 px-3 py-1.5 hover:bg-slate-100 disabled:opacity-50"
          >
            {t("detail.delete.cancel")}
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="text-red-800">
          {t(error as never)}
        </p>
      )}
    </section>
  );
}
