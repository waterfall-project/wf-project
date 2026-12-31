// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The end-to-end harness (US-0080): Playwright starts the fake back and the front, then
 * plays the paths of `e2e/` in a browser. Each path cites the requirement it covers in its
 * title (WF-QUA-0010). From EP-03, the same paths run against the real service by pointing
 * `WATERFALL_API_ADDRESS` at it.
 *
 * Every path plays against the front built for production, the one users open (US-0590): a
 * `next start` for each worker serves the paths, one the measure of the second of §4.6.2
 * (`opening.spec.ts`, US-0110/L2) and the paths against the service. The development server
 * rendered the pages of four workers in series, past the five seconds of an assertion (#1262), and
 * a single front built did so still, though faster (#1477). The front is built first
 * as `make build-front` builds it, with no API to reach (#131), unless `E2E_BUILT=1` says it is
 * built already — the chain builds it once for all its parts (`ci.yml`). `E2E_DEV_SERVER=1`, on a
 * workstation only, plays the paths against `next dev` instead, which spares a build at each run
 * again: never the measure, which says how fast the users' front is, and never in the chain (`CI`),
 * where it fails the run, saying so.
 *
 * The harness always starts its own servers, on ports of its own — never those of `make dev`,
 * 3000 and 4010 —, and its fake back serves a variant of the contract written where `make dev`
 * does not read it: a path played against servers it did not start would judge another version
 * of the code, or another contract (#150). A port already taken fails the run, saying so. The
 * environment moves the ports, for two checkouts on one workstation. With `WATERFALL_API_ADDRESS`
 * set, the paths run against the API it names, and no fake back is started.
 *
 * The front opens a connection of its own for each request to the API, Prism here whatever the
 * API, which closes an idle one (#1145).
 *
 * The measure never fails the run on the second itself: it writes what it measured, and warns
 * when an opening overran it (`opening.spec.ts`). It measures too the work of the browser to leave
 * a grid of a thousand tasks, the processor slowed, which fails past a second (`departure.spec.ts`,
 * US-0800): a fifth of it on a workstation, and the opening measured as fast on the runner of the
 * chain as there.
 *
 * `E2E_PART` plays half of the harness, as the chain does on separate runners (#492): `paths`,
 * every path but the measure, which Playwright can then spread over runners (`--shard`) — the
 * measure, depending on all of them, would otherwise drag every one into each part —; `measure`,
 * the measure alone, a runner to itself. Unset, the whole harness: the paths, then the measure.
 *
 * `browsers` plays the paths tagged `@browsers` — the grids, the Gantt, the curves — on `chrome`,
 * `msedge`, `firefox` and `webkit`, at 1366 points, and those tagged `@mobile` — the indicators,
 * read and never written — at 360 points in `mobile` (`make e2e-compat`, US-0290, WF-CMP-0010-A):
 * the other parts leave these projects out, and need Chromium alone to be installed.
 *
 * `service` plays the paths of `e2e/service/` alone (US-0340), which the others leave out:
 * against the real service, through the proxy of the contract that `WATERFALL_API_ADDRESS` names
 * (`make e2e-service`), with the real authentication — no fixed token —, and the front listening
 * on every interface, so that Keycloak reaches its back channel from its container (#681). They
 * play in seven projects: the installation first, whose administrator the bootstrap made, and whose
 * link serves once (US-0420); the paths, on several workers; those that change a setting of the
 * realm, which every account reads, one at a time once the others are done; the restoration of the
 * platform, which closes every session, after them, alone (US-0440); and last the guard of the run,
 * which reads the log of the proxy of the contract from the start of the run. The sixth, `shared`,
 * beside the paths, after the installation and before the realm, plays against the service the
 * paths of any file of `e2e/` tagged `@shared`, which `chromium` plays against the fake back: they
 * import `test` from `e2e/mode.ts` (EP-05, US-0810/L1). The seventh, `shared-serial`, plays those
 * of them that also carry `@serial`, one worker, after `shared` and before the realm (US-1330).
 *
 * `E2E_SERVICE_SERIAL=1` plays the last part of the paths against the service, which the chain
 * plays on a platform of its own (`make e2e-service SHARD=i/N`, US-1910): `shared-serial`, the
 * realm and the restoration, after the installation, without `service` and `shared`, which the
 * other parts play on theirs and which they then no longer wait for. Those parts play a test list
 * of `service` and `shared` alone (`wftools.e2eparts`).
 *
 * `reference` plays the paths of `e2e/reference/` alone (`make e2e-reference`, US-2950/L3), which
 * the other parts leave out: against the service platform that holds the reference set, restored by
 * `make service-reference-restore` and neither installed nor loaded again, through the same proxy
 * of the contract and the same front as `service`. Its project `reference-administrator` gives the
 * administrator of the installation the password of the paths first, which no path of a restored
 * set has set; the paths then sign in as the manager of their worker, as the shared ones do. They
 * affirm of the set what holds whatever its values: no example of the contract stands in them.
 *
 * `release` plays the seven flows and the three paths of the actors — every path that cites
 * WF-QUA-0050-A, `e2e/service/`'s and the shared ones of `e2e/` — on the Compose of production of
 * the images of a version, the reference set restored on it (`make e2e-release`, US-2990): no
 * server is started, the platform is up already. The paths go through its door, Caddy, as a user
 * does — the `baseURL` —, at `waterfall.localhost`, which the browser and the API client of
 * Playwright (`e2e/door-name.ts`) resolve at the loopback and whose certificate, of the authority
 * of Caddy, the browser accepts by its key alone; the preparation and
 * the guard of the contract use the accesses `compose.paths.yaml` adds (`e2e/service/realm.ts`).
 * The administrator of the restored set is given the password of the paths first, as for
 * `reference`.
 *
 * `measure-service` plays the measure of the journey of the grids against the service alone
 * (`make measure`, US-2210), in its project of the same name, which no other part and no goal of
 * the chain plays: its file, `e2e/measure/grids.measure.ts`, is no path (`*.measure.ts`), and the
 * other projects leave `e2e/measure/` aside. It plays against the API `WATERFALL_API_ADDRESS` names
 * directly, with no proxy of the contract, on one front built for production that listens on every
 * interface, as against the service, and holds its connections to the API as the users' front does.
 * `measure-version` plays the report of a version so, under the load of fifty users (`make
 * measure-version`, US-2300), in its project of the same name: its file alone,
 * `e2e/measure/version.measure.ts`. `measure-scale` plays the reading of the same revisions on two
 * platforms (`make measure-scale`, US-2970), its file alone, `e2e/measure/scale.measure.ts`.
 */
import { randomBytes } from "node:crypto";
import { availableParallelism } from "node:os";
import { resolve } from "node:path";

import { defineConfig, devices, type PlaywrightTestConfig } from "@playwright/test";

import { resolveAt } from "./e2e/door-name";
import { lastLogged } from "./e2e/service/proxy-log";

type Project = NonNullable<PlaywrightTestConfig["projects"]>[number];
type WebServer = Extract<
  NonNullable<PlaywrightTestConfig["webServer"]>,
  readonly unknown[]
>[number];

/** A port of the harness: the one the environment names, or its own; anything else refused. */
function port(variable: string, own: number): number {
  const named = process.env[variable];
  const chosen = named === undefined ? own : Number(named);
  if (!Number.isInteger(chosen) || chosen < 1 || chosen > 65_535) {
    throw new Error(`${variable} must be a port, a whole number from 1 to 65535: ${String(named)}`);
  }
  return chosen;
}

/** A switch of the harness: `1` sets it, unset or empty leaves it; anything else refused. */
function switchedOn(variable: string): boolean {
  const named = process.env[variable];
  if (named === undefined || named === "") {
    return false;
  }
  if (named !== "1") {
    throw new Error(`${variable} must be 1, or unset: ${named}`);
  }
  return true;
}

/**
 * The processors of the run: the share named by `WATERFALL_PROCESSORS`, or all of the machine's.
 */
function processors(): number {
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

// The fronts of the paths are one for each worker, on the ports from the first on: a slot owns
// forty of them in its block of a hundred (`20000 + 100·i`, offsets 40 to 79), and a forty-first
// would take a port of the next slot's block in silence (#1902).
const MAX_WORKERS = 40;

/**
 * The workers the environment names (`E2E_WORKERS`), or Playwright's own: half the processors — of
 * the share `make` gave the run (`WATERFALL_PROCESSORS`, US-1090), the workstation's when none is
 * given. A share that is not a whole number of 1 or more is refused. Workers named above the forty
 * fronts of a slot's block are refused; Playwright's own share is held to forty rather than
 * refused, on a machine of more than eighty processors (#1902).
 */
function workers(): number {
  const named = process.env.E2E_WORKERS;
  if (named === undefined || named === "") {
    return Math.min(MAX_WORKERS, Math.max(1, Math.floor(processors() / 2)));
  }
  const chosen = Number(named);
  if (!Number.isInteger(chosen) || chosen < 1) {
    throw new Error(`E2E_WORKERS must be a whole number of workers, 1 or more: ${named}`);
  }
  if (chosen > MAX_WORKERS) {
    throw new Error(
      `E2E_WORKERS must be ${String(MAX_WORKERS)} at most: a front is started for each worker, and the block of ports of a slot holds ${String(MAX_WORKERS)} of them (${named})`,
    );
  }
  return chosen;
}

const API_PORT = port("E2E_API_PORT", 4110);
// The port of the first front, the one Keycloak knows the back channel of the front at, against the
// service (`make e2e-service`).
const FRONT_PORT = port("E2E_FRONT_PORT", 3100);
// An API named by the environment is played against as it is: no fake back is started for it.
const NAMED_API = process.env.WATERFALL_API_ADDRESS;
const API = NAMED_API ?? `http://127.0.0.1:${String(API_PORT)}`;
const WORKERS = workers();
// An address where no API answers, which `make build-front` builds the front with (#131).
const NOWHERE = "http://127.0.0.1:9";
const onWorkstation = process.env.CI === undefined;
// Whether the front is built already, and whether the paths play against the development server.
const BUILT = switchedOn("E2E_BUILT");
const DEVELOPMENT_ASKED = switchedOn("E2E_DEV_SERVER");
if (DEVELOPMENT_ASKED && !onWorkstation) {
  throw new Error(
    "E2E_DEV_SERVER=1 plays the paths against next dev, on a workstation only: the chain (CI) plays them against the built front",
  );
}
// The front built for production refuses the fixed token of the fake back unless the harness says
// it is the harness (`WATERFALL_E2E`), which it says against the service too: the front then writes
// no warning of `closed` connections (#1265). Against an API the environment names, the real
// authentication stands; the front built for production does not start without the key of its
// server actions, which the run gives it unless the environment does.
const AUTHENTICATION =
  NAMED_API === undefined
    ? { WATERFALL_AUTH: "mock" }
    : {
        NEXT_SERVER_ACTIONS_ENCRYPTION_KEY:
          process.env.NEXT_SERVER_ACTIONS_ENCRYPTION_KEY ?? randomBytes(32).toString("base64"),
      };
// What the front of the harness is told: where the API is, and to open a connection of its own for
// each request — the API is Prism, the fake back or the proxy of the contract, which closes a
// connection idle for five seconds, which the front would otherwise send a request on
// (`Connections`, `src/api/client.ts`, #1145).
const FRONT_ENV = {
  WATERFALL_API_ADDRESS: API,
  WATERFALL_API_CONNECTIONS: "closed",
  WATERFALL_E2E: "1",
  ...AUTHENTICATION,
};
// What the front of the measure against the service is told: the users' front, whose connections
// to the API are kept alive, as in production — no proxy closes them there (US-2210).
const USERS_FRONT_ENV = { WATERFALL_API_ADDRESS: API, ...AUTHENTICATION };
// For the ventilation of `make measure-version` (US-5430) alone: the front writes the requests it
// makes of the API beside the report (`e2e/measure/front-calls.ts`).
const VENTILATION = process.env.E2E_MEASURE_VENTILATION ?? "";
const FRONT_CALLS_ENV: Record<string, string> =
  VENTILATION === ""
    ? {}
    : {
        E2E_FRONT_CALLS: `${VENTILATION}.calls`,
        NODE_OPTIONS: `--import ${resolve("e2e/measure/front-calls.ts")}`,
      };
const PARTS = [
  "paths",
  "measure",
  "service",
  "reference",
  "release",
  "measure-service",
  "measure-version",
  "measure-scale",
  "browsers",
] as const;
type Part = (typeof PARTS)[number];

/** The part of the harness the environment names, or the whole of it; anything else refused. */
function part(): Part | undefined {
  const named = process.env.E2E_PART;
  if (named === undefined || named === "") {
    return undefined;
  }
  const chosen = PARTS.find((candidate) => candidate === named);
  if (chosen === undefined) {
    throw new Error(`E2E_PART must be one of ${PARTS.join(", ")}, or unset: ${named}`);
  }
  return chosen;
}

const PART = part();
const PLAYS_SERVICE = PART === "service";
// The paths of the reference set (`make e2e-reference`, US-2950/L3): the platform of the service,
// restored from the set and not installed again, the front and the proxy as for the service.
const PLAYS_REFERENCE = PART === "reference";
// The flows and the paths of a version on the Compose of production of its images (`make
// e2e-release`, US-2990): the platform up already, reached through its door.
const PLAYS_RELEASE = PART === "release";
// The measure of the journey of the grids against the service (`make measure`, US-2210), and the
// report of a version under the load of fifty users (`make measure-version`, US-2300): the same
// harness, each its file.
const MEASURES_SERVICE =
  PART === "measure-service" || PART === "measure-version" || PART === "measure-scale";
if (MEASURES_SERVICE && NAMED_API === undefined) {
  throw new Error(`E2E_PART=${PART} measures against the API WATERFALL_API_ADDRESS names`);
}
const PLAYS_PATHS = PART === undefined || PART === "paths";
// The paths tagged for the browsers of the specification, and the indicators at 360 points (`make
// e2e-compat`, US-0290): the fake back and the front built for production, as the paths have them.
const PLAYS_BROWSERS = PART === "browsers";
// The measure never plays against the development server: the whole harness asked of it leaves the
// measure out, and the measure asked alone plays against the built front.
const DEVELOPMENT = DEVELOPMENT_ASKED && PART !== "measure" && !MEASURES_SERVICE;
const PLAYS_MEASURE = (PART === undefined && !DEVELOPMENT) || PART === "measure";
if ((PLAYS_SERVICE || PLAYS_REFERENCE || PLAYS_RELEASE) && NAMED_API === undefined) {
  throw new Error(`E2E_PART=${PART} plays against the service WATERFALL_API_ADDRESS names`);
}
// The paths against the service that play one at a time, alone on a platform of their own.
const SERIAL_ALONE = switchedOn("E2E_SERVICE_SERIAL");
if (SERIAL_ALONE && !PLAYS_SERVICE) {
  throw new Error(
    "E2E_SERVICE_SERIAL=1 plays the last part of the paths against the service: E2E_PART=service",
  );
}
// One front for each worker of the paths, on the ports that follow the first: a `next start` is one
// process, which rendered the pages of every worker in turn — busy three quarters of the time under
// six workers, the screen of the risks still loading five seconds after its click (#1477). A worker
// plays against the front of its place among the workers (`TEST_PARALLEL_INDEX`, which Playwright
// gives the process of each worker, where it reads this file again). One front alone for the
// service, whose realm knows the address of one, for the measure, played on one worker, and for the
// development server, of which two would share `.next/dev`. As many as the workers even for one
// file or a part: how many workers a run takes is not known as this file is read, and a file played
// test by test (`mode: "parallel"`) takes them all; each answers in about a second.
const FRONTS = (PLAYS_PATHS || PLAYS_BROWSERS) && !PLAYS_SERVICE && !DEVELOPMENT ? WORKERS : 1;
const frontAt = (index: number) => `http://127.0.0.1:${String(FRONT_PORT + index)}`;
const FRONT = frontAt(Number(process.env.TEST_PARALLEL_INDEX ?? "0") % FRONTS);

/** A setting of the part `release`, which `make e2e-release` gives; none, the run refused. */
function released(variable: string): string {
  const named = process.env[variable];
  if (named === undefined || named === "") {
    throw new Error(`E2E_PART=release needs ${variable}: run make e2e-release`);
  }
  return named;
}

/**
 * The door of the platform of a version and how the browser reaches it, for the part `release`:
 * its address, the `baseURL`; its local name resolved at the loopback, where the door listens —
 * the workstation may resolve it at `::1` —; its certificate accepted by the key it serves, and by
 * nothing else of an authority the browser does not know.
 */
const DOOR = PLAYS_RELEASE
  ? {
      address: released("E2E_RELEASE_BASE_URL"),
      args: [
        `--host-resolver-rules=MAP ${released("E2E_RELEASE_DOMAIN")} ${released("E2E_RELEASE_RESOLVE")}`,
        `--ignore-certificate-errors-spki-list=${released("E2E_RELEASE_DOOR_SPKI")}`,
      ],
    }
  : undefined;
// The API client of Playwright, which reads no argument of the browser, finds the door as it does:
// in this process and in each worker, which loads this file again. The client of a context of the
// browser runs beside the browser: `e2e-run-server` (Makefile) does the same there (#7342).
if (PLAYS_RELEASE) {
  resolveAt(released("E2E_RELEASE_DOMAIN"), released("E2E_RELEASE_RESOLVE"));
}
// From the root of the repository, where `make -C ..` runs; ignored by git.
const MOCK_SPEC = "frontend/.e2e/waterfall.mock.json";
const MEASURES = /(opening|departure)\.spec\.ts$/;
// The measure against the service and the unit tests of its arithmetic, which no path project
// plays.
const SERVICE_MEASURE = /e2e\/measure\//;
// The paths against the real service, which need its platform: `make e2e-service` alone plays them.
const SERVICE_PATHS = /e2e\/service\/.+\.spec\.ts$/;
// The paths of the reference set, which need the platform that holds it: `make e2e-reference` alone
// plays them, the setup of its administrator with them.
const REFERENCE_PATHS = /e2e\/reference\//;
// The tests of the unit chain that sit beside the paths (`*.dom.test.ts(x)`) are Vitest's: never
// played, as are those of the aids of the paths against the service (`e2e/service/*.test.ts`).
const UNIT_TESTS = /\.dom\.test\.tsx?$|e2e\/service\/.+\.test\.ts$/;
// The paths that change a setting of the realm for the time they run — a lifetime —, which every
// account of the realm reads: tagged, played alone.
const REALM_WIDE = /@realm-wide/;
// The paths shared by the fake back and the service, in any file of `e2e/`: tagged, played against
// both (`e2e/mode.ts`).
const SHARED = /@shared/;
// Those among them that write an object of which the installation holds one — the units of
// duration, the settings, the correspondence of the actual costs —: tagged too, played alone, after
// the others (US-1330).
const SERIAL = /@serial/;
// The paths that replace the whole platform — a restoration —, which closes every session, or
// stop a component of it — Redis, the directory — for the time they run (degraded mode,
// US-2860): tagged, played alone, after all the others.
const PLATFORM_WIDE = /@platform-wide/;
// The paths of the grids, the Gantt and the curves that the part `browsers` plays on the four
// browsers of the specification, at 1366 points; and those of the indicators at 360 points, in the
// project `mobile`, which `chromium` leaves out, for it plays at the width of its own (US-0290).
const BROWSERS = /@browsers/;
const MOBILE = /@mobile/;
// The moment the run started, which the workers inherit: the guard of the run reads the log of the
// proxy from it (`e2e/service/contract.ts`). The last line the proxy wrote before the run, on the
// clock of Docker that stamps its log, never the workstation's (`e2e/service/proxy-log.ts`). Kept
// by a worker, which loads this file again.
if (PLAYS_SERVICE || PLAYS_REFERENCE || PLAYS_RELEASE) {
  process.env.E2E_SERVICE_STARTED ??= lastLogged();
}

// Where the fake back is, for the measure that asks it directly (`opening.spec.ts`); kept by a
// worker, which loads this file again.
if (NAMED_API === undefined) {
  process.env.E2E_FAKE_BACK ??= API;
}

/** The fake back, started on the port of the harness — unless the environment names an API. */
function fakeBack(): WebServer[] {
  if (NAMED_API !== undefined) {
    return [];
  }
  return [
    {
      command: `make -C .. mock MOCK_PORT=${String(API_PORT)} MOCK_SPEC=${MOCK_SPEC}`,
      url: `http://127.0.0.1:${String(API_PORT)}/api/v1/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      // Signal the whole process group: make and pnpm start the servers as children.
      gracefulShutdown: { signal: "SIGTERM", timeout: 5_000 },
    },
  ];
}

/** The paths, in a French browser — unless the measure is played alone. */
function pathProjects(): Project[] {
  if (!PLAYS_PATHS) {
    return [];
  }
  return [
    {
      name: "chromium",
      testIgnore: [MEASURES, SERVICE_PATHS, SERVICE_MEASURE, REFERENCE_PATHS, UNIT_TESTS],
      grepInvert: MOBILE,
      use: { ...devices["Desktop Chrome"], locale: "fr-FR" },
    },
  ];
}

/**
 * The paths tagged `@browsers` on Chrome and Edge — the channels of Chromium —, Firefox and WebKit,
 * which stands for Safari, in the 1366 × 768 window of the specification (WF-CMP-0010-A); and the
 * paths tagged `@mobile` at 360 points, in Chromium's engine as a phone's. Only when the part
 * `browsers` is played: the other parts install and need Chromium alone.
 */
function browserProjects(): Project[] {
  if (!PLAYS_BROWSERS) {
    return [];
  }
  const viewport = { width: 1366, height: 768 };
  const desktop = (name: string, device: keyof typeof devices, channel?: string): Project => ({
    name,
    testIgnore: [MEASURES, SERVICE_PATHS, SERVICE_MEASURE, REFERENCE_PATHS, UNIT_TESTS],
    grep: BROWSERS,
    use: {
      ...devices[device],
      ...(channel === undefined ? {} : { channel }),
      viewport,
      locale: "fr-FR",
    },
  });
  return [
    desktop("chrome", "Desktop Chrome", "chrome"),
    desktop("msedge", "Desktop Edge", "msedge"),
    desktop("firefox", "Desktop Firefox"),
    desktop("webkit", "Desktop Safari"),
    {
      name: "mobile",
      testIgnore: [MEASURES, SERVICE_PATHS, SERVICE_MEASURE, REFERENCE_PATHS, UNIT_TESTS],
      grep: MOBILE,
      use: { ...devices["Pixel 5"], viewport: { width: 360, height: 740 }, locale: "fr-FR" },
    },
  ];
}

/** The paths against the real service, in a French browser — when they are the part played. */
function serviceProjects(): Project[] {
  if (!PLAYS_SERVICE) {
    return [];
  }
  // Keycloak's front end answers with a certificate of its own local authority (#680), which the
  // server of Next trusts by NODE_EXTRA_CA_CERTS, and the browser by this.
  const use = { ...devices["Desktop Chrome"], locale: "fr-FR", ignoreHTTPSErrors: true };
  // Alone on its platform, the last part neither plays nor waits for the projects the others play.
  const playedByTheOtherParts = ["service", "shared"];
  const beside = (...names: string[]) => (SERIAL_ALONE ? [] : names);
  const projects: Project[] = [
    {
      // The link of the bootstrap serves once: its path sets the password of the administrator,
      // through whom the others act.
      name: "installation",
      testMatch: /e2e\/service\/installation\.setup\.ts$/,
      teardown: "contract",
      use,
    },
    {
      // Each path signs in as an account of its own, or as one no other path closes the sessions
      // of: they share no session, and play on several workers (#730).
      name: "service",
      testMatch: SERVICE_PATHS,
      grepInvert: [REALM_WIDE, PLATFORM_WIDE],
      dependencies: ["installation"],
      use,
    },
    {
      // The paths the fake back plays too, each signed in as the manager of its worker
      // (`e2e/mode.ts`): chosen by their tag in any file, the measure's and `e2e/service/`'s
      // left out (`service` plays those), beside the paths.
      name: "shared",
      testIgnore: [MEASURES, SERVICE_PATHS, SERVICE_MEASURE, REFERENCE_PATHS, UNIT_TESTS],
      grep: SHARED,
      grepInvert: [SERIAL],
      dependencies: ["installation"],
      use,
    },
    {
      // The shared paths that write an object unique to the installation: one at a time, once the
      // others are done, so that no worker reads it as it changes (US-1330).
      name: "shared-serial",
      testIgnore: [MEASURES, SERVICE_PATHS, SERVICE_MEASURE, REFERENCE_PATHS, UNIT_TESTS],
      grep: SERIAL,
      // Waits for `shared` alone, not for `service`: the graph the full part has always drawn.
      dependencies: ["installation", ...beside("shared")],
      workers: 1,
      use,
    },
    {
      // A setting of the realm changed would reach the paths beside: these play once the others are
      // done, one at a time.
      name: "realm",
      testMatch: SERVICE_PATHS,
      grep: REALM_WIDE,
      dependencies: ["installation", ...beside(...playedByTheOtherParts), "shared-serial"],
      workers: 1,
      use,
    },
    {
      // A restoration replaces the whole platform and closes every session, and a path of the
      // degraded mode stops Redis or the directory for the time it runs, which every other path
      // would feel: the `@platform-wide` paths of both play last, alone.
      name: "restoration",
      testMatch: SERVICE_PATHS,
      grep: PLATFORM_WIDE,
      dependencies: ["installation", ...beside(...playedByTheOtherParts), "shared-serial", "realm"],
      workers: 1,
      use,
    },
    {
      name: "contract",
      testMatch: /e2e\/service\/contract\.teardown\.ts$/,
      use,
    },
  ];
  return projects.filter(
    ({ name }) => !SERIAL_ALONE || !playedByTheOtherParts.includes(name ?? ""),
  );
}

/**
 * The paths against the platform that holds the reference set, in a French browser — when they are
 * the part played: the administrator of the installation is given the password of the paths first,
 * then the paths of `e2e/reference/` play on several workers, each as the manager of its worker
 * (`e2e/mode.ts`), and the guard of the run closes them (US-2950/L3).
 */
function referenceProjects(): Project[] {
  if (!PLAYS_REFERENCE) {
    return [];
  }
  const use = { ...devices["Desktop Chrome"], locale: "fr-FR", ignoreHTTPSErrors: true };
  return [
    {
      name: "reference-administrator",
      testMatch: /e2e\/reference\/administrator\.setup\.ts$/,
      teardown: "contract",
      use,
    },
    {
      name: "reference",
      testMatch: /e2e\/reference\/.+\.spec\.ts$/,
      dependencies: ["reference-administrator"],
      use,
    },
    {
      name: "contract",
      testMatch: /e2e\/service\/contract\.teardown\.ts$/,
      use,
    },
  ];
}

// The paths that carry WF-QUA-0050-A, a flow or the path of an actor each; the witness read against
// the fake back alone, whose identifiers no restored set holds, left out.
const VERSION_PATHS = /\[WF-QUA-0050-A\]/;
const FAKE_BACK_ALONE = /e2e\/witness\.spec\.ts$/;
// The path that takes a backup of the whole platform (FBS-1.4): on the reference set restored, some
// 200 MB that the one worker of the platform dumps for about fifteen seconds, its tasks queued
// behind it — the analysis of an import the paths beside wait for a bounded time (`WORKING`) among
// them (#4122). Played once the others are done, it delays none of them.
const BACKS_UP_THE_PLATFORM = /e2e\/service\/administrator-path\.spec\.ts$/;

/**
 * The flows and the paths of a version on the Compose of production, in a French browser — when
 * they are the part played (US-2990): the administrator of the restored set given the password of
 * the paths first (`e2e/reference/administrator.setup.ts`), then every path that cites
 * WF-QUA-0050-A on several workers, the shared ones as the manager of their worker (`e2e/mode.ts`),
 * the one that backs the platform up after them, and the guard of the run last. The browser reaches
 * the door alone, by its name.
 */
function releaseProjects(): Project[] {
  if (DOOR === undefined) {
    return [];
  }
  const use = {
    ...devices["Desktop Chrome"],
    locale: "fr-FR",
    baseURL: DOOR.address,
    launchOptions: { args: DOOR.args },
  };
  return [
    {
      name: "release-administrator",
      testMatch: /e2e\/reference\/administrator\.setup\.ts$/,
      teardown: "contract",
      use,
    },
    {
      // On several workers, side by side: a path that changes the realm, the whole platform or an
      // object unique to the installation would reach the paths beside it, as against the service
      // (`serviceProjects`). None of them carries WF-QUA-0050-A; the harness fails on the first
      // that would (`src/test/harness.test.ts`), rather than leave it out unseen.
      name: "release",
      testIgnore: [
        MEASURES,
        SERVICE_MEASURE,
        REFERENCE_PATHS,
        FAKE_BACK_ALONE,
        BACKS_UP_THE_PLATFORM,
        UNIT_TESTS,
      ],
      grep: VERSION_PATHS,
      grepInvert: [REALM_WIDE, PLATFORM_WIDE, SERIAL],
      dependencies: ["release-administrator"],
      use,
    },
    {
      // The backup of the whole platform, once the paths beside are done (`BACKS_UP_THE_PLATFORM`).
      // It depends on `release`: a path of `release` that fails keeps this one from playing, and
      // the report says it skipped, not why.
      name: "release-backup",
      testMatch: BACKS_UP_THE_PLATFORM,
      grep: VERSION_PATHS,
      grepInvert: [REALM_WIDE, PLATFORM_WIDE, SERIAL],
      dependencies: ["release-administrator", "release"],
      use,
    },
    {
      name: "contract",
      testMatch: /e2e\/service\/contract\.teardown\.ts$/,
      use,
    },
  ];
}

/** The measure, against the front built for production — unless the paths are played alone. */
function measureProjects(): Project[] {
  if (!PLAYS_MEASURE) {
    return [];
  }
  return [
    {
      name: "measure",
      testMatch: MEASURES,
      // After all the other paths, so that the measure has the machine to itself; played
      // alone, it has a runner to itself. Its files one after the other: the opening of a grid
      // (`opening.spec.ts`) and the departure from one (`departure.spec.ts`) would otherwise
      // share the machine, and each weigh on what the other measures.
      dependencies: PLAYS_PATHS ? ["chromium"] : [],
      workers: 1,
      // No trace: recording one would weigh on what is measured.
      use: { ...devices["Desktop Chrome"], locale: "fr-FR", trace: "off" },
    },
  ];
}

/**
 * The fronts the parts play against, one for each worker of the paths (`FRONTS`): built for
 * production and started, or the development server when `E2E_DEV_SERVER=1` asks for it.
 * Playwright starts them one after the other, each answering before the next starts: the first
 * builds the front when it is not built, the others start on its build.
 */
function fronts(): WebServer[] {
  return Array.from({ length: FRONTS }, (_, index) => {
    // Against the service, on every interface: Keycloak posts to the back channel of the front
    // from its container, through the address of the workstation (`host.docker.internal`).
    const listening = `--hostname ${PLAYS_SERVICE || PLAYS_REFERENCE || MEASURES_SERVICE ? "0.0.0.0" : "127.0.0.1"} --port ${String(FRONT_PORT + index)}`;
    // Built as `make build-front` builds it: with no API to reach, which the address of the API
    // given to the server is not while it builds (#131). The build writes `.next`, the development
    // server `.next/dev`: the two live side by side.
    // Against the service, its output joins the log of the server, searched in the same way.
    const kept = PLAYS_SERVICE || PLAYS_REFERENCE ? " >> .e2e/front.log 2>&1" : "";
    const keeping = PLAYS_SERVICE || PLAYS_REFERENCE ? "mkdir -p .e2e && " : "";
    const build =
      BUILT || index > 0 ? "" : `${keeping}WATERFALL_API_ADDRESS=${NOWHERE} pnpm build${kept} && `;
    // Against the service, the output of the server is kept in `.e2e/front.log`, which Compose does
    // not hold: `make e2e-service` searches it, after the paths, for the secrets and the tokens the
    // platform knows (WF-OBS-0020, US-2900).
    return {
      command: DEVELOPMENT
        ? `${keeping}pnpm dev ${listening}${kept}`
        : `${build}${keeping}pnpm start ${listening}${kept}`,
      url: frontAt(index),
      env: MEASURES_SERVICE ? { ...USERS_FRONT_ENV, ...FRONT_CALLS_ENV } : FRONT_ENV,
      reuseExistingServer: false,
      timeout: DEVELOPMENT || build === "" ? 120_000 : 300_000,
      // Signal the whole process group: make and pnpm start the servers as children.
      gracefulShutdown: { signal: "SIGTERM", timeout: 5_000 },
    };
  });
}

/** The file of the measure against the service the part names. */
function serviceMeasureFile(): RegExp {
  if (PART === "measure-version") {
    return /e2e\/measure\/version\.measure\.ts$/;
  }
  return PART === "measure-scale"
    ? /e2e\/measure\/scale\.measure\.ts$/
    : /e2e\/measure\/grids\.measure\.ts$/;
}

/**
 * The measure of the journey of the grids against the service, alone (`make measure`, US-2210), or
 * the report of a version (`make measure-version`, US-2300), each in its project, of its file: one
 * worker, which plays every user of the measure in a browser context of its own, and no trace.
 */
function serviceMeasureProjects(): Project[] {
  if (!MEASURES_SERVICE) {
    return [];
  }
  return [
    {
      name: PART,
      testMatch: serviceMeasureFile(),
      workers: 1,
      use: {
        ...devices["Desktop Chrome"],
        locale: "fr-FR",
        ignoreHTTPSErrors: true,
        trace: "off",
        // A gesture that cannot be made fails its step, which the report counts unfinished, rather
        // than wait for the end of the test.
        actionTimeout: 15_000,
        navigationTimeout: 30_000,
      },
    },
  ];
}

export default defineConfig({
  testDir: "e2e",
  forbidOnly: !onWorkstation,
  retries: 0,
  workers: WORKERS,
  reporter: [["list"]],
  // An assertion waits five seconds on a workstation, ten in the chain, where two workers and their
  // fronts share the four processors of a runner: a screen that answers in a second there took
  // past five under load, and failed a run in the merge queue once a week without a defect behind
  // it (#2015). The measure keeps its own bounds (`opening.spec.ts`, `departure.spec.ts`).
  expect: { timeout: onWorkstation ? 5_000 : 10_000 },
  use: { baseURL: FRONT, trace: "retain-on-failure" },
  // `browser.newContext()` inherits the options of the project and the `test.use()` of the file:
  // a path that opens a context of its own (a second session, an account apart) names only what
  // it changes, and does not copy the configuration.
  // A French browser by default, the language of the reference catalogue: a path that needs
  // another language sets its own (`test.use({ locale })`).
  projects: [
    ...pathProjects(),
    ...browserProjects(),
    ...serviceProjects(),
    ...referenceProjects(),
    ...releaseProjects(),
    ...measureProjects(),
    ...serviceMeasureProjects(),
  ],
  // The platform of a version serves its own front, behind its door: nothing to start.
  webServer: PLAYS_RELEASE ? [] : [...fakeBack(), ...fronts()],
});
