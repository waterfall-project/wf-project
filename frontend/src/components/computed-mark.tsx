// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The one mark of a computed value, Σ (WF-IHM-0030): an image named « computed », whose name the
 * pointer also reads on hover — the `title` of its box, not a `<title>`, which would enter the text
 * of a cell —: the header of a column the server computes whole, the cell it computes, an amount
 * it computes. The help of each screen that shows it names it (US-3780).
 */
"use client";

import { Sigma } from "lucide-react";
import { useTranslations } from "next-intl";

/** Render Σ, named « computed » to assistive technologies and to the pointer. */
export function ComputedMark() {
  const t = useTranslations("grid");
  return (
    <span title={t("computed")} className="inline-flex shrink-0">
      <Sigma role="img" aria-label={t("computed")} className="size-3" />
    </span>
  );
}
