import { describe, expect, it } from "vitest";
import { readImpressum } from "./impressum";

describe("readImpressum", () => {
  it("splits the address into lines", () => {
    const impressum = readImpressum({
      IMPRESSUM_NAME: " Erika Mustermann ",
      IMPRESSUM_ADDRESS: "Musterstraße 1 | 12345 Musterstadt|",
      IMPRESSUM_EMAIL: "kontakt@example.org",
    });
    expect(impressum).toEqual({
      configured: true,
      name: "Erika Mustermann",
      address: ["Musterstraße 1", "12345 Musterstadt"],
      email: "kontakt@example.org",
    });
  });

  it("is not configured while any part is missing", () => {
    expect(readImpressum({ IMPRESSUM_NAME: "Erika Mustermann" }).configured).toBe(false);
    expect(readImpressum({}).configured).toBe(false);
  });
});
