import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { Retention } from "./Retention";

describe("Retention", () => {
  it("is off by default and saves a chosen period, with a warning first", async () => {
    const onSave = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<Retention months={null} onSave={onSave} />, "en");
    const select = screen.getByRole("combobox", { name: "Delete documents automatically" });
    expect(select).toHaveValue("off");
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();

    await userEvent.selectOptions(select, "12");
    expect(screen.getByText(/more than 12 months ago will be deleted for good/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(onSave).toHaveBeenCalledWith(12);
    expect(await screen.findByRole("status")).toHaveTextContent("Saved.");
  });

  it("can be turned off again", async () => {
    const onSave = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<Retention months={6} onSave={onSave} />, "de");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Dokumente automatisch löschen" }), "off");
    await userEvent.click(screen.getByRole("button", { name: "Speichern" }));
    expect(onSave).toHaveBeenCalledWith(null);
  });

  it("says so when saving fails", async () => {
    const onSave = vi.fn().mockResolvedValue({ ok: false, code: "network" });
    renderWithIntl(<Retention months={null} onSave={onSave} />, "en");
    await userEvent.selectOptions(screen.getByRole("combobox"), "3");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
  });
});
