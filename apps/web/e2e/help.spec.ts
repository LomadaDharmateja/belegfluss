import { expect, test } from "@playwright/test";

// How AI reading works and where it fails (EU AI Act Art. 4, AI literacy; docs/legal/eu-ai-act.md §6).
// Reachable without signing in, from every page.

test("the help page explains AI reading with the measured numbers, in German", async ({ browser }) => {
  const context = await browser.newContext({ locale: "de-DE" });
  const page = await context.newPage();
  await page.goto("/");
  await page.getByRole("link", { name: "So funktioniert das Lesen mit KI" }).click();
  await expect(page).toHaveURL(/\/hilfe$/);
  await expect(page.getByRole("heading", { level: 1, name: "So funktioniert das Lesen mit KI" })).toBeVisible();
  await expect(page.getByText("71,7 %", { exact: false })).toBeVisible();
  await context.close();
});

test("the help page in English", async ({ browser }) => {
  const context = await browser.newContext({ locale: "en-GB" });
  const page = await context.newPage();
  await page.goto("/hilfe");
  await expect(page.getByRole("heading", { level: 1, name: "How AI reading works" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Where it fails" })).toBeVisible();
  await expect(page.getByText("71.7 %", { exact: false })).toBeVisible();
  await context.close();
});
