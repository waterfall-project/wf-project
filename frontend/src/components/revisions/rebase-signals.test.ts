// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { example } from "@/test/fixtures";

import { namedLineages, packetsOf, refusedTasks } from "./rebase-signals";

type Report = components["schemas"]["StructureRebaseReport"];
type Refusal = Report["refusals"][number];

describe("the packets of a report of the update [US-4980]", () => {
  it("puts what is kept apart from what is received, in the order received", () => {
    const report = example("structure_rebase_report_refused") as Report;
    const { received, kept, refusals } = packetsOf(report);
    expect(kept.map((one) => one.label)).toEqual(["Mise en service sur site"]);
    expect(received.every((one) => one.change !== "kept")).toBe(true);
    expect(received.length + kept.length).toBe(report.differences.length);
    expect(refusals).toBe(report.refusals);
  });

  it("names the lineages the differences touch", () => {
    const report = example("structure_rebase_report") as Report;
    expect(namedLineages(report).has("01926f3a-7c00-7000-8000-000000000666")).toBe(true);
    expect(namedLineages(report).has("01926f3a-7c00-7000-8000-000000009999")).toBe(false);
  });
});

describe("the tasks a refusal of the update names [US-4980]", () => {
  it("names the tasks of a loop of links, each once, in the planning", () => {
    const { refusals } = example("structure_rebase_report_refused") as Report;
    expect(refusals.flatMap(refusedTasks)).toEqual([
      { label: "Montage des armoires sur site", grid: "planning", in: "branch" },
      { label: "Reprise des essais de câblage", grid: "planning", in: "branch" },
      { label: "Mise en service", grid: "planning", in: "branch" },
    ]);
  });

  it("names the two tasks of a link a summary cannot bear, and the task past the horizon", () => {
    const link: Refusal = {
      code: "LINK_FORBIDDEN",
      params: { link: [{ label: "Installation" }, { label: "Câblage" }] },
    };
    expect(refusedTasks(link).map((task) => task.label)).toEqual(["Installation", "Câblage"]);
    const horizon: Refusal = {
      code: "PROJECT_HORIZON_EXCEEDED",
      params: { task: { label: "Réception" } },
    };
    expect(refusedTasks(horizon)).toEqual([{ label: "Réception", grid: "planning", in: "branch" }]);
  });

  it("leads a task without a worked hour to the estimate, where its roles are, and names nothing else", () => {
    const hours: Refusal = {
      code: "TASK_WITHOUT_WORKING_HOURS",
      params: { tasks: [{ lineage_id: null, label: "Essais" }] },
    };
    expect(refusedTasks(hours)).toEqual([{ label: "Essais", grid: "estimate", in: "branch" }]);
    // A task the main structure adds has no node in the branch: it is in the main structure.
    const imported: Refusal = {
      code: "TASK_WITHOUT_WORKING_HOURS",
      params: {
        tasks: [
          { lineage_id: "01926f3a-7c00-7000-8000-000000000777", label: "Recette" },
          {
            project_id: "01926f3a-7c00-7000-8000-000000000001",
            node_id: "01926f3a-7c00-7000-8000-000000000778",
            label: "Essais",
          },
        ],
      },
    };
    expect(refusedTasks(imported)).toEqual([
      { label: "Recette", grid: "estimate", in: "main" },
      { label: "Essais", grid: "estimate", in: "branch" },
    ]);
    expect(refusedTasks({ code: "LINK_CYCLE" })).toEqual([]);
  });
});
