// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The amount of the amendment a grid reads, at its head (US-4940, US-4960): the one the page read
 * with the structure, then read anew from the structure (`readAmendmentAmount`) each time the
 * screen counts a write answered (`structure-writes.ts`) — an entry, a gesture, a paste —, without
 * reading the grid again, so that it follows a series of entries. The page read anew
 * (`router.refresh()` after an update, a creation) brings its own, which prevails over one read
 * before it. Only the last reading is kept (défaut n° 1 de `typescript.md`), and a reading that
 * fails leaves the amount in view, said to be perhaps behind.
 *
 * Mounted for one amendment: its parent keys it by the structure.
 */
"use client";

import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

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
export interface AmendmentAddress {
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
  readonly amendment: AmendmentAddress;
  /** The amount the page read with the structure. */
  readonly amount: Value | null;
  readonly outOfDate: boolean;
}) {
  const t = useTranslations("amendmentAmount");
  const writes = useStructureWrites();
  const [fresh, setFresh] = useState<Fresh>();
  const [behind, setBehind] = useState(false);
  const latest = useRef(0);
  // The amount of the page, as of the render: a reading is no reason to read again when it moves.
  const page = useRef(amount);
  useEffect(() => {
    page.current = amount;
  }, [amount]);
  const { projectId, revisionId, structureId } = amendment;
  useEffect(() => {
    if (writes === 0) {
      return;
    }
    latest.current += 1;
    const mine = latest.current;
    void readAmendmentAmount(projectId, revisionId, structureId).then((outcome) => {
      if (latest.current !== mine) {
        return;
      }
      if (outcome.kind === "done") {
        setFresh({ read: outcome.data, after: page.current });
      }
      setBehind(outcome.kind !== "done");
    });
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
      {behind && shown !== null ? <p role="status">{t("behind")}</p> : null}
    </>
  );
}
