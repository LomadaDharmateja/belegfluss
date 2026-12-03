import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { YourData } from "./YourData";

function setup(overrides: Partial<Parameters<typeof YourData>[0]> = {}, locale: "de" | "en" = "en") {
  const props = {
    researchConsent: false,
    onDownload: vi.fn().mockResolvedValue({ ok: false, code: "account_export.too_large" }),
    onConsentChange: vi.fn().mockResolvedValue({ ok: true }),
    onDelete: vi.fn().mockResolvedValue({ ok: true }),
    ...overrides,
  };
  renderWithIntl(<YourData {...props} />, locale);
  return props;
}

describe("YourData", () => {
  it("deletes only after the confirmation word is typed", async () => {
    const { onDelete } = setup();
    const button = screen.getByRole("button", { name: "Delete account for good" });
    expect(button).toBeDisabled();
    await userEvent.type(screen.getByLabelText('Type "DELETE" to confirm:'), "delete");
    expect(button).toBeDisabled(); // exact word only
    await userEvent.clear(screen.getByLabelText('Type "DELETE" to confirm:'));
    await userEvent.type(screen.getByLabelText('Type "DELETE" to confirm:'), "DELETE");
    await userEvent.click(button);
    expect(onDelete).toHaveBeenCalledOnce();
  });

  it("uses the German word in German", async () => {
    const { onDelete } = setup({}, "de");
    await userEvent.type(screen.getByLabelText("Zur Bestätigung „LÖSCHEN“ eingeben:"), "LÖSCHEN");
    await userEvent.click(screen.getByRole("button", { name: "Konto endgültig löschen" }));
    expect(onDelete).toHaveBeenCalledOnce();
  });

  it("gives and withdraws the research consent", async () => {
    const { onConsentChange } = setup({ researchConsent: true });
    const box = screen.getByRole("checkbox");
    expect(box).toBeChecked();
    await userEvent.click(box);
    expect(onConsentChange).toHaveBeenCalledWith(false);
    expect(box).not.toBeChecked();
  });

  it("explains a download that is too large", async () => {
    setup();
    await userEvent.click(screen.getByRole("button", { name: "Download" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too much data for one download.");
  });
});
