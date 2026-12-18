// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How an index of the contract is written where a chart lists or names it: its value as the API
 * wrote it, formatted (`formatDecimal`), or, when the API could not compute it, that it is not
 * computable with its reason — never a zero (WF-IND-0010). The one place that says it: the table
 * of the evolution of an index, the reading cursor and the table of the earned value curves write
 * an index the same way.
 */
"use client";

import { useLocale, useTranslations } from "next-intl";
import { useCallback } from "react";

import type { components } from "@/api/generated/schema";
import { formatDecimal } from "@/i18n/format";

/** An index and its zone (WF-IND-0070, WF-IND-0080). */
export type IndexValue = components["schemas"]["IndexValue"];

/**
 * The text of an index: its value written, or said not computable with its reason. Stable while the
 * language is: it is a dependency of the option of a chart, and an option that changes every render
 * has the chart destroyed and drawn again.
 */
export function useIndexText(): (index: IndexValue) => string {
  const t = useTranslations();
  const locale = useLocale();
  return useCallback(
    (index) => {
      const { value } = index;
      const computed = value.is_computable ? (value.value ?? null) : null;
      if (computed !== null) {
        return formatDecimal(computed, locale);
      }
      const reason = value.reason ?? null;
      return reason === null
        ? t("indicator.notComputable")
        : t("projectIndicators.notComputable", {
            reason: t(`enums.NotComputableReason.${reason}`),
          });
    },
    [t, locale],
  );
}

/** The value of an index in a cell: written, or said not computable with its reason. */
export function IndexFigure({ index }: { readonly index: IndexValue }) {
  return useIndexText()(index);
}
