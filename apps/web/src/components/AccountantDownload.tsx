"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { createPublicClient, downloadByLink, type ExportLinkInfoOut, fetchExportLink } from "@/api/client";
import { useAuthConfig } from "@/auth/AuthProvider";
import { once, useLinkToken } from "./LinkAction";
import { saveFile } from "./saveFile";

type Loaded = { ok: true; info: ExportLinkInfoOut } | { ok: false; code: string };
type Downloaded = { ok: true; zip: Blob } | { ok: false; code: string };

/**
 * The accountant's download page (M6b, ADR-0032): the link in the monthly email opens it. It shows
 * whose documents, which month and how many, then downloads the ZIP. No account needed.
 */
export function AccountantDownload({
  load,
  download,
  save = saveFile,
}: {
  load: (token: string) => Promise<Loaded>;
  download: (token: string) => Promise<Downloaded>;
  save?: (blob: Blob, name: string) => void;
}) {
  const t = useTranslations("emailLink.download");
  const format = useFormatter();
  const { token, read } = useLinkToken();
  const [info, setInfo] = useState<ExportLinkInfoOut | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "invalid" | "error">("loading");
  const [working, setWorking] = useState(false);

  useEffect(() => {
    if (!token) return;
    let active = true;
    void once(`download-info:${token}`, () => load(token)).then((result) => {
      if (!active) return;
      if (result.ok) {
        setInfo(result.info);
        setState("ready");
      } else setState(result.code.endsWith("invalid_link") ? "invalid" : "error");
    });
    return () => {
      active = false;
    };
  }, [token, load]);
  const shown = read && !token ? "invalid" : state;

  async function start() {
    if (!token || !info) return;
    setWorking(true);
    const result = await download(token);
    if (result.ok) save(result.zip, `belegfluss-${info.period_start.slice(0, 7)}.zip`);
    else setState(result.code.endsWith("invalid_link") ? "invalid" : "error");
    setWorking(false);
  }

  return (
    <section className="max-w-xl space-y-3">
      <h1 className="text-2xl font-semibold text-slate-900">{t("title")}</h1>
      {shown !== "ready" && (
        <p role="status" className="text-slate-700">
          {t(shown)}
        </p>
      )}
      {shown === "ready" && info && (
        <div className="space-y-3">
          <p className="text-slate-700">
            {t("intro", {
              organization: info.organization,
              month: format.dateTime(new Date(`${info.period_start}T12:00:00`), { month: "long", year: "numeric" }),
              documents: info.documents,
            })}
          </p>
          <p className="text-sm text-slate-600">
            {t("expires", { date: format.dateTime(new Date(info.expires_at), { dateStyle: "medium" }) })}{" "}
            {t("current")}
          </p>
          <button
            type="button"
            disabled={working}
            onClick={() => void start()}
            className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
          >
            {t("button")}
          </button>
        </div>
      )}
    </section>
  );
}

export function AccountantDownloadPage() {
  const { apiBaseUrl } = useAuthConfig();
  const [client] = useState(() => createPublicClient(apiBaseUrl));
  const [load] = useState(() => (token: string) => fetchExportLink(client, token));
  const [download] = useState(() => (token: string) => downloadByLink(client, token));
  return <AccountantDownload load={load} download={download} />;
}
