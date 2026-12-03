"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useState } from "react";
import type { ActionOutcome } from "@/api/client";
import { errorMessageKey } from "./errorMessage";

/**
 * Shown after sign-in until the current terms are accepted (ADR-0027). Accepting the terms (with
 * the data processing agreement) is required; the research consent is optional and unticked.
 */
export function TermsGate({
  onAccept,
  onDecline,
}: {
  onAccept: (research: boolean) => Promise<ActionOutcome>;
  onDecline: () => void;
}) {
  const t = useTranslations("termsGate");
  const tAll = useTranslations();
  const [accepted, setAccepted] = useState(false);
  const [research, setResearch] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function accept() {
    setWorking(true);
    setError(null);
    const result = await onAccept(research);
    setWorking(false);
    if (!result.ok) setError(tAll(errorMessageKey(result.code, (k) => tAll.has(k as never)) as never));
  }

  return (
    <section className="mx-auto max-w-2xl space-y-5 rounded-md border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-semibold text-slate-900">{t("title")}</h1>
      <p className="text-slate-700">{t("intro")}</p>
      <ul className="space-y-1 text-sm">
        <li>
          <Link href="/nutzungsbedingungen" target="_blank" className="text-emerald-800 underline">
            {t("termsLink")}
          </Link>
        </li>
        <li>
          <Link href="/datenschutz" target="_blank" className="text-emerald-800 underline">
            {t("privacyLink")}
          </Link>
        </li>
      </ul>
      <label className="flex items-start gap-3 text-sm text-slate-800">
        <input
          type="checkbox"
          checked={accepted}
          onChange={(event) => setAccepted(event.target.checked)}
          className="mt-1"
        />
        <span>{t("accept")}</span>
      </label>
      <label className="flex items-start gap-3 text-sm text-slate-700">
        <input
          type="checkbox"
          checked={research}
          onChange={(event) => setResearch(event.target.checked)}
          className="mt-1"
        />
        <span>{t("research")}</span>
      </label>
      <p className="text-sm text-slate-500">{t("yourData")}</p>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          disabled={!accepted || working}
          onClick={() => void accept()}
          className="rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          {t("continue")}
        </button>
        <button
          type="button"
          onClick={onDecline}
          className="rounded-md px-4 py-2 text-slate-700 hover:bg-slate-100"
        >
          {t("decline")}
        </button>
      </div>
    </section>
  );
}
