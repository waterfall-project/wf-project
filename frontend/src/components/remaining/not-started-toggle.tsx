// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * « Tâches non démarrées », a filter of the grid of the remaining to commit, in its bar among the
 * other filters (US-4320, WF-RAE-0040): pressed when the address asks the lines of the tasks not
 * started too — what it shows without opening anything —, it writes `progress` in the address, or
 * lifts it, and the page reads anew, which the server filters (`address.ts`). A press goes on from
 * the address last asked (`usePendingAddress`), and shows until the server answers for it
 * (défaut n° 21 de `typescript.md`).
 *
 * Every prop is data — the text is given translated —, never a function: a server component hands
 * it over (défaut n° 12 de `typescript.md`).
 */
"use client";

import { usePathname } from "next/navigation";
import { useOptimistic, useTransition } from "react";

import { DifferencesButton } from "@/components/grid/difference-filter-toggle";
import { usePendingAddress } from "@/components/grid/pending-address";

import { progressHref } from "./address";

/** Render the button that shows the tasks not started too, pressed when the address does. */
export function NotStartedToggle({
  label,
  help,
  shown,
}: {
  /** What the button says: « Tâches non démarrées ». */
  readonly label: string;
  /** What the button does, said in its tooltip. */
  readonly help: string;
  /** Whether the address asks the tasks not started too. */
  readonly shown: boolean;
}) {
  const pathname = usePathname();
  const { request } = usePendingAddress();
  const [pressed, press] = useOptimistic(shown);
  const [, startTransition] = useTransition();
  return (
    <DifferencesButton
      label={label}
      help={help}
      pressed={pressed}
      onPress={() => {
        startTransition(() => {
          press(!pressed);
          request((query) => progressHref(pathname, query, !pressed));
        });
      }}
    />
  );
}
