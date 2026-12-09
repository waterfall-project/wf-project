// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the front counts of its requests, in the format of Prometheus (WF-OBS-0010): how many, by
 * kind and status, and how long each took. The error rate is the share of those answered with a
 * status of 500 or more, as the API's (`waterfall_api_requests_total`): the rules of the alerts
 * (US-2880) compute it from these two series.
 *
 * The names are the interface, as the API's are (`backend/src/waterfall/platform/metrics.py`). No
 * label carries what a request holds: a request is named by its kind — a page, a server action, a
 * static asset — and never by its path, which holds identifiers of projects; no identity, no
 * secret (TFX-09).
 */
import { Counter, Gauge, Histogram, Registry } from "@prometheus-io/client";

import { countOpenSessions, StoreUnreachable } from "@/session/store";

/** The requests served, by kind and status. */
export const REQUESTS = "waterfall_front_requests_total";
/** The time taken to answer a request, by kind. */
export const REQUEST_DURATION = "waterfall_front_request_duration_seconds";

/** The sessions open in the store of the sessions, counted at each collection (US-4420). */
export const OPEN_SESSIONS = "waterfall_front_open_sessions";

/**
 * What a request asks for: a screen, a server action, a file of the build, or a probe of health
 * (the kubelet's, the Compose's), which asks for the home every few seconds and would weigh on the
 * count, the durations and the error rate of the screens.
 */
export type RequestKind = "page" | "action" | "asset" | "probe";

/** The agents of the probes of health: the kubelet's, and the healthcheck of the Compose. */
const PROBE_AGENTS = ["kube-probe/", "waterfall-healthcheck"];

/** The type of the exposition: the text format every version of Prometheus reads. */
export const CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8";

/**
 * The kind of a request, from its path, whether it carries the header of a server action, and its
 * user agent.
 */
export function requestKind(path: string, isAction: boolean, agent = ""): RequestKind {
  if (PROBE_AGENTS.some((probe) => agent.startsWith(probe))) {
    return "probe";
  }
  if (path.startsWith("/_next/")) {
    return "asset";
  }
  return isAction ? "action" : "page";
}

/** The registry of the front and the series it holds. */
export class FrontMetrics {
  readonly registry = new Registry();
  private readonly requests = new Counter({
    name: REQUESTS,
    help: "Requests served, by kind (page, action, asset or probe) and status of the answer.",
    labelNames: ["kind", "status"],
    registers: [this.registry],
  });
  private readonly durations = new Histogram({
    name: REQUEST_DURATION,
    help: "Time taken to answer a request, by kind.",
    labelNames: ["kind"],
    registers: [this.registry],
  });

  /**
   * The sessions open, read from the store of the sessions at each collection, no label. Several
   * fronts read one store and give the same figure: the dashboard takes the maximum. When the
   * store cannot be read the gauge is left without a value — absent, never 0, which would say the
   * platform has no session — and the collection goes on.
   */
  private readonly sessions = new Gauge({
    name: OPEN_SESSIONS,
    help: "Sessions open, counted in the store of the sessions of the front.",
    registers: [this.registry],
    collect: async () => {
      // An unlabelled gauge starts at 0: take that value away, so a failure leaves none.
      this.sessions.remove();
      try {
        this.sessions.set(await this.countSessions());
      } catch (error) {
        if (!(error instanceof StoreUnreachable)) {
          console.error("The open sessions cannot be counted", error);
        }
      }
    },
  });

  /** @param countSessions how the open sessions are counted: the store's, or a test's. */
  constructor(private readonly countSessions: () => Promise<number> = countOpenSessions) {}

  /** Count a request answered under its kind and status, and how long it took. */
  requestEnded(kind: RequestKind, status: number, seconds: number): void {
    this.requests.inc({ kind, status: String(status) });
    this.durations.observe({ kind }, seconds);
  }

  /** The metrics in the text format of Prometheus (`CONTENT_TYPE`). */
  expose(): Promise<string> {
    return this.registry.metrics();
  }
}
