// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { nameInitials } from "./initials";

describe("the initials of the name the API gives an account", () => {
  it.each([
    ["Camille Martin", "CM"],
    ["  Jean  de la Fontaine ", "JF"],
    ["éric moreau", "ÉM"],
    ["Prince", "P"],
    ["   ", ""],
    [null, ""],
  ])("are those of the first and the last words of %j: %j [WF-ADM-0080-A]", (name, shown) => {
    expect(nameInitials(name, "fr")).toBe(shown);
  });
});
