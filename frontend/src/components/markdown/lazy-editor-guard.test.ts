// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The editor of Markdown weighs on no page until it is shown (US-3740): ProseMirror and the parser
 * of Markdown are a chunk of their own, which only `lazy-markdown-editor.tsx` loads, by
 * `next/dynamic`. A module that imports the editor, or TipTap, statically would put them in the
 * chunk of its page. The sources are read, as the other guards read them.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";

import { describe, expect, it } from "vitest";

import { uncommented } from "@/test/uncommented";

const SOURCES = join(import.meta.dirname, "..", "..");
const MARKDOWN = import.meta.dirname;

/** The modules of the editor, which only one another and the way in may import. */
const EDITOR = ["markdown-editor", "markdown-toolbar", "link-form", "extensions"];

/** Every module of the front, tests and types left out. */
function modules(): string[] {
  return readdirSync(SOURCES, { recursive: true, withFileTypes: true })
    .filter(
      (entry) =>
        entry.isFile() &&
        /\.tsx?$/.test(entry.name) &&
        !entry.name.endsWith(".d.ts") &&
        !entry.name.includes(".test."),
    )
    .map((entry) => join(entry.parentPath, entry.name));
}

/** The modules a source imports statically, by the specifier it writes (types left out). */
function imported(source: string): string[] {
  const code = uncommented(source);
  return [
    ...code.matchAll(/^\s*(?:import|export)\s+(?!type\b)[^;]*?from\s*["']([^"']+)["']/gm),
  ].map(([, specifier = ""]) => specifier);
}

/** Whether a specifier names TipTap or a module of the editor. */
function namesTheEditor(specifier: string): boolean {
  return (
    specifier.startsWith("@tiptap/") ||
    EDITOR.some((name) => specifier === `./${name}` || specifier.endsWith(`/markdown/${name}`))
  );
}

describe("the editor of Markdown", () => {
  it("is imported statically by its own modules only, a screen loading it on demand [US-3740]", () => {
    const offending = modules().filter((file) => {
      const own = file.startsWith(MARKDOWN) && EDITOR.some((name) => file.includes(`/${name}.`));
      return !own && imported(readFileSync(file, "utf-8")).some(namesTheEditor);
    });
    expect(offending.map((file) => relative(SOURCES, file))).toEqual([]);
  });

  it("tells a static import of the editor from a dynamic one, and from a type [US-3740]", () => {
    expect(
      imported('import { MarkdownEditor } from "./markdown-editor";').some(namesTheEditor),
    ).toBe(true);
    expect(imported('import { Link } from "@tiptap/extension-link";').some(namesTheEditor)).toBe(
      true,
    );
    expect(
      imported('import type { Props } from "@/components/markdown/markdown-editor";').some(
        namesTheEditor,
      ),
    ).toBe(false);
    expect(imported('const x = import("./markdown-editor");').some(namesTheEditor)).toBe(false);
  });
});
