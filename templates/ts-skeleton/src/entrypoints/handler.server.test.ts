import { describe, expect, it } from "vitest";

import { handleServerArchive } from "./handler.server";

describe("handleServerArchive", () => {
  it("archives a draft with the trimmed reason", () => {
    expect(handleServerArchive("item-1", "Hello", " obsolete ")).toEqual({
      kind: "archived",
      id: "item-1",
      reason: "obsolete",
    });
  });

  it("rejects ids that could escape a path", () => {
    expect(() => handleServerArchive("../evil", "Hello", "obsolete")).toThrow("Invalid ItemId");
  });
});
