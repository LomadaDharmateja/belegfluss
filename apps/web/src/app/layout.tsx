import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { AuthProvider } from "@/auth/AuthProvider";
import { readAuthConfig } from "@/auth/config";
import { Footer } from "@/components/Footer";
import { Header } from "@/components/Header";
import { readImpressum } from "@/legal/impressum";
import { TIME_ZONE } from "@/i18n/locales";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("app");
  return { title: `${t("name")} · ${t("tagline")}` };
}

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();
  const messages = await getMessages();
  // Read at request time on the server, so the same build works in every environment.
  const authConfig = readAuthConfig();

  return (
    <html lang={locale}>
      <body className="flex min-h-screen flex-col bg-slate-50 text-slate-900 antialiased">
        <NextIntlClientProvider locale={locale} messages={messages} timeZone={TIME_ZONE}>
          <AuthProvider config={authConfig}>
            <Header />
            <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-8">{children}</main>
            <Footer feedbackEmail={readImpressum().email} />
          </AuthProvider>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
