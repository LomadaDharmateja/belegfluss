import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { LegalPage } from "@/components/LegalPage";
import { readImpressum } from "@/legal/impressum";
import { Provider } from "@/legal/Provider";

// The provider's details are read at request time (runtime settings, not the build).
export const dynamic = "force-dynamic";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("legal");
  return { title: `${t("impressumTitle")} · Belegfluss` };
}

export default async function ImpressumPage() {
  const t = await getTranslations("legal");
  return (
    <LegalPage title={t("impressumTitle")}>
      <p>{t("impressumBasis")}</p>
      <Provider impressum={readImpressum()} emailLabel={t("email")} missing={t("notConfigured")} />
      <h2>{t("aboutTitle")}</h2>
      <p>{t("about")}</p>
    </LegalPage>
  );
}
