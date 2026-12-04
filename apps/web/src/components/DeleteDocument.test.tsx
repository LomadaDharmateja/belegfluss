import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { DeleteDocument } from "./DeleteDocument";

describe("DeleteDocument", () => {
  it("deletes only after asking once more", async () => {
    const onDelete = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<DeleteDocument onDelete={onDelete} />);

    await userEvent.click(screen.getByRole("button", { name: "Delete …" }));
    expect(onDelete).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete" }));

    expect(onDelete).toHaveBeenCalledOnce();
  });

  it("can be cancelled", async () => {
    const onDelete = vi.fn();
    renderWithIntl(<DeleteDocument onDelete={onDelete} />, "de");

    await userEvent.click(screen.getByRole("button", { name: "Löschen …" }));
    await userEvent.click(screen.getByRole("button", { name: "Abbrechen" }));

    expect(onDelete).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Löschen …" })).toBeInTheDocument();
  });

  it("explains a failed deletion", async () => {
    const onDelete = vi.fn().mockResolvedValue({ ok: false, code: "document.delete_failed" });
    renderWithIntl(<DeleteDocument onDelete={onDelete} />);

    await userEvent.click(screen.getByRole("button", { name: "Delete …" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The document couldn't be deleted.");
  });
});
