// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The form of a link of the editor of Markdown (US-3740), opened by the toolbar under it: the
 * address of the link the selection is in, or an empty field. Only an address `isSafeHref` admits
 * is applied — `http`, `https` or `mailto`, written in full —; any other is refused, said under the
 * field, and the text stays as it was. Applied without a selection, the address is written as its
 * own text.
 *
 * It is a group, not a `<form>`: the editor is set in the forms of a revision (US-3750), and a form
 * within a form is not HTML — its submission would send the one around it.
 */
"use client";

import type { Editor } from "@tiptap/react";
import { useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import { isSafeHref, typedHref } from "./links";

/** Make the selection a link to the address, or write the address as a link where the caret is. */
function applyLink(editor: Editor, href: string): void {
  const chain = editor.chain().focus().extendMarkRange("link");
  if (editor.state.selection.empty && !editor.isActive("link")) {
    chain.insertContent({ type: "text", text: href, marks: [{ type: "link", attrs: { href } }] });
  } else {
    chain.setLink({ href });
  }
  chain.run();
}

/** The form of a link: its address, applied, removed, or the form closed. */
export function LinkForm({
  id,
  editor,
  onClose,
}: {
  readonly id: string;
  readonly editor: Editor;
  readonly onClose: () => void;
}) {
  const t = useTranslations("markdownEditor");
  const fieldId = useId();
  const labelId = useId();
  const refusalId = useId();
  const linked = editor.isActive("link");
  const [address, setAddress] = useState(() => {
    const href: unknown = editor.getAttributes("link").href;
    return linked && typeof href === "string" ? href : "";
  });
  const [refused, setRefused] = useState(false);
  const field = useRef<HTMLInputElement>(null);

  // The form opens on its field, where the address is typed.
  useEffect(() => {
    field.current?.focus();
  }, []);

  const apply = () => {
    const href = typedHref(address);
    if (!isSafeHref(href)) {
      setRefused(true);
      field.current?.focus();
      return;
    }
    applyLink(editor, href);
    onClose();
  };

  return (
    <div
      id={id}
      role="group"
      aria-labelledby={labelId}
      className="flex flex-wrap items-center gap-2"
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          onClose();
        }
        // Enter in the field applies the link, and submits no form around the editor — but not the
        // Enter that confirms a composition (an input method), which the link waits for.
        if (event.key === "Enter" && event.target === field.current) {
          if (event.nativeEvent.isComposing) {
            return;
          }
          event.preventDefault();
          event.stopPropagation();
          apply();
        }
      }}
    >
      <label id={labelId} htmlFor={fieldId} className="text-sm">
        {t("linkAddress")}
      </label>
      <Input
        ref={field}
        id={fieldId}
        className="w-64"
        value={address}
        aria-invalid={refused}
        aria-describedby={refused ? refusalId : undefined}
        onChange={(event) => {
          setAddress(event.target.value);
          setRefused(false);
        }}
      />
      <Button type="button" size="sm" onClick={apply}>
        {t("linkApply")}
      </Button>
      {linked ? (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={() => {
            editor.chain().focus().extendMarkRange("link").unsetLink().run();
            onClose();
          }}
        >
          {t("linkRemove")}
        </Button>
      ) : null}
      <Button type="button" size="sm" variant="ghost" onClick={onClose}>
        {t("linkCancel")}
      </Button>
      {refused ? (
        <p id={refusalId} role="alert" className="w-full text-sm text-destructive">
          {t("linkRefused")}
        </p>
      ) : null}
    </div>
  );
}
