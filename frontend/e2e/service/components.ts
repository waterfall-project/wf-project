// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the paths of the degraded mode ask of the platform: a component of the slot stopped for the
 * time of a path, and always started again, whatever the path found (WF-EXP-0040-A, tableau 12).
 *
 * A component is named by the identifier of its container, which `make e2e-service` gives the way
 * it gives that of the database (`E2E_SERVICE_DATABASE`): the paths stop and start these
 * containers, of the slot of the worktree, by their identifier alone — never by a pattern. Stopping
 * one reaches every path that plays beside, which is why the paths that use this are tagged
 * `@platform-wide` and play alone (`playwright.config.ts`).
 */
import { execFileSync } from "node:child_process";
import { readdirSync, readFileSync } from "node:fs";

import { settled } from "./interface-settled";

/**
 * The components the paths stop, and the variable of the environment that names each container:
 * started again in this order (`startAllAgain`), Redis before the processes that need it.
 */
const CONTAINERS = {
  cache: "E2E_SERVICE_CACHE",
  directory: "E2E_SERVICE_DIRECTORY",
  worker: "E2E_SERVICE_WORKER",
  restore: "E2E_SERVICE_RESTORE",
} as const;

/**
 * A component of the platform the paths stop: Redis, the directory of the enterprise, the worker,
 * the service of the restoration.
 */
export type Stoppable = keyof typeof CONTAINERS;

/**
 * What a component takes down with it: the processes that end when it stops — the worker and the
 * service of the restoration end on the loss of Redis (`serve`, `waterfall.worker.main`) —, which
 * their policy (`restart: unless-stopped`) would start again in the middle of the path. Each of
 * these restarts takes an interface of the host away, then plugs a new one, and Chromium, which
 * runs on the network of the host, fails a request it is opening then with
 * `net::ERR_NETWORK_CHANGED` (#6145). They are stopped before the component, and started after it.
 */
const TAKEN_DOWN: Partial<Record<Stoppable, readonly Stoppable[]>> = {
  cache: ["worker", "restore"],
};

/** The identifier of the container of a component, as `make e2e-service` gave it. */
export function container(component: Stoppable): string {
  const name = process.env[CONTAINERS[component]];
  if (name === undefined || name === "") {
    throw new Error(
      `${CONTAINERS[component]} must name the container of the ${component}: run make e2e-service`,
    );
  }
  return name;
}

/**
 * What Docker says of a container: its health, `healthy` once its check passes — or, for one that
 * has no check, as the worker has none, `healthy` once it runs.
 *
 * That says only that the process of the worker runs, not that it takes tasks: the worker serves
 * its metrics (`registry.serve`), but nothing that tells it is ready, and it has no health check of
 * Docker — hence « healthy » as soon as it runs —; adding one to its image is out of the scope of
 * the paths. The paths that need it wait for what the worker does (a marking run), not for it.
 */
function health(id: string): string {
  const format =
    "{{if .State.Health}}{{.State.Health.Status}}{{else if .State.Running}}healthy{{else}}{{.State.Status}}{{end}}";
  return execFileSync("docker", ["inspect", "--format", format, id], {
    encoding: "utf8",
  }).trim();
}

/** The longest `untilReady` waits for one container. */
const HEALTHY_WITHIN = 60_000;

/**
 * The time a hook has to start every component again (`startAllAgain`): the wait of each, and a
 * margin for the `docker start` calls, so that it grows with the components and is never short.
 */
export const START_ALL_AGAIN_TIMEOUT = Object.keys(CONTAINERS).length * HEALTHY_WITHIN + 20_000;

/**
 * A file of the kernel, or nothing for one gone: another platform of the workstation plugs and
 * unplugs its own interfaces at any moment.
 */
function kernelFile(path: string): string | undefined {
  try {
    return readFileSync(path, "utf8").trim();
  } catch {
    return undefined;
  }
}

/**
 * The names, on the host, of the interfaces a container is plugged into: the other end of each of
 * its own but its loopback, by the index the container reads (`iflink`). None when Docker does not
 * plug it into the network of this host — a namespace the host does not show, rootless Docker.
 */
function hostInterfaces(id: string): string[] {
  const listed = execFileSync(
    "docker",
    [
      "exec",
      id,
      "sh",
      "-c",
      'for i in /sys/class/net/*; do echo "$(cat "$i/ifindex") $(cat "$i/iflink")"; done',
    ],
    { encoding: "utf8" },
  );
  const ends = new Set(
    listed
      .trim()
      .split("\n")
      .map((line) => line.split(" "))
      .filter(([index, link]) => index !== link)
      .map(([, link]) => link),
  );
  return readdirSync("/sys/class/net").filter((name) =>
    ends.has(kernelFile(`/sys/class/net/${name}/ifindex`) ?? ""),
  );
}

/**
 * Whether the host has settled an interface (`interface-settled.ts`): its address of the link made,
 * its duplicate detection over — the last change of the interface, which the kernel says about a
 * second and a half after the container started (measured on a workstation, 1.2 to 1.6 s after
 * `docker start` returned, #6145), and which Chromium takes for a change of the network.
 */
function settledOnHost(name: string): boolean {
  const setting = (key: string): string | undefined =>
    kernelFile(`/proc/sys/net/ipv6/conf/${name}/${key}`);
  return settled(name, {
    disableIpv6: setting("disable_ipv6"),
    addrGenMode: setting("addr_gen_mode"),
    inet6: kernelFile("/proc/net/if_inet6"),
  });
}

/**
 * What a container is not ready for, or nothing when it is: it is not healthy, or the host has not
 * settled an interface of it, or the reading of its interfaces failed. A container that ended since
 * it started (the worker and the restoration have no health check: `health` says healthy while they
 * run) cannot be asked for its interfaces: that is not ready yet, and the reason says so. The
 * reading that fails is said with its message, which `untilReady` gives at its bound: a programming
 * error is never taken for a container that is slow to start.
 */
function notReadyBecause(id: string): string | undefined {
  try {
    const status = health(id);
    if (status !== "healthy") {
      return `its health is « ${status} », not « healthy »`;
    }
    // Read again at each try: a container that restarts is plugged into a new interface.
    const unsettled = hostInterfaces(id).filter((name) => !settledOnHost(name));
    return unsettled.length === 0
      ? undefined
      : `the host has not settled its interface ${unsettled.join(", ")}`;
  } catch (error) {
    return `its state could not be read: ${error instanceof Error ? error.message : String(error)}`;
  }
}

/**
 * Wait, up to a minute, for a container whose health check passes and whose interfaces the host has
 * settled: until then, the kernel still changes them, and a request Chromium opens at that moment
 * fails with `net::ERR_NETWORK_CHANGED` (#6145). The failure says what the last try waited for.
 */
async function untilReady(id: string): Promise<void> {
  const until = Date.now() + HEALTHY_WITHIN;
  for (let waiting = notReadyBecause(id); waiting !== undefined; waiting = notReadyBecause(id)) {
    if (Date.now() > until) {
      throw new Error(`the container ${id} is not ready a minute after it started: ${waiting}`);
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
}

/** Stop a container, and with it its interface on the host, before `docker stop` returns. */
function stop(id: string): void {
  execFileSync("docker", ["stop", "--time", "10", id], { stdio: "ignore" });
}

/** Start a container again and wait until it is ready; nothing to do for one that runs. */
function startAgain(id: string): Promise<void> {
  const running = execFileSync("docker", ["inspect", "--format", "{{.State.Running}}", id], {
    encoding: "utf8",
  }).trim();
  if (running !== "true") {
    execFileSync("docker", ["start", id], { stdio: "ignore" });
  }
  return untilReady(id);
}

/**
 * Empty Redis, every database of it, as a restart of it with nothing kept would: the sessions of
 * the front and the queue of the tasks are gone (WF-ARC-0040-A). The password is the one Redis
 * holds for its own `redis-cli` (`REDISCLI_AUTH` of its container), which this never reads.
 */
export function emptyCache(): void {
  const id = container("cache");
  const redis = (...command: string[]): string =>
    execFileSync("docker", ["exec", id, "redis-cli", ...command], { encoding: "utf8" }).trim();
  // `redis-cli` exits 0 on an error reply (`NOAUTH`, `ERR`): the reply is what says it worked.
  const flushed = redis("FLUSHALL");
  if (flushed !== "OK") {
    throw new Error(`FLUSHALL did not empty Redis: ${flushed}`);
  }
}

/**
 * Start every component the paths stop again, whatever the worker that stopped it became: the
 * `finally` of `whileStopped` does not run for a worker killed on a timeout, so the file that
 * stops a component calls this in an `afterAll`, which Playwright runs in a new worker then.
 */
export async function startAllAgain(): Promise<void> {
  for (const component of Object.keys(CONTAINERS) as Stoppable[]) {
    await startAgain(container(component));
  }
}

/** Start a component again, then what it took down: these need it, and would end again without. */
async function startAgainWithTaken(component: Stoppable): Promise<void> {
  await startAgain(container(component));
  for (const taken of TAKEN_DOWN[component] ?? []) {
    await startAgain(container(taken));
  }
}

/**
 * Run a path while a component is stopped, then start it again and wait for it, so that a path
 * that failed leaves the platform whole for the paths after it. What the component takes down with
 * it is stopped before it and started after it (`TAKEN_DOWN`): nothing of the platform starts or
 * stops while the path runs. A failure of the path stays the error thrown: the one of the restart
 * is said on the console, never in its place.
 */
export async function whileStopped<T>(component: Stoppable, run: () => Promise<T>): Promise<T> {
  let result: T;
  try {
    // A stop that fails leaves what was stopped before it stopped: it is started again below, the
    // component first, then what it took down in the order it was stopped, and `startAgain`
    // leaves alone what runs.
    for (const taken of TAKEN_DOWN[component] ?? []) {
      stop(container(taken));
    }
    stop(container(component));
    result = await run();
  } catch (error) {
    try {
      await startAgainWithTaken(component);
    } catch (restart) {
      console.error(`the ${component} did not start again after the path failed:`, restart);
    }
    throw error;
  }
  await startAgainWithTaken(component);
  return result;
}
