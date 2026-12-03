import { LEGAL_VERSION } from "./version";

/** "Stand: 4. Dezember 2026" / "As of 4 December 2026", for the top of a legal text. */
export function legalDate(locale: string): string {
  return new Intl.DateTimeFormat(locale === "en" ? "en-GB" : "de-DE", {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${LEGAL_VERSION}T00:00:00Z`));
}
