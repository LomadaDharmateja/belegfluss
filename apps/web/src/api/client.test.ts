import { describe, expect, it, vi } from "vitest";
import { fetchOrganisation, type ApiClient } from "./client";

/** A client whose GET /me answers with `data`, or throws like a network failure. */
function clientAnswering(data: unknown): ApiClient {
  const get = data instanceof Error ? vi.fn().mockRejectedValue(data) : vi.fn().mockResolvedValue({ data });
  return { GET: get } as unknown as ApiClient;
}

const me = { user_id: "u", organizations: [{ id: "org-1" }], terms_version: "2026-12-04", research_consent: false };

describe("fetchOrganisation", () => {
  it("gives the organisation once the terms are accepted", async () => {
    const result = await fetchOrganisation(clientAnswering({ ...me, terms_accepted: true }));
    expect(result).toEqual({ kind: "org", orgId: "org-1" });
  });

  it("asks for the terms first when they aren't accepted", async () => {
    const result = await fetchOrganisation(clientAnswering({ ...me, terms_accepted: false }));
    expect(result).toEqual({ kind: "terms", version: "2026-12-04" });
  });

  it("reports an error when /me fails or can't be reached", async () => {
    expect(await fetchOrganisation(clientAnswering(undefined))).toEqual({ kind: "error" });
    expect(await fetchOrganisation(clientAnswering(new TypeError("offline")))).toEqual({ kind: "error" });
  });
});
