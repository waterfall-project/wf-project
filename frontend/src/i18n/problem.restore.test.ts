// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { offTheWire, say } from "@/test/refusals";

import { CATALOGUES } from "./catalogues";
import type { ProblemText } from "./problem";

describe("the reasons of a restore test", () => {
  const failed = (reasons: unknown): Promise<ProblemText> =>
    offTheWire({ code: "RESTORE_TEST_FAILED", params: { reasons } });

  it("says every reason in the order of the test, joined as the language joins [US-5090]", async () => {
    const reasons = ["not_started", "indicators_differ", "overdue"];
    expect(say(await failed(reasons), "en")).toBe(
      `${CATALOGUES.en.errors.RESTORE_TEST_FAILED} Reasons: ${CATALOGUES.en.enums.RestoreTestReason.not_started}, ${CATALOGUES.en.enums.RestoreTestReason.indicators_differ} and ${CATALOGUES.en.enums.RestoreTestReason.overdue}.`,
    );
    expect(say(await failed(reasons), "fr")).toBe(
      `${CATALOGUES.fr.errors.RESTORE_TEST_FAILED} Motifs : ${CATALOGUES.fr.enums.RestoreTestReason.not_started}, ${CATALOGUES.fr.enums.RestoreTestReason.indicators_differ} et ${CATALOGUES.fr.enums.RestoreTestReason.overdue}.`,
    );
  });

  it("drops a reason it has no label for, and tells a single one in the singular [US-5090]", async () => {
    expect(say(await failed(["projects_differ", "inconnu"]), "en")).toBe(
      `${CATALOGUES.en.errors.RESTORE_TEST_FAILED} Reason: ${CATALOGUES.en.enums.RestoreTestReason.projects_differ}.`,
    );
    expect(say(await failed(["inconnu"]), "en")).toBe(CATALOGUES.en.errors.RESTORE_TEST_FAILED);
  });

  it.each([null, "x", 3, [1, null]])(
    "says the sentence alone for reasons that are not a list of codes (%j) [US-5090]",
    async (reasons) => {
      expect(say(await failed(reasons), "fr")).toBe(CATALOGUES.fr.errors.RESTORE_TEST_FAILED);
    },
  );
});
