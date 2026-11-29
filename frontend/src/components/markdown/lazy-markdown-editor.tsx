// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The way in to the editor of Markdown (US-3740, US-3750): the only module a screen imports to show
 * it. The editor — ProseMirror, the parser of Markdown — is a chunk of its own, loaded in the browser
 * when the panel or the form that holds it is first shown, never rendered on the server: it weighs on
 * no page that imports this module, until it is shown. Meanwhile a box of its height holds its place.
 */
"use client";

import { useTranslations } from "next-intl";
import dynamic, { type DynamicOptionsLoadingProps } from "next/dynamic";

import type { MarkdownEditorProps } from "./markdown-editor";

/** The place of the editor while its chunk loads, or the message that it could not: same height. */
export function Loading({ error }: Partial<DynamicOptionsLoadingProps>) {
  const t = useTranslations("markdownEditor");
  const failed = error !== undefined && error !== null;
  return (
    <div
      role={failed ? "alert" : "status"}
      className="flex h-35 items-center justify-center rounded-md border border-input bg-muted px-3 text-sm text-muted-foreground"
    >
      {failed ? t("loadFailed") : t("loading")}
    </div>
  );
}

/** The editor of Markdown, loaded on demand, in the browser only. */
export const LazyMarkdownEditor = dynamic<MarkdownEditorProps>(
  () => import("./markdown-editor").then((loaded) => loaded.MarkdownEditor),
  { ssr: false, loading: Loading },
);

export type { MarkdownEditorProps };
