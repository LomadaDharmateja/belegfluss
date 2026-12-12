import { readFileSync, readdirSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";
import de from "../../messages/de.json";
import en from "../../messages/en.json";

// The product is called Invoklar (ADR-0040). "belegfluss" stays only as the internal codename
// (packages, settings, Azure names), so it must not reach anything a user reads.
const OLD_NAME = /Belegfluss/;

// Tests run from apps/web (package.json).
const web = process.cwd();
const read = (path: string) => readFileSync(resolve(web, path), "utf-8");

/** Every file whose text users see, apart from the translations. */
const userVisibleFiles = [
  ...readdirSync(resolve(web, "src/legal"))
    .filter((name) => name.endsWith(".tsx"))
    .map((name) => join("src/legal", name)),
  "src/app/impressum/page.tsx",
  "src/app/datenschutz/page.tsx",
  "src/app/nutzungsbedingungen/page.tsx",
  "src/components/Footer.tsx",
  "public/samples/NOTICE.txt",
];

describe("the product name", () => {
  it("is Invoklar in both languages", () => {
    expect(en.app.name).toBe("Invoklar");
    expect(de.app.name).toBe("Invoklar");
  });

  it("no translation uses the old name", () => {
    const texts = [JSON.stringify(de), JSON.stringify(en)];
    for (const text of texts) expect(text).not.toMatch(OLD_NAME);
  });

  it.each(userVisibleFiles)("%s doesn't use the old name", (path) => {
    expect(read(path)).not.toMatch(OLD_NAME);
  });
});
