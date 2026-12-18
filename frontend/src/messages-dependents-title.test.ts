// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

import { describe, expect, it } from "vitest";

import en from "../messages/en.json";
import fr from "../messages/fr.json";

describe("the title of the section of amendments and own estimates", () => {
  it("names the amendments and the own estimates of the risks, in both languages [US-4710]", () => {
    expect(fr.revisionScreen.dependents.title).toBe("Avenants et devis propres des risques");
    expect(en.revisionScreen.dependents.title).toBe("Amendments and own estimates of risks");
  });
});
