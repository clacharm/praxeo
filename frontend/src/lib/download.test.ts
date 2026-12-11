import { describe, expect, it } from "vitest";

import { attachmentName } from "./download";

describe("attachmentName", () => {
  it("lit le nom annoncé, sinon garde le nom par défaut", () => {
    expect(attachmentName('attachment; filename="pae-concevoir-alice.pdf"', "pae.pdf")).toBe("pae-concevoir-alice.pdf");
    expect(attachmentName("attachment", "pae.pdf")).toBe("pae.pdf");
    expect(attachmentName(undefined, "pae.pdf")).toBe("pae.pdf");
  });
});
