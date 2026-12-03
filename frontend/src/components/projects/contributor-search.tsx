// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The search of the accounts to inscribe, in the dialog of the contributors (US-3590, #4487): under
 * the accounts the server proposes, a field that asks `searchContributorCandidates` from two
 * characters — the server answers twenty accounts at most, each by its identifier and its name, and
 * says whether others match (`has_more`), which is told: a search narrows, it is not paged through.
 * An account found is inscribed as a participant or as a project manager — as a participant alone
 * on a project terminal (WF-CYC-0100) —; one the list already holds is not proposed a second time.
 *
 * The keyboard drives it: the arrows go down from the field to the accounts found and between their
 * commands, and an account inscribed gives the focus back to the field. An answer is applied only
 * to the text it was asked for (typescript.md, defect 1): the text is captured when it is typed,
 * not in an effect, and the dialog gone, nothing is applied.
 */
"use client";

import { Search, UserPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import { type KeyboardEvent, type RefObject, useEffect, useId, useRef, useState } from "react";

import { searchContributorCandidates } from "@/api/actions/projects";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { useAccountNaming } from "@/components/account/account-name";
import { KeptName } from "@/components/account/anonymized-name";
import { OutcomeNotice } from "@/components/commands/outcome-notice";
import { rejectedRead } from "@/components/commands/rejection";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import type { Contributor } from "./settings-grids";

type Candidates = components["schemas"]["ContributorCandidates"];
type Candidate = components["schemas"]["ContributorCandidate"];

/** The fewest characters the server searches from, and the most it accepts. */
const MIN_LENGTH = 2;
const MAX_LENGTH = 100;
/** The pause after the last key before the server is asked. */
const PAUSE = 250;

/** What the search holds: the text an answer is of, and that answer. */
interface Answer {
  readonly text: string;
  readonly outcome: Outcome<Candidates>;
}

/**
 * The accounts an answer found that the list does not hold, whether others match, and how many the
 * server found before the list took some.
 */
function accountsFound(outcome: Outcome<Candidates> | undefined, taken: readonly Contributor[]) {
  if (outcome?.kind !== "done") {
    return { items: [], more: false, total: 0 };
  }
  const items = outcome.data.items.filter(
    (one) => !taken.some((row) => row.user_id === one.user_id),
  );
  return { items, more: outcome.data.has_more, total: outcome.data.items.length };
}

/**
 * The arrows of the keyboard: down from the field to the first command of the accounts found, then
 * from command to command; up the other way, back to the field.
 */
function moveFocus(
  event: KeyboardEvent<HTMLElement>,
  list: HTMLUListElement | null,
  field: HTMLInputElement | null,
) {
  if (event.key !== "ArrowDown" && event.key !== "ArrowUp") {
    return;
  }
  const all = [...(list?.querySelectorAll<HTMLElement>("button") ?? [])];
  const at = all.indexOf(event.target as HTMLElement);
  const next = event.key === "ArrowDown" ? at + 1 : at - 1;
  if (next >= all.length || (at === -1 && event.key === "ArrowUp")) {
    return;
  }
  event.preventDefault();
  (next < 0 ? field : all[next])?.focus();
}

/** What the status line says: a search under way, or what the answer found. */
function status(
  t: ReturnType<typeof useTranslations<"projectLists.contributors">>,
  asking: boolean,
  current: Outcome<Candidates> | undefined,
  counts: { readonly found: number; readonly total: number; readonly more: boolean },
): string | null {
  if (asking) {
    return t("searchAsking");
  }
  if (current?.kind !== "done") {
    return null;
  }
  if (counts.found > 0) {
    return t("searchFound", { count: counts.found });
  }
  return counts.total > 0 || counts.more ? t("searchNoOther") : t("searchNone");
}

/**
 * The search of the accounts to inscribe. `taken` is the list the dialog holds, whose accounts are
 * not proposed; `inscribe` adds one found, with its capacity; `busy`, the list being sent, the
 * field is read-only, which keeps its focus, and the commands are left unavailable.
 */
export function ContributorSearch({
  project,
  taken,
  terminal,
  busy,
  inscribe,
}: {
  readonly project: string;
  readonly taken: readonly Contributor[];
  readonly terminal: boolean;
  readonly busy: boolean;
  readonly inscribe: (account: Candidate, kind: Contributor["kind"]) => void;
}) {
  const t = useTranslations("projectLists.contributors");
  const id = useId();
  const [text, setText] = useState("");
  const [answer, setAnswer] = useState<Answer>();
  // A text is being searched for: typed, and not answered yet.
  const [asking, setAsking] = useState(false);
  // The text searched for, set the moment it is typed: an answer of another text finds it changed.
  const latest = useRef("");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const field = useRef<HTMLInputElement>(null);
  const found = useRef<HTMLUListElement>(null);
  // The dialog gone, an answer on its way applies nothing.
  useEffect(
    () => () => {
      latest.current = "";
      clearTimeout(timer.current);
    },
    [],
  );

  // The list being sent, a search armed and not yet asked is dropped: the field is read-only and
  // nothing may be asked meanwhile (#5513). The text stays, its answer is not applied; the state
  // is adjusted in the render, not in an effect (react.dev, « storing information from previous
  // renders »).
  // Should the sending fail and the dialog stay open, the text stays in the field with no search
  // nor status: typing it again asks anew (accepted, no automatic relaunch).
  if (busy && asking) {
    setAsking(false);
  }
  useEffect(() => {
    if (busy) {
      latest.current = "";
      clearTimeout(timer.current);
    }
  }, [busy]);

  const type = (typed: string) => {
    const searched = typed.trim();
    setText(typed);
    latest.current = searched;
    clearTimeout(timer.current);
    if (searched.length < MIN_LENGTH) {
      setAnswer(undefined);
      setAsking(false);
      return;
    }
    setAsking(true);
    timer.current = setTimeout(() => {
      void searchContributorCandidates(project, searched)
        .catch(rejectedRead)
        .then((outcome) => {
          if (latest.current === searched) {
            setAsking(false);
            setAnswer({ text: searched, outcome });
          }
        });
    }, PAUSE);
  };

  const current = answer?.text === text.trim() ? answer.outcome : undefined;
  const { items, more, total } = accountsFound(current, taken);
  return (
    <section
      aria-label={t("searchLabel")}
      className="space-y-1"
      onKeyDown={(event) => {
        moveFocus(event, found.current, field.current);
      }}
    >
      <h3 className="text-sm font-medium">
        <label htmlFor={`${id}-search`}>{t("searchLabel")}</label>
      </h3>
      <div className="relative">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-2 left-3 size-4 text-muted-foreground"
        />
        <Input
          ref={field}
          id={`${id}-search`}
          type="search"
          className="pl-9"
          autoComplete="off"
          maxLength={MAX_LENGTH}
          aria-describedby={`${id}-hint`}
          value={text}
          readOnly={busy}
          onChange={(event) => {
            // The list being sent, the field is read-only: nothing typed starts a search.
            if (busy) {
              return;
            }
            type(event.target.value);
          }}
        />
      </div>
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">
        {t("searchHint")}
      </p>
      <p role="status" aria-live="polite" className="text-sm text-muted-foreground empty:sr-only">
        {status(t, asking, current, { found: items.length, total, more })}
      </p>
      {current === undefined || current.kind === "done" ? null : (
        <OutcomeNotice
          outcome={current}
          dismissible
          onClear={() => {
            setAnswer(undefined);
          }}
        />
      )}
      {items.length === 0 ? null : (
        <FoundAccounts
          items={items}
          terminal={terminal}
          busy={busy}
          listRef={found}
          inscribe={(one, kind) => {
            inscribe(one, kind);
            field.current?.focus();
          }}
        />
      )}
      {more ? <p className="text-sm text-muted-foreground">{t("searchMore")}</p> : null}
    </section>
  );
}

/** The accounts found, each with the commands that inscribe it. */
function FoundAccounts({
  items,
  terminal,
  busy,
  listRef,
  inscribe,
}: {
  readonly items: readonly Candidate[];
  readonly terminal: boolean;
  readonly busy: boolean;
  readonly listRef: RefObject<HTMLUListElement | null>;
  readonly inscribe: (account: Candidate, kind: Contributor["kind"]) => void;
}) {
  const t = useTranslations("projectLists.contributors");
  const naming = useAccountNaming();
  return (
    <ul ref={listRef} aria-label={t("searchResults")} className="space-y-1">
      {items.map((one) => {
        const name = naming.kept(one.display_name);
        return (
          <li key={one.user_id} className="flex items-center justify-between gap-2 text-sm">
            <KeptName name={one.display_name} />
            <span className="flex gap-1">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={busy}
                aria-label={t("inscribeParticipant", { name })}
                onClick={() => {
                  inscribe(one, "contributor");
                }}
              >
                <UserPlus aria-hidden="true" />
                {t("participant")}
              </Button>
              {terminal ? null : (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={busy}
                  aria-label={t("inscribeManager", { name })}
                  onClick={() => {
                    inscribe(one, "project_manager");
                  }}
                >
                  <UserPlus aria-hidden="true" />
                  {t("projectManager")}
                </Button>
              )}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
