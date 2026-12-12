import { useTranslations } from "next-intl";
import Link from "next/link";

/**
 * On every page, signed in or not: the legal pages must be one click away (§ 5 DDG), and so does
 * the help on AI reading (EU AI Act Art. 4).
 */
export function Footer({ feedbackEmail }: { feedbackEmail: string }) {
  const t = useTranslations("footer");
  const link = "text-slate-600 hover:text-slate-900 hover:underline";
  return (
    <footer className="border-t border-slate-200 bg-white">
      <nav
        aria-label={t("label")}
        className="mx-auto flex max-w-5xl flex-wrap gap-x-6 gap-y-2 px-6 py-4 text-sm"
      >
        <Link href="/impressum" className={link}>
          {t("impressum")}
        </Link>
        <Link href="/datenschutz" className={link}>
          {t("privacy")}
        </Link>
        <Link href="/nutzungsbedingungen" className={link}>
          {t("terms")}
        </Link>
        <Link href="/hilfe" className={link}>
          {t("help")}
        </Link>
        {feedbackEmail && (
          <a href={`mailto:${feedbackEmail}?subject=Invoklar%20Feedback`} className={link}>
            {t("feedback")}
          </a>
        )}
        <span className="ml-auto text-slate-500">{t("pilot")}</span>
      </nav>
    </footer>
  );
}
