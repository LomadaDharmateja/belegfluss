import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { UploadOutcome } from "@/api/client";
import { renderWithIntl } from "@/test/renderWithIntl";
import { SAMPLES, SampleInvoices } from "./SampleInvoices";

// The served files themselves (tests run from apps/web), so the bytes are the real ones.
const served = (path: string) => readFileSync(resolve(process.cwd(), "public", path.slice(1)));
const load = async (path: string) => new Blob([served(path)]);
const added: UploadOutcome = { kind: "added", document: {} as never };

describe("SampleInvoices", () => {
  it("uploads both samples byte for byte, named in the user's language", async () => {
    const upload = vi.fn().mockResolvedValue(added);
    const onDone = vi.fn();
    renderWithIntl(<SampleInvoices upload={upload} onDone={onDone} load={load} />, "de");

    await userEvent.click(screen.getByRole("button", { name: "Mit Beispielrechnungen ausprobieren" }));

    expect(upload).toHaveBeenCalledTimes(2);
    const files = upload.mock.calls.map(([file]) => file as File);
    expect(files.map((f) => f.name)).toEqual(["beispiel-xrechnung.xml", "beispiel-rechnung.pdf"]);
    for (const [index, sample] of SAMPLES.entries()) {
      // Same bytes, so the pilot report recognises them by SHA-256 (ADR-0028).
      expect(Buffer.from(await files[index].arrayBuffer()).equals(served(sample.path))).toBe(true);
      expect(files[index].type).toBe(sample.type);
    }
    expect(onDone).toHaveBeenCalledOnce();
  });

  it("says so when the samples can't be added", async () => {
    const upload = vi.fn().mockResolvedValue({ kind: "error", code: "network" });
    renderWithIntl(<SampleInvoices upload={upload} onDone={vi.fn()} load={load} />);

    await userEvent.click(screen.getByRole("button", { name: "Try with sample invoices" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("The samples couldn't be added.");
    expect(upload).toHaveBeenCalledOnce(); // stops at the first failure
  });
});
