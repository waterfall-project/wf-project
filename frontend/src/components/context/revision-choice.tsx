// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The choice of a revision, in the banner of the reading context (US-2330, WF-IHM-0020): a button
 * that opens a menu of the revisions offered in the order the server lists them, the one chosen
 * checked — as the choice of the structure (`StructureChoice`). By the pointer as by the keyboard:
 * the button opens the menu at Enter, Space or the down arrow, the arrows go from one revision to
 * the next, Enter chooses.
 *
 * `RevisionMenu` is the menu of the base of a comparison (`BaseChoice`), the button « Comparer
 * à… » — « Comparée à … » once a base is chosen — whose accessible name begins with its text.
 * `ReadRevisionChoice` is the revision read (US-4200): a button that shows its name — for the
 * revision under way, « En cours · issue de … » —, a padlock and « lecture seule » when it is read
 * only, « référence » when it is the reference; its menu gives, for each revision, its name and
 * its state, and for the revision under way the version name it is a copy of; and, for the
 * revision read when it has one, an entry « Description » that opens its description, formatted,
 * in a popover beside the button; the popover is named by the entry, the region it holds — which
 * scrolls — by the revision it describes. The name wraps rather than truncates on a narrow screen:
 * « En cours · issue de … » stays readable.
 *
 * A choice only changes the address, from the address last asked (`usePendingAddress`), shared by
 * the screen between its banner and its grid (`PendingAddress`): a filter of the sub-project chosen
 * just before is kept (défaut n° 20 de `typescript.md`); the menu shows the revision chosen checked
 * until the page read anew arrives (défaut n° 21).
 *
 * Every prop is data, the texts given translated: the banner, a server component, hands them over
 * (défaut n° 12).
 */
"use client";

import { ChevronDown, FileText, GitBranch, GitCompareArrows, Lock } from "lucide-react";
import { usePathname } from "next/navigation";
import { useOptimistic, useRef, useState, useTransition } from "react";

import { usePendingAddress } from "@/components/grid/pending-address";
import { MarkdownView } from "@/components/markdown/markdown-view";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Popover, PopoverAnchor, PopoverContent } from "@/components/ui/popover";

import { baseHref, revisionHref } from "./revision";

/**
 * A revision offered, by its identifier and the text that names it; and, in the menu of the
 * revision read, what it is besides — its state, the revision it is a copy of, the reference.
 */
export interface RevisionOption {
  readonly revision_id: string;
  readonly text: string;
  readonly detail?: string | undefined;
}

/** What a choice of a revision offers, and which revision it shows chosen. */
export interface RevisionChoiceProps {
  /** The accessible name of the button, which names the revision chosen. */
  readonly label: string;
  /** The revisions offered, in the order the server lists them. */
  readonly options: readonly RevisionOption[];
  /** The revision chosen; none checked when none is. */
  readonly chosen: string | undefined;
}

/** The description of the revision read, and the texts that offer it. */
export interface RevisionDescription {
  /** The text written, in Markdown. */
  readonly text: string;
  /** The text of the entry of the menu that opens it. */
  readonly entry: string;
  /** The name of the region that shows it, which a keyboard scrolls: the revision it describes. */
  readonly label: string;
}

/** What the button of the revision read shows besides its accessible name. */
export interface ReadRevisionChoiceProps extends RevisionChoiceProps {
  /** The name of the revision read, shown on the button. */
  readonly name: string;
  /** The mention of a revision read only, with its padlock; none when it is not. */
  readonly readOnly: string | undefined;
  /** The mention of the reference; none when it is not. */
  readonly reference: string | undefined;
  /** The description of the revision read; none when it has none. */
  readonly description: RevisionDescription | undefined;
}

/**
 * The revision shown chosen — the one of the address, or the one chosen until it arrives — and the
 * choice of another, which asks its address in the transition that shows it checked; the one shown
 * chosen again asks nothing.
 */
function useChosen(chosen: string | undefined, onChoose: (revisionId: string) => void) {
  const [shown, show] = useOptimistic(chosen);
  const [, startTransition] = useTransition();
  const choose = (revisionId: string) => {
    // The revision shown chosen again asks nothing: the screen already reads it, or is on its way.
    if (revisionId === shown) {
      return;
    }
    startTransition(() => {
      show(revisionId);
      onChoose(revisionId);
    });
  };
  return { shown, choose };
}

/** The revisions of a menu, the one shown chosen checked, each with what it is besides its name. */
function RevisionItems({
  options,
  shown,
  choose,
}: {
  readonly options: readonly RevisionOption[];
  readonly shown: string | undefined;
  readonly choose: (revisionId: string) => void;
}) {
  return (
    <DropdownMenuRadioGroup value={shown ?? ""}>
      {options.map((option) => (
        <DropdownMenuRadioItem
          key={option.revision_id}
          value={option.revision_id}
          textValue={option.text}
          onSelect={() => {
            choose(option.revision_id);
          }}
        >
          {option.detail === undefined ? (
            option.text
          ) : (
            // Two blocks, so that the accessible name keeps a space between the name and the rest.
            <div className="min-w-0">
              <div>{option.text}</div>
              <div className="text-xs text-muted-foreground">{option.detail}</div>
            </div>
          )}
        </DropdownMenuRadioItem>
      ))}
    </DropdownMenuRadioGroup>
  );
}

/** Render a menu of revisions behind a button that says its text, named by its label. */
export function RevisionMenu({
  label,
  text,
  options,
  chosen,
  onChoose,
}: RevisionChoiceProps & {
  /** What the button says; the label, its accessible name, begins with it (WCAG 2.5.3). */
  readonly text: string;
  /** Ask the address of the revision chosen; called in the transition that shows it checked. */
  readonly onChoose: (revisionId: string) => void;
}) {
  const { shown, choose } = useChosen(chosen, onChoose);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          className="h-6 min-w-0 gap-1.5 rounded-md px-2 py-0 text-xs whitespace-normal"
          aria-label={label}
        >
          <GitCompareArrows aria-hidden="true" className="size-3.5 shrink-0" />
          {/* Below 640 points « Comparer à… » is hidden from the eye, the icon and the arrow keeping
              the row of the tabs; it stays the accessible name. A base chosen is always shown. */}
          <span className={chosen === undefined ? "max-sm:sr-only" : undefined}>{text}</span>
          <ChevronDown aria-hidden="true" className="size-3.5 shrink-0 text-muted-foreground" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-80">
        <RevisionItems options={options} shown={shown} choose={choose} />
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/**
 * Render the choice of the revision a screen reads: the revision chosen opens on the same screen,
 * the sub-project, the date of calculation and the base of a comparison kept — but for the base
 * itself, which lifts the comparison (`revisionHref`).
 */
export function ReadRevisionChoice({
  label,
  options,
  chosen,
  name,
  readOnly,
  reference,
  description,
}: ReadRevisionChoiceProps) {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  const { shown, choose } = useChosen(chosen, (revisionId) => {
    request((query) => revisionHref(pathname, query, revisionId));
  });
  const [describing, setDescribing] = useState(false);
  // The menu closed by its entry « Description » leaves the focus to the popover it opens.
  const opening = useRef(false);
  const button = useRef<HTMLButtonElement>(null);
  return (
    <Popover open={describing} onOpenChange={setDescribing}>
      <DropdownMenu>
        <PopoverAnchor asChild>
          <DropdownMenuTrigger asChild>
            <Button
              ref={button}
              type="button"
              variant="outline"
              className="h-auto min-h-6 max-w-full min-w-0 gap-1.5 px-2 py-0 text-left text-xs whitespace-normal"
              aria-label={label}
            >
              <GitBranch aria-hidden="true" className="size-3.5 text-muted-foreground" />
              <span className="min-w-0 break-words">{name}</span>
              {readOnly === undefined ? null : (
                <span className="flex items-center gap-1 font-normal">
                  <Lock aria-hidden="true" className="size-3.5" />
                  {readOnly}
                </span>
              )}
              {reference === undefined ? null : <Badge variant="outline">{reference}</Badge>}
              <ChevronDown aria-hidden="true" className="size-3.5 text-muted-foreground" />
            </Button>
          </DropdownMenuTrigger>
        </PopoverAnchor>
        <DropdownMenuContent
          align="start"
          className="w-80"
          onCloseAutoFocus={(event) => {
            if (opening.current) {
              opening.current = false;
              event.preventDefault();
            }
          }}
        >
          <RevisionItems options={options} shown={shown} choose={choose} />
          {description === undefined ? null : (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                aria-haspopup="dialog"
                onSelect={() => {
                  opening.current = true;
                  setDescribing(true);
                }}
              >
                <FileText aria-hidden="true" />
                {description.entry}
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
      {description === undefined ? null : (
        <PopoverContent
          align="start"
          aria-label={description.entry}
          className="w-96 max-w-[calc(100vw-2rem)] p-0"
          onCloseAutoFocus={(event) => {
            // Back to the button of the revision, which the popover stands beside: the entry that
            // opened it is gone with its menu.
            event.preventDefault();
            button.current?.focus();
          }}
        >
          {/* A long text scrolls within its own height, at the keyboard as at the pointer. */}
          <div
            role="region"
            aria-label={description.label}
            tabIndex={0}
            className="max-h-80 overflow-y-auto rounded-md p-3 outline-none focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:ring-inset"
          >
            <MarkdownView text={description.text} headingsAsText />
          </div>
        </PopoverContent>
      )}
    </Popover>
  );
}

/**
 * Render the choice of the base a grid is compared to (US-2330): the base chosen is set in the
 * address, the rest of it kept; the banner lifts it by a link of its own (`ChipLift`).
 */
export function BaseChoice(props: RevisionChoiceProps & { readonly text: string }) {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  return (
    <RevisionMenu
      {...props}
      onChoose={(baseId) => {
        request((query) => baseHref(pathname, query, baseId));
      }}
    />
  );
}
