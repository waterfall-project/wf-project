// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

const FRONT = fileURLToPath(new URL("../..", import.meta.url));
const CONFIG = join(FRONT, "vitest.config.ts");
const VITEST = join(FRONT, "node_modules", "vitest", "vitest.mjs");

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
  let directory = "";

  beforeAll(() => {
    directory = mkdtempSync(join(tmpdir(), "waterfall-setup-dom-"));
    writeFileSync(
      join(directory, "vitest.config.mjs"),
      `import { dirname, isAbsolute, join } from "node:path";
import config from ${JSON.stringify(CONFIG)};

const found = config.test.projects.find((project) => project.test?.name === "dom");
if (!found) {
  throw new Error("The project named dom is not in the projects of vitest.config.ts");
}
const dom = found.test;
const absolute = (file) => (isAbsolute(file) ? file : join(${JSON.stringify(FRONT)}, file));

export default {
  resolve: config.resolve,
  test: {
    // The root is the front, as the environment of a document loads its setup files by it; the
    // directory is the one that holds the test, outside the repository.
    root: ${JSON.stringify(FRONT)},
    dir: dirname(new URL(import.meta.url).pathname),
    globals: true,
    environment: dom.environment,
    setupFiles: dom.setupFiles.map(absolute),
    include: ["*.test.mjs"],
    reporters: ["default"],
  },
};
`,
    );
    writeFileSync(
      join(directory, "writes.test.mjs"),
      `it("writes on the error output", () => {
  console.error("a warning no test reads");
});
it("writes nothing", () => {});
`,
    );
  });

  afterAll(() => {
    rmSync(directory, { recursive: true, force: true });
  });

  it("fails a test that writes on the error output, and only that one [US-4770]", () => {
    // The child process must not colour its report, whatever the environment forces (CI).
    const inherited = { ...process.env };
    delete inherited.FORCE_COLOR;
    const run = spawnSync(
      process.execPath,
      [VITEST, "run", "--config", join(directory, "vitest.config.mjs")],
      {
        cwd: directory,
        encoding: "utf8",
        env: { ...inherited, NO_COLOR: "1", WATERFALL_PROCESSORS: "2" },
      },
    );
    const told = `${run.stdout}\n${run.stderr}`;
    expect(told).toContain("A test wrote on the error output");
    expect(told).toContain("writes on the error output › console.error: a warning no test reads");
    expect(told).toMatch(/1 failed \| 1 passed/);
    expect(run.status).not.toBe(0);
  }, 60_000);
});
