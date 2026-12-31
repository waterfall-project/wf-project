// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, renderHook } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import type { Outcome } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { type CellReading, useCellWrites } from "./cell-writes";
import type { CellEntry, RowsWritten } from "./columns";
import { ESTIMATE_FIELDS, type EstimateNode } from "./estimate";
import { type NodeList, nodeFresher, nodeKey, type NodeTotals, projectNodes } from "./nodes";

// The totals of a filtered grid once a gesture is written (US-5740, #7728): the nodes read alone
// bring them. The grids themselves are proved by `structure-reread.dom.test.tsx`.
const reading = vi.hoisted(() => ({ nodes: false }));
vi.mock("./grid-reading", async (original) => ({
  ...(await original<typeof import("./grid-reading")>()),
  useNodesUnderWay: () => () => reading.nodes,
}));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: vi.fn() }),
}));

const nodes = projectNodes(example("nodes_estimate") as NodeList, ESTIMATE_FIELDS);
const LABOUR = "Raccordement des borniers";
const ADDRESS = "/projects/p/revisions/r/estimate?search=a";

function French({ children }: { readonly children: ReactNode }) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {children}
    </NextIntlClientProvider>
  );
}

describe("the totals of a filtered grid after a gesture", () => {
  it("are those of the nodes read alone, never those read before it, though the row that had them read is not in that reading [US-5740]", async () => {
    const retotal = vi.fn(() =>
      Promise.resolve<Outcome<NodeTotals>>({
        kind: "done",
        data: { ...nodes.totals, hours: "38.5" },
      }),
    );
    const { result, rerender } = renderHook(
      (read: CellReading<EstimateNode, NodeTotals>) =>
        useCellWrites(read, { rowKey: nodeKey, fresher: nodeFresher, retotal }),
      {
        initialProps: { address: ADDRESS, rows: nodes.items, totals: nodes.totals },
        wrapper: French,
      },
    );
    const row = nodes.items.find((node) => node.estimate_line?.label === LABOUR) as EstimateNode;
    const entry: CellEntry<EstimateNode, NodeTotals> = {
      kind: { type: "decimal", nullable: false },
      in: () => true,
      value: (node) => node.estimate_line?.hours ?? null,
      write: (from) =>
        Promise.resolve<Outcome<RowsWritten<EstimateNode, NodeTotals>>>({
          kind: "done",
          data: {
            rows: [{ ...from, lock_version: from.lock_version + 1 }],
            changed: [],
            parts: [],
            totals: undefined,
            order: 1,
          },
        }),
    };
    await act(async () => {
      result.current.write({ row, column: "hours", entry, value: "14", shown: "14" });
      await new Promise((settle) => setTimeout(settle, 0));
    });
    expect(result.current.totals?.hours).toBe("38.5");
    // A gesture written: the nodes are being read, and bring their totals.
    reading.nodes = true;
    act(() => {
      result.current.applied({ rows: [], changed: [], parts: [], totals: undefined, order: 2 });
    });
    expect(retotal).toHaveBeenCalledTimes(1);
    // The row written left the filter; the totals read are those the page had.
    reading.nodes = false;
    rerender({
      address: ADDRESS,
      rows: nodes.items.filter((node) => node !== row),
      totals: { ...nodes.totals },
    });
    expect(result.current.totals).toBeUndefined();
  });
});
