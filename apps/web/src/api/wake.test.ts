import { describe, expect, it, vi } from "vitest";
import { wakeApi } from "./wake";

describe("wakeApi", () => {
  it("asks the API's health endpoint once, without waiting for the answer", () => {
    const fetchImpl = vi.fn().mockReturnValue(new Promise(() => {})); // never answers
    const result = wakeApi("https://api.example", fetchImpl);
    expect(result).toBeUndefined();
    expect(fetchImpl).toHaveBeenCalledTimes(1);
    expect(fetchImpl).toHaveBeenCalledWith("https://api.example/health", { cache: "no-store" });
  });

  it("ignores an API that can't be reached", async () => {
    const fetchImpl = vi.fn().mockRejectedValue(new TypeError("fetch failed"));
    expect(() => wakeApi("http://localhost:8000", fetchImpl)).not.toThrow();
    await Promise.resolve(); // the rejection is handled, so nothing is reported as unhandled
  });
});
