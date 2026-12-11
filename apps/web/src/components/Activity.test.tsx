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

describe("Activity", () => {
  it("names each action and who did it, and loads older events", async () => {
    const onMore = vi.fn().mockResolvedValue(OLDER);
    renderWithIntl(<Activity first={FIRST} onMore={onMore} />, "en");
    expect(screen.getByText("Document deleted after the retention period")).toBeInTheDocument();
    expect(screen.getByText("by Belegfluss")).toBeInTheDocument();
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
