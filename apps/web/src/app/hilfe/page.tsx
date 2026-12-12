import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { LegalPage } from "@/components/LegalPage";

// How AI reading works and where it fails: the AI-literacy measure of the EU AI Act, Art. 4
// (docs/legal/eu-ai-act.md §6). The numbers come from eval/reports/test-final.md (M3).

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("help");
  return { title: `${t("title")} · Invoklar` };
}

export default async function HelpPage() {
  const t = await getTranslations("help");
  return (
    <LegalPage title={t("title")}>
      <p>{t("intro")}</p>

      <h2>{t("howTitle")}</h2>
      <ul>
        <li>{t("howXml")}</li>
        <li>{t("howAi")}</li>
        <li>{t("howChecks")}</li>
        <li>{t("howYou")}</li>
      </ul>

      <h2>{t("failsTitle")}</h2>
      <ul>
        <li>{t("failsMeasured")}</li>
        <li>{t("failsFields")}</li>
        <li>{t("failsPhotos")}</li>
        <li>{t("failsChecks")}</li>
      </ul>

      <h2>{t("mistakesTitle")}</h2>
      <ul>
        <li>{t("mistakeIban")}</li>
        <li>{t("mistakeDueDate")}</li>
        <li>{t("mistakeVatId")}</li>
        <li>{t("mistakeLines")}</li>
      </ul>

      <h2>{t("doTitle")}</h2>
      <ul>
        <li>{t("doCompare")}</li>
        <li>{t("doIban")}</li>
        <li>{t("doPhoto")}</li>
        <li>{t("doAsk")}</li>
      </ul>

      <h2>{t("dataTitle")}</h2>
      <p>{t.rich("data", { privacy: (chunks) => <Link href="/datenschutz">{chunks}</Link> })}</p>

      <p className="text-sm text-slate-500">{t("source")}</p>
    </LegalPage>
  );
}
