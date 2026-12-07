import { screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { tokenFromHash } from "@/api/client";
import { renderWithIntl } from "@/test/renderWithIntl";
import { forgetLinkTokens, LinkAction } from "./LinkAction";

const TOKEN = "x".repeat(22); // a made-up link token (22 URL-safe characters)

afterEach(() => {
  window.history.replaceState(null, "", "/");
  forgetLinkTokens();
});

describe("tokenFromHash", () => {
  it("accepts only a plausible token", () => {
    expect(tokenFromHash(`#${TOKEN}`)).toBe(TOKEN);
    expect(tokenFromHash("")).toBeNull();
    expect(tokenFromHash("#short")).toBeNull();
    expect(tokenFromHash("#<script>alert(1)</script>abcdefghij")).toBeNull();
  });
});

describe("LinkAction", () => {
  it("sends the fragment's token and removes it from the address bar", async () => {
    window.history.replaceState(null, "", `/email/confirm#${TOKEN}`);
    const perform = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<LinkAction action="confirm" perform={perform} />);
    expect(await screen.findByText("Thank you: the address is confirmed.")).toBeInTheDocument();
    expect(perform).toHaveBeenCalledExactlyOnceWith(TOKEN);
    expect(window.location.hash).toBe("");
    expect(window.location.href).not.toContain(TOKEN);
  });

  it("sends the token once even when the page mounts twice, as it does after hydration", async () => {
    // AuthProvider renders the page without MsalProvider during hydration and inside it afterwards,
    // so React replaces the page right after it loaded: the first copy has already taken the token
    // out of the address bar (found on dev, 2026-12-07).
    window.history.replaceState(null, "", `/email/confirm#${TOKEN}`);
    const perform = vi.fn().mockResolvedValue({ ok: true });
    const first = renderWithIntl(<LinkAction action="confirm" perform={perform} />);
    first.unmount();
    renderWithIntl(<LinkAction action="confirm" perform={perform} />);
    expect(await screen.findByText("Thank you: the address is confirmed.")).toBeInTheDocument();
    expect(perform).toHaveBeenCalledExactlyOnceWith(TOKEN);
  });

  it("says that these emails stop, not every email to the address", async () => {
    // Found on dev (2026-12-07): with the same address for the notes and the accountant, the notes'
    // stop link ended only the notes, as it should, but the page said "this address gets no more
    // emails from Belegfluss".
    window.history.replaceState(null, "", `/email/stop#${TOKEN}`);
    const perform = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<LinkAction action="stop" perform={perform} />);
    expect(await screen.findByText("Done: you'll get no more of these emails from Belegfluss.")).toBeInTheDocument();
  });

  it("says when a link is no longer valid", async () => {
    window.history.replaceState(null, "", `/email/stop#${TOKEN}`);
    const perform = vi.fn().mockResolvedValue({ ok: false, code: "email.invalid_link" });
    renderWithIntl(<LinkAction action="stop" perform={perform} />, "de");
    expect(await screen.findByText(/Dieser Link ist nicht mehr gültig/)).toBeInTheDocument();
  });

  it("calls nothing without a token", async () => {
    window.history.replaceState(null, "", "/email/confirm");
    const perform = vi.fn();
    renderWithIntl(<LinkAction action="confirm" perform={perform} />);
    expect(await screen.findByText(/no longer valid/)).toBeInTheDocument();
    expect(perform).not.toHaveBeenCalled();
  });
});
