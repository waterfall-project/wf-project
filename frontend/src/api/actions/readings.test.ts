// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { afterEach, describe, expect, it, vi } from "vitest";

import { noteUnlistedReading } from "./readings";

// The note of a page read whole out of the closed list (US-5740): what it writes in the log of the
// server, and what a request that sends anything else writes there.
const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
afterEach(() => {
  warn.mockClear();
});

describe("the note of a page read whole out of the closed list", () => {
  it("writes the reason and the screen in the log of the server [US-5740]", async () => {
    await noteUnlistedReading("undeclared", "/projects/p-1/revisions/r-1/planning");
    expect(warn).toHaveBeenCalledExactlyOnceWith(
      "A gesture read its page whole, out of the closed list: undeclared, on /projects/p-1/revisions/r-1/planning",
    );
  });

  it.each([
    "compared",
    "submenu",
    "undoneStructure",
    "undoneRisk",
    "undoneUnshown",
    "amendmentInArrears",
    "anything a request says",
    "",
  ])("writes nothing for %j, which is no reading out of the list [US-5740]", async (why) => {
    await noteUnlistedReading(why, "/projects");
    expect(warn).not.toHaveBeenCalled();
  });

  it.each(["/projects\nforged line", "https://elsewhere.example/", "/".padEnd(400, "a")])(
    "does not write an address that is not the path of a screen: %j [US-5740]",
    async (screen) => {
      await noteUnlistedReading("undeclared", screen);
      expect(warn).toHaveBeenCalledExactlyOnceWith(
        "A gesture read its page whole, out of the closed list: undeclared, on an unknown screen",
      );
    },
  );
});
