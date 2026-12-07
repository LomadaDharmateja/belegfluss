"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import type { ActionOutcome, InboundStatusOut } from "@/api/client";
import { errorMessageKey } from "./errorMessage";

type Issued = { ok: true; address: string } | { ok: false; code: string };

/**
 * Settings → "Email inbox" (M6a, ADR-0031). The address is a secret: the server keeps only its
 * hash, so it is shown once, right after it is created. Replacing or turning it off needs a
 * confirmation, because forwarding rules that use the old address stop working at once.
 */
export function EmailInbox({
  status,
  onIssue,
  onTurnOff,
  onReload,
  copy = (text) => navigator.clipboard.writeText(text),
}: {
  status: InboundStatusOut;
  onIssue: () => Promise<Issued>;
  onTurnOff: () => Promise<ActionOutcome>;
  onReload: () => Promise<void>;
  copy?: (text: string) => Promise<void>;
}) {
  const t = useTranslations("emailInbox");
  const tAll = useTranslations();
  const format = useFormatter();
  const [address, setAddress] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [confirming, setConfirming] = useState<"new" | "off" | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function fail(code: string) {
    setError(tAll(errorMessageKey(code, (k) => tAll.has(k as never)) as never));
  }

  async function issue() {
    setWorking(true);
    setError(null);
    setConfirming(null);
    const result = await onIssue();
    if (result.ok) {
      setAddress(result.address);
      setCopied(false);
      await onReload();
    } else fail(result.code);
    setWorking(false);
  }

  async function turnOff() {
    setWorking(true);
    setError(null);
    setConfirming(null);
    const result = await onTurnOff();
    if (result.ok) {
      setAddress(null);
      await onReload();
    } else fail(result.code);
    setWorking(false);
  }

  async function copyAddress(text: string) {
    try {
      await copy(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  // On right after issuing, even before the reload has brought the new status.
  const enabled = status.enabled || address !== null;
  const button = "rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50";

  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-900">{t("title")}</h2>
      <p className="text-sm text-slate-600">{t("intro")}</p>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}

      {!enabled && (
        <div className="space-y-2">
          <p className="text-sm text-slate-700">{t("off")}</p>
          <button type="button" disabled={working} onClick={() => void issue()} className={button}>
            {t("turnOn")}
          </button>
        </div>
      )}

      {enabled && (
        <div className="space-y-3">
          {status.created_at && (
            <p className="text-sm text-slate-700">
              {t("onSince", { date: format.dateTime(new Date(status.created_at), { dateStyle: "medium" }) })}
            </p>
          )}
          {address ? (
            <div className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50 p-3">
              <h3 className="font-medium text-slate-800">{t("addressTitle")}</h3>
              <div className="flex flex-wrap items-center gap-2">
                <code className="break-all rounded bg-white px-2 py-1 text-sm">{address}</code>
                <button type="button" onClick={() => void copyAddress(address)} className={button}>
                  {copied ? t("copied") : t("copy")}
                </button>
              </div>
              <p className="text-sm text-slate-700">{t("addressOnce")}</p>
              <p className="text-sm text-slate-600">{t("howTo")}</p>
            </div>
          ) : (
            <p className="text-sm text-slate-600">{t("addressHidden")}</p>
          )}
          <p className="text-xs text-slate-500">{t("limits")}</p>

          {confirming ? (
            <div className="space-y-2 rounded-md border border-amber-200 bg-amber-50 p-3">
              <p className="text-sm text-slate-800">{confirming === "new" ? t("confirmNew") : t("confirmOff")}</p>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={working}
                  onClick={() => void (confirming === "new" ? issue() : turnOff())}
                  className={button}
                >
                  {t("yes")}
                </button>
                <button type="button" onClick={() => setConfirming(null)} className={button}>
                  {t("cancel")}
                </button>
              </div>
            </div>
          ) : (
            <div className="flex gap-2">
              <button type="button" disabled={working} onClick={() => setConfirming("new")} className={button}>
                {t("newAddress")}
              </button>
              <button type="button" disabled={working} onClick={() => setConfirming("off")} className={button}>
                {t("turnOff")}
              </button>
            </div>
          )}
        </div>
      )}

      <div className="space-y-2">
        <h3 className="font-medium text-slate-800">{t("recentTitle")}</h3>
        {status.recent.length === 0 ? (
          <p className="text-sm text-slate-500">{t("recentEmpty")}</p>
        ) : (
          <ul className="space-y-1 text-sm text-slate-700">
            {status.recent.map((email) => (
              <li key={email.received_at}>
                <span className="tabular-nums text-slate-500">
                  {format.dateTime(new Date(email.received_at), { dateStyle: "medium", timeStyle: "short" })}
                </span>
                {": "}
                {[
                  t("recentAccepted", { count: email.accepted }),
                  email.duplicates > 0 ? t("recentDuplicates", { count: email.duplicates }) : null,
                  email.rejected > 0 ? t("recentRejected", { count: email.rejected }) : null,
                ]
                  .filter(Boolean)
                  .join(", ")}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
