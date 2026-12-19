// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { example } from "@/test/fixtures";

import type { CurveSeries } from "./curve-series-chart";
import { drawnMarks, type IndexHistory } from "./index-marks";

const CURVES = example("earned_value_curves") as CurveSeries;
const HISTORY = example("index_history") as IndexHistory;

describe("the marks the evolution of an index draws", () => {
  it("are the marked revisions of the scope on the axis, and none of the point of the day [WF-IND-0130-A][US-4700]", () => {
    expect(drawnMarks(CURVES, HISTORY).map((mark) => mark.version_name)).toEqual(["Référence"]);
  });

  it("are none when no revision was marked, or when every marking falls off the axis [WF-IND-0130-A][US-4700]", () => {
    const [project, ...others] = HISTORY.scopes;
    if (project === undefined) {
      throw new Error("the example has no scope");
    }
    const unmarked = {
      ...HISTORY,
      scopes: [
        { ...project, points: project.points.map((point) => ({ ...point, version_name: null })) },
        ...others,
      ],
    };
    expect(drawnMarks(CURVES, unmarked)).toEqual([]);
    const off = {
      ...HISTORY,
      scopes: [
        {
          ...project,
          points: project.points.map((point) => ({ ...point, at: "2030-01-01T00:00:00Z" })),
        },
        ...others,
      ],
    };
    expect(drawnMarks(CURVES, off)).toEqual([]);
  });

  it("are none when the curves carry no index [WF-IND-0130-A][US-4700]", () => {
    expect(drawnMarks({ ...CURVES, indices: null }, HISTORY)).toEqual([]);
  });
});
