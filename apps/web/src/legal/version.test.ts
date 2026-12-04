import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { TERMS_VERSION } from "./version";

describe("legal texts version", () => {
  it("is the version the API asks users to accept", () => {
    // Tests run from apps/web (package.json); the API is its sibling.
    const api = readFileSync(resolve(process.cwd(), "../api/src/belegfluss/legal.py"), "utf-8");
    expect(api).toMatch(new RegExp(`^TERMS_VERSION = "${TERMS_VERSION}"$`, "m"));
  });
});
