// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import en from "../../messages/en.json" with { type: "json" };
import fr from "../../messages/fr.json" with { type: "json" };
import { accountButtonName } from "./realm";

// The names the button takes on screen, written here and not read: the harness follows the
// catalogues, so a label that changes in one of them is told by this list alone.
const SHOWN = [
  ["French", fr, ["Compte de Jeanne Montgolfier, JM", "Compte de Jeanne Montgolfier"]],
  ["English", en, ["Account of Jeanne Montgolfier, JM", "Account of Jeanne Montgolfier"]],
] as const;

describe("the name of the button of the account", () => {
  it.each(SHOWN)(
    "is recognised in %s, with initials or without [US-5360]",
    (_, catalogue, shown) => {
      const { label, labelWithoutInitials } = catalogue.accountMenu;
      const written = [label, labelWithoutInitials].map((message) =>
        message.replace("{name}", "Jeanne Montgolfier").replace("{initials}", "JM"),
      );
      expect(written).toEqual(shown);
      for (const name of written) {
        expect(name).toMatch(accountButtonName("Jeanne Montgolfier"));
      }
    },
  );

  it("reads the name of the person as written, not as a pattern [US-5360]", () => {
    const pattern = accountButtonName("J. (Jo) Doe");
    expect("Account of J. (Jo) Doe, JD").toMatch(pattern);
    expect("Account of Jx Jo Doe, JD").not.toMatch(pattern);
  });
});
