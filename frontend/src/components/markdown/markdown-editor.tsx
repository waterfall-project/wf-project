// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The editor of a text written in Markdown, common to the forms that take one (US-3740, US-3750): a
 * visual editor, on TipTap, that reads Markdown and writes it back — headings, bold, italic, lists
 * and links, nothing else (`extensions.ts`). Its toolbar is a toolbar of the keyboard: one stop of
 * Tab, the arrows between its buttons, each named and saying whether it is pressed.
 *
 * Heavy — ProseMirror and the parser of Markdown —, it is never imported directly by a screen: it is
 * loaded on demand through `lazy-markdown-editor.tsx`, in the browser only.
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
  /** The text, in Markdown; a new one replaces what the editor holds, without calling `onChange`. */
  readonly markdown: string;
  /** The accessible name of the text, the label of the field. */
  readonly label: string;
  /** Called with the text, in Markdown, on each change the writer makes. */
  readonly onChange?: (markdown: string) => void;
  /** Called with the text, in Markdown, when the text loses the focus. */
  readonly onBlur?: (markdown: string) => void;
}

/** The classes of the text being written: the field of the charter, the text as the view draws it. */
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
    link: active("link"),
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
      changed.current?.(updated.getMarkdown());
    },
    onBlur: ({ editor: blurred }) => {
      left.current?.(blurred.getMarkdown());
    },
  });

  // A text given anew — another task shown, a text read again — replaces the one written, unless it
  // is the one the editor already holds: the text the writer gave back by `onChange`.
  useEffect(() => {
    if (editor !== null && markdown !== editor.getMarkdown()) {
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
            setLinking((open) => !open);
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
