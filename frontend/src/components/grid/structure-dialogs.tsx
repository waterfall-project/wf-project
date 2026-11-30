// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The dialogs of the gestures of structure of a grid (US-0460): the one that names a task about to
 * be created (WF-PLA-0130), the one that makes a line — « Insérer une ligne », its nature, its role
 * or its category found by a few letters, its quantity, which the contract requires of a node
 * created (`NodeCreate`, WF-DEV-0020) (US-3650) — and the confirmation of the deletion of a summary,
 * which carries its subordinates away (WF-PLA-0070). None writes: they hand what was entered to the
 * gesture, which sends it.
 */
"use client";

import { ListPlus, Plus, Trash2, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type RefObject, type SubmitEvent, useId, useRef, useState } from "react";

import { EntryPicker } from "@/components/reference/entry-picker";
import { Button } from "@/components/ui/button";
import { DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatDecimal, parseDecimal, typePadDecimal } from "@/i18n/format";

import { type LineRow, proposalFor } from "./structure-entry";
import type { Entered, EntryReference, LineEntry } from "./structure-rules";

/** The longest label of a node the contract takes. */
const LABEL_LENGTH = 300;

/** What the dialog of a creation says it creates: a task, or a line under a task. */
export type Created = "task" | "line";

/** The quantity a line starts with. */
const QUANTITY = "1";

/**
 * The field of the label of a node about to be created: required for a task; optional for a line,
 * which the server names after its task and its role when it is left out (WF-DEV-0020).
 */
function LabelField({
  id,
  created,
  label,
  missing,
  inputRef,
  onChange,
}: {
  readonly id: string;
  readonly created: Created;
  readonly label: string;
  readonly missing: boolean;
  readonly inputRef: RefObject<HTMLInputElement | null>;
  readonly onChange: (label: string) => void;
}) {
  const t = useTranslations("grid.structure");
  const entry = useTranslations("grid.entry");
  const described = missing ? `${id}-problem` : `${id}-composed`;
  return (
    <div className="grid gap-1">
      <Label htmlFor={`${id}-label`}>{t("labelField")}</Label>
      <Input
        ref={inputRef}
        id={`${id}-label`}
        value={label}
        maxLength={LABEL_LENGTH}
        aria-required={created === "task" ? true : undefined}
        aria-invalid={missing ? true : undefined}
        aria-describedby={missing || created === "line" ? described : undefined}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
      {created === "line" ? (
        <p id={`${id}-composed`} className="text-xs text-muted-foreground">
          {t("composedLabel")}
        </p>
      ) : null}
      {missing ? (
        <p id={`${id}-problem`} className="text-sm text-destructive">
          {entry("required")}
        </p>
      ) : null}
    </div>
  );
}

/** The title of a dialog that creates a node, and the hint that says what it asks. */
function FormHeader({
  title,
  under,
  hint,
}: {
  readonly title: string;
  readonly under: string | undefined;
  readonly hint: string;
}) {
  const t = useTranslations("grid.structure");
  return (
    <DialogHeader>
      <DialogTitle>{title}</DialogTitle>
      <DialogDescription>
        {under === undefined ? hint : t("underHint", { under, hint })}
      </DialogDescription>
    </DialogHeader>
  );
}

/**
 * The dialog that names a task about to be created: its label, which the contract requires. Hands it
 * when it is valid.
 */
export function CreateForm({
  title,
  under,
  pending,
  onCreate,
  onCancel,
}: {
  /** What the dialog is titled: the gesture, with the row it acts on. */
  readonly title: string;
  /** The row the dialog acts on, named; none for the first task of a grid with no row. */
  readonly under: string | undefined;
  readonly pending: boolean;
  readonly onCreate: (entered: Entered) => void;
  readonly onCancel: () => void;
}) {
  const t = useTranslations("grid.structure");
  const form = useTranslations("reference.form");
  const id = useId();
  const [label, setLabel] = useState("");
  const [missing, setMissing] = useState(false);
  const labelInput = useRef<HTMLInputElement>(null);
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (pending) {
      return;
    }
    const typed = label.trim();
    if (typed === "") {
      setMissing(true);
      labelInput.current?.focus();
      return;
    }
    setMissing(false);
    onCreate({ label: typed, line: undefined });
  };
  return (
    <>
      <FormHeader title={title} under={under} hint={t("taskHint")} />
      <form aria-label={title} noValidate onSubmit={submit} className="grid gap-3">
        <LabelField
          id={id}
          created="task"
          label={label}
          missing={missing}
          inputRef={labelInput}
          onChange={setLabel}
        />
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onCancel}>
            <X aria-hidden="true" />
            {form("cancel")}
          </Button>
          <Button type="submit" aria-busy={pending}>
            <Plus aria-hidden="true" />
            {form(pending ? "sending" : "create")}
          </Button>
        </DialogFooter>
      </form>
    </>
  );
}

/** What is wrong in what the dialog of a line was given, if anything. */
type Problem = "quantity" | "entry";

/** The quantity of a line, read in the format of the language, with its error. */
function QuantityField({
  id,
  quantity,
  invalid,
  inputRef,
  onChange,
}: {
  readonly id: string;
  readonly quantity: string;
  readonly invalid: boolean;
  readonly inputRef: RefObject<HTMLInputElement | null>;
  readonly onChange: (quantity: string) => void;
}) {
  const t = useTranslations("grid.structure");
  const entry = useTranslations("grid.entry");
  const locale = useLocale();
  return (
    <div className="grid gap-1">
      <Label htmlFor={`${id}-quantity`}>{t("quantityField")}</Label>
      <Input
        ref={inputRef}
        id={`${id}-quantity`}
        inputMode="decimal"
        onKeyDown={(event) => {
          typePadDecimal(event, locale);
        }}
        value={quantity}
        aria-required
        aria-invalid={invalid ? true : undefined}
        aria-describedby={invalid ? `${id}-problem` : undefined}
        onChange={(event) => {
          onChange(event.target.value);
        }}
      />
      {invalid ? (
        <p id={`${id}-problem`} className="text-sm text-destructive">
          {entry("notANumber", { example: formatDecimal("1234.5", locale) })}
        </p>
      ) : null}
    </div>
  );
}

/**
 * The dialog « Insérer une ligne » (US-3650): the nature, then the role or the category found by a
 * few letters (`EntryPicker`), the quantity, and the label if one is wanted — all of it by the
 * keyboard, the search taking the focus. « Insérer » hands the line and closes; « Insérer, puis une
 * autre » hands it and, once the answer says it is written, starts over — the nature and the node
 * kept, the rest emptied, the focus back in the search — for the line to follow; a line handed while
 * a write is under way is ignored, and says so. The nature and the node proposed are `proposalFor`'s, from
 * the row the dialog is asked from and what the session employed last.
 */
export function LineForm({
  title,
  under,
  row,
  entry,
  employed,
  pending,
  onCreate,
  onCancel,
}: {
  readonly title: string;
  readonly under: string | undefined;
  /** The row the line is inserted after or under; none, and the session's proposal stands alone. */
  readonly row: LineRow | undefined;
  readonly entry: EntryReference;
  /** The roles and the categories the lines of the revision carry. */
  readonly employed: readonly string[];
  readonly pending: boolean;
  /** Hand a line; `another` says the dialog stays open for the next. */
  readonly onCreate: (entered: Entered, another: boolean) => void;
  readonly onCancel: () => void;
}) {
  const t = useTranslations("grid.structure");
  const form = useTranslations("reference.form");
  const locale = useLocale();
  const id = useId();
  const [proposal] = useState(() => proposalFor(row, entry));
  const [label, setLabel] = useState("");
  const [picked, setPicked] = useState<LineEntry>();
  const [quantity, setQuantity] = useState(formatDecimal(QUANTITY, locale));
  const [problem, setProblem] = useState<Problem>();
  const search = useRef<HTMLInputElement>(null);
  const quantityInput = useRef<HTMLInputElement>(null);
  const labelInput = useRef<HTMLInputElement>(null);
  const hand = (another: boolean) => {
    if (pending) {
      return;
    }
    const parsed = parseDecimal(quantity, locale, "decimal");
    if (parsed === undefined) {
      setProblem("quantity");
      quantityInput.current?.focus();
      return;
    }
    if (picked === undefined) {
      setProblem("entry");
      search.current?.focus();
      return;
    }
    setProblem(undefined);
    // Nothing is emptied here: the form starts over when the answer says the line is written
    // (`GestureDialog`). A refusal closes the dialog (`settleDialog`), and what was entered goes
    // with it.
    onCreate({ label: label.trim(), line: { entry: picked, quantity: parsed } }, another);
  };
  return (
    <>
      <FormHeader title={title} under={under} hint={t("lineHint")} />
      <form
        aria-label={title}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          hand(false);
        }}
        className="grid gap-3"
      >
        <EntryPicker
          costTypes={entry.costTypes}
          categories={entry.categories}
          roles={entry.roles}
          nodes={entry.nodes}
          employed={employed}
          nature={proposal.nature}
          node={proposal.node}
          value={picked}
          onPick={setPicked}
          searchRef={search}
          autoFocus
        />
        {problem === "entry" ? (
          <p role="alert" className="text-sm text-destructive">
            {t("entryRequired")}
          </p>
        ) : null}
        <QuantityField
          id={id}
          quantity={quantity}
          invalid={problem === "quantity"}
          inputRef={quantityInput}
          onChange={setQuantity}
        />
        <LabelField
          id={id}
          created="line"
          label={label}
          missing={false}
          inputRef={labelInput}
          onChange={setLabel}
        />
        <p role="status" aria-live="polite" className="text-sm text-muted-foreground empty:hidden">
          {pending ? t("lineWaiting") : null}
        </p>
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onCancel}>
            <X aria-hidden="true" />
            {form("cancel")}
          </Button>
          <Button
            type="button"
            variant="outline"
            aria-busy={pending}
            aria-disabled={pending}
            onClick={() => {
              hand(true);
            }}
          >
            <ListPlus aria-hidden="true" />
            {t("insertAnother")}
          </Button>
          <Button type="submit" aria-busy={pending} aria-disabled={pending}>
            <Plus aria-hidden="true" />
            {pending ? form("sending") : t("insert")}
          </Button>
        </DialogFooter>
      </form>
    </>
  );
}

/**
 * The confirmation of the deletion of a node that carries others away: a summary, whose
 * subordinates, their lines and their links go with it (WF-PLA-0070).
 */
export function DeleteConfirmation({
  label,
  pending,
  onConfirm,
  onCancel,
}: {
  readonly label: string;
  readonly pending: boolean;
  readonly onConfirm: () => void;
  readonly onCancel: () => void;
}) {
  const t = useTranslations("grid.structure");
  const form = useTranslations("reference.form");
  return (
    <>
      <DialogHeader>
        <DialogTitle>{t("deleteTitle", { label })}</DialogTitle>
        <DialogDescription>{t("deleteHint", { label })}</DialogDescription>
      </DialogHeader>
      <DialogFooter>
        <Button type="button" variant="outline" onClick={onCancel}>
          <X aria-hidden="true" />
          {form("cancel")}
        </Button>
        <Button type="button" aria-busy={pending} onClick={onConfirm}>
          <Trash2 aria-hidden="true" />
          {t(pending ? "deleting" : "deleteConfirm")}
        </Button>
      </DialogFooter>
    </>
  );
}
