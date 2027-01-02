// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The clients the account has let act in its name, each by its name — its identifier when the
 * provider gives none —, with the withdrawal of the agreement (US-5280, WF-SEC-0020). The
 * withdrawal is confirmed in a dialog, which says what it does: the client is refused at its next
 * request, and asks the agreement anew at the next sign-in through it, while the session in
 * Waterfall goes on. Confirmed, the button of the row waits for the answer.
 *
 * Nothing is said withdrawn that the API has not said so: a refusal — the identity provider not
 * answering (503) among them — is told under the list, which keeps the client. Each client refused
 * has its own notice, under its name: two withdrawals under way lose neither. It is dismissed, the
 * focus going to the list: a client that has left the list has no row to try again from. An
 * agreement already withdrawn elsewhere (`NOT_FOUND`) is said as such. The list is the one the page
 * reads anew once answered, or once a withdrawal was lost after it left: when the row of the focus
 * has left it, the focus goes to the list, never to the page.
 *
 * Locked (`lockedBy`), for the public account of a demonstration, no agreement is withdrawn.
 */
"use client";

import { Unplug, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import { revokeClientGrant } from "@/api/actions/account";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { WaitingIcon, waitingAttributes } from "@/components/commands/waiting";
import { DoneNotice } from "@/components/notices/done-notice";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";

import { WAITING } from "./form";
import type { ClientGrant } from "./grants";

/** The client the confirmation asks about, and the button it was asked from. */
interface Asked {
  readonly grant: ClientGrant;
  readonly trigger: HTMLElement;
  readonly open: boolean;
}

/** The name a client goes by: the one the provider gives, else its identifier. */
function nameOf(grant: ClientGrant): string {
  return grant.name ?? grant.client_id;
}

/** What was said of a withdrawal, and of which client. */
interface Said {
  readonly title: string;
  readonly subject: string;
}

/** A refusal of a withdrawal, and of which client. */
interface Refused {
  readonly outcome: Outcome<unknown>;
  readonly subject: string;
}

/** Render the clients accepted, and withdraw the agreement given to one once confirmed. */
export function ClientGrants({
  grants,
  lockedBy,
}: {
  readonly grants: readonly ClientGrant[];
  readonly lockedBy?: string | undefined;
}) {
  const t = useTranslations("account.clientGrants");
  const held = useHeldCommand();
  const [asked, setAsked] = useState<Asked>();
  // The clients whose withdrawal is under way: each row waits for its own answer, which lifts it in
  // the very update that tells it — not a transition (#1484).
  const [busy, setBusy] = useState<ReadonlySet<string>>(() => new Set());
  const [said, setSaid] = useState<Said>();
  const [refused, setRefused] = useState<ReadonlyMap<string, Refused>>(() => new Map());
  // The last write lost once sent: the withdrawals wait until the list has been read anew
  // (US-2240).
  const [lost, setLost] = useState<Outcome<unknown>>();
  const reading = useReadAnew(lost);
  const locked = lockedBy !== undefined;
  const list = useRef<HTMLDivElement>(null);
  // The client whose withdrawal took the focus of its row with it, once the list no longer has it.
  const leaving = useRef(new Set<string>());
  useEffect(() => {
    for (const clientId of leaving.current) {
      if (!grants.some((grant) => grant.client_id === clientId)) {
        leaving.current.delete(clientId);
        if (document.activeElement === document.body || document.activeElement === null) {
          list.current?.focus();
        }
      }
    }
  }, [grants]);

  const forget = (clientId: string) => {
    setRefused((before) => new Map([...before].filter(([each]) => each !== clientId)));
  };

  const withdraw = (grant: ClientGrant) => {
    const clientId = grant.client_id;
    const name = nameOf(grant);
    setSaid(undefined);
    forget(clientId);
    setBusy((before) => new Set(before).add(clientId));
    leaving.current.add(clientId);
    void held(revokeClientGrant(clientId)).then((outcome) => {
      setBusy((before) => new Set([...before].filter((each) => each !== clientId)));
      if (outcome.kind === "done") {
        setSaid({ title: t("revoked", { name }), subject: name });
      } else if (outcome.kind === "refused" && outcome.problem.code === "NOT_FOUND") {
        setSaid({ title: t("alreadyRevoked", { name }), subject: name });
      } else {
        // Lost once sent, it may have been done: the row may yet leave the list read anew.
        if (outcome.kind === "unreachable" && outcome.sent === true) {
          setLost(outcome);
        } else {
          leaving.current.delete(clientId);
        }
        setRefused((before) => new Map(before).set(clientId, { outcome, subject: name }));
      }
    });
  };

  const name = asked === undefined ? "" : nameOf(asked.grant);
  return (
    <div
      ref={list}
      role="group"
      aria-label={t("title")}
      tabIndex={-1}
      className="grid gap-3 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      {grants.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("none")}</p>
      ) : (
        <ul className="divide-y text-sm">
          {grants.map((grant) => {
            const waiting = busy.has(grant.client_id) || reading;
            return (
              <li
                key={grant.client_id}
                className="flex flex-wrap items-center justify-between gap-2 py-2 first:pt-0"
              >
                <span className="min-w-0 break-words">{nameOf(grant)}</span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  aria-haspopup="dialog"
                  aria-label={t("revokeNamed", { name: nameOf(grant) })}
                  {...waitingAttributes(waiting)}
                  {...(locked ? { "aria-disabled": true, "aria-describedby": lockedBy } : {})}
                  className={WAITING}
                  onClick={(event) => {
                    if (!waiting && !locked) {
                      setAsked({ grant, trigger: event.currentTarget, open: true });
                    }
                  }}
                >
                  <WaitingIcon waiting={waiting} icon={<Unplug aria-hidden="true" />} />
                  {t("revoke")}
                </Button>
              </li>
            );
          })}
        </ul>
      )}
      {[...refused].map(([clientId, { outcome, subject }]) => (
        <OutcomeNotice
          key={clientId}
          outcome={outcome}
          subject={subject}
          lead={subject}
          reading={reading}
          onClear={() => {
            forget(clientId);
          }}
          onDismissed={() => {
            list.current?.focus();
          }}
          dismissible
        />
      ))}
      <DoneNotice title={said?.title} subject={said?.subject} of={said} />
      <AlertDialog
        open={asked?.open ?? false}
        onOpenChange={(open) => {
          if (!open) {
            setAsked((before) => (before === undefined ? before : { ...before, open }));
          }
        }}
      >
        <AlertDialogContent
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            (asked?.trigger.isConnected === true ? asked.trigger : list.current)?.focus();
          }}
        >
          <AlertDialogHeader>
            <AlertDialogTitle>{t("confirmTitle", { name })}</AlertDialogTitle>
            <AlertDialogDescription>{t("confirmEffect", { name })}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>
              <X aria-hidden="true" />
              {t("keep")}
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (asked !== undefined) {
                  withdraw(asked.grant);
                }
              }}
            >
              <Unplug aria-hidden="true" />
              {t("revoke")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
