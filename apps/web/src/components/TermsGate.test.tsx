import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { TermsGate } from "./TermsGate";

const ACCEPT =
  "I accept the terms of use including the data processing agreement and have read the privacy policy.";

describe("TermsGate", () => {
  it("continues only after the terms are accepted, without research consent by default", async () => {
    const onAccept = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<TermsGate onAccept={onAccept} onDecline={vi.fn()} />, "en");
    const button = screen.getByRole("button", { name: "Accept and continue" });
    expect(button).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: /Optional:/ })).not.toBeChecked();

    await userEvent.click(screen.getByRole("checkbox", { name: ACCEPT }));
    await userEvent.click(button);
    expect(onAccept).toHaveBeenCalledWith(false);
  });

  it("passes the optional research consent when ticked", async () => {
    const onAccept = vi.fn().mockResolvedValue({ ok: true });
    renderWithIntl(<TermsGate onAccept={onAccept} onDecline={vi.fn()} />, "de");
    await userEvent.click(screen.getByRole("checkbox", { name: /^Ich akzeptiere/ }));
    await userEvent.click(screen.getByRole("checkbox", { name: /^Freiwillig:/ }));
    await userEvent.click(screen.getByRole("button", { name: "Zustimmen und weiter" }));
    expect(onAccept).toHaveBeenCalledWith(true);
  });

  it("links the texts and lets the person decline", async () => {
    const onDecline = vi.fn();
    renderWithIntl(<TermsGate onAccept={vi.fn()} onDecline={onDecline} />, "en");
    expect(screen.getByRole("link", { name: "Privacy policy" })).toHaveAttribute("href", "/datenschutz");
    expect(
      screen.getByRole("link", { name: "Terms of use with the data processing agreement" }),
    ).toHaveAttribute("href", "/nutzungsbedingungen");
    await userEvent.click(screen.getByRole("button", { name: "Don't accept and sign out" }));
    expect(onDecline).toHaveBeenCalled();
  });

  it("shows a translated error", async () => {
    const onAccept = vi.fn().mockResolvedValue({ ok: false, code: "terms.outdated" });
    renderWithIntl(<TermsGate onAccept={onAccept} onDecline={vi.fn()} />, "en");
    await userEvent.click(screen.getByRole("checkbox", { name: ACCEPT }));
    await userEvent.click(screen.getByRole("button", { name: "Accept and continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The terms have changed.");
  });
});
