import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { LegalPage } from "@/components/LegalPage";
import { legalDate } from "@/legal/dated";
import { TERMS_VERSION } from "@/legal/version";
import { TermsDe } from "@/legal/TermsDe";
import { TermsEn } from "@/legal/TermsEn";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("legal");
  return { title: `${t("termsTitle")} · Belegfluss` };
}

export default async function TermsPage() {
  const locale = await getLocale();
  const t = await getTranslations("legal");
  return (
    <LegalPage
      title={t("termsTitle")}
      dated={t("dated", { date: legalDate(TERMS_VERSION, locale) })}
      note={locale === "en" ? t("translationNote") : undefined}
    >
      {locale === "en" ? <TermsEn /> : <TermsDe />}
    </LegalPage>
  );
}
