import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { InboundStatusOut } from "@/api/client";
import { renderWithIntl } from "@/test/renderWithIntl";
import { EmailInbox } from "./EmailInbox";

const OFF: InboundStatusOut = { available: true, enabled: false, created_at: null, rotated_at: null, recent: [] };
const ON: InboundStatusOut = {
  available: true,
  enabled: true,
  created_at: "2026-12-07T09:00:00Z",
  rotated_at: null,
  recent: [
    { received_at: "2026-12-07T10:00:00Z", accepted: 1, duplicates: 1, rejected: 2 },
    { received_at: "2026-12-07T09:30:00Z", accepted: 0, duplicates: 0, rejected: 0 },
  ],
};
const ADDRESS = "abcdefghijklmnopqrstuvwxyz@in.example.test";

function setup(status: InboundStatusOut, overrides: Partial<Parameters<typeof EmailInbox>[0]> = {}, locale: "de" | "en" = "en") {
  const props = {
    status,
    onIssue: vi.fn().mockResolvedValue({ ok: true, address: ADDRESS }),
    onTurnOff: vi.fn().mockResolvedValue({ ok: true }),
    onReload: vi.fn().mockResolvedValue(undefined),
    copy: vi.fn().mockResolvedValue(undefined),
    ...overrides,
  };
  const view = renderWithIntl(<EmailInbox {...props} />, locale);
  return { props, view };
}

describe("EmailInbox", () => {
  it("is off until turned on, then shows the address once with a copy button", async () => {
    const { props } = setup(OFF);
    expect(screen.getByText("The email inbox is off.")).toBeInTheDocument();
    expect(screen.queryByText(ADDRESS)).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Turn on email inbox" }));
    expect(props.onIssue).toHaveBeenCalledOnce();
    expect(props.onReload).toHaveBeenCalledOnce();
    expect(await screen.findByText(ADDRESS)).toBeInTheDocument();
    expect(screen.getByText(/shown only once/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Copy" }));
    expect(props.copy).toHaveBeenCalledWith(ADDRESS);
    expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("never shows an address it didn't just create", () => {
    setup(ON);
    expect(screen.queryByText(/@in\.example\.test/)).not.toBeInTheDocument();
    expect(screen.getByText(/shown only when it is created/)).toBeInTheDocument();
  });

  it("asks before replacing the address, because the old one stops at once", async () => {
    const { props } = setup(ON);
    await userEvent.click(screen.getByRole("button", { name: "New address" }));
    expect(props.onIssue).not.toHaveBeenCalled();
    expect(screen.getByText(/stops working at once, including forwarding rules/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(props.onIssue).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("button", { name: "New address" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes" }));
    expect(props.onIssue).toHaveBeenCalledOnce();
    expect(await screen.findByText(ADDRESS)).toBeInTheDocument();
  });

  it("asks before turning off", async () => {
    const { props } = setup(ON);
    await userEvent.click(screen.getByRole("button", { name: "Turn off" }));
    expect(screen.getByText(/Turn the email inbox off\?/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Yes" }));
    expect(props.onTurnOff).toHaveBeenCalledOnce();
    expect(props.onReload).toHaveBeenCalledOnce();
  });

  it("lists recent emails with counts only", () => {
    setup(ON);
    expect(screen.getByText(/1 new invoice, 1 already there, 2 not invoices/)).toBeInTheDocument();
    expect(screen.getByText(/no new invoice$/)).toBeInTheDocument();
  });

  it("shows a translated error", async () => {
    setup(OFF, { onIssue: vi.fn().mockResolvedValue({ ok: false, code: "inbound.unavailable" }) }, "de");
    await userEvent.click(screen.getByRole("button", { name: "E-Mail-Postfach einschalten" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Der Empfang per E-Mail ist noch nicht eingerichtet.");
  });
});
