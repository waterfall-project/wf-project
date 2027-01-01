// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The attachment of a technical account (US-5290, WF-ADM-0210): the account is declared at the
 * identity provider, and attached here under a label, chosen among those the provider declares and
 * no account carries yet (`listDeclaredTechnicalAccounts`), read when the dialog opens: a live
 * region says the reading, and the focus goes from the button that closes to the list that
 * replaces it. A list that
 * is empty says so and sends to the page of the operating documentation that declares one; a
 * provider that does not answer is told as any refusal, never as an empty list. Neither the choice
 * nor the label may be left blank; the server judges the rest (`attachTechnicalAccount`): an
 * account already attached or a label already borne (409) and an account the provider no longer
 * declares (422) at their fields, any other refusal under the form, which stays open. The account
 * attached is born active and without a role, which the table gives it like any other.
 *
 * No screen shows, asks or takes its secret, which the identity provider holds and renews.
 *
 * The dialog may be closed while the attachment is under way: an attachment answered is said all
 * the same, and a refusal told above the table, on the reading it was sent from (`useListReport`).
 */
"use client";

import { Bot, X } from "lucide-react";
import { useLocale, useMessages, useTranslations } from "next-intl";
import {
  type RefObject,
  type SubmitEvent,
  useEffect,
  useId,
  useRef,
  useState,
  useTransition,
} from "react";

import { attachTechnicalAccount, listDeclaredTechnicalAccounts } from "@/api/actions/users";
import type { components } from "@/api/generated/schema";
import type { Outcome } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { OutcomeNotice, useNoteRefusal, useReadAnew } from "@/components/commands/outcome-notice";
import { rejectedRead, rejectedWrite } from "@/components/commands/rejection";
import { useListReading } from "@/components/reference/list-reading";
import { useListReport } from "@/components/reference/reactivation";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { problemMessage } from "@/i18n/problem";

import type { User } from "./admin-grids";
import { NAME_LENGTH } from "./user-address";

type FieldProblem = components["schemas"]["FieldProblem"];
type Declared = components["schemas"]["DeclaredTechnicalAccount"];

/** The fields of the attachment, in their order, by the name the contract gives each. */
const FIELDS = ["client_id", "label"] as const;

type Field = (typeof FIELDS)[number];

/** The sentence of a value already held, by the field that holds it (409 `ALREADY_EXISTS`). */
const TAKEN = { client_id: "alreadyAttached", label: "labelTaken" } as const;

/**
 * The refusals of the server the form says at a field, and the outcome to tell under it: none when
 * every refusal is said at its field.
 */
function placed(outcome: Outcome<unknown>): {
  readonly refused: ReadonlyMap<Field, FieldProblem>;
  readonly told: Outcome<unknown> | undefined;
} {
  const refused = new Map<Field, FieldProblem>();
  if (!("problem" in outcome) || outcome.problem.fields === undefined) {
    return { refused, told: outcome };
  }
  const rest = outcome.problem.fields.filter((problem) => {
    const field = FIELDS.find((name) => problem.pointer === `/${name}`);
    if (field !== undefined) {
      refused.set(field, problem);
    }
    return field === undefined;
  });
  if (refused.size === 0) {
    return { refused, told: outcome };
  }
  return {
    refused,
    told:
      rest.length === 0 ? undefined : { ...outcome, problem: { ...outcome.problem, fields: rest } },
  };
}

/** What the reading of the opening answered, and whether the button that closes held the focus. */
interface Declaration {
  readonly answer: Outcome<Declared[]>;
  readonly fromClose: boolean;
}

/**
 * The declared accounts the reading of the opening answered, or its refusal; undefined while it is
 * under way.
 */
function useDeclared(close: RefObject<HTMLButtonElement | null>): Declaration | undefined {
  const [read, setRead] = useState<Declaration>();
  useEffect(() => {
    let wanted = true;
    void listDeclaredTechnicalAccounts()
      .catch(rejectedRead)
      .then((answer) => {
        if (wanted) {
          // Asked before the list replaces the button: once gone, it no longer tells.
          setRead({ answer, fromClose: document.activeElement === close.current });
        }
      });
    return () => {
      wanted = false;
    };
  }, [close]);
  return read;
}

/**
 * What the reading says before a choice is offered: that it is under way, why it failed, or that no
 * account is to be attached; nothing once there is one. Its live region stays, so that what it
 * comes to say is announced.
 */
function Reading({
  read,
  onClose,
}: {
  readonly read: Outcome<Declared[]> | undefined;
  readonly onClose: () => void;
}) {
  const t = useTranslations("admin.users.technical");
  let said = "";
  if (read === undefined) {
    said = t("reading");
  } else if (read.kind === "done" && read.data.length === 0) {
    said = t("none");
  }
  return (
    <>
      {/* Out of the flow while it says nothing, never out of the accessibility tree. */}
      <p
        role="status"
        className={
          said === "" ? "sr-only" : read === undefined ? "text-sm text-muted-foreground" : "text-sm"
        }
      >
        {said}
      </p>
      {read === undefined || read.kind === "done" ? null : (
        <OutcomeNotice outcome={read} onDismissed={onClose} onClear={onClose} />
      )}
    </>
  );
}

/** Render the dialog that attaches a technical account. */
export function TechnicalAttachment({
  onAttached,
  onClose,
  onClosed,
}: {
  /** Take the account attached, the dialog open or closed. */
  readonly onAttached: (user: User) => void;
  readonly onClose: () => void;
  /** Give the focus back where the dialog was opened from, once it has closed. */
  readonly onClosed: () => void;
}) {
  const t = useTranslations("admin.users.technical");
  const form = useTranslations("reference.form");
  const locale = useLocale();
  const messages = useMessages();
  const list = useListReport();
  const id = useId();
  const close = useRef<HTMLButtonElement>(null);
  const declaration = useDeclared(close);
  const read = declaration?.answer;
  const [chosen, setChosen] = useState("");
  const [label, setLabel] = useState("");
  const [problems, setProblems] = useState<ReadonlyMap<Field, FieldProblem>>(() => new Map());
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  const [pending, startTransition] = useTransition();
  // A write lost once sent: the dialog waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(outcome);
  const listReading = useListReading();
  const holding = reading || listReading;
  // The list holds the navigations while the attachment answers (#688).
  const own = useHeldCommand();
  const held = list?.held ?? own;
  const noteRefusal = useNoteRefusal();
  const controls = useRef<Partial<Record<Field, HTMLElement | null>>>({});
  const open = useRef(true);
  useEffect(() => {
    open.current = true;
    return () => {
      open.current = false;
    };
  }, []);
  // The field refused first, which takes the focus after the commit that says its refusal (#1484).
  const [focused, setFocused] = useState<{ readonly name: Field }>();
  useEffect(() => {
    if (focused !== undefined) {
      controls.current[focused.name]?.focus();
    }
  }, [focused]);
  // The list arrived in place of the button that held the focus: the focus goes to it, and stays
  // where it is when the account had put it elsewhere.
  useEffect(() => {
    if (declaration?.fromClose === true) {
      controls.current.client_id?.focus();
    }
  }, [declaration]);

  /** Say the refusals at their fields, and give the focus to the first one refused. */
  const refuse = (refused: ReadonlyMap<Field, FieldProblem>) => {
    setProblems(refused);
    const first = FIELDS.find((name) => refused.has(name));
    if (first !== undefined) {
      setFocused({ name: first });
    }
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (pending || holding) {
      return;
    }
    setOutcome(undefined);
    const values = { client_id: chosen, label: label.trim() };
    const blank = new Map<Field, FieldProblem>(
      FIELDS.filter((name) => values[name] === "").map((name) => [
        name,
        { pointer: `/${name}`, code: "VALUE_REQUIRED" },
      ]),
    );
    refuse(blank);
    if (blank.size > 0) {
      return;
    }
    // The reading the form is sent from: a refusal answered once the dialog is gone is told on it.
    const generation = list?.generation ?? 0;
    startTransition(async () => {
      const answer = await held(attachTechnicalAccount(values).catch(rejectedWrite()));
      if (answer.kind === "done") {
        onAttached(answer.data);
        if (open.current) {
          onClose();
        }
      } else if (!open.current) {
        list?.report({ outcome: answer, generation, names: {} });
      } else {
        const told = placed(answer);
        if (told.refused.size > 0) {
          // Said at its fields: noted whole, the notice of the rest noting nothing more.
          noteRefusal(answer, { parts: [told.told] });
        }
        // In the transition too: the refusal is told in the commit that ends the request (#1484).
        startTransition(() => {
          refuse(told.refused);
          setOutcome(told.told);
        });
      }
    });
  };

  /** The sentence of the refusal of a field. */
  const sentence = (name: Field, problem: FieldProblem) =>
    problem.code === "ALREADY_EXISTS"
      ? t(TAKEN[name])
      : problemMessage(problem, { locale, messages });

  /** What says a field refused, and marks it so. */
  const described = (name: Field) => {
    const refused = problems.has(name);
    return {
      "aria-invalid": refused ? true : undefined,
      "aria-describedby": refused ? `${id}-${name}-problem` : undefined,
    } as const;
  };

  /** The refusal of a field, under it. */
  const said = (name: Field) => {
    const problem = problems.get(name);
    return problem === undefined ? null : (
      <p id={`${id}-${name}-problem`} className="text-sm text-destructive">
        {sentence(name, problem)}
      </p>
    );
  };

  const declared = read?.kind === "done" ? read.data : undefined;

  return (
    <Dialog
      open
      onOpenChange={(opened) => {
        if (!opened) {
          onClose();
        }
      }}
    >
      <DialogContent
        aria-busy={pending || read === undefined}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          onClosed();
        }}
      >
        <DialogHeader>
          <DialogTitle>{t("attach")}</DialogTitle>
          <DialogDescription>{t("hint")}</DialogDescription>
        </DialogHeader>
        <Reading read={read} onClose={onClose} />
        {declared !== undefined && declared.length > 0 ? (
          <form aria-label={t("attach")} noValidate onSubmit={submit} className="grid gap-3">
            <div className="grid gap-1">
              <Label htmlFor={`${id}-client_id`}>{t("account")}</Label>
              <NativeSelect
                ref={(element) => {
                  controls.current.client_id = element;
                }}
                id={`${id}-client_id`}
                aria-required
                value={chosen}
                {...described("client_id")}
                onChange={(changed) => {
                  setChosen(changed.target.value);
                }}
              >
                <option value="">{t("choose")}</option>
                {declared.map((each) => (
                  <option key={each.client_id} value={each.client_id}>
                    {t("choice", { client: each.client_id, name: each.name })}
                  </option>
                ))}
              </NativeSelect>
              {said("client_id")}
            </div>
            <div className="grid gap-1">
              <Label htmlFor={`${id}-label`}>{t("label")}</Label>
              <Input
                ref={(element) => {
                  controls.current.label = element;
                }}
                id={`${id}-label`}
                autoComplete="off"
                value={label}
                maxLength={NAME_LENGTH}
                aria-required
                {...described("label")}
                onChange={(changed) => {
                  setLabel(changed.target.value);
                }}
              />
              {said("label")}
            </div>
            <OutcomeNotice
              outcome={outcome}
              reading={reading}
              onClear={() => {
                setOutcome(undefined);
              }}
              onDismissed={onClose}
            />
            <DialogFooter>
              <Button type="button" variant="outline" onClick={onClose}>
                <X aria-hidden="true" />
                {form("cancel")}
              </Button>
              <Button
                type="submit"
                aria-busy={pending || holding}
                aria-disabled={holding ? true : undefined}
              >
                <Bot aria-hidden="true" />
                {pending ? form("sending") : t("submit")}
              </Button>
            </DialogFooter>
          </form>
        ) : (
          <DialogFooter>
            <Button ref={close} type="button" variant="outline" onClick={onClose}>
              <X aria-hidden="true" />
              {t("close")}
            </Button>
          </DialogFooter>
        )}
      </DialogContent>
    </Dialog>
  );
}
