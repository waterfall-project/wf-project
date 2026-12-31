// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The entry of a cell of a grid, in place of its value (WF-IHM-0040): a field for a text or a
 * number, the list of its choices for a category or a role — the search of `EntryPicker` where the
 * reference data allow it (`PickerEditor`, US-3660). It takes the focus as it opens, its
 * value selected in full — what is typed replaces it, a key of the cursor lifts the selection —,
 * unless a character typed opened it: the caret then goes after that character (#3122).
 * Enter validates it, and the cursor goes to the row below — to the cell the row was started
 * from when Tab went along it —; Tab validates it and goes to the next cell that takes an entry,
 * Shift+Tab to the one before, traversing the computed cells; Escape abandons it, the cell left
 * as it was. Leaving it otherwise — a click elsewhere — validates it where it is, or abandons it
 * when it cannot be validated: the cell goes back to its value, the focus is not held, and the
 * history of the messages notes the abandon with the text typed and why it was not taken (#4438).
 * Enter during a composition of characters — a dead key, an input method — ends the composition,
 * it validates nothing.
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { type KeyboardEvent, useLayoutEffect, useRef } from "react";

import { pressedKeys } from "@/components/commands/shortcuts";
import { useCurrency } from "@/currency/context";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { typePadDecimal } from "@/i18n/format";

import { type EntryProblem, firstChoice, takesPadDecimal } from "./cell-values";
import { type Choice, type EntryKind, formatCell, notANumberExample } from "./columns";
import { type GestureQueue, useHoldEntering } from "./gesture-queue";
import type { CellDraft } from "./grid-keyboard";
import { PickerEditor } from "./picker-editor";

/** How long a pause forgets what was typed in a list, in milliseconds. */
const SEARCH_PAUSE = 1_000;

/** Where the cursor goes once an entry is validated: below, along the row, or nowhere. */
export type EntryMove = "down" | "next" | "previous" | "none";

/** The keys that abandon an entry, and those that validate it, from the register. */
const ABANDONING_KEYS = pressedKeys("cancelEntry");
const VALIDATING_KEYS = pressedKeys("validateEntry");

/** What a key asks of an entry: to validate it and go somewhere, to abandon it, or nothing. */
function keyMove(event: KeyboardEvent): EntryMove | "abandon" | undefined {
  // The Enter that ends a composition of characters (a dead key, an input method) validates
  // nothing: the browser reports it as composing. Only Enter is guarded: Safari ends the
  // composition before the keydown of that Enter (`isComposing` false), and no keyCode check tells
  // them apart without the deprecated API.
  if (event.key === "Enter" && event.nativeEvent.isComposing) {
    return undefined;
  }
  if (ABANDONING_KEYS.includes(event.key)) {
    return "abandon";
  }
  if (!VALIDATING_KEYS.includes(event.key)) {
    return undefined;
  }
  if (event.key === "Tab") {
    return event.shiftKey ? "previous" : "next";
  }
  return "down";
}

/** What an entry is, where it starts, and what it does once validated or abandoned. */
export interface CellEditorProps {
  readonly kind: EntryKind;
  /** The name of the entry: the heading of its column. */
  readonly label: string;
  /** The text it starts from — the identifier of the choice made, for a list. */
  readonly text: string;
  /** The character typed that opened it, if one did: a list goes on searching from it. */
  readonly typed: string | undefined;
  /** The identifier of what says why the text was not validated, when it was not. */
  readonly invalid: string | undefined;
  /**
   * Whether the entry waits for the server to name the rows it typed: its text, validated, is read
   * only and busy until it answers.
   */
  readonly asking?: boolean;
  /** The queue of the gestures of its grid, held as long as the entry is open (US-5740). */
  readonly queue?: GestureQueue | undefined;
  /** Validate the text: whether the entry is done — a number misread keeps it open. */
  readonly onValidate: (text: string, move: EntryMove) => boolean;
  /** Abandon the entry: from the keyboard, the focus back on its cell; on a blur, where it went. */
  readonly onAbandon: (refocus: boolean) => void;
}

/**
 * The keyboard a value is typed on: digits for a whole number, a number for a decimal or an amount,
 * any text otherwise — a duration and its unit, a date and its separators.
 */
function inputModeOf(kind: EntryKind): "numeric" | "decimal" | undefined {
  switch (kind.type) {
    case "integer":
      return "numeric";
    case "decimal":
    case "money":
      return "decimal";
    default:
      return undefined;
  }
}

/**
 * Why the text of an entry was not validated, as a sentence — with an example of the form, for a
 * number — : what the field names as its description, and what the history notes of an abandon.
 */
export function useProblemText(): (problem: EntryProblem, kind: EntryKind) => string {
  const t = useTranslations("grid.entry");
  const locale = useLocale();
  const currency = useCurrency();
  return (problem, kind) => {
    const amount = formatCell("money", "1234.56", locale, currency);
    const texts: Readonly<Record<EntryProblem, () => string>> = {
      required: () => t("required"),
      tooLong: () => t("tooLong", { max: kind.type === "text" ? (kind.maxLength ?? 0) : 0 }),
      notADuration: () => t("notADuration"),
      notADate: () => t("notADate", { example: formatCell("date", "2026-12-31", locale) }),
      notPredecessors: () => t("notPredecessors"),
      unknownRow: () => t("unknownRow"),
      unresolvedRow: () => t("unresolvedRow"),
      rowGone: () => t("rowGone"),
      gridClosed: () => t("gridClosed"),
      notANumber: () =>
        t("notANumber", { example: notANumberExample(kind.type, locale, currency) }),
      twoDecimals: () => t("twoDecimals", { example: amount }),
    };
    return texts[problem]();
  };
}

/** Render the entry of a cell. */
export function CellEditor({
  kind,
  label,
  text,
  typed,
  invalid,
  asking = false,
  queue,
  onValidate,
  onAbandon,
}: CellEditorProps) {
  const t = useTranslations("grid.entry");
  const locale = useLocale();
  useHoldEntering(queue);
  const field = useRef<HTMLInputElement | HTMLSelectElement>(null);
  // What was typed in a list, which picks the first choice whose name starts with it; forgotten
  // after a pause, as a list of the browser forgets it.
  // The character that opened the list is searched on from, whatever the pause after it.
  const search = useRef({ typed: typed ?? "", at: Number.POSITIVE_INFINITY });
  // Done once validated or abandoned: the blur that follows as it goes validates nothing more.
  const done = useRef(false);
  // Read once, at mount, by an effect that runs once: a ref keeps the exhaustive-deps rule
  // satisfied.
  const opened = useRef(typed);
  useLayoutEffect(() => {
    const element = field.current;
    element?.focus();
    if (element instanceof HTMLInputElement) {
      if (opened.current === undefined) {
        // An entry opened on its value (Enter, F2, a double click) selects all of it: what is
        // typed replaces it, and a key of the cursor or a click in the field lifts the selection
        // to correct it.
        element.select();
      } else {
        // The character that opened it is already there: the caret goes after it, as when typing
        // goes on — a selection would have the next key erase it.
        element.setSelectionRange(element.value.length, element.value.length);
      }
    }
  }, []);
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement | HTMLSelectElement>) => {
    // The decimal key of the pad types the separator of the language in a number (#4941).
    if (takesPadDecimal(kind) && typePadDecimal(event, locale)) {
      return;
    }
    const move = keyMove(event);
    if (move === undefined) {
      if (kind.type === "choice" && event.currentTarget instanceof HTMLSelectElement) {
        const none = { id: "", label: t("none"), active: true };
        searchList(event, event.currentTarget, [
          ...(kind.nullable ? [none] : []),
          ...kind.choices(),
        ]);
      }
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    done.current = true;
    if (move === "abandon") {
      onAbandon(true);
    } else {
      done.current = onValidate(event.currentTarget.value, move);
    }
  };
  /** Pick, from a character typed in a list, the first choice whose name starts with the search. */
  const searchList = (
    event: KeyboardEvent,
    list: HTMLSelectElement,
    choices: readonly Choice[],
  ) => {
    if (!/^.$/u.test(event.key) || event.ctrlKey || event.metaKey || event.altKey) {
      return;
    }
    const now = Date.now();
    const kept = now - search.current.at < SEARCH_PAUSE ? search.current.typed : "";
    // Space opens the list, as the browser's does, unless it goes on a search (#198).
    if (event.key === " " && kept === "") {
      return;
    }
    event.preventDefault();
    search.current = { typed: kept + event.key, at: now };
    const found = firstChoice(choices, search.current.typed, locale);
    if (found !== undefined) {
      list.value = found.id;
    }
  };
  const common = {
    // A list or a field: the one reference takes either.
    ref: (element: HTMLInputElement | HTMLSelectElement | null) => {
      field.current = element;
    },
    "aria-label": label,
    "aria-invalid": invalid === undefined ? undefined : true,
    "aria-describedby": invalid,
    defaultValue: text,
    onKeyDown,
    // Left otherwise, validated where it is — abandoned if it cannot be. The window left, the
    // field keeps the focus of its document: nothing is left, nothing validated.
    onBlur: (event: { readonly currentTarget: HTMLInputElement | HTMLSelectElement }) => {
      if (!done.current && document.activeElement !== event.currentTarget) {
        done.current = true;
        if (!onValidate(event.currentTarget.value, "none")) {
          // What cannot be validated goes back to its value; the grid notes why (`abandon`).
          onAbandon(false);
        }
      }
    },
  };
  if (kind.type === "choice" && kind.picker !== undefined) {
    return (
      <PickerEditor
        pick={kind.picker}
        label={label}
        text={text}
        typed={typed}
        invalid={invalid}
        onValidate={onValidate}
        onAbandon={onAbandon}
      />
    );
  }
  if (kind.type === "choice") {
    return (
      // The list is as wide as its values need, at least 12rem, and lies over the cells
      // around it, a pinned column included, whatever the width of its column (US-4290): the cell
      // it opens in lets it overflow (`BodyCell`).
      <div className="relative h-6 w-full">
        <div className="absolute top-0 left-0 w-max min-w-[max(100%,12rem)]">
          <NativeSelect {...common} className="h-6 rounded-sm text-xs">
            {kind.nullable || text === "" ? <option value="">{t("none")}</option> : null}
            {/* The choices that may be chosen, and the one made if it was deactivated since. */}
            {kind
              .choices()
              .filter((choice) => choice.active || choice.id === text)
              .map((choice) => (
                <option key={choice.id} value={choice.id}>
                  {choice.code === undefined
                    ? choice.label
                    : t("codedChoice", { code: choice.code, label: choice.label })}
                </option>
              ))}
          </NativeSelect>
        </div>
      </div>
    );
  }
  return (
    <Input
      {...common}
      inputMode={inputModeOf(kind)}
      readOnly={asking}
      aria-busy={asking || undefined}
      maxLength={kind.type === "text" ? kind.maxLength : undefined}
      className={
        kind.type === "text"
          ? "h-6 rounded-sm px-1 text-xs"
          : "h-6 rounded-sm px-1 text-right text-xs"
      }
    />
  );
}

/**
 * Why the entry of a cell was not validated, which its field names as its description: a cell
 * left blank that may not be, a text too long, no number of the language — with an example of
 * one —, an amount with more than two decimals.
 */
export function EntryProblemNotice({
  id,
  draft,
  kind,
}: {
  readonly id: string;
  readonly draft: CellDraft | undefined;
  readonly kind: EntryKind | undefined;
}) {
  const problemText = useProblemText();
  const problem = draft?.problem;
  if (problem === undefined || kind === undefined) {
    return null;
  }
  return (
    <p id={id} role="alert" className="text-sm text-destructive">
      {problemText(problem, kind)}
    </p>
  );
}
