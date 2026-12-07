import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { AccountantDownload } from "./AccountantDownload";
import { forgetLinkTokens } from "./LinkAction";

const TOKEN = "x".repeat(22); // a made-up link token (22 URL-safe characters)
const INFO = {
  organization: "Muster GmbH",
  period_start: "2026-11-01",
  period_end: "2026-11-30",
  documents: 12,
  expires_at: "2026-12-21T07:00:00Z",
};

afterEach(() => {
  window.history.replaceState(null, "", "/");
  forgetLinkTokens();
});

describe("AccountantDownload", () => {
  it("shows whose documents and which month, then downloads the ZIP", async () => {
    window.history.replaceState(null, "", `/download#${TOKEN}`);
    const zip = new Blob(["zip"]);
    const props = {
      load: vi.fn().mockResolvedValue({ ok: true, info: INFO }),
      download: vi.fn().mockResolvedValue({ ok: true, zip }),
      save: vi.fn(),
    };
    renderWithIntl(<AccountantDownload {...props} />);
    expect(await screen.findByText("Muster GmbH shares its approved documents for November 2026: 12 documents.")).toBeInTheDocument();
    expect(window.location.href).not.toContain(TOKEN);

    await userEvent.click(screen.getByRole("button", { name: "Download ZIP" }));
    expect(props.download).toHaveBeenCalledWith(TOKEN);
    expect(props.save).toHaveBeenCalledWith(zip, "belegfluss-2026-11.zip");
  });

  it("says when the link is no longer valid", async () => {
    window.history.replaceState(null, "", `/download#${TOKEN}`);
    const props = {
      load: vi.fn().mockResolvedValue({ ok: false, code: "export.invalid_link" }),
      download: vi.fn(),
    };
    renderWithIntl(<AccountantDownload {...props} />, "de");
    expect(await screen.findByText(/Bitte fragen Sie das Unternehmen nach einem neuen/)).toBeInTheDocument();
    expect(props.download).not.toHaveBeenCalled();
  });
});
