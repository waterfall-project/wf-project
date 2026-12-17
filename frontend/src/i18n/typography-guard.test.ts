// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The typography of the catalogues (US-3440, FTE-07): the French catalogue writes the apostrophe
 * of the typographic charter (’), never the straight one ('), and the English catalogue writes no
 * French quotation marks (« »), the quotes of its language being “ ”. A text a user reads breaks
 * neither; they would otherwise wait for a review to be seen.
 *
 * The straight apostrophe is also the escape of the ICU messages: `'{'` writes a brace, `''` an
 * apostrophe. The guard judges the text a user reads, so an apostrophe that escapes a brace is no
 * text — it is set aside by reading the message as ICU does, not by an exemption —, while `''`,
 * which renders a straight apostrophe, is refused like any other.
 */
import { describe, expect, it } from "vitest";

import { CATALOGUES } from "./catalogues";

/** A fault of a catalogue: the key of the text, and what is wrong with it. */
export interface Fault {
  readonly key: string;
  readonly fault: string;
}

// What an apostrophe quotes in an ICU message: the characters of its syntax.
const ICU_SYNTAX = new Set(["{", "}", "<", ">", "#"]);

/** Whether the `'` at a position is glued to a letter, before an opening: `l'{nom}`, the trap. */
function gluedBeforeOpening(message: string, at: number): boolean {
  return /\p{L}/u.test(message.charAt(at - 1)) && "{<#".includes(message.charAt(at + 1));
}

/**
 * The straight apostrophes of a message that a user reads, as ICU renders it: `''` is one, a lone
 * `'` before a letter or a space is one, and a `'` before a character of the syntax opens a quoted
 * section, to the next lone `'`, that is no text of the user's but the escape of what it holds —
 * unless it is glued to a letter before an opening (`l'{nom}`: the trap, no escape).
 */
export function readApostrophes(message: string): number {
  let read = 0;
  let quoted = false;
  for (let at = 0; at < message.length; at += 1) {
    if (message.charAt(at) !== "'") {
      continue;
    }
    if (message.charAt(at + 1) === "'") {
      read += 1;
      at += 1;
    } else if (quoted) {
      quoted = false;
    } else if (ICU_SYNTAX.has(message.charAt(at + 1)) && !gluedBeforeOpening(message, at)) {
      quoted = true;
    } else {
      read += 1;
    }
  }
  return read;
}

/** Every text of a catalogue, with the dotted key it is read by. */
function texts(node: unknown, key = ""): [string, string][] {
  if (typeof node === "string") {
    return [[key, node]];
  }
  if (typeof node === "object" && node !== null) {
    return Object.entries(node).flatMap(([name, child]) =>
      texts(child, key === "" ? name : `${key}.${name}`),
    );
  }
  return [];
}

/** The faults of a French catalogue: a text with a straight apostrophe a user reads. */
export function frenchFaults(catalogue: unknown): Fault[] {
  return texts(catalogue)
    .filter(([, text]) => readApostrophes(text) > 0)
    .map(([key]) => ({ key, fault: "a straight apostrophe: write ’" }));
}

/** The faults of an English catalogue: a text with French quotation marks. */
export function englishFaults(catalogue: unknown): Fault[] {
  return texts(catalogue)
    .filter(([, text]) => /[«»]/.test(text))
    .map(([key]) => ({ key, fault: "French quotation marks: write “ ”" }));
}

describe("the typography of the catalogues [US-3440]", () => {
  it("refuses a straight apostrophe in a French text, and an apostrophe that escapes the syntax of ICU is no text [US-3440]", () => {
    expect(frenchFaults({ a: { b: "l'avion", c: "l’avion", d: "d''un jour" } })).toEqual([
      { key: "a.b", fault: "a straight apostrophe: write ’" },
      { key: "a.d", fault: "a straight apostrophe: write ’" },
    ]);
    expect(
      frenchFaults({ a: "Écrire '{'nom'}' entre accolades", b: "Le '<'b'>' n’est pas lu" }),
    ).toEqual([]);
    expect(frenchFaults({ a: "l'{nom}" })).toEqual([
      { key: "a", fault: "a straight apostrophe: write ’" },
    ]);
    expect(frenchFaults({ a: "'{'x'}' puis l'avion" })).toEqual([
      { key: "a", fault: "a straight apostrophe: write ’" },
    ]);
  });

  it("refuses French quotation marks in an English text, and keeps the quotes of its language [US-3440]", () => {
    expect(englishFaults({ a: "Open « Risks »", b: "Open “Risks”", c: "Manager's view" })).toEqual([
      { key: "a", fault: "French quotation marks: write “ ”" },
    ]);
  });

  it("finds no straight apostrophe in the texts of the French catalogue [US-3440]", () => {
    expect(frenchFaults(CATALOGUES.fr)).toEqual([]);
  });

  it("finds no French quotation marks in the texts of the English catalogue [US-3440]", () => {
    expect(englishFaults(CATALOGUES.en)).toEqual([]);
  });
});
