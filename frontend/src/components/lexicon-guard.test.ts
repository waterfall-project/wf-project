// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The guard of the lexicon of the screens of an amendment and of a risk (US-4970, #6414): the words
 * of how the branches are made — « différentiel », « structure principale », « base », « recomposer »,
 * « élagué », « réduit », « devis propre », « ce qu'il désigne » — are no longer said to the user,
 * who reads of the amendment, the risk, the project and what the amendment or the risk changes. The
 * sources are read, as the other guards of this directory read them: every text of the catalogs
 * `messages/fr.json` and `en.json`, and every page of help (`help/`), in both languages. The words
 * are matched by precise expressions, because a bare « base » would refuse « base de données »,
 * « database » or « base amount » — words of the project that mean nothing of a branch:
 *
 * - French: « différentiel » (and « structure différentielle »), « structure principale »,
 *   « recompos… » (recomposer, recomposition), « élagu… », « réduit à ce qu… » (a risk estimate
 *   reduced to what it designates; not « se réduit au projet »), « devis propre » (« chiffrage du
 *   risque »), « ce qu'il désigne » and « ce que l'avenant désigne », « sa base » and « nouvelle
 *   base » (the base of a branch; not « base de comparaison », « la base » of a computation, nor
 *   « base de données »).
 * - English: « differential », « main structure », « recompos… », « pruned », « reduced to what »,
 *   « own estimate » (« risk estimate »), « what it designates » and « what the amendment
 *   designates », « its base » and « new base » (not « base of the project », « base amount »,
 *   « database »).
 *
 * Three kinds of text stay out of the guard, and each says why:
 *
 * - **The quotations of the glossary** of a notion (the lines `> **Term** — …` of `help/…/notions/`):
 *   `help.test.ts` demands them word for word from the glossary of the specification, which keeps its
 *   terms (« Différentiel », « Structure de coûts »).
 * - **The target of a link** of a page of help, a file name: `notions/avenant-et-differentiel.md` keeps
 *   its name, which the help and its tests cite.
 * - **The texts of the update of a branch** (the namespaces `UPDATE_NAMESPACES`, and the pages of
 *   help, for the three phrases `UPDATE_PHRASES`): « garde une valeur contre le projet », « ce qu'il
 *   désigne » and « nouvelle base » are those of the report of the update, which US-4980 rewrites with
 *   its screen; its lot empties this exemption.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const FRONT = join(import.meta.dirname, "..", "..");

type Language = "fr" | "en";

/** The words that no text shown says any more, by language. */
const REFUSED: Readonly<Record<Language, readonly RegExp[]>> = {
  fr: [
    /diff[ée]rentiel/i,
    /structure principale/i,
    /recompos/i,
    /[ée]lagu/i,
    /r[ée]duit(?:e|s|es)? [àa] ce (?:qu|que)/i,
    /devis propre/i,
    /\b(?:sa|nouvelle) base\b(?! de donn[ée]es)/i,
  ],
  en: [
    /differential/i,
    /main structure/i,
    /recompos/i,
    /\bpruned\b/i,
    /reduced to what/i,
    /own estimate/i,
    /\b(?:its|new) base\b(?! (?:of the project|amount))/i,
  ],
};

/** The phrases of the report of the update of a branch, which US-4980 rewrites. */
const UPDATE_PHRASES: Readonly<Record<Language, readonly RegExp[]>> = {
  fr: [
    /garde une valeur contre le projet/i,
    /gardent une valeur contre le projet/i,
    /ce qu[’']il d[ée]signe/i,
    /ce que l[’']avenant d[ée]signe/i,
    /nouvelle base/i,
  ],
  en: [
    /keeps? a value against the project/i,
    /what it designates/i,
    /what the amendment designates/i,
    /new base/i,
  ],
};

/** The texts of the catalog that carry the phrases of the update, by their first key. */
const UPDATE_NAMESPACES: ReadonlySet<string> = new Set([
  "amendmentLate",
  "amendmentUpdate",
  "ownEstimateLate",
  "ownEstimateEntry",
  "ownEstimateFirst",
  "ownEstimatesOutOfDate",
  "rebaseReport",
  "mergeReport",
]);

/** A text shown, and where it is. */
interface Shown {
  readonly where: string;
  readonly text: string;
  /** The first key of its catalog, or none for a page of help. */
  readonly namespace: string | undefined;
}

/** Every text of a catalog, by the path of its key. */
function catalogTexts(language: Language): Shown[] {
  const found: Shown[] = [];
  const walk = (node: unknown, path: readonly string[]): void => {
    if (typeof node === "string") {
      found.push({ where: `${language}.json:${path.join(".")}`, text: node, namespace: path[0] });
    } else if (node !== null && typeof node === "object") {
      for (const [key, child] of Object.entries(node)) {
        walk(child, [...path, key]);
      }
    }
  };
  walk(JSON.parse(readFileSync(join(FRONT, "messages", `${language}.json`), "utf-8")), []);
  return found;
}

/** Every line of every page of help of a language, but the quotations of the glossary. */
function helpTexts(language: Language): Shown[] {
  const root = join(FRONT, "help", language);
  const found: Shown[] = [];
  for (const entry of readdirSync(root, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !entry.name.endsWith(".md")) {
      continue;
    }
    const file = join(entry.parentPath, entry.name);
    readFileSync(file, "utf-8")
      .split("\n")
      .forEach((line, index) => {
        if (!line.startsWith("> ")) {
          found.push({
            where: `${file.slice(FRONT.length + 1)}:${index + 1}`,
            // The target of a link is a file name, not a text shown: its slug keeps « differentiel ».
            text: line.replace(/\]\([^)]*\)/g, "]()"),
            namespace: undefined,
          });
        }
      });
  }
  return found;
}

/** The refused words of a text, the exempt phrases of the update left aside where they are exempt. */
function refusedIn(shown: Shown, language: Language): string[] {
  const exempt = shown.namespace === undefined || UPDATE_NAMESPACES.has(shown.namespace);
  let text = shown.text;
  if (exempt) {
    for (const phrase of UPDATE_PHRASES[language]) {
      text = text.replace(new RegExp(phrase, "gi"), "");
    }
  }
  return REFUSED[language].filter((word) => word.test(text)).map((word) => String(word));
}

describe("the lexicon of the screens of an amendment and of a risk (US-4970)", () => {
  for (const language of ["fr", "en"] as const) {
    it(`says none of the refused words in the catalog nor in the help, in ${language}`, () => {
      const texts = [...catalogTexts(language), ...helpTexts(language)];
      expect(texts.length).toBeGreaterThan(1000);
      const found = texts.flatMap((shown) =>
        refusedIn(shown, language).map((word) => `${shown.where} ${word}`),
      );
      expect(found).toEqual([]);
    });
  }

  it("refuses the words it is made to refuse, and lets through the words that only look like them", () => {
    const refuses = (language: Language, text: string): boolean =>
      refusedIn({ where: "", text, namespace: "other" }, language).length > 0;
    expect(refuses("fr", "Un différentiel du projet")).toBe(true);
    expect(refuses("fr", "La structure principale a reçu")).toBe(true);
    expect(refuses("fr", "Recomposition du risque")).toBe(true);
    expect(refuses("fr", "Le devis propre « A »")).toBe(true);
    expect(refuses("fr", "Réduit à ce qu’il désigne")).toBe(true);
    expect(refuses("fr", "fait du projet sa nouvelle base")).toBe(true);
    expect(refuses("fr", "L’arborescence se réduit au projet")).toBe(false);
    expect(refuses("fr", "La base de données est restaurée")).toBe(false);
    expect(refuses("fr", "sa base de données")).toBe(false);
    expect(refuses("fr", "Comparée à « A », changer de base")).toBe(false);
    expect(refuses("en", "A differential structure")).toBe(true);
    expect(refuses("en", "The main structure")).toBe(true);
    expect(refuses("en", "Recompose the own estimate")).toBe(true);
    expect(refuses("en", "A pruned estimate")).toBe(true);
    expect(refuses("en", "makes the project its new base")).toBe(true);
    expect(refuses("en", "The risk estimate and the database")).toBe(false);
    expect(refuses("en", "as a share of the base of the project")).toBe(false);
    expect(refuses("en", "Amount at the base amount")).toBe(false);
  });

  it("lets the phrases of the update through in their texts only", () => {
    const inUpdate = { where: "", text: "garde une valeur contre le projet", namespace: "rebaseReport" };
    expect(refusedIn(inUpdate, "fr")).toEqual([]);
    expect(refusedIn({ ...inUpdate, text: "nouvelle base", namespace: "rebaseReport" }, "fr")).toEqual(
      [],
    );
  });
});
