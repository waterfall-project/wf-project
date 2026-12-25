// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { execFileSync } from "node:child_process";
import dns from "node:dns";
import { mkdirSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs";
import { type AddressInfo, createServer } from "node:net";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { createServer as createSecureServer } from "node:tls";

import { type PlaywrightTestConfig, request } from "@playwright/test";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";

// The platform of `make dev`, whose servers the end-to-end paths must never play against (#150).
const COMPOSE = readFileSync(
  join(import.meta.dirname, "../../../deploy/compose/compose.dev.yaml"),
  "utf-8",
);

/** The root of the repository, where the Makefile is. */
const REPOSITORY = join(import.meta.dirname, "../../..");

/**
 * The ports `make dev` publishes on the workstation: `- "3000:3000"`, or with a listening address
 * in front, `- "127.0.0.1:4010:4010"`.
 */
const DEVELOPMENT_PORTS = [...COMPOSE.matchAll(/- "(?:[\d.]+:)?(\d+):\d+"/g)].map(
  (match) => match[1],
);

/** The file of the contract the fake back of `make dev` serves, from the root of the repository. */
const DEVELOPMENT_SPEC = /- \.\.\/\.\.\/(\S+):\/contract\//.exec(COMPOSE)?.[1];

const VARIABLES = [
  "WATERFALL_API_ADDRESS",
  "WATERFALL_AUTH",
  "E2E_API_PORT",
  "E2E_FRONT_PORT",
  "E2E_PART",
  "E2E_SERVICE_SERIAL",
  "E2E_BUILT",
  "E2E_DEV_SERVER",
  "E2E_WORKERS",
  "WATERFALL_PROCESSORS",
  "TEST_PARALLEL_INDEX",
  "CI",
  "NEXT_SERVER_ACTIONS_ENCRYPTION_KEY",
  "E2E_RELEASE_BASE_URL",
  "E2E_RELEASE_DOMAIN",
  "E2E_RELEASE_RESOLVE",
  "E2E_RELEASE_DOOR_SPKI",
];

/** The configuration of the harness, read anew under the environment of the test. */
async function harness(): Promise<PlaywrightTestConfig> {
  vi.resetModules();
  return (await import("../../playwright.config")).default;
}

/** The projects the harness plays, by name, each with the projects it waits for. */
function projectsOf(config: PlaywrightTestConfig) {
  return (config.projects ?? []).map((project) => [project.name, project.dependencies ?? []]);
}

/** The servers the harness starts. */
function serversOf(config: PlaywrightTestConfig) {
  return [config.webServer ?? []].flat();
}

/** The fronts the harness starts: the servers that are told where the API is. */
function frontsOf(config: PlaywrightTestConfig) {
  return serversOf(config).filter((server) => server.env !== undefined);
}

/** The front the harness starts, when it starts one alone. */
async function frontOf(): Promise<NonNullable<ReturnType<typeof serversOf>[number]>> {
  const fronts = frontsOf(await harness());
  expect(fronts).toHaveLength(1);
  const [front] = fronts;
  if (front === undefined) {
    throw new Error("no front");
  }
  return front;
}

/** Play against the service, as `make e2e-service` does. */
function againstTheService(): void {
  vi.stubEnv("E2E_PART", "service");
  // Read by the configuration from the log of the proxy, which the run of the service has.
  vi.stubEnv("E2E_SERVICE_STARTED", "2026-10-21T00:00:00.000000000Z");
  vi.stubEnv("WATERFALL_API_ADDRESS", "http://127.0.0.1:4210");
}

/** The settings of the part `release`, as `wftools.releasepaths` gives them (US-2990). */
const RELEASE = {
  E2E_RELEASE_BASE_URL: "https://waterfall.localhost:20191",
  E2E_RELEASE_DOMAIN: "waterfall.localhost",
  E2E_RELEASE_RESOLVE: "127.0.0.1",
  E2E_RELEASE_DOOR_SPKI: "a-fingerprint-of-the-key-of-the-door",
} as const;

/** Play the paths of a version on the Compose of production, as `make e2e-release` does. */
function againstARelease(): void {
  vi.stubEnv("E2E_PART", "release");
  vi.stubEnv("E2E_SERVICE_STARTED", "2026-11-29T00:00:00.000000000Z");
  vi.stubEnv("WATERFALL_API_ADDRESS", "http://127.0.0.1:20195");
  for (const [variable, value] of Object.entries(RELEASE)) {
    vi.stubEnv(variable, value);
  }
}

/** One worker, one front, unless a test says otherwise. */
const WORKERS = "1";

beforeEach(() => {
  for (const variable of VARIABLES) {
    vi.stubEnv(variable, undefined);
  }
  vi.stubEnv("E2E_WORKERS", WORKERS);
});

/**
 * The environment of the shell as the tests see it once `beforeEach` has cleared it: `VARIABLES`
 * unset, one worker. A listing in `beforeAll`, which runs before it, starts from this one, not
 * from what the shell exports — `CI`, `E2E_WORKERS`, `E2E_PART` (#7113).
 */
function clearedEnvironment(): NodeJS.ProcessEnv {
  const environment: NodeJS.ProcessEnv = { ...process.env, E2E_WORKERS: WORKERS };
  for (const variable of VARIABLES.filter((name) => name !== "E2E_WORKERS")) {
    environment[variable] = undefined;
  }
  return environment;
}

/** The resolvers of the worker, which reading the harness of a version replaces (US-5530). */
const { lookup } = dns;
const { lookup: promised } = dns.promises;

afterEach(() => {
  vi.unstubAllEnvs();
  Object.assign(dns, { lookup });
  Object.assign(dns.promises, { lookup: promised });
});

describe("the end-to-end harness", () => {
  it("reads the ports and the contract of make dev", () => {
    expect(DEVELOPMENT_PORTS).toEqual(["4010", "3000"]);
    expect(DEVELOPMENT_SPEC).toBe("docs/api/waterfall.mock.json");
  });

  it("starts every server it plays against, and refuses a port already taken", async () => {
    const servers = serversOf(await harness());
    expect(servers).toHaveLength(2);
    for (const server of servers) {
      expect(server.reuseExistingServer).toBe(false);
    }
  });

  it("plays on ports of its own, none of make dev's", async () => {
    const config = await harness();
    const servers = serversOf(config);
    const addresses = [
      config.use?.baseURL,
      ...(config.projects ?? []).map((project) => project.use?.baseURL),
      ...servers.map((server) => server.url),
    ].filter((address) => address !== undefined);
    const ports = addresses.map((address) => new URL(address).port);
    // The fake back and the front, each on its own port.
    expect(new Set(ports)).toEqual(new Set(["4110", "3100"]));
    for (const server of servers) {
      expect(server.command).toContain(new URL(server.url ?? "").port);
    }
  });

  it("moves its ports as the environment says", async () => {
    vi.stubEnv("E2E_API_PORT", "4050");
    vi.stubEnv("E2E_FRONT_PORT", "3050");
    const servers = serversOf(await harness());
    expect(servers.map((server) => new URL(server.url ?? "").port)).toEqual(["4050", "3050"]);
    expect(servers[0]?.command).toContain("MOCK_PORT=4050");
  });

  it.each(["0", "65536", "30.5", "port", ""])("refuses %j as a port", async (named) => {
    vi.stubEnv("E2E_FRONT_PORT", named);
    await expect(harness()).rejects.toThrow("E2E_FRONT_PORT must be a port");
  });

  it("writes the contract its fake back serves where make dev does not read it", async () => {
    const mock = serversOf(await harness()).find((server) =>
      server.command.startsWith("make -C .. mock"),
    );
    const spec = / MOCK_SPEC=(\S+)/.exec(mock?.command ?? "")?.[1];
    expect(spec).toBeDefined();
    expect(spec).not.toBe(DEVELOPMENT_SPEC);
  });

  it("plays against the API the environment names, and starts no fake back for it", async () => {
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://api.example:8080");
    vi.stubEnv("NEXT_SERVER_ACTIONS_ENCRYPTION_KEY", "a-key-of-the-server-actions");
    const servers = serversOf(await harness());
    expect(servers.map((server) => server.command)).not.toContainEqual(
      expect.stringContaining("mock"),
    );
    expect(servers).toHaveLength(1);
    expect(servers[0]?.env).toEqual({
      WATERFALL_API_ADDRESS: "http://api.example:8080",
      WATERFALL_API_CONNECTIONS: "closed",
      WATERFALL_E2E: "1",
      NEXT_SERVER_ACTIONS_ENCRYPTION_KEY: "a-key-of-the-server-actions",
    });
  });

  it("gives the front built against a named API a key of its server actions, which it does not start without", async () => {
    vi.stubEnv("WATERFALL_API_ADDRESS", "http://api.example:8080");
    const key = (await frontOf()).env?.NEXT_SERVER_ACTIONS_ENCRYPTION_KEY ?? "";
    // The 32 bytes of an AES-256 key, as Next reads it.
    expect(Buffer.from(key, "base64")).toHaveLength(32);
  });

  it("has the front send the token of the fake back, and say it is the harness that builds it for production", async () => {
    expect((await frontOf()).env).toMatchObject({ WATERFALL_AUTH: "mock", WATERFALL_E2E: "1" });
  });

  it("says it is the harness against the service too, where the real authentication stands (#1265)", async () => {
    againstTheService();
    const { env } = await frontOf();
    expect(env).toMatchObject({ WATERFALL_E2E: "1", WATERFALL_API_CONNECTIONS: "closed" });
    expect(env).not.toHaveProperty("WATERFALL_AUTH");
  });

  it("has the front open a connection of its own for each request to the API, which Prism closes when idle (#1145)", async () => {
    expect((await frontOf()).env?.WATERFALL_API_CONNECTIONS).toBe("closed");
  });

  it("warms no route before the paths: the built front compiles nothing on demand", async () => {
    expect((await harness()).globalSetup).toBeUndefined();
  });

  it("plays the paths, then the measure once they all passed, against one front", async () => {
    const config = await harness();
    expect(projectsOf(config)).toEqual([
      ["chromium", []],
      ["measure", ["chromium"]],
    ]);
    for (const project of config.projects ?? []) {
      expect(project.use?.baseURL).toBeUndefined();
    }
  });

  it.each([
    ["the whole harness", undefined],
    ["the paths alone", "paths"],
    ["the measure alone", "measure"],
  ])("plays %s against the front built for production, built first", async (_part, named) => {
    vi.stubEnv("E2E_PART", named);
    const { command } = await frontOf();
    expect(command).toBe(
      "WATERFALL_API_ADDRESS=http://127.0.0.1:9 pnpm build && pnpm start --hostname 127.0.0.1 --port 3100",
    );
  });

  it("builds the front with no API to reach, as make build-front does (#131)", () => {
    const makefile = readFileSync(join(import.meta.dirname, "../../../Makefile"), "utf-8");
    const nowhere = /^NOWHERE := (\S+)$/m.exec(makefile)?.[1];
    expect(nowhere).toBe("http://127.0.0.1:9");
    expect(makefile).toContain("build-front: export WATERFALL_API_ADDRESS = $(NOWHERE)");
  });

  it("starts the front built already when E2E_BUILT says so", async () => {
    vi.stubEnv("E2E_BUILT", "1");
    expect((await frontOf()).command).toBe("pnpm start --hostname 127.0.0.1 --port 3100");
  });

  it("plays the paths against the service on the built front, listening on every interface", async () => {
    againstTheService();
    vi.stubEnv("E2E_BUILT", "1");
    const config = await harness();
    expect(serversOf(config).map((server) => server.command)).toEqual([
      "mkdir -p .e2e && pnpm start --hostname 0.0.0.0 --port 3100 >> .e2e/front.log 2>&1",
    ]);
    expect(projectsOf(config).map(([name]) => name)).not.toContain("measure");
  });

  it("keeps the output of the build in the log of the front too, against the service", async () => {
    againstTheService();
    const config = await harness();
    const command = serversOf(config)[0]?.command ?? "";
    // The part before `pnpm start` is the build: it is redirected to the log, whatever its other
    // options (the address of the API, the port) say.
    const build = command.split("pnpm start")[0] ?? "";
    expect(build).toContain("pnpm build >> .e2e/front.log 2>&1");
  });

  it("keeps the output of the build nowhere when the front is not played against the service", async () => {
    const { command } = await frontOf();
    expect(command).toContain("pnpm build");
    expect(command).not.toContain(".e2e/front.log");
  });

  it("plays the paths against the service in projects, those that change the whole after the others (US-1910)", async () => {
    againstTheService();
    expect(projectsOf(await harness())).toEqual([
      ["installation", []],
      ["service", ["installation"]],
      ["shared", ["installation"]],
      ["shared-serial", ["installation", "shared"]],
      ["realm", ["installation", "service", "shared", "shared-serial"]],
      ["restoration", ["installation", "service", "shared", "shared-serial", "realm"]],
      ["contract", []],
    ]);
  });

  it("plays the last part of the paths against the service alone, without the projects the other parts play (US-1910)", async () => {
    againstTheService();
    vi.stubEnv("E2E_SERVICE_SERIAL", "1");
    expect(projectsOf(await harness())).toEqual([
      ["installation", []],
      ["shared-serial", ["installation"]],
      ["realm", ["installation", "shared-serial"]],
      ["restoration", ["installation", "shared-serial", "realm"]],
      ["contract", []],
    ]);
  });

  it("refuses the last part of the paths against the service elsewhere (US-1910)", async () => {
    vi.stubEnv("E2E_SERVICE_SERIAL", "1");
    await expect(harness()).rejects.toThrow("E2E_SERVICE_SERIAL=1 plays the last part");
  });

  it("plays every project against the service when E2E_SERVICE_SERIAL is empty (US-1910)", async () => {
    againstTheService();
    vi.stubEnv("E2E_SERVICE_SERIAL", "");
    expect(projectsOf(await harness()).map(([name]) => name)).toEqual([
      "installation",
      "service",
      "shared",
      "shared-serial",
      "realm",
      "restoration",
      "contract",
    ]);
  });

  it.each(["0", "2"])("refuses E2E_SERVICE_SERIAL=%j, which must be 1 (US-1910)", async (value) => {
    againstTheService();
    vi.stubEnv("E2E_SERVICE_SERIAL", value);
    await expect(harness()).rejects.toThrow("must be 1");
  });

  it.each(["paths", "measure"])(
    "refuses E2E_SERVICE_SERIAL=1 under E2E_PART=%s (US-1910)",
    async (part) => {
      vi.stubEnv("E2E_PART", part);
      vi.stubEnv("E2E_SERVICE_SERIAL", "1");
      await expect(harness()).rejects.toThrow("E2E_SERVICE_SERIAL=1 plays the last part");
    },
  );

  it("plays the paths alone, which can be spread over runners", async () => {
    vi.stubEnv("E2E_PART", "paths");
    expect(projectsOf(await harness())).toEqual([["chromium", []]]);
  });

  it("plays the measure alone", async () => {
    vi.stubEnv("E2E_PART", "measure");
    expect(projectsOf(await harness())).toEqual([["measure", []]]);
  });

  it.each(["both", "chromium", "Paths"])("refuses %j as a part", async (named) => {
    vi.stubEnv("E2E_PART", named);
    await expect(harness()).rejects.toThrow("E2E_PART must be one of paths, measure");
  });

  it.each(["E2E_BUILT", "E2E_DEV_SERVER"])("refuses %s other than 1", async (variable) => {
    vi.stubEnv(variable, "yes");
    await expect(harness()).rejects.toThrow(`${variable} must be 1, or unset: yes`);
  });
});

describe("the paths against the development server, on a workstation (E2E_DEV_SERVER)", () => {
  it("plays the paths against next dev, and leaves the measure out of the whole harness", async () => {
    vi.stubEnv("E2E_DEV_SERVER", "1");
    const config = await harness();
    expect(projectsOf(config)).toEqual([["chromium", []]]);
    expect(serversOf(config).map((server) => server.command)).toContainEqual(
      "pnpm dev --hostname 127.0.0.1 --port 3100",
    );
  });

  it("plays the paths against the service on next dev, on every interface", async () => {
    againstTheService();
    vi.stubEnv("E2E_DEV_SERVER", "1");
    expect((await frontOf()).command).toBe(
      "mkdir -p .e2e && pnpm dev --hostname 0.0.0.0 --port 3100 >> .e2e/front.log 2>&1",
    );
  });

  it("never plays the measure against it: the measure alone is built and started", async () => {
    vi.stubEnv("E2E_DEV_SERVER", "1");
    vi.stubEnv("E2E_PART", "measure");
    const config = await harness();
    expect(projectsOf(config)).toEqual([["measure", []]]);
    expect((await frontOf()).command).toContain("pnpm build && pnpm start");
  });

  it("fails the run in the chain, saying so", async () => {
    vi.stubEnv("E2E_DEV_SERVER", "1");
    vi.stubEnv("CI", "true");
    await expect(harness()).rejects.toThrow(
      "E2E_DEV_SERVER=1 plays the paths against next dev, on a workstation only",
    );
  });

  it("is not needed in the chain, which plays against the built front", async () => {
    vi.stubEnv("CI", "true");
    vi.stubEnv("E2E_BUILT", "1");
    expect((await frontOf()).command).toBe("pnpm start --hostname 127.0.0.1 --port 3100");
  });
});

describe("the fronts of the harness, one for each worker of the paths (#1477)", () => {
  it("starts a front for each worker, on the ports after the first, the first alone building it", async () => {
    vi.stubEnv("E2E_WORKERS", "3");
    const config = await harness();
    expect(config.workers).toBe(3);
    expect(frontsOf(config).map((server) => [server.command, server.url])).toEqual([
      [
        "WATERFALL_API_ADDRESS=http://127.0.0.1:9 pnpm build && pnpm start --hostname 127.0.0.1 --port 3100",
        "http://127.0.0.1:3100",
      ],
      ["pnpm start --hostname 127.0.0.1 --port 3101", "http://127.0.0.1:3101"],
      ["pnpm start --hostname 127.0.0.1 --port 3102", "http://127.0.0.1:3102"],
    ]);
  });

  it.each([
    ["0", "http://127.0.0.1:3050"],
    ["2", "http://127.0.0.1:3052"],
    ["4", "http://127.0.0.1:3051"],
  ])("has the worker of place %s play against its own front", async (index, front) => {
    vi.stubEnv("E2E_WORKERS", "3");
    vi.stubEnv("E2E_FRONT_PORT", "3050");
    vi.stubEnv("TEST_PARALLEL_INDEX", index);
    expect((await harness()).use?.baseURL).toBe(front);
  });

  it.each([
    [12, 6],
    [4, 2],
    [3, 1],
    [1, 1],
  ])(
    "plays on %i processors with %i workers, half of them, when the environment names no number of workers",
    async (processors, expected) => {
      vi.doMock("node:os", async (original) => ({
        ...(await original<typeof import("node:os")>()),
        availableParallelism: () => processors,
      }));
      vi.stubEnv("E2E_WORKERS", undefined);
      vi.stubEnv("E2E_BUILT", "1");
      try {
        const config = await harness();
        expect(config.workers).toBe(expected);
        expect(frontsOf(config)).toHaveLength(expected);
      } finally {
        vi.doUnmock("node:os");
      }
    },
  );

  it.each([
    ["the measure alone", { E2E_PART: "measure" }],
    ["the development server", { E2E_DEV_SERVER: "1" }],
  ])("starts one front alone for %s", async (_part, environment) => {
    vi.stubEnv("E2E_WORKERS", "3");
    for (const [variable, value] of Object.entries(environment)) {
      vi.stubEnv(variable, value);
    }
    expect(frontsOf(await harness())).toHaveLength(1);
  });

  it("starts one front alone against the service, whose realm knows the address of one", async () => {
    againstTheService();
    vi.stubEnv("E2E_WORKERS", "3");
    vi.stubEnv("TEST_PARALLEL_INDEX", "2");
    const config = await harness();
    expect(frontsOf(config)).toHaveLength(1);
    expect(config.use?.baseURL).toBe("http://127.0.0.1:3100");
  });

  it.each([
    ["12", 6],
    ["6", 3],
    ["3", 1],
    ["1", 1],
  ])(
    "plays on the share %s of the processors that make gave it with %i workers, half of it (US-1090)",
    async (share, expected) => {
      vi.stubEnv("WATERFALL_PROCESSORS", share);
      vi.stubEnv("E2E_WORKERS", undefined);
      vi.stubEnv("E2E_BUILT", "1");
      expect((await harness()).workers).toBe(expected);
    },
  );

  it("plays on the workers the environment names, whatever the share of the processors (US-1090)", async () => {
    vi.stubEnv("WATERFALL_PROCESSORS", "12");
    vi.stubEnv("E2E_WORKERS", "2");
    expect((await harness()).workers).toBe(2);
  });

  it.each(["0", "-1", "2.5", "half"])(
    "refuses %j as a share of the processors (US-1090)",
    async (named) => {
      vi.stubEnv("WATERFALL_PROCESSORS", named);
      vi.stubEnv("E2E_WORKERS", undefined);
      await expect(harness()).rejects.toThrow(
        "WATERFALL_PROCESSORS must be a whole number of processors",
      );
    },
  );

  it("plays on forty workers, the fronts a slot's block of ports holds (#1902)", async () => {
    vi.stubEnv("E2E_WORKERS", "40");
    vi.stubEnv("E2E_FRONT_PORT", "20040");
    const config = await harness();
    expect(config.workers).toBe(40);
    const fronts = frontsOf(config);
    expect(fronts).toHaveLength(40);
    expect(fronts.at(-1)?.url).toBe("http://127.0.0.1:20079");
  });

  it("refuses more than forty workers, which would take the ports of the next slot (#1902)", async () => {
    vi.stubEnv("E2E_WORKERS", "41");
    await expect(harness()).rejects.toThrow(
      "E2E_WORKERS must be 40 at most: a front is started for each worker, and the block of ports of a slot holds 40 of them",
    );
  });

  it("holds Playwright's own share to forty workers, on a machine of more than eighty processors (#1902)", async () => {
    vi.stubEnv("WATERFALL_PROCESSORS", "200");
    vi.stubEnv("E2E_WORKERS", undefined);
    expect((await harness()).workers).toBe(40);
  });

  it.each(["0", "-1", "2.5", "two"])("refuses %j as a number of workers", async (named) => {
    vi.stubEnv("E2E_WORKERS", named);
    await expect(harness()).rejects.toThrow("E2E_WORKERS must be a whole number of workers");
  });

  it.each([
    ["3", "3"],
    ["", ""],
  ])(
    "is told the workers by make e2e WORKERS=%j, which passes none to Playwright itself",
    (named, told) => {
      // The recipe of make e2e run, its installation and its Playwright replaced (the tools of the
      // fake back, Redocly and Prism, are binaries of the store of pnpm that the installation
      // fills, and make e2e starts neither: #1901, #2913): what Playwright would be started under,
      // and with which arguments. Run apart from the make that runs the tests: in the chain,
      // `make coverage-front SHARD=2/2` hands its part to make e2e through the environment and
      // MAKEFLAGS, which then plays `--shard=2/2` of the paths (US-0590b).
      const environment = { ...process.env };
      delete environment.MAKEFLAGS;
      delete environment.MAKELEVEL;
      // The ports of slot 0, which a worktree with no slot of its own would otherwise lack: the
      // Makefile takes them from the environment before it asks the registry of slots (US-1100).
      environment.E2E_API_PORT = "4110";
      environment.E2E_FRONT_PORT = "3100";
      environment.E2E_METRICS_FRONT_PORT = "3180";
      environment.E2E_METRICS_PORT = "3181";
      const run = execFileSync(
        "make",
        [
          "-s",
          "e2e",
          `WORKERS=${named}`,
          "SHARD=",
          "E2E_DEV_SERVER=",
          "E2E_BUILT=1",
          "TESTS=e2e/accessibility.spec.ts",
          "PNPM=true",
          "PNPM_HEAVY=printenv E2E_WORKERS; echo",
        ],
        { cwd: REPOSITORY, encoding: "utf-8", env: environment },
      );
      const [workersTold, playwright] = run.trimEnd().split("\n");
      expect(workersTold).toBe(told);
      expect(playwright).toBe("exec playwright test e2e/accessibility.spec.ts");
    },
  );
});

/** The front, where `playwright` and its configuration are. */
const FRONT = join(import.meta.dirname, "../..");

/** The tests Playwright lists, by file under the directory of the tests, each file's titles. */
type Listing = Map<string, string[]>;

/** What the JSON report of `playwright test --list` holds of a suite, the part this reads. */
interface ListedSuite {
  file?: string;
  specs?: { title: string; file: string; tags?: string[] }[];
  suites?: ListedSuite[];
}

/**
 * The tests Playwright lists under a configuration, each title followed by the tags the test
 * carries and its title does not already say: the tags of the option `{ tag }` of the test and
 * of the `test.describe` around it, which Playwright resolves — a title written by
 * concatenation, a path under a `describe`, are seen as it will play them (#7061). Slow to
 * start, a second or two: no browser, no server.
 */
function listing(environment: NodeJS.ProcessEnv, ...config: string[]): Listing {
  const report = execFileSync(
    join(FRONT, "node_modules/.bin/playwright"),
    ["test", "--list", "--reporter=json", ...config],
    { cwd: FRONT, encoding: "utf-8", env: environment, maxBuffer: 1 << 26 },
  );
  const found: Listing = new Map();
  const visit = (suite: ListedSuite): void => {
    for (const { title, file, tags = [] } of suite.specs ?? []) {
      const missing = tags.filter((tag) => !title.includes(`@${tag}`)).map((tag) => `@${tag}`);
      found.set(file, [...(found.get(file) ?? []), [title, ...missing].join(" ")]);
    }
    suite.suites?.forEach(visit);
  };
  (JSON.parse(report) as { suites: ListedSuite[] }).suites.forEach(visit);
  return found;
}

/** The environment under which the part `release` is configured, as `make e2e-release` sets it. */
function releaseEnvironment(): NodeJS.ProcessEnv {
  return {
    ...clearedEnvironment(),
    ...RELEASE,
    E2E_PART: "release",
    E2E_SERVICE_STARTED: "2026-11-29T00:00:00.000000000Z",
    WATERFALL_API_ADDRESS: "http://127.0.0.1:20195",
  };
}

/** The tests a directory holds, whatever the projects of the harness would play of them. */
function listingAll(root: string, folder: string): Listing {
  const config = join(folder, "all.config.mjs");
  writeFileSync(
    config,
    `export default { testDir: ${JSON.stringify(root)}, testMatch: /\\.spec\\.ts$/ };\n`,
  );
  return listing(clearedEnvironment(), "-c", config);
}

/** The tests the part `release` plays, by file under `e2e/`, as its projects filter them. */
function releasePlays(): Listing {
  return listing(releaseEnvironment());
}

/** Every test of the paths under `e2e/`, the unit tests that sit among them left out. */
function allPaths(): Listing {
  const folder = mkdtempSync(join(tmpdir(), "listing-"));
  try {
    return listingAll(join(FRONT, "e2e"), folder);
  } finally {
    rmSync(folder, { recursive: true, force: true });
  }
}

describe("the paths of a version on the Compose of production (US-2990) [WF-QUA-0050-A]", () => {
  it("is a part of the harness", async () => {
    vi.stubEnv("E2E_PART", "nothing");
    await expect(harness()).rejects.toThrow(/E2E_PART must be one of [^:]*\brelease\b/);
  });

  it("plays the administrator of the restored set, the paths of a version on its workers, the backup of the platform after them, then the guard of the contract", async () => {
    againstARelease();
    expect(projectsOf(await harness())).toEqual([
      ["release-administrator", []],
      ["release", ["release-administrator"]],
      ["release-backup", ["release-administrator", "release"]],
      ["contract", []],
    ]);
  });

  it("plays the path that backs the whole platform up apart from the others, whose tasks would queue behind its backup (#4122)", async () => {
    againstARelease();
    const projects = (await harness()).projects ?? [];
    const backup = projects.find(({ name }) => name === "release-backup");
    const beside = projects.find(({ name }) => name === "release");
    const path = "e2e/service/administrator-path.spec.ts";
    const matches = (patterns: unknown) =>
      [patterns].flat().some((pattern) => pattern instanceof RegExp && pattern.test(path));
    expect(matches(backup?.testMatch)).toBe(true);
    expect(matches(beside?.testIgnore)).toBe(true);
  });

  it("starts no server: the platform of the version serves its own front, behind its door", async () => {
    againstARelease();
    expect(serversOf(await harness())).toEqual([]);
  });

  it("reaches the door by its name at the loopback, its certificate accepted by its key alone", async () => {
    againstARelease();
    const config = await harness();
    for (const project of config.projects ?? []) {
      expect(project.use?.baseURL).toBe(RELEASE.E2E_RELEASE_BASE_URL);
      expect(project.use?.launchOptions?.args).toEqual([
        "--host-resolver-rules=MAP waterfall.localhost 127.0.0.1",
        "--ignore-certificate-errors-spki-list=a-fingerprint-of-the-key-of-the-door",
      ]);
      expect(project.use?.ignoreHTTPSErrors).toBeUndefined();
    }
  });

  describe("the API client of Playwright, where no system knows the name of the door (#7342)", () => {
    // `.invalid` is resolved nowhere (RFC 2606), as `waterfall.localhost` in the work image.
    const DOOR = "door.invalid";

    /** Read the harness of a version whose door has that name. */
    async function doorNamed(): Promise<void> {
      againstARelease();
      vi.stubEnv("E2E_RELEASE_DOMAIN", DOOR);
      await harness();
    }

    it("reaches the door by its name, which the request keeps, and no other name [US-5530]", async () => {
      // Answers the Host header it was asked with.
      const door = createServer((socket) => {
        socket.once("data", (asked) => {
          const host = /^host: (.*)$/im.exec(asked.toString("latin1"))?.[1]?.trim() ?? "";
          socket.end(
            `HTTP/1.1 200 OK\r\nContent-Length: ${String(host.length)}\r\nConnection: close\r\n\r\n${host}`,
          );
        });
      });
      await new Promise<void>((resolve) => door.listen(0, "127.0.0.1", resolve));
      const port = String((door.address() as AddressInfo).port);
      const calls = await request.newContext();
      try {
        await expect(calls.get(`http://${DOOR}:${port}/`)).rejects.toThrow(/ENOTFOUND/);
        await doorNamed();
        const answer = await calls.get(`http://${DOOR}:${port}/`);
        expect(await answer.text()).toBe(`${DOOR}:${port}`);
        await expect(calls.get(`http://other.${DOOR}:${port}/`)).rejects.toThrow(/ENOTFOUND/);
      } finally {
        await calls.dispose();
        door.close();
      }
    });

    it("asks the door for its certificate by its name [US-5530]", async () => {
      const named: string[] = [];
      // Refused once named: the name asked is what is read, no certificate is needed.
      const door = createSecureServer({
        SNICallback: (name, answer) => {
          named.push(name);
          answer(new Error("no certificate"));
        },
      });
      await new Promise<void>((resolve) => door.listen(0, "127.0.0.1", resolve));
      const calls = await request.newContext();
      try {
        await doorNamed();
        const port = String((door.address() as AddressInfo).port);
        await expect(calls.get(`https://${DOOR}:${port}/`)).rejects.toThrow();
        expect(named).toEqual([DOOR]);
      } finally {
        await calls.dispose();
        door.close();
      }
    });

    it("leaves the names to the system in the other parts [US-5530]", async () => {
      againstTheService();
      vi.stubEnv("E2E_RELEASE_DOMAIN", DOOR);
      vi.stubEnv("E2E_RELEASE_RESOLVE", "127.0.0.1");
      await harness();
      expect(dns.lookup).toBe(lookup);
      expect(dns.promises.lookup).toBe(promised);
    });
  });

  it.each(Object.keys(RELEASE))("refuses a run without %s", async (variable) => {
    againstARelease();
    vi.stubEnv(variable, undefined);
    await expect(harness()).rejects.toThrow(
      `E2E_PART=release needs ${variable}: run make e2e-release`,
    );
  });

  it("refuses a run without the address of the API, the proxy of the contract", async () => {
    againstARelease();
    vi.stubEnv("WATERFALL_API_ADDRESS", undefined);
    await expect(harness()).rejects.toThrow(
      "E2E_PART=release plays against the service WATERFALL_API_ADDRESS names",
    );
  });

  it("refuses E2E_SERVICE_SERIAL=1, which plays the last part of the paths against the service alone", async () => {
    againstARelease();
    vi.stubEnv("E2E_SERVICE_SERIAL", "1");
    await expect(harness()).rejects.toThrow("E2E_SERVICE_SERIAL=1 plays the last part");
  });

  it("leaves out the paths that change the realm, the whole platform or an object unique to the installation, played side by side", async () => {
    againstARelease();
    const played = (await harness()).projects?.filter(({ name }) =>
      ["release", "release-backup"].includes(name ?? ""),
    );
    expect(played?.map((project) => project.grepInvert)).toEqual([
      [/@realm-wide/, /@platform-wide/, /@serial/],
      [/@realm-wide/, /@platform-wide/, /@serial/],
    ]);
  });

  // Playwright lists the paths once, for the tests that read them: listed inside a test, the first
  // went over its five seconds on a runner that plays the other tests beside (#7113). Measured on
  // the poste, 2026-12-22: the two listings and the whole file take 2.4 s; the limit is eight
  // times that, for a runner several times slower.
  let everyPath: Listing;
  let releasedPaths: Listing;
  beforeAll(() => {
    everyPath = allPaths();
    releasedPaths = releasePlays();
  }, 20_000);

  /** The titles of a listing that cite the paths of a version, by file. */
  function versionPaths(found: Listing): Record<string, string[]> {
    const cited = [...found]
      .map(([file, titles]): [string, string[]] => [
        file,
        titles.filter((title) => title.includes("[WF-QUA-0050-A]")),
      ])
      .filter(([, titles]) => titles.length > 0);
    return Object.fromEntries(cited.sort(([one], [other]) => one.localeCompare(other)));
  }

  it.each([
    ["E2E_WORKERS", "4"],
    ["CI", "1"],
    ["E2E_PART", "service"],
  ])(
    "lists the paths alike whatever the shell exports, %s=%s among them (#7113)",
    (variable, value) => {
      vi.stubEnv(variable, value);
      expect(clearedEnvironment()[variable]).toBe(variable === "E2E_WORKERS" ? WORKERS : undefined);
      expect(releasePlays()).toEqual(releasedPaths);
    },
    20_000,
  );

  it("has no path of a version among those it leaves out, which no run would then play", () => {
    const left = Object.values(versionPaths(everyPath))
      .flat()
      .filter((title) => /@realm-wide|@platform-wide|@serial/.test(title));
    expect(left).toEqual([]);
  });

  it("reads a tag given as an option, or on the describe around the path, and a title written in pieces (#7061)", () => {
    const folder = mkdtempSync(join(tmpdir(), "titles-"));
    try {
      // The specs import `@playwright/test`, which they find beside the front's own.
      symlinkSync(join(FRONT, "node_modules"), join(folder, "node_modules"));
      const root = join(folder, "paths");
      mkdirSync(root);
      writeFileSync(
        join(root, "tagged.spec.ts"),
        [
          'import { test } from "@playwright/test";',
          'test("plain [WF-QUA-0050-A]", async () => {});',
          'test("tagged [WF-QUA-0050-A]", { tag: "@platform-wide" }, async () => {});',
          'test("listed [WF-QUA-0050-A]", { tag: ["@serial", "@shared"] }, async () => {});',
          'test("pieces " + "of [WF-QUA-0050-A]", { tag: "@serial" }, async () => {});',
          "test(`templated [WF-QUA-0050-A]`, async () => {});",
          'test.describe("a group", { tag: "@realm-wide" }, () => {',
          '  test("under a describe [WF-QUA-0050-A]", async () => {});',
          "});",
        ].join("\n"),
      );
      expect(listingAll(root, folder).get("tagged.spec.ts")).toEqual([
        "plain [WF-QUA-0050-A]",
        "tagged [WF-QUA-0050-A] @platform-wide",
        "listed [WF-QUA-0050-A] @serial @shared",
        "pieces of [WF-QUA-0050-A] @serial",
        "templated [WF-QUA-0050-A]",
        "under a describe [WF-QUA-0050-A] @realm-wide",
      ]);
    } finally {
      rmSync(folder, { recursive: true, force: true });
    }
  });

  it("finds the paths of a version in the files that carry them, the part plays all but the witness", () => {
    const counts = (found: Record<string, string[]>) =>
      Object.fromEntries(Object.entries(found).map(([file, titles]) => [file, titles.length]));
    // The three exchanges of the project manager, the path of the administrator, the actual costs,
    // the indicators of the project manager and the path of the portfolio manager, and the witness
    // of the fake back, which the part leaves out by its file.
    const all = {
      "exchanges.spec.ts": 3,
      "service/actual-costs-import.spec.ts": 1,
      "service/administrator-path.spec.ts": 1,
      "service/portfolio-manager.spec.ts": 1,
      "service/project-manager-indicators.spec.ts": 1,
      "witness.spec.ts": 1,
    };
    expect(counts(versionPaths(everyPath))).toEqual(all);
    const { "witness.spec.ts": witness, ...played } = all;
    expect(witness).toBe(1);
    expect(counts(versionPaths(releasedPaths))).toEqual(played);
  });
});
