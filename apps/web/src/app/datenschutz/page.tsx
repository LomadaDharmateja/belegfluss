import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { LegalPage } from "@/components/LegalPage";
import { legalDate } from "@/legal/dated";
import { PRIVACY_VERSION } from "@/legal/version";
import { readImpressum } from "@/legal/impressum";
import { PrivacyDe } from "@/legal/PrivacyDe";
import { PrivacyEn } from "@/legal/PrivacyEn";

export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("legal");
  return { title: `${t("privacyTitle")} · Belegfluss` };
}

export default async function PrivacyPage() {
  const locale = await getLocale();
  const t = await getTranslations("legal");
  const impressum = readImpressum();
  return (
    <LegalPage
      title={t("privacyTitle")}
      dated={t("dated", { date: legalDate(PRIVACY_VERSION, locale) })}
      note={locale === "en" ? t("translationNote") : undefined}
    >
      {locale === "en" ? <PrivacyEn impressum={impressum} /> : <PrivacyDe impressum={impressum} />}
    </LegalPage>
  );
}
