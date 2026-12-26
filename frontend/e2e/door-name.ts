// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The name of the door of a version, `waterfall.localhost`, resolved by Node as the browser
 * resolves it (US-5530, #7342).
 *
 * The browser is told where the door is by `--host-resolver-rules`; the API client of Playwright is
 * not, and asks the resolver of the system it runs on. `playwright.request` runs in the worker, but
 * `context.request` runs where the browser is started: in the chain, the server of the work image
 * (`e2e-run-server`, Makefile), whose system knows names by its files and DNS alone. Whether a DNS
 * server knows `*.localhost` depends on the runner, and two publications failed on it. So both
 * processes call this: `playwright.config.ts`, which each worker reads, and `e2e-run-server`.
 *
 * Playwright has no public option for it. It asks `dns.promises.lookup` at each request; that
 * function and `dns.lookup`, which the sockets of Node ask, answer for this one name as for the
 * address. The request keeps its name: the Host header, the server name of TLS and the check of
 * the certificate are untouched, and so is every other name.
 *
 * Node runs this file as it is in the image, by stripping its types: it imports Node's own modules
 * alone.
 */
import dns from "node:dns";

/** The lookup given, which answers for `name` as for `address`, and for any other as before. */
function answering<Lookup extends (...asked: never[]) => unknown>(
  lookup: Lookup,
  name: string,
  address: string,
): Lookup {
  return new Proxy(lookup, {
    apply: (target, self, [host, ...rest]: unknown[]): unknown =>
      Reflect.apply(target, self, [host === name ? address : host, ...rest]),
  });
}

/** Have this process resolve `name`, and no other, at `address`, whatever its system answers. */
export function resolveAt(name: string, address: string): void {
  Object.assign(dns, { lookup: answering(dns.lookup, name, address) });
  Object.assign(dns.promises, { lookup: answering(dns.promises.lookup, name, address) });
}
