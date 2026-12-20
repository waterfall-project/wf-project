// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The amount of the amendment a grid reads, at its head (US-4940, US-4960): the one the page read
 * with the structure, then read anew from the structure (`readAmendmentAmount`) each time the
 * screen counts a write answered (`structure-writes.tsx`) — an entry, a gesture, a paste —, without
 * reading the grid again, so that it follows a series of entries. The page read anew
 * (`router.refresh()` after an update, a creation) brings its own, which prevails over one read
 * before it. Only the last reading is kept (défaut n° 1 de `typescript.md`), and a reading that
 * fails leaves the amount in view, said to be perhaps behind until the page brings another.
 *
 * Mounted for one amendment: its parent keys it by the structure.
 */
"use client";

import { useTranslations } from "next-intl";
import { useEffect, useEffectEvent, useRef, useState } from "react";

import { readAmendmentAmount } from "@/api/actions/revisions";
import type { AmendmentAmount as Value } from "@/components/context/structure";

import { AmendmentAmount } from "./amendment-amount";
import { useStructureWrites } from "./structure-writes";

/** An amount read after the writes, and the amount of the page it came after. */
interface Fresh {
  readonly read: Value | null;
  readonly after: Value | null;
}

/** Where the amendment is. */
export interface AmendmentLocation {
  readonly projectId: string;
  readonly revisionId: string;
  readonly structureId: string;
}

/** The amount of the amendment, followed through the writes of its grid. */
export function AmendmentAmountLive({
  amendment,
  amount,
  outOfDate,
}: {
  readonly amendment: AmendmentLocation;
  /** The amount the page read with the structure. */
  readonly amount: Value | null;
  readonly outOfDate: boolean;
}) {
  const t = useTranslations("amendmentAmount");
  const writes = useStructureWrites();
  const [fresh, setFresh] = useState<Fresh>();
  // The amount of the page a failed reading came after: the notice goes with it, and is gone when
  // the page brings another.
  const [behindAfter, setBehindAfter] = useState<{ readonly after: Value | null }>();
  const latest = useRef(0);
  // The amount of the page as of the render the reading is launched in, not as of its answer: a
  // page that has moved since prevails over the reading, with no reference to keep up in an effect.
  const launch = useEffectEvent(
    (mine: number, read: Promise<Awaited<ReturnType<typeof readAmendmentAmount>>>) => {
      const after = amount;
      void read.then((outcome) => {
        if (latest.current !== mine) {
          return;
        }
        if (outcome.kind === "done") {
          setFresh({ read: outcome.data, after });
          setBehindAfter(undefined);
        } else {
          setBehindAfter({ after });
        }
      });
    },
  );
  const { projectId, revisionId, structureId } = amendment;
  useEffect(() => {
    if (writes === 0) {
      return;
    }
    latest.current += 1;
    launch(latest.current, readAmendmentAmount(projectId, revisionId, structureId));
  }, [writes, projectId, revisionId, structureId]);
  useEffect(
    () => () => {
      latest.current += 1;
    },
    [],
  );
  const shown = fresh?.after === amount ? fresh.read : amount;
  return (
    <>
      <AmendmentAmount amount={shown} outOfDate={outOfDate} />
      {behindAfter?.after === amount && shown !== null ? <p role="status">{t("behind")}</p> : null}
    </>
  );
}
