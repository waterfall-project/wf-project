// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import { amendmentWords, type CourseRow, MAX_LANES, revisionLanes } from "./revision-lanes";

const OFFER = "01926f3a-7c00-7000-8000-000000000100";
const REFERENCE = "01926f3a-7c00-7000-8000-000000000101";
const CURRENT = "01926f3a-7c00-7000-8000-000000000102";
const FIRST = "01926f3a-7c00-7000-8000-000000000212";
const SECOND = "01926f3a-7c00-7000-8000-000000000213";

/** The history of an example of the contract, the most recent revision first. */
function history(name: string): CourseRow[] {
  return (example(name) as { items: CourseRow[] }).items;
}

/** The mention of the second amendment on the current revision of the example `revisions`. */
function carried(): CourseRow["differentials"][number] {
  const mention = history("revisions")[0]?.differentials[0];
  if (mention === undefined) {
    throw new Error("the example `revisions` carries the second amendment on its draft");
  }
  return mention;
}

/**
 * A variant of the mention of the second amendment on the current revision of `revisions`: the
 * same mention, under another lineage and label, created in the revision given — what the example,
 * which holds two amendments, does not hold.
 */
function variant(
  lineage: number,
  created: string,
  outcome: "carried" | "merged" = "carried",
  ended: string | null = null,
) {
  const id = `01926f3a-7c00-7000-8000-${String(900 + lineage).padStart(12, "0")}`;
  return {
    ...carried(),
    lineage_id: id,
    structure_id: id,
    label: `Avenant ${String(lineage)}`,
    created_revision_id: created,
    outcome,
    ended_revision_id: ended,
  };
}

describe("the lanes of the graph of the history", () => {
  it("draws an amendment created, carried and merged from the revision of its birth to that of its merge, and one created and merged in the same revision there alone [US-4250]", () => {
    const graph = revisionLanes(history("revisions_amendment_merged"));
    expect(graph.width).toBe(2);
    // The second amendment, merged in 102: it comes from below and curves into the trunk.
    expect(graph.rows[0]).toEqual({
      lanes: [{ lane: 1, above: false, below: true, born: false, end: "merged", carried: false }],
      hidden: 0,
    });
    // In 101, the first leaves the trunk and joins it again; the second leaves it and runs up.
    expect(graph.rows[1]).toEqual({
      lanes: [
        { lane: 0, above: false, below: false, born: true, end: "merged", carried: false },
        { lane: 1, above: true, below: false, born: true, end: undefined, carried: true },
      ],
      hidden: 0,
    });
    // The offer, older than both, carries none: the trunk alone.
    expect(graph.rows[2]).toEqual({ lanes: [], hidden: 0 });
  });

  it("draws an amendment still to merge up to the current revision, open there [US-4250]", () => {
    const graph = revisionLanes(history("revisions"));
    expect(graph.rows[0]?.lanes).toEqual([
      { lane: 1, above: false, below: true, born: false, end: undefined, carried: true },
    ]);
  });

  it("stops an abandoned amendment on the revision it was abandoned from, past the last marked one that carried it [US-4250]", () => {
    const graph = revisionLanes(history("revisions_amendment_abandoned"));
    expect(graph.rows[0]?.lanes).toEqual([
      { lane: 1, above: false, below: true, born: false, end: "abandoned", carried: false },
    ]);
    expect(graph.rows[1]?.lanes[1]).toEqual({
      lane: 1,
      above: true,
      below: false,
      born: true,
      end: undefined,
      carried: true,
    });
  });

  it("gives an amendment the first lane free from its birth to its end, in the order of their creation [US-4250]", () => {
    // From the oldest: 1 is created in the offer and merged in the reference; 2, created in the
    // offer, runs on; 3, created in the draft, takes the lane of 1, free by then.
    const rows: CourseRow[] = [
      { revision_id: CURRENT, differentials: [variant(2, OFFER), variant(3, CURRENT)] },
      {
        revision_id: REFERENCE,
        differentials: [variant(1, OFFER, "merged", REFERENCE), variant(2, OFFER)],
      },
      {
        revision_id: OFFER,
        differentials: [variant(1, OFFER, "carried", REFERENCE), variant(2, OFFER)],
      },
    ];
    const graph = revisionLanes(rows);
    expect(graph.width).toBe(2);
    expect(graph.rows[0]?.lanes.map(({ lane, born }) => ({ lane, born }))).toEqual([
      { lane: 0, born: true },
      { lane: 1, born: false },
    ]);
    expect(graph.rows[1]?.lanes.map(({ lane, end }) => ({ lane, end }))).toEqual([
      { lane: 0, end: "merged" },
      { lane: 1, end: undefined },
    ]);
  });

  it("draws four lanes at most, and counts in each revision the amendments it mentions that are not drawn [US-4250]", () => {
    const five = [1, 2, 3, 4, 5].map((lineage) => variant(lineage, CURRENT));
    const graph = revisionLanes([
      { revision_id: CURRENT, differentials: five },
      { revision_id: OFFER, differentials: [] },
    ]);
    expect(graph.width).toBe(MAX_LANES);
    expect(graph.rows[0]?.lanes.map(({ lane }) => lane)).toEqual([0, 1, 2, 3]);
    expect(graph.rows[0]?.hidden).toBe(1);
    expect(graph.rows[1]).toEqual({ lanes: [], hidden: 0 });
  });

  it("draws nothing for an amendment abandoned in the revision of its birth, which the history mentions nowhere [US-4250]", () => {
    // The draft of `revisions` without its amendments: one created there and abandoned before any
    // marking leaves no mention, and the history carries none of it.
    const graph = revisionLanes([{ revision_id: CURRENT, differentials: [] }]);
    expect(graph).toEqual({ rows: [{ lanes: [], hidden: 0 }], width: 0 });
  });
});

describe("the amendments of a revision in words", () => {
  it("say each amendment created, carried, merged, with the revisions of its creation and of its merge [US-4250]", () => {
    const rows = history("revisions_amendment_merged");
    const [merging, reference, offer] = rows;
    expect(merging && amendmentWords(merging, rows)).toEqual([
      {
        lineage: SECOND,
        label: "Avenant 2 — reprise des essais",
        state: "merged",
        created: REFERENCE,
        end: "merged",
        ended: CURRENT,
      },
    ]);
    expect(reference && amendmentWords(reference, rows)).toEqual([
      {
        lineage: FIRST,
        label: "Avenant 1 — extension du poste",
        state: "createdMerged",
        created: REFERENCE,
        end: "merged",
        ended: REFERENCE,
      },
      {
        lineage: SECOND,
        label: "Avenant 2 — reprise des essais",
        state: "created",
        created: REFERENCE,
        end: "merged",
        ended: CURRENT,
      },
    ]);
    expect(offer && amendmentWords(offer, rows)).toEqual([]);
  });

  it("say an abandoned amendment carried up to the last marked revision, its abandonment named, then abandoned [US-4250]", () => {
    const rows = history("revisions_amendment_abandoned");
    const [current, reference] = rows;
    expect(current && amendmentWords(current, rows).map(({ state, end }) => [state, end])).toEqual([
      ["abandoned", "abandoned"],
    ]);
    expect(
      reference && amendmentWords(reference, rows).map(({ state, end }) => [state, end]),
    ).toEqual([
      ["createdMerged", "merged"],
      ["created", "abandoned"],
    ]);
  });

  it("say an amendment taken over, its course still open [US-4250]", () => {
    const rows = history("revisions");
    const [current] = rows;
    expect(current && amendmentWords(current, rows).map(({ state, end }) => [state, end])).toEqual([
      ["carried", undefined],
    ]);
  });

  it("say an amendment ended in a revision the bounded history does not show as ended, neither merged nor abandoned [US-4250]", () => {
    const rows = history("revisions");
    const [current] = rows;
    const gone = "01926f3a-7c00-7000-8000-00000000ffff";
    const bounded = current
      ? [{ ...current, differentials: [variant(1, current.revision_id, "carried", gone)] }]
      : [];
    const [only] = bounded;
    expect(
      only && amendmentWords(only, bounded).map(({ state, end, ended }) => [state, end, ended]),
    ).toEqual([["created", "unseen", gone]]);
    // The lane stops at the newest revision that mentions it: it does not run on, nor end.
    expect(revisionLanes(bounded).rows[0]?.lanes).toEqual([
      { lane: 0, above: false, below: false, born: true, end: undefined, carried: true },
    ]);
  });
});
