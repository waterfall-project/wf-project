// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The editor of a text written in Markdown, common to the forms that take one (US-3740, US-3750): a
 * visual editor, on TipTap, that reads Markdown and writes it back — headings, bold, italic, lists
 * and links, nothing else (`extensions.ts`). Its toolbar is a toolbar of the keyboard: one stop of
 * Tab, the arrows between its buttons, each named and saying whether it is pressed.
 *
 * What the editor does not know is lost as soon as the text is modified: it reads a code span, a
 * block of code, a table, a rule, an image as nothing, flattens a quote and drops a strike, which
 * the view shows. So it gives nothing back — neither `onChange` nor `onBlur` — until the writer has
 * modified the text, and a parent saves only what it is given: a focus and a blur never write a
 * loss. The parent gives `markdown` back as it received it, unchanged and, if it likes, late: a
 * text the editor gave since the last time it took one from its parent is an echo and is left
 * alone, so that a delayed value — a debounce answering `Xa` after `Xab` was given — does not undo
 * the typing; any other text replaces the text written (and clears the modification). The editor is
 * not told which text it shows by the text alone: a parent that shows another text of the same
 * content — another task, a text read again — mounts it anew, under a `key` of its own (#5264).
 *
 * Heavy — ProseMirror and the parser of Markdown —, it is never imported directly by a screen: it
 * is loaded on demand through `lazy-markdown-editor.tsx`, in the browser only.
 */
"use client";

import { EditorContent, useEditor, useEditorState, type Editor } from "@tiptap/react";
import { useEffect, useId, useRef, useState } from "react";

import { cn } from "@/components/ui/utils";

import { EXTENSIONS } from "./extensions";
import { LinkForm } from "./link-form";
import { EDITOR_HEADINGS, MARKDOWN_TEXT } from "./markdown-classes";
import { MarkdownToolbar, type Pressed } from "./markdown-toolbar";

/** What a form gives the editor, and what the editor tells it. */
export interface MarkdownEditorProps {
  /**
   * The text, in Markdown; a new one replaces what the editor holds, without calling `onChange`.
   */
  readonly markdown: string;
  /** The accessible name of the text, the label of the field. */
  readonly label: string;
  /** Called with the text, in Markdown, on each change the writer makes. */
  readonly onChange?: (markdown: string) => void;
  /** Called with the text, in Markdown, when the text loses the focus — once it was modified. */
  readonly onBlur?: (markdown: string) => void;
}

/**
 * The classes of the text being written: the field of the charter, the text as the view draws it.
 */
const FIELD = cn(
  MARKDOWN_TEXT,
  EDITOR_HEADINGS,
  "min-h-24 rounded-md border border-input bg-background px-3 py-2 text-foreground outline-none",
  "focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring",
);

/** Which of the commands of the toolbar the selection of the editor is in. */
function pressedOf(editor: Editor | null): Pressed {
  const active = (name: string, attributes?: Record<string, unknown>) =>
    editor?.isActive(name, attributes) ?? false;
  return {
    heading1: active("heading", { level: 1 }),
    heading2: active("heading", { level: 2 }),
    heading3: active("heading", { level: 3 }),
    bold: active("bold"),
    italic: active("italic"),
    bulletList: active("bulletList"),
    orderedList: active("orderedList"),
  };
}

/** The editor of a text in Markdown: its toolbar, the form of a link when it is open, the text. */
export function MarkdownEditor({ markdown, label, onChange, onBlur }: MarkdownEditorProps) {
  const textId = useId();
  const formId = useId();
  const [linking, setLinking] = useState(false);
  // The callbacks of the form, read when the editor calls back: the editor is made once.
  const changed = useRef(onChange);
  const left = useRef(onBlur);
  // Whether the writer modified the text since it was given, and the texts given back since.
  const modified = useRef(false);
  const emitted = useRef(new Set<string>());
  useEffect(() => {
    changed.current = onChange;
    left.current = onBlur;
  }, [onChange, onBlur]);

  const editor = useEditor({
    extensions: EXTENSIONS,
    content: markdown,
    contentType: "markdown",
    // The editor is made in an effect, as TipTap asks of a component Next may render ahead: the
    // way in never renders it on the server (`ssr: false`), and this keeps it safe if one did.
    immediatelyRender: false,
    editorProps: {
      attributes: {
        id: textId,
        role: "textbox",
        "aria-multiline": "true",
        "aria-label": label,
        class: FIELD,
      },
    },
    onUpdate: ({ editor: updated }) => {
      // Only the writer's transactions reach here: the text given is set without emitting.
      modified.current = true;
      const text = updated.getMarkdown();
      emitted.current.add(text);
      changed.current?.(text);
    },
    onBlur: ({ editor: blurred }) => {
      if (modified.current) {
        left.current?.(blurred.getMarkdown());
      }
    },
  });

  // A text given anew — a text read again — replaces the one written, unless the writer gave it
  // back by `onChange` since the last text given: an echo, however late, is not a new text.
  useEffect(() => {
    if (editor === null || emitted.current.has(markdown)) {
      return;
    }
    modified.current = false;
    emitted.current.clear();
    if (markdown !== editor.getMarkdown()) {
      editor.commands.setContent(markdown, { contentType: "markdown", emitUpdate: false });
    }
  }, [editor, markdown]);

  // The name of the text follows the label the form gives.
  useEffect(() => {
    editor?.view.dom.setAttribute("aria-label", label);
  }, [editor, label]);

  const pressed = useEditorState({ editor, selector: ({ editor: shown }) => pressedOf(shown) });

  return (
    <div className="space-y-2">
      {editor === null ? null : (
        <MarkdownToolbar
          editor={editor}
          pressed={pressed ?? pressedOf(null)}
          controls={textId}
          linking={linking}
          linkForm={formId}
          onLink={() => {
            // The toolbar leaves the focus where it is: closed from here, the form would take away
            // the focus it holds; held elsewhere, by this button at the keyboard, it stays.
            if (linking && document.getElementById(formId)?.contains(document.activeElement)) {
              editor.commands.focus();
            }
            setLinking(!linking);
          }}
        />
      )}
      {linking && editor !== null ? (
        <LinkForm
          id={formId}
          editor={editor}
          onClose={() => {
            setLinking(false);
            editor.commands.focus();
          }}
        />
      ) : null}
      <EditorContent editor={editor} />
    </div>
  );
}
