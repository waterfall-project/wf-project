// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The avatar of the account, which the user puts, replaces or withdraws alone (WF-ADM-0080): a
 * PNG or JPEG image, the media types the contract declares — the field offers no other, and
 * says so of a file of another kind rather than send what the API would refuse —, no larger than
 * the bound of the installation (`avatar_max_bytes`), said before the image is chosen and said
 * again of an image above it, which is not sent —, and, when the account has one, the offer to
 * withdraw it. The API judges the image it receives; once it has done what it was asked, the page
 * is rendered again with the avatar the account now has. Locked (`lockedBy`), for the public
 * account of a demonstration, it is greyed and sends nothing.
 */
"use client";

import { Trash2, Upload } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type SubmitEvent, useEffect, useId, useRef, useState } from "react";

import { removeAvatar, replaceAvatar } from "@/api/actions/account";
import type { Outcome, Settled } from "@/api/problem";
import { useHeldCommand } from "@/components/commands/held";
import { OutcomeNotice, useReadAnew } from "@/components/commands/outcome-notice";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatBytes } from "@/i18n/format";

import { AVATAR_ACCEPT, isAvatarType } from "./avatar-types";
import { DoneNotice } from "@/components/notices/done-notice";
import { WAITING } from "./form";

/** Whether the account has an avatar to withdraw, and the largest image the installation takes. */
export interface AvatarFormProps {
  readonly hasAvatar: boolean;
  /** `Installation.avatar_max_bytes`: the size, in bytes, above which the API refuses an image. */
  readonly maxBytes: number;
  /** The element that says why the avatar cannot be changed, when it cannot. */
  readonly lockedBy?: string | undefined;
}

/** What the API did last: put the image, or withdraw it. */
type Done = "uploaded" | "removed";

/** Render the command that withdraws the avatar the account has, when it has one. */
function Withdraw({
  shown,
  inert,
  lockedBy,
  onWithdraw,
}: {
  readonly shown: boolean;
  readonly inert: boolean;
  readonly lockedBy: string | undefined;
  readonly onWithdraw: () => void;
}) {
  const t = useTranslations("account.avatar");
  if (!shown) {
    return null;
  }
  return (
    <Button
      type="button"
      variant="outline"
      aria-disabled={inert}
      aria-describedby={lockedBy}
      className={WAITING}
      onClick={onWithdraw}
    >
      <Trash2 aria-hidden="true" />
      {t("remove")}
    </Button>
  );
}

/** Render the choice of an image, and the withdrawal of the avatar the account has. */
export function AvatarForm({ hasAvatar, maxBytes, lockedBy }: AvatarFormProps) {
  const t = useTranslations("account.avatar");
  const locale = useLocale();
  const id = useId();
  const [file, setFile] = useState<File>();
  const [outcome, setOutcome] = useState<Outcome<unknown>>();
  const [done, setDone] = useState<Done>();
  // Busy from the press to the answer, and lifted in the very update that tells it — not a
  // transition, whose end would wait for every other async action of the page, the tasks of the
  // shell's tracker among them (#1484).
  const [busy, setBusy] = useState(false);
  // A write lost once sent: the form waits until the screen has been read anew (US-2240).
  const reading = useReadAnew(outcome);
  const waiting = busy || reading;
  // Nothing is asked while a request is under way, nor ever when locked.
  const inert = waiting || lockedBy !== undefined;
  // A link clicked while the image is sent or withdrawn waits for it, and is not followed when
  // refused.
  const held = useHeldCommand();
  const field = useRef<HTMLInputElement>(null);
  const wrongType = file !== undefined && !isAvatarType(file.type);
  const tooLarge = file !== undefined && !wrongType && file.size > maxBytes;
  const invalid = wrongType || tooLarge;
  const blocked = inert || file === undefined || invalid;
  const size = formatBytes(maxBytes, locale);
  // Withdrawn, the avatar takes its button with it: the focus goes to the choice of an image.
  useEffect(() => {
    if (done === "removed") {
      field.current?.focus();
    }
  }, [done]);
  const run = (action: () => Promise<Settled>, success: Done, form?: HTMLFormElement) => {
    if (inert) {
      return;
    }
    setBusy(true);
    void held(action()).then((result) => {
      // With the outcome, the fieldset active again: the choice of an image takes the focus a
      // withdrawal gives it.
      setBusy(false);
      setOutcome(result);
      setDone(result.kind === "done" ? success : undefined);
      if (result.kind === "done") {
        form?.reset();
        setFile(undefined);
      }
    });
  };
  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (blocked) {
      return;
    }
    const data = new FormData();
    data.set("avatar", file);
    run(() => replaceAvatar(data), "uploaded", event.currentTarget);
  };
  return (
    <form aria-busy={waiting} onSubmit={submit} className="grid gap-4">
      {/* Held while an image is sent: one chosen meanwhile would be lost unsaid. */}
      <fieldset disabled={inert} aria-describedby={lockedBy} className="grid max-w-sm gap-2">
        <Label htmlFor={`${id}-file`}>{t("file")}</Label>
        <Input
          ref={field}
          id={`${id}-file`}
          name="avatar"
          type="file"
          accept={AVATAR_ACCEPT}
          aria-invalid={invalid ? true : undefined}
          aria-describedby={invalid ? `${id}-limit ${id}-invalid` : `${id}-limit`}
          onChange={(event) => {
            setFile(event.target.files?.[0]);
          }}
          className="h-auto py-1.5"
        />
        <p id={`${id}-limit`} className="text-sm text-muted-foreground">
          {t("limit", { size })}
        </p>
        {invalid ? (
          <p id={`${id}-invalid`} role="alert" className="text-sm text-destructive">
            {wrongType ? t("wrongType") : t("tooLarge", { size })}
          </p>
        ) : null}
      </fieldset>
      <OutcomeNotice
        outcome={outcome}
        reading={reading}
        onClear={() => {
          setOutcome(undefined);
        }}
      />
      <DoneNotice title={done === undefined ? undefined : t(done)} of={outcome} />
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          aria-disabled={blocked}
          aria-describedby={lockedBy}
          className={WAITING}
        >
          <Upload aria-hidden="true" />
          {t("upload")}
        </Button>
        <Withdraw
          shown={hasAvatar}
          inert={inert}
          lockedBy={lockedBy}
          onWithdraw={() => {
            run(removeAvatar, "removed");
          }}
        />
      </div>
    </form>
  );
}
