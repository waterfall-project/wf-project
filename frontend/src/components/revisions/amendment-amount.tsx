// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The amount of an amendment not merged (US-4940, WF-REV-0100), as the service computed it
 * (`CostStructure.amount`, `StructureMergeReport.amount`): the net gap of the re-estimated amounts
 * of the amendment and of the project it was prepared against, in total and by cost type, signed —
 * a negative amount, an amendment that removes more than it adds, is written with its sign, a
 * positive one with its `+`. The screen sums nothing (WF-ARC-0020): the total and each cost type
 * are written as received, in the order received, and an amendment that changes nothing says zero.
 *
 * On an amendment to update, the amount is read against the project as it stood at the last update
 * or the last entry of the amendment, not against the project of today: the mention says so. The
 * screens of the grid and of the report of the merge write it as a block, the list of the
 * amendments of the revisions screen in a line of its table.
 */
import { useTranslations } from "next-intl";

import { Amount } from "@/components/amount";
import type { AmendmentAmount as Value } from "@/components/context/structure";

/** The amount of an amendment, in total and by cost type; nothing for a structure that has none. */
export function AmendmentAmount({
  amount,
  outOfDate = false,
  layout = "block",
}: {
  readonly amount: Value | null | undefined;
  /** Whether the amendment is to update: the amount is read against the project of its update. */
  readonly outOfDate?: boolean;
  /** `block` above a grid or in a report, `line` in a cell of a table. */
  readonly layout?: "block" | "line";
}) {
  const t = useTranslations("amendmentAmount");
  if (amount === null || amount === undefined) {
    return null;
  }
  const kinds =
    amount.by_cost_type.length === 0 ? null : (
      <ul aria-label={t("byCostType")} className="flex flex-wrap gap-x-3 text-muted-foreground">
        {amount.by_cost_type.map((kind) => (
          <li key={kind.cost_type_id} className="tabular-nums">
            {t("costType", { label: kind.label })} <Amount value={kind.amount} signed />
          </li>
        ))}
      </ul>
    );
  if (layout === "line") {
    return (
      <div className="text-sm">
        <span className="tabular-nums font-medium">
          <Amount value={amount.total} signed />
        </span>
        {outOfDate ? <span className="ml-2">{t("outOfDateShort")}</span> : null}
        {kinds}
      </div>
    );
  }
  return (
    <section aria-label={t("title")} className="basis-full space-y-0.5 text-sm">
      <p>
        <span className="font-medium">{t("lead")}</span>{" "}
        <strong className="tabular-nums">
          <Amount value={amount.total} signed />
        </strong>
      </p>
      {kinds}
      {outOfDate ? <p>{t("outOfDate")}</p> : null}
    </section>
  );
}
