// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";

import { parsedEntry } from "./cell-values";
import type { DurationUnit, EntryKind } from "./columns";

interface CorpusEntry {
  readonly note: string;
  readonly text: string;
  readonly language: Locale;
  readonly kind: "decimal" | "money" | "integer" | "duration" | "date";
  readonly value?: string;
  readonly refused?: "notANumber" | "twoDecimals" | "notADuration" | "notADate";
}

/** The corpus the back replays too (`backend/tests/test_cell_reading.py`). */
const CORPUS = (
  JSON.parse(readFileSync(`${import.meta.dirname}/../../../../fixtures/entries.json`, "utf-8")) as {
    entries: CorpusEntry[];
  }
).entries;

/** The kind of entry of a cell of this type, the suffixes being those of the language. */
function kindOf(entry: CorpusEntry): EntryKind {
  if (entry.kind === "duration") {
    return {
      type: "duration",
      suffix: (unit: DurationUnit) => CATALOGUES[entry.language].enums.DurationUnit[unit],
      written: (value) => value,
    };
  }
  return entry.kind === "date" ? { type: "date" } : { type: entry.kind, nullable: false };
}

describe("the entries of the common corpus, read in the language of the user", () => {
  it("is well formed and covers every kind, language and refusal [WF-INTF-0180-A]", () => {
    const kinds = ["decimal", "money", "integer", "duration", "date"];
    const languages = Object.keys(CATALOGUES);
    for (const entry of CORPUS) {
      const title = `${entry.language} ${entry.kind} « ${entry.text} »`;
      expect(languages, title).toContain(entry.language);
      expect(kinds, title).toContain(entry.kind);
      expect((entry.value === undefined) !== (entry.refused === undefined), title).toBe(true);
    }
    expect(new Set(CORPUS.map((entry) => entry.kind))).toEqual(new Set(kinds));
    expect(new Set(CORPUS.map((entry) => entry.language))).toEqual(new Set(languages));
    expect(new Set(CORPUS.flatMap((entry) => entry.refused ?? []))).toEqual(
      new Set(["notANumber", "twoDecimals", "notADuration", "notADate"]),
    );
    for (const kind of kinds) {
      for (const language of languages) {
        const couple = CORPUS.filter((entry) => entry.kind === kind && entry.language === language);
        expect(
          couple.some((entry) => entry.value !== undefined),
          `${language} ${kind} has a value`,
        ).toBe(true);
        expect(
          couple.some((entry) => entry.refused !== undefined),
          `${language} ${kind} has a refusal`,
        ).toBe(true);
      }
    }
  });

  it.each(
    CORPUS.map(
      (entry) =>
        [`${entry.language} ${entry.kind} « ${entry.text} » (${entry.note})`, entry] as const,
    ),
  )("%s reads as the back reads it [WF-INTF-0180-A]", (_title, entry) => {
    const read = parsedEntry(kindOf(entry), entry.text, entry.language);
    expect(read).toEqual(
      entry.refused === undefined ? { value: entry.value } : { problem: entry.refused },
    );
  });
});
