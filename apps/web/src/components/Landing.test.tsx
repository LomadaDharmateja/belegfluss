import { afterEach, describe, expect, it, vi } from "vitest";
import { renderWithIntl } from "@/test/renderWithIntl";
import { Landing } from "./Landing";

describe("Landing", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("wakes the API once, so it is up by the time the visitor has signed in", () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("{}"));
    vi.stubGlobal("fetch", fetchMock);
    renderWithIntl(<Landing signIn={null} apiBaseUrl="https://api.example" />, "en");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith("https://api.example/health", { cache: "no-store" });
  });

  it("wakes nothing without an API address", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    renderWithIntl(<Landing signIn={null} />, "en");
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
