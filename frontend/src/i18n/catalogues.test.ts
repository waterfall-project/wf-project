// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The files the catalogues are written in (US-5580): the `enums` of each language in a file of
 * their own, the only one of `messages/` the tests of the back read, and the rest in another. Put
 * back in `fr.json`, the enums would be hidden by those of their file when the two are assembled,
 * and no type would say so.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import paths from "../../e2e/catalogue";
import { CATALOGUES } from "./catalogues";

const MESSAGES = join(import.meta.dirname, "..", "..", "messages");

/** A file of `messages/`, by its first-level keys. */
function namespaces(file: string): Record<string, unknown> {
  return JSON.parse(readFileSync(join(MESSAGES, file), "utf-8")) as Record<string, unknown>;
}

describe("the files of the catalogues [US-5580]", () => {
  it("are two for each language, and no other", () => {
    const expected = Object.keys(CATALOGUES).flatMap((locale) => [
      `${locale}.json`,
      `enums.${locale}.json`,
    ]);
    expect(readdirSync(MESSAGES).sort()).toEqual(expected.sort());
  });

  it.each(Object.entries(CATALOGUES))(
    "hold in %s the enums alone in one, everything else in the other, and make the catalogue",
    (locale, catalogue) => {
      const enums = namespaces(`enums.${locale}.json`);
      const others = namespaces(`${locale}.json`);
      expect(Object.keys(enums)).toEqual(["enums"]);
      expect(Object.keys(others)).not.toContain("enums");
      expect(catalogue).toEqual({ ...others, ...enums });
    },
  );

  it("give the paths of e2e/ the same whole reference catalogue", () => {
    expect(paths).toEqual(CATALOGUES.fr);
  });
});
