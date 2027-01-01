// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { example } from "@/test/fixtures";

import { initials, nameInitials } from "./initials";

type User = components["schemas"]["User"];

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

describe("the initials of a compound name", () => {
  // `display_name` is one string and the contract does not say where the first name ends, so
  // its words are cut at the first and the last, which `initials` need not do.
  it("differ between the single name of a contributor and the two names of an account [WF-ADM-0080-A]", () => {
    expect(nameInitials("Anne Marie Le Gall", "fr")).toBe("AG");
    expect(initials({ first_name: "Anne Marie", last_name: "Le Gall", label: null }, "fr")).toBe(
      "AL",
    );
  });
});

describe("the initials of a technical account", () => {
  it("are those of its label, which stands for its name [WF-ADM-0210-A] [US-5290]", () => {
    const [technical] = (example("users_technical") as { items: User[] }).items;
    expect(technical).toMatchObject({ first_name: null, last_name: null });
    expect(technical && initials(technical, "fr")).toBe("SE");
  });
});
