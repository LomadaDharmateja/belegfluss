import { expect, test } from "@playwright/test";

// The legal pages must be reachable without signing in, from every page (§ 5 DDG; ADR-0027).

test("the footer links the legal pages, and the Impressum shows the provider", async ({ browser }) => {
  const context = await browser.newContext({ locale: "de-DE" });
  const page = await context.newPage();
  await page.goto("/");
  await page.getByRole("link", { name: "Impressum" }).click();
  await expect(page.getByRole("heading", { name: "Impressum" })).toBeVisible();
  await expect(page.getByText("Erika Mustermann")).toBeVisible();
  await expect(page.getByText("12345 Musterstadt")).toBeVisible();
  await expect(page.getByRole("link", { name: "kontakt@example.org" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Feedback" })).toHaveAttribute(
    "href",
    "mailto:kontakt@example.org?subject=Belegfluss%20Feedback",
  );
  await context.close();
});

test("the German privacy policy and terms with the AVV", async ({ browser }) => {
  const context = await browser.newContext({ locale: "de-DE" });
  const page = await context.newPage();
  await page.goto("/");
  await page.getByRole("link", { name: "Datenschutz" }).click();
  await expect(page.getByRole("heading", { name: "Datenschutzerklärung" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "1. Wer ist verantwortlich?" })).toBeVisible();

  await page.getByRole("link", { name: "Nutzungsbedingungen" }).first().click();
  await expect(
    page.getByRole("heading", { name: "Anlage: Vertrag über die Auftragsverarbeitung (Art. 28 DSGVO)" }),
  ).toBeVisible();
  await context.close();
});

test("the English texts say the German version is binding", async ({ browser }) => {
  const context = await browser.newContext({ locale: "en-GB" });
  const page = await context.newPage();
  await page.goto("/datenschutz");
  await expect(page.getByRole("heading", { name: "Privacy policy" })).toBeVisible();
  await expect(page.getByText("The German version is binding.")).toBeVisible();
  await page.goto("/nutzungsbedingungen");
  await expect(page.getByRole("heading", { name: "Terms of use" })).toBeVisible();
  await context.close();
});
