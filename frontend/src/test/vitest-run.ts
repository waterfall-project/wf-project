// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The real run of Vitest the wiring tests of the setup files make: one project of
 * `vitest.config.ts`, with its setup files as the configuration lists them, on a test file of a
 * directory of the system, outside the repository, which writes on the error output.
 */
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const FRONT = fileURLToPath(new URL("../..", import.meta.url));
const CONFIG = join(FRONT, "vitest.config.ts");
const VITEST = join(FRONT, "node_modules", "vitest", "vitest.mjs");

/** What a run of the project told: its output, and whether it failed. */
export interface ProjectRun {
  readonly told: string;
  readonly status: number | null;
}

/**
 * Run the test file `writes.test.mjs` — one test that writes on the error output, one that writes
 * nothing — under the project named `name` of `vitest.config.ts`. The environment of the project
 * is kept; the root is the front for `dom`, as the environment of a document loads its setup files
 * by it, and the directory of the file for `node`.
 */
export function runProject(name: "node" | "dom"): ProjectRun {
  const directory = mkdtempSync(join(tmpdir(), `waterfall-setup-${name}-`));
  try {
    writeFileSync(
      join(directory, "vitest.config.mjs"),
      `import { dirname, isAbsolute, join } from "node:path";
import config from ${JSON.stringify(CONFIG)};

const found = config.test.projects.find((project) => project.test?.name === ${JSON.stringify(name)});
if (!found) {
  throw new Error("The project named ${name} is not in the projects of vitest.config.ts");
}
const project = found.test;
const absolute = (file) => (isAbsolute(file) ? file : join(${JSON.stringify(FRONT)}, file));
const here = dirname(new URL(import.meta.url).pathname);

export default {
  resolve: config.resolve,
  test: {
    root: ${name === "dom" ? JSON.stringify(FRONT) : "here"},
    dir: here,
    globals: true,
    environment: project.environment,
    setupFiles: project.setupFiles.map(absolute),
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
    return { told: `${run.stdout}\n${run.stderr}`, status: run.status };
  } finally {
    rmSync(directory, { recursive: true, force: true });
  }
}
