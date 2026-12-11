"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useState } from "react";
import type { ActivityEventOut, ActivityOut } from "@/api/client";

/**
 * Settings → "Activity" (M9b): the organisation's audit events, newest first. Only the action, when
 * and who (you, another member, Belegfluss) are stored, never a document's content (ADR-0013).
 */
export function Activity({ first, onMore }: { first: ActivityOut; onMore: (before: string) => Promise<ActivityOut | null> }) {
  const t = useTranslations("activity");
  const format = useFormatter();
  const [events, setEvents] = useState<ActivityEventOut[]>(first.events);
  const [next, setNext] = useState<string | null>(first.next_before);
  const [loading, setLoading] = useState(false);

  async function more() {
    if (!next) return;
    setLoading(true);
    const page = await onMore(next);
    if (page) {
      setEvents((shown) => [...shown, ...page.events]);
      setNext(page.next_before);
    }
    setLoading(false);
  }

  const label = (action: string) => (t.has(`actions.${action}` as never) ? t(`actions.${action}` as never) : action);

  return (
    <section className="space-y-2">
      <h2 className="font-medium text-slate-800">{t("title")}</h2>
      <p className="text-sm text-slate-600">{t("hint")}</p>
      {events.length === 0 ? (
        <p className="text-sm text-slate-600">{t("empty")}</p>
      ) : (
        <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 text-sm">
          {events.map((event) => (
            <li key={`${event.at}-${event.action}-${event.target_id ?? ""}`} className="flex flex-wrap gap-x-2 px-3 py-2">
              <time className="text-slate-500" dateTime={event.at}>
                {format.dateTime(new Date(event.at), { dateStyle: "medium", timeStyle: "short" })}
              </time>
              <span className="text-slate-900">{label(event.action)}</span>
              <span className="text-slate-500">{t(`actor.${event.actor}`)}</span>
            </li>
          ))}
        </ul>
      )}
      {next && (
        <button
          type="button"
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm hover:bg-slate-100 disabled:opacity-50"
          disabled={loading}
          onClick={() => void more()}
        >
          {t("more")}
        </button>
      )}
    </section>
  );
}
