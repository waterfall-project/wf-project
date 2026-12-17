// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The guard of the skips of the paths (US-3440, FTE-12): a path is not skipped, nor held aside,
 * without a reason a reader finds. The sources of `e2e/**` are read by the parser of TypeScript
 * (`e2e-sources.ts`), and the first argument of each `test.skip` is judged:
 *
 * - `inService` or `!inService`, alone or among the operands of a `||` or an `&&`: the path is
 *   played against the fake back or against the service, as the mode says;
 * - a constant of `NAMED_SKIPS`, which says its issue and its reason: the cases that mode does not
 *   tell. The list is no exemption: an entry that no skip names any more is refused, so that the
 *   issue that lifts a skip removes its entry.
 *
 * A `test.skip` with no condition, a `fixme`, and a `.only` — which leaves the rest of the suite
 * unplayed — are refused.
 */
import ts from "typescript";
import { describe, expect, it } from "vitest";

import { chain, type E2eSource, e2eSources, lineOf, parseSource, visit } from "./e2e-sources";

/** A constant a skip may be conditioned on, where it is declared, and why it stands. */
interface NamedSkip {
  readonly name: string;
  readonly files: readonly string[];
  /** Where the name stands in a skip: the condition (first argument) or the reason (second). */
  readonly in: "condition" | "reason";
  /** The issue that lifts the skip, or why it is permanent. */
  readonly lift: { readonly issue: number } | { readonly permanent: true };
  readonly reason: string;
}

/**
 * The constants, other than the mode, that a `test.skip` names: in its condition, or in its reason.
 * `NOT_BUILT` and `NO_VOLUME_IN_SERVICE` are the two cases `main` held when the guard was written.
 * `NOT_BUILT` is a mode of replay, permanent; `NO_VOLUME_IN_SERVICE` waits for its issue.
 */
export const NAMED_SKIPS: readonly NamedSkip[] = [
  {
    name: "NOT_BUILT",
    files: ["e2e/metrics.spec.ts"],
    in: "condition",
    lift: { permanent: true },
    reason:
      "the path starts the front built for production on ports of its own: it is not played on the development server, nor against a service",
  },
  {
    name: "NO_VOLUME_IN_SERVICE",
    files: ["e2e/header-views.spec.ts", "e2e/remaining.spec.ts"],
    in: "reason",
    lift: { issue: 6368 },
    reason:
      "the witness of the volumes of §4.6.2, its remaining to commit and its Kanban, is served by the fake back alone; US-4750 reads what the service serves",
  },
];

/** A fault of a source: the line, and what the path declares wrongly. */
export interface SkipFault {
  readonly path: string;
  readonly line: number;
  readonly fault: string;
}

const MODE = new Set(["inService", "!inService"]);

/** The text of a condition without its parentheses. */
function bare(node: ts.Expression): ts.Expression {
  return ts.isParenthesizedExpression(node) ? bare(node.expression) : node;
}

/** Whether a condition is the mode, or has it among the operands of its `||` and `&&`. */
function tellsMode(node: ts.Expression): boolean {
  const condition = bare(node);
  // A composed condition is admitted as soon as the mode is one of its operands: the guard does not
  // prove that the skip depends on the mode (`true || inService` passes).
  if (MODE.has(condition.getText())) {
    return true;
  }
  if (
    ts.isBinaryExpression(condition) &&
    (condition.operatorToken.kind === ts.SyntaxKind.BarBarToken ||
      condition.operatorToken.kind === ts.SyntaxKind.AmpersandAmpersandToken)
  ) {
    return tellsMode(condition.left) || tellsMode(condition.right);
  }
  return false;
}

/** The identifiers of NAMED_SKIPS that a source names in its skips, each at its own place. */
export function namedBy(source: E2eSource): string[] {
  const names: string[] = [];
  visit(source.tree, (node) => {
    if (isCall(node, "skip")) {
      const [condition, reason] = node.arguments;
      for (const named of NAMED_SKIPS) {
        const argument = named.in === "condition" ? condition : reason;
        if (argument !== undefined && namesIn(argument, named.name)) {
          names.push(named.name);
        }
      }
    }
  });
  return names;
}

/** Whether an identifier is somewhere in an expression. */
function namesIn(expression: ts.Node, name: string): boolean {
  let found = false;
  visit(expression, (inner) => {
    if (ts.isIdentifier(inner) && inner.text === name) {
      found = true;
    }
  });
  return found;
}

/** Whether a node is a call of `test.skip`, or of `test.<group>.skip`. */
function isCall(node: ts.Node, last: string): node is ts.CallExpression {
  if (!ts.isCallExpression(node)) {
    return false;
  }
  const names = chain(node.expression);
  return names?.[0] === "test" && names.at(-1) === last;
}

/** What is wrong with a `.skip` access, or nothing: the part of the judgement a call settles. */
function skipFault(path: string, access: ts.PropertyAccessExpression): string | undefined {
  const names = chain(access) ?? [];
  const call = access.parent;
  const [condition] = ts.isCallExpression(call) && call.expression === access ? call.arguments : [];
  if (names.length !== 2 || names[0] !== "test") {
    return `\`${names.join(".")}\` is refused: skip each test by its condition`;
  }
  if (condition === undefined) {
    return "`test.skip` with no condition is refused: say `inService` or `!inService`";
  }
  if (!tellsMode(condition) && !allowed(path, condition)) {
    return `\`test.skip(${condition.getText()})\` is neither \`inService\` nor \`!inService\` nor a constant of NAMED_SKIPS`;
  }
  return undefined;
}

/** The faults of the skips of one source. */
export function skipFaults(source: E2eSource): SkipFault[] {
  const faults: SkipFault[] = [];
  visit(source.tree, (node) => {
    if (!ts.isPropertyAccessExpression(node)) {
      return;
    }
    const names = chain(node) ?? [];
    if (names[0] !== "test" && names[0] !== "describe") {
      return;
    }
    const last = node.name.text;
    const fault =
      last === "only" || last === "fixme"
        ? `\`${names.join(".")}\` is refused`
        : last === "skip"
          ? skipFault(source.path, node)
          : undefined;
    if (fault !== undefined) {
      faults.push({ path: source.path, line: lineOf(source, node), fault });
    }
  });
  return faults;
}

/** Whether a condition is a constant of the named list, declared for this source. */
function allowed(path: string, condition: ts.Expression): boolean {
  return NAMED_SKIPS.some((n) => n.name === condition.getText() && n.files.includes(path));
}

/** A source written for the trials. */
const trial = (text: string) => parseSource("e2e/trial.spec.ts", text);

describe("the skips of the paths [US-3440]", () => {
  it("admits a skip on the mode, alone or composed with another condition, and on a constant of the named list [US-3440]", () => {
    const source = parseSource(
      "e2e/metrics.spec.ts",
      [
        'test.skip(inService, "a");',
        'test.skip(!inService, "b");',
        'test.skip(!inService || manager === undefined, "c");',
        'test.skip((inService && other) || x, "d");',
        'test.skip(NOT_BUILT, "e");',
      ].join("\n"),
    );
    expect(skipFaults(source)).toEqual([]);
  });

  it("refuses a skip with no condition, a condition that is not the mode, and a constant the list does not name [US-3440]", () => {
    const faults = skipFaults(
      trial(
        [
          "test.skip();",
          "test.skip(true);",
          "test.skip(NOT_BUILT);",
          'test.skip(!other, "x");',
          "test.skip(true, NO_VOLUME_IN_SERVICE);",
          "test.skip(other, NOT_BUILT);",
        ].join("\n"),
      ),
    );
    expect(faults.map((f) => f.line)).toEqual([1, 2, 3, 4, 5, 6]);
    expect(faults[0]?.fault).toContain("no condition");
    expect(faults[1]?.fault).toContain("`test.skip(true)`");
  });

  it("refuses a `test.skip` used as a value, a skipped group, a `fixme` and an `.only` [US-3440]", () => {
    const faults = skipFaults(
      trial(
        [
          "const held = test.skip;",
          'test.describe.skip("group", () => {});',
          'test.fixme("title", () => {});',
          'test.only("title", () => {});',
          'test.describe.only("group", () => {});',
        ].join("\n"),
      ),
    );
    expect(faults.map((f) => f.line)).toEqual([1, 2, 3, 4, 5]);
  });

  it("reads the syntax, not the text: a skip in a comment or a string is none [US-3440]", () => {
    const source = trial(
      ["// test.skip(true);", 'const text = "test.only(x)";', "/* test.fixme() */"].join("\n"),
    );
    expect(skipFaults(source)).toEqual([]);
  });

  it("holds every skip of the paths today [US-3440]", () => {
    const sources = e2eSources();
    expect(sources.length).toBeGreaterThan(50);
    expect(sources.flatMap(skipFaults)).toEqual([]);
  });

  it("gives each constant of the named list its lifting issue or its permanence, its reason, and a skip that names it [US-3440]", () => {
    const sources = e2eSources();
    for (const named of NAMED_SKIPS) {
      expect("issue" in named.lift ? named.lift.issue : 1, named.name).toBeGreaterThan(0);
      expect(named.reason, named.name).not.toBe("");
      for (const file of named.files) {
        const source = sources.find((s) => s.path === file);
        expect(source, `${named.name}: ${file} is no source of e2e/`).toBeDefined();
        expect(
          source === undefined ? [] : namedBy(source),
          `${named.name} is named by no skip of ${file}: remove it from NAMED_SKIPS`,
        ).toContain(named.name);
      }
    }
  });
});
