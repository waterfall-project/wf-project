// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { runProject } from "./vitest-run";

/**
 * The guard is wired where the tests run: a real run of Vitest, with the project `node` of
 * `vitest.config.ts` — its setup files, as the configuration lists them — on a test file of a
 * directory of the system, outside the repository, which writes on the error output. Retire the
 * setup file from the project, or its `afterEach` from the setup file, and the run passes.
 */
describe("the guard of the error output, in the project `node`", () => {
  it("fails a test that writes on the error output, and only that one [US-3430]", () => {
    const run = runProject("node");
    expect(run.told).toContain("A test wrote on the error output");
    expect(run.told).toContain(
      "writes on the error output › console.error: a warning no test reads",
    );
    expect(run.told).toMatch(/1 failed \| 1 passed/);
    expect(run.status).not.toBe(0);
  }, 60_000);
});
