// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Configuration of the unit tests of the front, and of their coverage.
 *
 * Two projects, told apart by the name of the file, never by a comment in a test:
 *
 * - `node`, for `*.test.ts` and `*.test.tsx`: the logic, and the server components of
 *   `src/app/`, which render where they run in production — without a document, so that
 *   one touching `window` fails its test;
 * - `dom`, for `*.dom.test.ts` and `*.dom.test.tsx`: the client components, which Testing
 *   Library renders into a document. happy-dom provides it: under jsdom, Vitest hands the
 *   `Request` of Node a `Blob` of jsdom, which jsdom 30.1 no longer lets it read, and a
 *   multipart body never finishes streaming, whatever the version of jsdom;
 * - `lint`, for the guards that run ESLint on code, typed, which take a minute or more each: a
 *   project of their own, which the chain plays on a runner of its own while the two others are
 *   spread over two more (`make check-front-tests`, `.github/workflows/front.yml`), and never
 *   measures: the guards cover nothing of `src/` (`make coverage-front`, #2015).
 *
 * A worker for each processor but one, as Vitest takes by itself outside watch mode, four at most
 * (`workers`, #1474). The one left is the main process's, which gathers the results, and under
 * coverage the coverage of every worker. The workstation, a laptop of twelve processors, gained
 * nothing beyond four, and each test only ran slower: the coverage of the whole suite took 325 s on
 * twelve workers, 319 s on six and 300 s on four, its slowest test of a component 5.4 s — past its
 * five seconds —, 4.4 s and 1.9 s. A runner of the chain, four processors, plays on three: on four
 * of the workstation's cores, the coverage of the half `2/2` took 121 s on four workers and 131 s
 * on three, but 29 of its tests passed the second on four, 11 on three.
 *
 * Where `make` admits several heavy runs at once, each has its share of the processors
 * (`WATERFALL_PROCESSORS`, US-1090), and the workers follow it as they follow the processors.
 */
import { availableParallelism } from "node:os";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// `server-only` refuses to load outside the server bundle of Next; every test empties it.
const SERVER_ONLY = "src/test/setup.ts";
const DOM = ["src/**/*.dom.test.{ts,tsx}", "e2e/**/*.dom.test.{ts,tsx}"];
const LINT = [
  "src/api/network-guard.test.ts",
  "src/i18n/text-guard.test.ts",
  "src/theme/colour-guard.test.ts",
];

/**
 * The workers of a run on so many processors: one for each but one, as Vitest takes by itself
 * outside watch mode, the one left to the main process, which gathers the results and the coverage
 * of the workers; four at most (#1474).
 */
export function workers(processors: number): number {
  return Math.min(4, Math.max(1, processors - 1));
}

/**
 * The processors a run has: the share `make` gave it (`WATERFALL_PROCESSORS`, the processors of the
 * workstation divided by the heavy runs it admits at once, US-1090), or all of them when none is
 * given. A share that is not a whole number of 1 or more is refused, never left aside.
 */
export function processors(): number {
  const named = process.env.WATERFALL_PROCESSORS;
  if (named === undefined || named === "") {
    return availableParallelism();
  }
  const chosen = Number(named);
  if (!Number.isInteger(chosen) || chosen < 1) {
    throw new Error(
      `WATERFALL_PROCESSORS must be a whole number of processors, 1 or more: ${named}`,
    );
  }
  return chosen;
}

export default defineConfig({
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    maxWorkers: workers(processors()),
    projects: [
      {
        extends: true,
        test: {
          name: "node",
          // The legs of the bench around Prism (bench/contract-proxy.ts) are tried with the logic,
          // and so is the arithmetic of the measure against the service (e2e/measure/report.ts).
          include: [
            "src/**/*.test.{ts,tsx}",
            "bench/**/*.test.ts",
            "e2e/measure/**/*.test.ts",
            "e2e/service/**/*.test.ts",
          ],
          exclude: [...DOM, ...LINT],
          environment: "node",
          setupFiles: [SERVER_ONLY, "src/test/setup-node.ts"],
        },
      },
      {
        extends: true,
        test: {
          name: "lint",
          include: LINT,
          environment: "node",
          setupFiles: [SERVER_ONLY],
        },
      },
      {
        extends: true,
        test: {
          name: "dom",
          include: DOM,
          environment: "happy-dom",
          // Fifteen seconds for a test of a component, not the five of Vitest. A scenario that
          // opens a form twice, runs axe on it and clicks through it takes a second alone
          // (`risk-lifecycle.dom.test.tsx`, « Déclarer survenu », 1.1 s on the workstation,
          // 2026-11-22); measured on three workers that share a runner with the coverage, it
          // overran the five seconds in the queue of #4717 (runs 45016155370 and 45024108511), and
          // three times its merge was played again for it. A slow test is not a defect; one that
          // waits forever still fails here, its wait named.
          testTimeout: 15_000,
          setupFiles: [SERVER_ONLY, "src/test/setup-dom.ts"],
        },
      },
    ],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      // The generated client is types only, and src/test/ is the tooling of the tests —
      // setup, the fake client —, not code of the front: the thresholds measure the code
      // written by hand that ships.
      exclude: ["src/**/*.test.{ts,tsx}", "src/api/generated/**", "src/test/**"],
      reporter: ["text", "json-summary"],
    },
  },
});
