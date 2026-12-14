import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { ActivityOut } from "@/api/client";
import { renderWithIntl } from "@/test/renderWithIntl";
import { Activity } from "./Activity";

const FIRST: ActivityOut = {
  events: [
    { action: "document.expired", at: "2026-12-11T10:00:00Z", actor: "system", target_id: "00000000-0000-0000-0000-000000000001" },
    { action: "retention.changed", at: "2026-12-11T09:00:00Z", actor: "you", target_id: null },
  ],
  next_before: "2026-12-11T09:00:00Z",
};
const OLDER: ActivityOut = {
  events: [{ action: "something.new", at: "2026-12-10T09:00:00Z", actor: "member", target_id: null }],
  next_before: null,
};

// Every action the API records with an organisation (audit.record / audit_action in apps/api).
// Actions without one (terms.accepted, account.exported, user.*) never reach this list.
const ORG_ACTIONS = [
  "org.created",
  "document.uploaded",
  "document.received_by_email",
  "document.processed",
  "document.failed",
  "document.reopened",
  "document.deleted",
  "document.expired",
  "invoice.corrected",
  "export.created",
  "export.link_sent",
  "export.downloaded_by_link",
  "email.requested",
  "email.confirmed",
  "email.stopped",
  "email.turned_off",
  "inbound.address_issued",
  "inbound.disabled",
  "retention.changed",
];

describe("Activity", () => {
  // Regression (prod, 2026-12-14): "document.uploaded" and "document.received_by_email" showed as raw keys.
  it.each(["en", "de"] as const)("has a label for every action the API records (%s)", (locale) => {
    const events = ORG_ACTIONS.map((action, i) => ({
      action,
      at: `2026-12-11T10:${String(i).padStart(2, "0")}:00Z`,
      actor: "system" as const,
      target_id: null,
    }));
    renderWithIntl(<Activity first={{ events, next_before: null }} onMore={vi.fn()} />, locale);
    const unlabelled = ORG_ACTIONS.filter((action) => screen.queryByText(action) !== null);
    expect(unlabelled).toEqual([]);
  });

  it("names each action and who did it, and loads older events", async () => {
    const onMore = vi.fn().mockResolvedValue(OLDER);
    renderWithIntl(<Activity first={FIRST} onMore={onMore} />, "en");
    expect(screen.getByText("Document deleted after the retention period")).toBeInTheDocument();
    expect(screen.getByText("by Invoklar")).toBeInTheDocument();
    expect(screen.getByText("Retention setting changed")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Show older" }));
    expect(onMore).toHaveBeenCalledWith("2026-12-11T09:00:00Z");
    expect(await screen.findByText("something.new")).toBeInTheDocument(); // an unknown action shows as stored
    expect(screen.queryByRole("button", { name: "Show older" })).not.toBeInTheDocument();
  });

  it("says when nothing is recorded yet", () => {
    renderWithIntl(<Activity first={{ events: [], next_before: null }} onMore={vi.fn()} />, "de");
    expect(screen.getByText("Noch nichts aufgezeichnet.")).toBeInTheDocument();
  });
});
