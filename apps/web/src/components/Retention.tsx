"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import type { ActionOutcome } from "@/api/client";
import { errorMessageKey } from "./errorMessage";

export type RetentionMonths = 3 | 6 | 12 | 24 | null;
const CHOICES: RetentionMonths[] = [null, 3, 6, 12, 24];

/**
 * Settings → "How long documents are kept" (M9b). Off unless chosen (the owner's decision): users
 * must keep invoices for years themselves, so a deletion period is never set for them.
 */
export function Retention({
  months,
  onSave,
}: {
  months: RetentionMonths;
  onSave: (months: RetentionMonths) => Promise<ActionOutcome>;
}) {
  const t = useTranslations("retention");
  const tAll = useTranslations();
  const [saved, setSaved] = useState<RetentionMonths>(months);
  const [choice, setChoice] = useState<RetentionMonths>(months);
  const [working, setWorking] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  async function save() {
    setWorking(true);
    setMessage(null);
    const result = await onSave(choice);
    if (result.ok) {
      setSaved(choice);
      setMessage({ kind: "ok", text: t("saved") });
    } else {
      setMessage({ kind: "error", text: tAll(errorMessageKey(result.code, (k) => tAll.has(k as never)) as never) });
    }
    setWorking(false);
  }

  return (
    <section className="space-y-2">
      <h2 className="font-medium text-slate-800">{t("title")}</h2>
      <p className="text-sm text-slate-600">{t("hint")}</p>
      <label className="flex flex-wrap items-center gap-2 text-sm">
        {t("label")}
        <select
          className="rounded-md border border-slate-300 px-2 py-1.5"
          value={choice ?? "off"}
          onChange={(event) => setChoice(event.target.value === "off" ? null : (Number(event.target.value) as RetentionMonths))}
        >
          {CHOICES.map((value) => (
            <option key={value ?? "off"} value={value ?? "off"}>
              {value === null ? t("off") : t("months", { count: value })}
            </option>
          ))}
        </select>
      </label>
      {choice !== null && <p className="text-sm text-amber-800">{t("warning", { count: choice })}</p>}
      <button
        type="button"
        className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50"
        disabled={working || choice === saved}
        onClick={() => void save()}
      >
        {t("save")}
      </button>
      {message && (
        <p role={message.kind === "ok" ? "status" : "alert"} className={message.kind === "ok" ? "text-sm text-green-700" : "text-sm text-red-700"}>
          {message.text}
        </p>
      )}
    </section>
  );
}
