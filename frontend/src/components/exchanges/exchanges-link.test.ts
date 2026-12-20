// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { Revision } from "@/components/context/read-only";
import type { Project } from "@/components/context/reading";
import type { ProjectContext } from "@/navigation/context";
import { leafOf } from "@/navigation/functions";
import { example } from "@/test/fixtures";

import { exchangesView, exportMenuView } from "./exchanges-link";

const EXCHANGES = leafOf("FBS-4.3.4");
const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const CONTEXT: ProjectContext = {
  projectId: PROJECT,
  revisionId: REVISION,
  revisionInPath: true,
  parameters: new URLSearchParams(),
};
const ADDRESS = `/projects/${PROJECT}/revisions/${REVISION}/exchanges`;

const project = (name = "project") => example(name) as Project;
const revision = (name = "revision") => example(name) as Revision;

/** A revision that lists none of the exports. */
function withoutExports(): Revision {
  const read = revision();
  return {
    ...read,
    available_commands: read.available_commands.filter(
      ({ command }) => !command.startsWith("export_"),
    ),
  };
}

describe("the button « Importer / Exporter » of a grid [US-4260]", () => {
  it("is offered when the project lists the import of the nature of the grid, and leads to the screen on that nature", () => {
    expect(exchangesView(project(), revision(), "estimate", CONTEXT, EXCHANGES)).toBe(
      `${ADDRESS}?kind=estimate`,
    );
    expect(exchangesView(project(), revision(), "actual_costs", CONTEXT, EXCHANGES)).toBe(
      `${ADDRESS}?kind=actual_costs`,
    );
  });

  it("is offered for an export alone, when the project lists no import", () => {
    expect(
      exchangesView(project("project_reader"), revision(), "remaining", CONTEXT, EXCHANGES),
    ).toBe(`${ADDRESS}?kind=remaining`);
  });

  it("is absent when the service lists neither the import nor an export of the nature of the grid", () => {
    expect(
      exchangesView(project("project_reader"), withoutExports(), "estimate", CONTEXT, EXCHANGES),
    ).toBeUndefined();
    // The actual costs have no export: no import listed, nothing to offer.
    expect(
      exchangesView(project("project_reader"), revision(), "actual_costs", CONTEXT, EXCHANGES),
    ).toBeUndefined();
  });

  it("is presented unavailable, with the condition that lacks, when all it offers is unavailable (WF-IHM-0090)", () => {
    expect(
      exchangesView(
        project("project_pricing_estimator"),
        withoutExports(),
        "estimate",
        CONTEXT,
        EXCHANGES,
      ),
    ).toEqual({
      unavailable: { is_available: false, missing_conditions: ["may_create_revision"] },
    });
  });

  it("offers no import on a revision marked, and keeps the export", () => {
    const marked = revision("revision_marked");
    expect(exchangesView(project(), marked, "estimate", CONTEXT, EXCHANGES)).toBe(
      `${ADDRESS}?kind=estimate`,
    );
    // The actual costs are imported on a revision marked: their import stays offered.
    expect(exchangesView(project(), marked, "actual_costs", CONTEXT, EXCHANGES)).toBe(
      `${ADDRESS}?kind=actual_costs`,
    );
  });
});

describe("the button « Exporter » of a grid [US-4260]", () => {
  const STRUCTURE = "01926f3a-7c00-7000-8000-000000000201";

  it("holds the exports of the nature the revision lists, for the structure read", () => {
    const view = exportMenuView(revision(), "ms_project_schedule", STRUCTURE);
    expect(view?.menu.formats.map(({ kind }) => kind)).toEqual([
      "ms_project_schedule",
      "task_tree_image",
    ]);
    expect(view?.menu).toMatchObject({
      projectId: PROJECT,
      revisionId: REVISION,
      structureId: STRUCTURE,
    });
  });

  it("is absent on the actual costs, which no export makes, and when the service lists none", () => {
    expect(exportMenuView(revision(), "actual_costs", STRUCTURE)).toBeUndefined();
    expect(exportMenuView(withoutExports(), "estimate", STRUCTURE)).toBeUndefined();
    expect(exportMenuView(undefined, "estimate", STRUCTURE)).toBeUndefined();
  });

  it("stays on a revision marked", () => {
    expect(exportMenuView(revision("revision_marked"), "estimate", STRUCTURE)).toBeDefined();
  });

  it("holds the estimate of an amendment in two entries of the one offer, whole and filtered to what it changes [US-4950]", () => {
    const view = exportMenuView(revision(), "estimate", STRUCTURE, "amendment");
    expect(view?.menu.formats.map(({ kind, scope }) => [kind, scope])).toEqual([
      ["estimate", "whole"],
      ["estimate", "changes"],
    ]);
    const [whole, changes] = view?.menu.formats ?? [];
    expect(whole?.offer).toBe(changes?.offer);
  });

  it("holds the one export of the estimate, with no option, on the main structure and on a risk [US-4950]", () => {
    for (const structureKind of [undefined, "main", "risk"] as const) {
      const view = exportMenuView(revision(), "estimate", STRUCTURE, structureKind);
      expect(view?.menu.formats.map(({ kind, scope }) => [kind, scope])).toEqual([
        ["estimate", undefined],
      ]);
    }
  });

  it("splits no other format of an amendment [US-4950]", () => {
    const view = exportMenuView(revision(), "ms_project_schedule", STRUCTURE, "amendment");
    expect(view?.menu.formats.every(({ scope }) => scope === undefined)).toBe(true);
  });
});
