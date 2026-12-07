"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState, useSyncExternalStore } from "react";
import { type ActionOutcome, confirmEmail, createPublicClient, stopEmails, tokenFromHash } from "@/api/client";
import { useAuthConfig } from "@/auth/AuthProvider";

type State = "working" | "done" | "invalid" | "error";

// The page can mount twice: AuthProvider renders it without MsalProvider during hydration and inside
// it afterwards, so React replaces it right after loading. The token and the request therefore live
// outside the component, per page: read once, sent once (found on dev, 2026-12-07).
const takenTokens = new Map<string, string | null>(); // path → token
const sentRequests = new Map<string, Promise<unknown>>(); // action and token → the one request

/** The link's token: taken from the fragment, which is then removed from the address bar. */
function takeToken(): string | null {
  const path = window.location.pathname;
  if (window.location.hash) {
    takenTokens.set(path, tokenFromHash(window.location.hash));
    window.history.replaceState(null, "", path);
  }
  return takenTokens.get(path) ?? null;
}

/** Runs `call` once per key on this page; a second copy of the page gets the same result. */
export function once<T>(key: string, call: () => Promise<T>): Promise<T> {
  if (!sentRequests.has(key)) sentRequests.set(key, call());
  return sentRequests.get(key) as Promise<T>;
}

/** Tests: forget tokens and requests from earlier renders. */
export function forgetLinkTokens(): void {
  takenTokens.clear();
  sentRequests.clear();
}

const noSubscription = () => () => {};

/** The link's token, read in the browser after hydration (the server has no address bar). */
export function useLinkToken(): { token: string | null; read: boolean } {
  const read = useSyncExternalStore(
    noSubscription,
    () => true,
    () => false,
  );
  const token = useSyncExternalStore(noSubscription, takeToken, () => null);
  return { token, read };
}

/**
 * The page behind a confirmation link or a stop link in a Belegfluss email (M6b, ADR-0032). No
 * sign-in: the token is the key. It goes to the API in the request body, never in a URL.
 */
export function LinkAction({
  action,
  perform,
}: {
  action: "confirm" | "stop";
  perform: (token: string) => Promise<ActionOutcome>;
}) {
  const t = useTranslations(`emailLink.${action}`);
  const { token, read } = useLinkToken();
  const [state, setState] = useState<State>("working");

  useEffect(() => {
    if (!token) return;
    let active = true;
    void once(`${action}:${token}`, () => perform(token)).then((result) => {
      if (active) setState(result.ok ? "done" : result.code.endsWith("invalid_link") ? "invalid" : "error");
    });
    return () => {
      active = false;
    };
  }, [action, token, perform]);
  const shown: State = read && !token ? "invalid" : state;

  return (
    <section className="max-w-xl space-y-3">
      <h1 className="text-2xl font-semibold text-slate-900">{t("title")}</h1>
      <p role="status" className="text-slate-700">
        {t(shown)}
      </p>
    </section>
  );
}

/** The page components: the API's address comes from the server's runtime configuration. */
export function ConfirmEmailPage() {
  const { apiBaseUrl } = useAuthConfig();
  const [client] = useState(() => createPublicClient(apiBaseUrl));
  const [perform] = useState(() => (token: string) => confirmEmail(client, token));
  return <LinkAction action="confirm" perform={perform} />;
}

export function StopEmailsPage() {
  const { apiBaseUrl } = useAuthConfig();
  const [client] = useState(() => createPublicClient(apiBaseUrl));
  const [perform] = useState(() => (token: string) => stopEmails(client, token));
  return <LinkAction action="stop" perform={perform} />;
}
