// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The screen of failure: what a page shows in place of the one it could not render, never a blank
 * screen. The API out of reach is announced as such; a read the front held no session for leads to
 * the sign-in page at once, without a click, a whole document loaded — the sign-in opens a session
 * that lives, and cannot loop —; a read the API refused for want of a session offers the link to
 * it, and goes nowhere by itself: the token the front held was refused, and another could be too; a
 * read the front held no session for just after the realm refused a sign-in says that refusal, and
 * offers the link alike, which would loop otherwise (US-5040); the session closed
 * (`SESSION_REVOKED`), that link asks for the identifiers again (#855). Either way the sign-in
 * comes back to the screen (`loginHref`, from the address the browser shows). A read the API
 * refused for a component of the platform unavailable names it, by its label in the catalogue
 * (WF-EXP-0040). Any other error is unexpected, with the reference that finds it again in the logs
 * when it carries one. An account Waterfall does not admit is offered the way out: the realm signs
 * it in again at each sign-in, and the shell offers it no menu of the account (#664). In every
 * case, the user may try again: the page is read anew from the server.
 *
 * A restoration of the platform closes every session, and the API answers nothing but its probe
 * until it is done (WF-ADM-0160, #604): the screen asks the probe first, and says the maintenance —
 * every user signed out until it ends — in place of the failure, then the way to sign in again once
 * it is done. The sign-in a lost session leads to waits for the answer of the probe; its link is
 * shown at once, so that a probe which does not answer leaves no dead end (US-5030).
 *
 * A screen out of any function, in the airy column, its title at the size of the airy ones, the
 * offer to try again an outlined command of the screen: the filled button is for the principal
 * command of a card alone (US-2130).
 *
 * A client component, as every error boundary of Next is: it receives the error as Next
 * forwards it (`failure.ts`), and the texts of the provider around it.
 */
"use client";

import { CircleAlert, LogOut, RotateCcw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect } from "react";

import { SignIn, useSignInHref } from "@/components/commands/outcome-notice";
import { Screen } from "@/components/shell/page-header";
import { Button } from "@/components/ui/button";
import { loadDocument } from "@/navigation/document";
import { REALM_SIGN_OUT_ROUTE } from "@/navigation/login";

import { type BoundaryError, FAILURE_TEXTS, type Failure, failureOf } from "./failure";
import { RestorationNotice, useRestorationPhase } from "./maintenance";

/** Lead to the sign-in page at once, the link shown until the document is loaded. */
function LeadToSignIn() {
  const href = useSignInHref();
  useEffect(() => {
    loadDocument(href);
  }, [href]);
  return <SignIn />;
}

/**
 * The way out of the session of the realm, a whole document loaded: the route sends the browser to
 * another site, which the router of Next would fetch.
 */
function RealmSignOut() {
  const t = useTranslations("failure");
  return (
    <a
      href={REALM_SIGN_OUT_ROUTE}
      className="inline-flex items-center gap-1.5 font-medium underline"
    >
      <LogOut aria-hidden="true" className="size-4" />
      {t("signOut")}
    </a>
  );
}

/**
 * The way out a failure offers, if any: the sign-in page — at once for a request the front held no
 * session for, by a link for a read the API refused for want of one or after a sign-in the realm
 * refused, a sign-in that asks for the identifiers again for a session closed (#855) —, or the way
 * out of the session of the realm for an account Waterfall does not admit (#664). The screen of
 * failure and the screen "not found" offer the same (`src/app/not-found.tsx`).
 */
export function FailureWayOut({ kind }: { readonly kind: Failure["kind"] }) {
  switch (kind) {
    case "session_lost":
      return <LeadToSignIn />;
    case "sign_in_refused":
    case "signed_out":
      return <SignIn />;
    case "revoked":
      return <SignIn reauthenticate />;
    case "not_admitted":
      return <RealmSignOut />;
    default:
      return null;
  }
}

/** The error a boundary caught, and how to try the page again. */
export interface SystemFailureProps {
  readonly error: BoundaryError;
  readonly retry: () => void;
}

/** Render what went wrong, and the offer to try again. */
export function SystemFailure({ error, retry }: SystemFailureProps) {
  const t = useTranslations("failure");
  const components = useTranslations("enums.PlatformComponent");
  const phase = useRestorationPhase(undefined);
  const failure = failureOf(error);
  const reference = failure.kind === "unexpected" ? failure.reference : undefined;
  const component =
    failure.kind === "component_unavailable" ? components(failure.component) : undefined;
  if (phase.kind === "maintenance" || phase.kind === "abandoned" || phase.kind === "done") {
    return (
      <Screen density="airy">
        <RestorationNotice phase={phase} />
      </Screen>
    );
  }
  return (
    <Screen density="airy">
      <div role="alert" className="space-y-2">
        <h1 className="flex items-center gap-2 text-xl font-semibold">
          <CircleAlert aria-hidden="true" className="size-5 shrink-0 text-destructive" />
          {t(`${FAILURE_TEXTS[failure.kind]}.title`)}
        </h1>
        <p>{t(`${FAILURE_TEXTS[failure.kind]}.explanation`)}</p>
        {component === undefined ? null : <p>{t("component", { component })}</p>}
        {reference === undefined ? null : (
          <p className="text-muted-foreground">{t("reference", { reference })}</p>
        )}
        {failure.kind === "session_lost" && phase.kind === "asking" ? (
          <SignIn />
        ) : (
          <FailureWayOut kind={failure.kind} />
        )}
      </div>
      <Button type="button" variant="outline" size="sm" className="w-fit" onClick={retry}>
        <RotateCcw aria-hidden="true" />
        {t("retry")}
      </Button>
    </Screen>
  );
}
