"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { type ActionOutcome, confirmEmail, createPublicClient, stopEmails, tokenFromHash } from "@/api/client";
import { useAuthConfig } from "@/auth/AuthProvider";

type State = "working" | "done" | "invalid" | "error";

/** Reads the link's token from the fragment once, and removes it from the address bar. */
export function useLinkToken(): { token: string | null; read: boolean } {
  const [result, setResult] = useState<{ token: string | null; read: boolean }>({ token: null, read: false });
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return; // React runs effects twice in development
    started.current = true;
    const token = tokenFromHash(window.location.hash);
    window.history.replaceState(null, "", window.location.pathname);
    setResult({ token, read: true });
  }, []);
  return result;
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
  const done = useRef(false);

  useEffect(() => {
    if (!token || done.current) return;
    done.current = true;
    void perform(token).then((result) =>
      setState(result.ok ? "done" : result.code.endsWith("invalid_link") ? "invalid" : "error"),
    );
  }, [token, perform]);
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
