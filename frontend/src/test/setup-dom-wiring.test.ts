// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { runProject } from "./vitest-run";

/**
 * The guard is wired where the tests run: a real run of Vitest, with the project `dom` of
 * `vitest.config.ts` — its environment and its setup files, as the configuration lists them — on
 * a test file of a directory of the system, outside the repository, which writes on the error
 * output. Retire the setup file from the project, or its `afterEach(refuseStderr)` from the setup
 * file, and the run passes: `setup-dom.dom.test.tsx` tries the functions of the guard on a console
 * of its own, never that the project holds them. The same is done for the project `node`
 * (`setup-node-wiring.test.ts`).
 */
describe("the guard of the error output, in the project `dom`", () => {
  it("fails a test that writes on the error output, and only that one [US-4770]", () => {
    const run = runProject("dom");
    expect(run.told).toContain("A test wrote on the error output");
    expect(run.told).toContain(
      "writes on the error output › console.error: a warning no test reads",
    );
    expect(run.told).toMatch(/1 failed \| 1 passed/);
    expect(run.status).not.toBe(0);
  }, 60_000);
});
