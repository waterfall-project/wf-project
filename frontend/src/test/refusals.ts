// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The sentence of a refusal, and the refusals of the examples of the contract, for the tests. */
import { expect } from "vitest";

import { createApiClient } from "@/api/client";
import { decode } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import type { Locale } from "@/i18n/locale";
import { problemMessage, type ProblemText } from "@/i18n/problem";

import { example } from "./fixtures";

/** The sentence of a refusal in a language. */
export function say(problem: ProblemText, locale: Locale): string {
  return problemMessage(problem, { locale, messages: CATALOGUES[locale] });
}

/**
 * A refusal of an example of the contract, as the test reads it: written as a literal, which the
 * example must match — if the generated example changes, the assertion fails here —, never the
 * example read by a shape assumed for it (#2846).
 */
export function fromExample(name: string, refusal: ProblemText): ProblemText {
  expect(example(name)).toMatchObject(refusal);
  return refusal;
}

/**
 * A refusal as the decoder gives it off the wire — a body of a service newer than the front, whose
 * values may lie outside the enumerations of the contract, which no test could write as a literal
 * of the types. A body without `status` and `correlation_id` is given a 409 and a reference.
 */
export async function offTheWire(body: object): Promise<ProblemText> {
  const wire = Response.json(
    { status: 409, correlation_id: "req-409", ...body },
    { status: 409, headers: { "content-type": "application/problem+json" } },
  );
  const client = createApiClient({
    address: "http://api.invalid",
    fetch: () => Promise.resolve(wire),
  });
  // Any operation does: the decoder reads the answer, not the route — the one that needs no
  // parameter of the path, and answers a 409 in the contract, is enough.
  const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
  expect.assert("problem" in outcome, "the body is decoded as a refusal");
  return outcome.problem;
}
