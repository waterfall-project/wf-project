// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * What the screen of failure makes of an error a page threw: the API out of reach, no
 * session, or an unexpected defect, with the identifier that finds it again in the logs.
 *
 * In production, Next forwards to an error boundary no more of an error thrown on the server
 * than its `digest` — its message and its class stay on the server. An error that sets its
 * own `digest` keeps it: the API out of reach carries `UNREACHABLE_DIGEST`, a request the front
 * held no session for `SESSION_LOST_DIGEST` — `SIGN_IN_REFUSED_DIGEST` when the realm has just
 * refused a sign-in of the browser —, a refusal of the API for want of a session
 * `SESSION_REQUIRED_DIGEST`, one for a session closed `SESSION_REVOKED_DIGEST`, one for a
 * deactivated account `ACCOUNT_DEACTIVATED_DIGEST`, one for an account Waterfall does not admit
 * `ACCOUNT_NOT_ADMITTED_DIGEST`, which the boundary tells apart; a refusal for a component of the
 * platform unavailable names it behind `COMPONENT_PREFIX` (WF-EXP-0040); an unexpected
 * answer of the API carries the correlation identifier of the request (WF-OBS-0020), which
 * the API wrote in its logs, behind `CORRELATION_PREFIX`; any other error — an answer without
 * the envelope or without its identifier among them — the digest Next computes, which Next
 * writes in its own logs.
 *
 * The prefix keeps a value the API sends from standing as a digest Next or this module gives
 * a meaning to: a `NEXT_REDIRECT;…` would be followed by Next, a bare `WATERFALL_…` would be
 * taken for another failure.
 *
 * Pure, and free of the client of the API: the boundary, a client component, reads it.
 */
import type { components } from "@/api/generated/schema";

/** The digest of an error that says the API did not answer at all. */
export const UNREACHABLE_DIGEST = "WATERFALL_API_UNREACHABLE";

/**
 * The digest of an error that says the front holds no session that lives for the request, which
 * did not leave (`SessionLost`, `src/session/tokens.ts`): the screen of failure leads to the
 * sign-in page at once, which cannot loop.
 */
export const SESSION_LOST_DIGEST = "WATERFALL_SESSION_LOST";

/**
 * The digest of an error that says the front holds no session for the request, the realm having
 * refused a sign-in of the browser a moment ago (`SignInRefused`, `src/session/tokens.ts`): the
 * screen says the refusal and offers the sign-in page by a link, never leading there by itself,
 * which would loop (WF-SEC-0020-A, US-5040).
 */
export const SIGN_IN_REFUSED_DIGEST = "WATERFALL_SIGN_IN_REFUSED";

/**
 * The digest of an error that says the API refused the read for want of a session (401), the
 * front having presented a token: the screen of failure offers the sign-in page, and goes nowhere
 * by itself — the token it would bring back could be refused again.
 */
export const SESSION_REQUIRED_DIGEST = "WATERFALL_SESSION_REQUIRED";

/**
 * The digest of an error that says the API refused the read, the token being of a sign-in that
 * precedes the closing of the sessions of the account (401 `SESSION_REVOKED`, #855): the screen of
 * failure offers a sign-in that asks for the identifiers again, by a link — as for want of a
 * session.
 */
export const SESSION_REVOKED_DIGEST = "WATERFALL_SESSION_REVOKED";

/** The digest of an error that says the API refused the read, the account being deactivated. */
export const ACCOUNT_DEACTIVATED_DIGEST = "WATERFALL_ACCOUNT_DEACTIVATED";

/**
 * The digest of an error that says the API refused the read, the account being one Waterfall does
 * not admit (#664): not a deactivated account, which it never was, nor a session to open again.
 */
export const ACCOUNT_NOT_ADMITTED_DIGEST = "WATERFALL_ACCOUNT_NOT_ADMITTED";

/** What comes before the correlation identifier of the API in a digest. */
export const CORRELATION_PREFIX = "WATERFALL_CORRELATION;";

/** The digest that carries a correlation identifier of the API. */
export function correlationDigest(correlationId: string): string {
  return `${CORRELATION_PREFIX}${correlationId}`;
}

/** The form the contract gives a correlation identifier (`Problem.correlation_id`). */
const CORRELATION = /^[A-Za-z0-9._-]{1,64}$/;

/**
 * Whether a value has the form the contract gives a correlation identifier: never empty, and of
 * the characters the contract allows, which the front may show and put in a digest as is.
 */
export function isCorrelation(value: unknown): value is string {
  return typeof value === "string" && CORRELATION.test(value);
}

/** A component of the platform, which a refusal names when it is unavailable (WF-EXP-0040). */
export type PlatformComponent = components["schemas"]["PlatformComponent"];

/**
 * Every component of the contract: typed by the enumeration, so that a component added to it fails
 * the type check here until the front knows it.
 */
const PLATFORM_COMPONENTS: Readonly<Record<PlatformComponent, true>> = {
  api: true,
  worker: true,
  database: true,
  cache: true,
  object_storage: true,
  identity_provider: true,
  metrics: true,
  front: true,
};

/** Whether a value is a component of the platform the contract names. */
export function isPlatformComponent(value: unknown): value is PlatformComponent {
  return typeof value === "string" && Object.hasOwn(PLATFORM_COMPONENTS, value);
}

/** What comes before the component of the platform a read found unavailable, in a digest. */
export const COMPONENT_PREFIX = "WATERFALL_COMPONENT_UNAVAILABLE;";

/**
 * The digest of an error that says the API refused the read, a component of the platform being
 * unavailable (503 `COMPONENT_UNAVAILABLE`): the screen of failure names it.
 */
export function componentDigest(component: PlatformComponent): string {
  return `${COMPONENT_PREFIX}${component}`;
}

/** The component a digest names as unavailable, if it names one the contract knows. */
function componentOf(digest: string | undefined): PlatformComponent | undefined {
  const component = digest?.startsWith(COMPONENT_PREFIX)
    ? digest.slice(COMPONENT_PREFIX.length)
    : undefined;
  return isPlatformComponent(component) ? component : undefined;
}

/** An error as an error boundary receives it. */
export type BoundaryError = Error & { readonly digest?: string | undefined };

/**
 * What the screen of failure says: the API out of reach, no session — the front held none, and
 * the screen leads to the sign-in page at once, or the API refused the one it held, and the screen
 * offers the way to sign in —, a sign-in the realm refused — the screen says it, and offers the
 * way to sign in again —, the session closed — the screen offers a sign-in that asks for
 * the identifiers again —, the account deactivated or not admitted, a component of the platform
 * unavailable, which it names, or a defect, with its reference when the error carries one.
 */
export type Failure =
  | {
      readonly kind:
        | "unreachable"
        | "session_lost"
        | "sign_in_refused"
        | "signed_out"
        | "revoked"
        | "deactivated"
        | "not_admitted";
    }
  | { readonly kind: "component_unavailable"; readonly component: PlatformComponent }
  | { readonly kind: "unexpected"; readonly reference: string | undefined };

/**
 * The reference a digest shows: the correlation identifier it carries, or itself; none when
 * it is empty — an empty identifier would show a reference followed by nothing.
 */
function referenceOf(digest: string | undefined): string | undefined {
  const reference = digest?.startsWith(CORRELATION_PREFIX)
    ? digest.slice(CORRELATION_PREFIX.length)
    : digest;
  return reference === "" ? undefined : reference;
}

/** Class the error a boundary caught. */
export function failureOf(error: BoundaryError): Failure {
  if (error.digest === UNREACHABLE_DIGEST) {
    return { kind: "unreachable" };
  }
  if (error.digest === SESSION_LOST_DIGEST) {
    return { kind: "session_lost" };
  }
  if (error.digest === SIGN_IN_REFUSED_DIGEST) {
    return { kind: "sign_in_refused" };
  }
  if (error.digest === SESSION_REQUIRED_DIGEST) {
    return { kind: "signed_out" };
  }
  if (error.digest === SESSION_REVOKED_DIGEST) {
    return { kind: "revoked" };
  }
  if (error.digest === ACCOUNT_DEACTIVATED_DIGEST) {
    return { kind: "deactivated" };
  }
  if (error.digest === ACCOUNT_NOT_ADMITTED_DIGEST) {
    return { kind: "not_admitted" };
  }
  const component = componentOf(error.digest);
  if (component !== undefined) {
    return { kind: "component_unavailable", component };
  }
  return { kind: "unexpected", reference: referenceOf(error.digest) };
}

/**
 * The texts of each failure in the catalogue, under `failure`: the one table the screen of failure
 * and the screen "not found" read, the latter for a session the API refuses, or a sign-in the realm
 * refused (`src/app/not-found.tsx`).
 */
export const FAILURE_TEXTS = {
  unreachable: "unreachable",
  session_lost: "signedOut",
  sign_in_refused: "signInRefused",
  signed_out: "signedOut",
  revoked: "revoked",
  deactivated: "deactivated",
  not_admitted: "notAdmitted",
  component_unavailable: "componentUnavailable",
  unexpected: "unexpected",
} as const satisfies Record<Failure["kind"], string>;
