import { useTranslations } from "next-intl";
import { type ReactNode, useEffect } from "react";
import { wakeApi } from "@/api/wake";

/**
 * Public start page. `signIn` is the sign-in button, or null if sign-in isn't configured. With
 * `apiBaseUrl` it wakes the API once, so it is up by the time the visitor has signed in (M10).
 */
export function Landing({ signIn, apiBaseUrl }: { signIn: ReactNode | null; apiBaseUrl?: string }) {
  const t = useTranslations("landing");
  useEffect(() => {
    if (apiBaseUrl) wakeApi(apiBaseUrl);
  }, [apiBaseUrl]);
  return (
    <section className="mx-auto max-w-2xl py-12">
      <h1 className="text-3xl font-semibold tracking-tight text-slate-900">{t("title")}</h1>
      <p className="mt-4 text-lg text-slate-600">{t("subtitle")}</p>
      <ul className="mt-8 space-y-2 text-slate-700">
        <li>✓ {t("pointCollect")}</li>
        <li>✓ {t("pointCheck")}</li>
        <li>✓ {t("pointHandoff")}</li>
      </ul>
      <div className="mt-10">
        {signIn ? (
          <>
            {signIn}
            <p className="mt-3 text-sm text-slate-500">{t("signInHint")}</p>
          </>
        ) : (
          <p role="status" className="rounded-md bg-amber-50 p-3 text-sm text-amber-900">
            {t("notConfigured")}
          </p>
        )}
      </div>
    </section>
  );
}
