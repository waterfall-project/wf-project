// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The toolbar of the editor of Markdown (US-3740): one button per form the editor writes, each
 * named by the catalogue and pressed when the selection is in that form. A toolbar of the keyboard,
 * as WAI-ARIA describes it: Tab enters it on one button and leaves it, the arrows, Home and End
 * move between its buttons. A press keeps the selection of the text: the button does not take it.
 * Each bears the tooltip of a command, with the keys that press it in the text.
 */
"use client";

import type { Editor } from "@tiptap/react";
import {
  Bold,
  Heading1,
  Heading2,
  Heading3,
  Italic,
  Link as LinkIcon,
  List,
  ListOrdered,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { type KeyboardEvent, useRef, useState } from "react";

import { shortcutKeys } from "@/components/commands/shortcuts";
import { CommandTooltip } from "@/components/commands/command-tooltip";
import { Button } from "@/components/ui/button";

/** The commands of the toolbar, by the key that names them in the catalogue. */
export type Command =
  "heading1" | "heading2" | "heading3" | "bold" | "italic" | "bulletList" | "orderedList" | "link";

/**
 * Whether the selection is in the form of each command that has a state: the link opens its form
 * and is no state of the toolbar (it says whether its form is open, not whether it is pressed).
 */
export type Pressed = Readonly<Record<Exclude<Command, "link">, boolean>>;

/**
 * A button of the toolbar: its command, its icon, the keys TipTap presses it by, as
 * `aria-keyshortcuts` names them, and what it does to the text (none: the link, which opens its
 * form).
 */
interface Tool {
  readonly command: Command;
  readonly icon: LucideIcon;
  readonly keys?: string;
  readonly run?: (editor: Editor) => void;
}

const TOOLS: readonly Tool[] = [
  {
    command: "heading1",
    icon: Heading1,
    keys: shortcutKeys("heading1"),
    run: (editor) => editor.chain().focus().toggleHeading({ level: 1 }).run(),
  },
  {
    command: "heading2",
    icon: Heading2,
    keys: shortcutKeys("heading2"),
    run: (editor) => editor.chain().focus().toggleHeading({ level: 2 }).run(),
  },
  {
    command: "heading3",
    icon: Heading3,
    keys: shortcutKeys("heading3"),
    run: (editor) => editor.chain().focus().toggleHeading({ level: 3 }).run(),
  },
  {
    command: "bold",
    icon: Bold,
    keys: shortcutKeys("bold"),
    run: (editor) => editor.chain().focus().toggleBold().run(),
  },
  {
    command: "italic",
    icon: Italic,
    keys: shortcutKeys("italic"),
    run: (editor) => editor.chain().focus().toggleItalic().run(),
  },
  {
    command: "bulletList",
    icon: List,
    keys: shortcutKeys("bulletList"),
    run: (editor) => editor.chain().focus().toggleBulletList().run(),
  },
  {
    command: "orderedList",
    icon: ListOrdered,
    keys: shortcutKeys("orderedList"),
    run: (editor) => editor.chain().focus().toggleOrderedList().run(),
  },
  { command: "link", icon: LinkIcon },
];

/** The button the key moves to, from the one at `from`, or undefined for another key. */
function movedTo(key: string, from: number): number | undefined {
  const last = TOOLS.length - 1;
  switch (key) {
    case "ArrowRight":
      return from === last ? 0 : from + 1;
    case "ArrowLeft":
      return from === 0 ? last : from - 1;
    case "Home":
      return 0;
    case "End":
      return last;
    default:
      return undefined;
  }
}

/** The toolbar of the editor: its commands, and the one that opens the form of a link. */
export function MarkdownToolbar({
  editor,
  pressed,
  controls,
  linking,
  linkForm,
  onLink,
}: {
  readonly editor: Editor;
  readonly pressed: Pressed;
  /** The identifier of the text the toolbar formats. */
  readonly controls: string;
  /** Whether the form of a link is open, and its identifier. */
  readonly linking: boolean;
  readonly linkForm: string;
  readonly onLink: () => void;
}) {
  const t = useTranslations("markdownEditor");
  const [current, setCurrent] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  const onKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const next = movedTo(event.key, current);
    if (next === undefined) {
      return;
    }
    event.preventDefault();
    setCurrent(next);
    buttons.current[next]?.focus();
  };

  return (
    <div
      role="toolbar"
      aria-label={t("toolbar")}
      aria-controls={controls}
      className="flex flex-wrap gap-1"
      onKeyDown={onKeyDown}
    >
      {TOOLS.map(({ command, icon: Icon, keys, run }, index) => (
        <CommandTooltip key={command} label={t(command)} help={t(`help.${command}`)} keys={keys}>
          <Button
            ref={(button) => {
              buttons.current[index] = button;
            }}
            type="button"
            variant="ghost"
            size="icon"
            className="rounded-md aria-pressed:bg-accent aria-pressed:text-accent-foreground"
            tabIndex={index === current ? 0 : -1}
            aria-label={t(command)}
            aria-pressed={command === "link" ? undefined : pressed[command]}
            aria-expanded={run === undefined ? linking : undefined}
            aria-controls={run === undefined && linking ? linkForm : undefined}
            // The press keeps the selection of the text, which the command formats.
            onMouseDown={(event) => {
              event.preventDefault();
            }}
            onFocus={() => {
              setCurrent(index);
            }}
            onClick={() => {
              if (run === undefined) {
                onLink();
              } else {
                run(editor);
              }
            }}
          >
            <Icon aria-hidden />
          </Button>
        </CommandTooltip>
      ))}
    </div>
  );
}
