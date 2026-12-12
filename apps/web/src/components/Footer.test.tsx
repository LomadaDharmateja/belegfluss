import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { Footer } from "./Footer";

describe("Footer", () => {
  it("links the legal pages and the feedback address", () => {
    renderWithIntl(<Footer feedbackEmail="kontakt@example.org" />, "de");
    expect(screen.getByRole("link", { name: "Impressum" })).toHaveAttribute("href", "/impressum");
    expect(screen.getByRole("link", { name: "Datenschutz" })).toHaveAttribute("href", "/datenschutz");
    expect(screen.getByRole("link", { name: "Nutzungsbedingungen" })).toHaveAttribute(
      "href",
      "/nutzungsbedingungen",
    );
    expect(screen.getByRole("link", { name: "Feedback" })).toHaveAttribute(
      "href",
      "mailto:kontakt@example.org?subject=Invoklar%20Feedback",
    );
  });

  it("links the help page on AI reading (EU AI Act Art. 4)", () => {
    renderWithIntl(<Footer feedbackEmail="" />, "en");
    expect(screen.getByRole("link", { name: "How AI reading works" })).toHaveAttribute("href", "/hilfe");
  });

  it("has no feedback link while no address is configured", () => {
    renderWithIntl(<Footer feedbackEmail="" />, "en");
    expect(screen.getByRole("link", { name: "Privacy" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Feedback" })).not.toBeInTheDocument();
  });
});
