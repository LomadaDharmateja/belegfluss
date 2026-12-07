"use client";

import { useFormatter, useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState } from "react";
import type { ActionOutcome, EmailKind, EmailStatusOut } from "@/api/client";
import { errorMessageKey } from "./errorMessage";

type Recipient = EmailStatusOut["notes"];

/**
 * Settings → "Emails from Belegfluss" (M6b, ADR-0032): a daily note for the signed-in member, and a
 * monthly download link for the accountant. Every address gets a confirmation link first (double
 * opt-in); until it is confirmed, nothing else is sent to it.
 */
export function EmailOut({
  status,
  onSave,
  onTurnOff,
  onReload,
}: {
  status: EmailStatusOut;
  onSave: (kind: EmailKind, address: string, language: "de" | "en") => Promise<ActionOutcome>;
  onTurnOff: (kind: EmailKind) => Promise<ActionOutcome>;
  onReload: () => Promise<void>;
}) {
  const t = useTranslations("emailOut");
  const format = useFormatter();
  const link = status.last_link;
  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-900">{t("title")}</h2>
      <Part kind="notes" recipient={status.notes} onSave={onSave} onTurnOff={onTurnOff} onReload={onReload} />
      <Part
        kind="accountant"
        recipient={status.accountant}
        onSave={onSave}
        onTurnOff={onTurnOff}
        onReload={onReload}
      />
      {link && (
        <p className="text-sm text-slate-600">
          {t("lastLink", {
            month: format.dateTime(new Date(`${link.period_start}T12:00:00`), { month: "long", year: "numeric" }),
            downloads: link.downloads,
          })}{" "}
          {link.revoked
            ? t("lastLinkRevoked")
            : link.sent_at
              ? t("lastLinkSent", {
                  sent: format.dateTime(new Date(link.sent_at), { dateStyle: "medium" }),
                  expires: format.dateTime(new Date(link.expires_at), { dateStyle: "medium" }),
                })
              : t("lastLinkNotSent")}
        </p>
      )}
    </section>
  );
}

function Part({
  kind,
  recipient,
  onSave,
  onTurnOff,
  onReload,
}: {
  kind: EmailKind;
  recipient: Recipient;
  onSave: (kind: EmailKind, address: string, language: "de" | "en") => Promise<ActionOutcome>;
  onTurnOff: (kind: EmailKind) => Promise<ActionOutcome>;
  onReload: () => Promise<void>;
}) {
  const t = useTranslations("emailOut");
  const tAll = useTranslations();
  const locale = useLocale() === "en" ? "en" : "de";
  const [address, setAddress] = useState("");
  const [editing, setEditing] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);

  async function run(action: () => Promise<ActionOutcome>, after: () => void) {
    setWorking(true);
    setError(null);
    const result = await action();
    if (result.ok) {
      after();
      await onReload();
    } else {
      setError(tAll(errorMessageKey(result.code, (k) => tAll.has(k as never)) as never));
    }
    setWorking(false);
  }

  function save(event: FormEvent) {
    event.preventDefault();
    const typed = address.trim();
    void run(
      () => onSave(kind, typed, locale),
      () => {
        setSent(typed);
        setEditing(false);
        setAddress("");
      },
    );
  }

  const button = "rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50";
  const showForm = !recipient || editing;

  return (
    <div className="space-y-2 rounded-md border border-slate-200 p-3">
      <h3 className="font-medium text-slate-800">{t(`${kind}.title`)}</h3>
      <p className="text-sm text-slate-600">{t(`${kind}.hint`)}</p>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      {sent && <p className="text-sm text-emerald-800">{t("linkSent", { address: sent })}</p>}

      {recipient && !editing && (
        <div className="space-y-2">
          <p className="text-sm text-slate-700">
            {recipient.confirmed
              ? t("confirmed", { address: recipient.address })
              : t("pending", { address: recipient.address })}
          </p>
          <div className="flex gap-2">
            {!recipient.confirmed && (
              <button
                type="button"
                disabled={working}
                onClick={() => void run(() => onSave(kind, recipient.address, locale), () => setSent(recipient.address))}
                className={button}
              >
                {t("sendAgain")}
              </button>
            )}
            <button type="button" disabled={working} onClick={() => setEditing(true)} className={button}>
              {t("change")}
            </button>
            <button
              type="button"
              disabled={working}
              onClick={() => void run(() => onTurnOff(kind), () => setSent(null))}
              className={button}
            >
              {t("turnOff")}
            </button>
          </div>
        </div>
      )}

      {showForm && (
        <form onSubmit={save} className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col text-sm text-slate-700">
            {t("addressLabel")}
            <input
              type="email"
              required
              maxLength={254}
              value={address}
              onChange={(event) => setAddress(event.target.value)}
              className="mt-1 rounded-md border border-slate-300 px-2 py-1"
            />
          </label>
          <button type="submit" disabled={working} className={button}>
            {t("send")}
          </button>
          {editing && (
            <button type="button" onClick={() => setEditing(false)} className={button}>
              {t("cancel")}
            </button>
          )}
        </form>
      )}
    </div>
  );
}
