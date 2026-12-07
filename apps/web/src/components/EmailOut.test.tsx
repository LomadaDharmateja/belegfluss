import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { EmailStatusOut } from "@/api/client";
import { renderWithIntl } from "@/test/renderWithIntl";
import { EmailOut } from "./EmailOut";

const NONE: EmailStatusOut = { available: true, notes: null, accountant: null, last_link: null };
const SET: EmailStatusOut = {
  available: true,
  notes: {
    address: "me@example.test",
    language: "en",
    confirmed: true,
    requested_at: "2026-12-07T09:00:00Z",
    confirmed_at: "2026-12-07T09:05:00Z",
  },
  accountant: {
    address: "kanzlei@example.test",
    language: "de",
    confirmed: false,
    requested_at: "2026-12-07T10:00:00Z",
    confirmed_at: null,
  },
  last_link: {
    period_start: "2026-11-01",
    period_end: "2026-11-30",
    sent_at: "2026-12-07T07:00:00Z",
    expires_at: "2026-12-21T07:00:00Z",
    downloads: 2,
    revoked: false,
  },
};

function setup(status: EmailStatusOut, overrides: Partial<Parameters<typeof EmailOut>[0]> = {}, locale: "de" | "en" = "en") {
  const props = {
    status,
    onSave: vi.fn().mockResolvedValue({ ok: true }),
    onTurnOff: vi.fn().mockResolvedValue({ ok: true }),
    onReload: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  };
  renderWithIntl(<EmailOut {...props} />, locale);
  return props;
}

describe("EmailOut", () => {
  it("sends a confirmation link for a new address and says nothing else is sent until confirmed", async () => {
    const props = setup(NONE);
    const [notesField] = screen.getAllByLabelText("Email address");
    await userEvent.type(notesField, "me@example.test");
    await userEvent.click(screen.getAllByRole("button", { name: "Send confirmation link" })[0]);
    expect(props.onSave).toHaveBeenCalledWith("notes", "me@example.test", "en");
    expect(props.onReload).toHaveBeenCalledOnce();
    expect(await screen.findByText(/Nothing else is sent until it is confirmed/)).toBeInTheDocument();
  });

  it("shows confirmed and pending addresses and the last link to the accountant", () => {
    setup(SET);
    expect(screen.getByText("On: me@example.test")).toBeInTheDocument();
    expect(screen.getByText(/Waiting for confirmation: kanzlei@example.test/)).toBeInTheDocument();
    expect(screen.getByText(/November 2026, downloaded 2 times/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Send the link again" })).toBeInTheDocument();
  });

  it("turns the accountant off", async () => {
    const props = setup(SET);
    const offButtons = screen.getAllByRole("button", { name: "Turn off" });
    await userEvent.click(offButtons[1]);
    expect(props.onTurnOff).toHaveBeenCalledWith("accountant");
  });

  it("shows a translated error", async () => {
    setup(NONE, { onSave: vi.fn().mockResolvedValue({ ok: false, code: "email.limit_reached" }) }, "de");
    await userEvent.type(screen.getAllByLabelText("E-Mail-Adresse")[1], "kanzlei@example.test");
    await userEvent.click(screen.getAllByRole("button", { name: "Bestätigungslink senden" })[1]);
    expect(await screen.findByRole("alert")).toHaveTextContent("zu viele Bestätigungs-E-Mails");
  });
});
