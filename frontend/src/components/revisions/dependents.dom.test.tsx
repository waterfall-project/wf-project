// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { example, fakeClient } from "@/test/fixtures";

import { dependentRows, isDependent, needsReport } from "./dependents";
import { DependentsPanel } from "./dependents-panel";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions",
  useSearchParams: () => new URLSearchParams(),
}));

type CostStructure = components["schemas"]["CostStructure"];
type Report = components["schemas"]["StructureRebaseReport"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";

/** The structures of the current revision, as the contract's example lists them. */
const STRUCTURES = example("structures") as CostStructure[];
/** The structure of the example, by its label. */
function named(label: string, from: readonly CostStructure[] = STRUCTURES): CostStructure {
  const found = from.find((structure) => structure.label.startsWith(label));
  if (found === undefined) {
    throw new Error(`the example has no structure ${label}`);
  }
  return found;
}
/**
 * The own estimate late of the example, made entire: the marking prunes every own estimate against
 * the base it keeps, so no example of the contract lists one entire and late any more (US-4890).
 * A counterfactual variant of the line of structure 206 of `structures` (US-4890, EP-14/L45a),
 * passed to the panel as a prop and never served: `is_pruned` is false, and its commands are the
 * ones the service listed before it was pruned — entry waiting for the update (`own_estimate_up_to_date`),
 * the update offered (`rebase`), no recomposition.
 */
function entire(pruned: CostStructure): CostStructure {
  return {
    ...pruned,
    is_pruned: false,
    available_commands: pruned.available_commands
      .filter(({ command }) => command !== "recompose")
      .map((offer) => {
        if (offer.command === "rebase") {
          return { ...offer, is_available: true, missing_conditions: [] };
        }
        return {
          ...offer,
          missing_conditions: offer.missing_conditions.filter(
            (condition) => condition !== "own_estimate_whole",
          ),
        };
      }),
  };
}
const OWN_LATE = entire(named("Indisponibilité"));
/** The structures of the example, the own estimate late of the risk made entire. */
const LISTED = STRUCTURES.map((structure) =>
  structure.structure_id === OWN_LATE.structure_id ? OWN_LATE : structure,
);
const OWN_UP_TO_DATE = named("Risque de reprise");
const AMENDMENT = named("Avenant 2");
/** A value the example is known to carry. */
function present<T>(value: T | null | undefined): T {
  if (value === undefined || value === null) {
    throw new Error("the example lacks a value the test reads");
  }
  return value;
}
const OWN_PRUNED = present(
  (example("structures_next_revision") as CostStructure[]).find(
    (structure) => structure.kind === "risk",
  ),
);
const KEEPS = example("structure_rebase_report_risk") as Report;
const CLEAN = example("structure_rebase_report_risk_clean") as Report;
const IDENTIFIED = new Set(
  [OWN_LATE, OWN_UP_TO_DATE, OWN_PRUNED].map(({ risk_id: id }) => present(id)),
);

/** A structure of the example, out of date from before the date was kept. */
function undated(structure: CostStructure): CostStructure {
  return { ...structure, out_of_date_since: null };
}

/** The panel of the lines, in French. */
function panel(structures: readonly CostStructure[], reports = new Map<string, Report>()) {
  const rows = dependentRows(structures, IDENTIFIED, reports);
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TaskTracker>
        <DependentsPanel projectId={PROJECT} revisionId={REVISION} rows={rows} />
      </TaskTracker>
    </NextIntlClientProvider>,
  );
}

/** The row of the table that names a structure. */
function row(label: string): HTMLElement {
  return screen.getByRole("link", { name: label }).closest("tr") as HTMLElement;
}

describe("the panel of what depends on the project", () => {
  it("lists a line per amendment not merged and per own estimate of a risk identified, with a link to its grid [US-4230]", () => {
    panel(STRUCTURES);
    expect(screen.getByRole("table", { name: "Avenants et chiffrages des risques" })).toBeTruthy();
    const link = screen.getByRole("link", { name: AMENDMENT.label });
    expect(link.getAttribute("href")).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/planning?structure=${AMENDMENT.structure_id}`,
    );
    expect(within(row(AMENDMENT.label)).getByText("Avenant")).toBeTruthy();
    expect(within(row(OWN_LATE.label)).getByText("Chiffrage du risque")).toBeTruthy();
    // The main structure, and the own estimate a risk occurred consumed, are no line.
    expect(screen.queryByRole("link", { name: "Structure principale" })).toBeNull();
    expect(screen.queryByRole("link", { name: named("Retard de livraison").label })).toBeNull();
    expect(screen.getAllByRole("row")).toHaveLength(1 + 3);
  });

  it("leaves out the own estimate of a risk that is not identified, and all of them when the risks are not readable [US-4230]", () => {
    expect(
      dependentRows(STRUCTURES, new Set([present(OWN_UP_TO_DATE.risk_id)]), new Map()).map(
        (line) => line.label,
      ),
    ).toEqual([AMENDMENT.label, OWN_UP_TO_DATE.label]);
    expect(dependentRows(STRUCTURES, undefined, new Map()).map((line) => line.label)).toEqual([
      AMENDMENT.label,
    ]);
    expect(isDependent(named("Structure principale"), IDENTIFIED)).toBe(false);
  });

  it("says each line up to date or out of date, and since when for one out of date with a date [US-4230]", () => {
    panel(LISTED);
    expect(within(row(OWN_UP_TO_DATE.label)).getByText("À jour")).toBeTruthy();
    const late = row(OWN_LATE.label);
    expect(within(late).getByText(/À actualiser depuis le/)).toBeTruthy();
    expect(late.querySelector("time")?.getAttribute("datetime")).toBe("2026-02-01T09:00:00Z");
  });

  it("says out of date, without a date, a structure that has none [US-4230]", () => {
    panel([undated(OWN_LATE)]);
    const late = row(OWN_LATE.label);
    expect(within(late).getByText("À actualiser")).toBeTruthy();
    expect(late.querySelector("time")).toBeNull();
    expect(late.textContent).not.toContain("depuis");
  });

  it("offers « Mettre à jour » available on a line out of date, and nothing on one up to date [US-4230]", () => {
    panel(LISTED);
    const late = within(row(OWN_LATE.label)).getByRole("button", {
      name: /Mettre à jour le chiffrage du risque/,
    });
    expect(late.getAttribute("aria-disabled")).not.toBe("true");
    expect(within(row(OWN_UP_TO_DATE.label)).queryByRole("button")).toBeNull();
    expect(within(row(AMENDMENT.label)).queryByRole("button")).toBeNull();
  });

  it("presents « Mettre à jour » unavailable with the condition it lacks, and not at all when the structure does not list it [WF-IHM-0090-A] [US-4230]", () => {
    const amendments = example("structures_amendments") as CostStructure[];
    const marked = named("Avenant 2", amendments);
    panel([marked]);
    const button = within(row(marked.label)).getByRole("button", {
      name: /Mettre à jour l’avenant/,
    });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(within(row(marked.label)).getByText(/\S/, { selector: "[id$='-unmet']" })).toBeTruthy();
    document.body.innerHTML = "";
    const unlisted: CostStructure = {
      ...marked,
      available_commands: marked.available_commands.filter(({ command }) => command !== "rebase"),
    };
    panel([unlisted]);
    expect(within(row(marked.label)).queryByRole("button")).toBeNull();
  });

  it("says that the contractualisation of an amendment out of date starts with its update [US-4230]", () => {
    const amendments = example("structures_amendments") as CostStructure[];
    panel([named("Avenant 2", amendments)]);
    expect(screen.getByText("Sa contractualisation commence par sa mise à jour.")).toBeTruthy();
  });

  it("says that an own estimate out of date whose update keeps a value prevents the marking, and nothing when it signals nothing [US-4230]", () => {
    const kept = dependentRows([OWN_LATE], IDENTIFIED, new Map([[OWN_LATE.structure_id, KEEPS]]));
    expect(kept[0]?.prevents).toBe("marking");
    const clean = dependentRows([OWN_LATE], IDENTIFIED, new Map([[OWN_LATE.structure_id, CLEAN]]));
    expect(clean[0]?.prevents).toBeUndefined();
    expect(needsReport(OWN_LATE)).toBe(true);
    expect(needsReport(OWN_UP_TO_DATE)).toBe(false);
    expect(needsReport(AMENDMENT)).toBe(false);
    panel([OWN_LATE], new Map([[OWN_LATE.structure_id, KEEPS]]));
    expect(
      screen.getByText("Empêche le marquage de la révision et la contractualisation d’un avenant."),
    ).toBeTruthy();
  });

  it("presents the report of an update that keeps a value against the project, to confirm, from the line of an own estimate [US-4230] [WF-RIS-0070-A]", async () => {
    const REPORT =
      "GET /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase";
    const REBASE =
      "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/rebase";
    const client = fakeClient({ [REPORT]: "structure_rebase_report_risk" });
    server.client = client;
    panel([OWN_LATE], new Map([[OWN_LATE.structure_id, KEEPS]]));
    await userEvent.click(
      within(row(OWN_LATE.label)).getByRole("button", {
        name: /Mettre à jour le chiffrage du risque/,
      }),
    );
    const form = await screen.findByRole("form", { name: "Mettre à jour le chiffrage du risque" });
    expect(
      await within(form).findByRole("list", { name: "Gravité et provision recalculées" }),
    ).toBeTruthy();
    const confirm = await within(form).findByRole("button", { name: "Confirmer la mise à jour" });
    expect(confirm.getAttribute("aria-disabled")).not.toBe("true");
    await waitFor(() => {
      expect(client.calls.some((call) => call.route === REPORT)).toBe(true);
    });
    // Nothing is written until the user confirms.
    expect(client.calls.some((call) => call.route === REBASE)).toBe(false);
  });

  it("does not say up to date a structure whose state the service does not give [US-4230]", () => {
    const unsaid: CostStructure = { ...OWN_UP_TO_DATE, is_up_to_date: null };
    const [line] = dependentRows([unsaid], IDENTIFIED, new Map());
    expect(line?.state).toBe("unstated");
    panel([unsaid]);
    expect(within(row(unsaid.label)).queryByText("À jour")).toBeNull();
    expect(within(row(unsaid.label)).queryByText(/À actualiser/)).toBeNull();
  });

  it("reads the report of an own estimate out of date whose update is listed unavailable [US-4230]", () => {
    const unavailable: CostStructure = {
      ...OWN_LATE,
      available_commands: OWN_LATE.available_commands.map((offer) =>
        offer.command === "rebase" ? { ...offer, is_available: false } : offer,
      ),
    };
    expect(needsReport(unavailable)).toBe(true);
  });

  it("says that what an own estimate out of date prevents could not be determined, when its report is missing, update unavailable or unlisted [US-4230]", () => {
    const unlisted: CostStructure = {
      ...OWN_LATE,
      available_commands: OWN_LATE.available_commands.filter(({ command }) => command !== "rebase"),
    };
    expect(needsReport(unlisted)).toBe(false);
    expect(dependentRows([unlisted], IDENTIFIED, new Map())[0]?.prevents).toBe("unknown");
    panel([unlisted]);
    expect(screen.getByText("Ce qu’il empêche n’a pas pu être déterminé.")).toBeTruthy();
  });

  it("says a risk estimate to prepare so, with no command, neither to recompose nor to update [US-4970] [US-4230]", () => {
    panel([OWN_PRUNED]);
    const line = row(OWN_PRUNED.label);
    expect(within(line).getByText("À préparer")).toBeTruthy();
    expect(within(line).queryByRole("button")).toBeNull();
    expect(within(line).queryByRole("button", { name: /Mettre à jour/ })).toBeNull();
  });

  it("uses no word of branch, merge or base [US-4230]", () => {
    panel(STRUCTURES, new Map([[OWN_LATE.structure_id, KEEPS]]));
    expect(screen.getByRole("table").textContent).not.toMatch(/branche|fusion|base\b/i);
  });

  it("shows no panel when nothing depends on the project [US-4230]", () => {
    const { container } = panel([named("Structure principale")]);
    expect(container.textContent).toBe("");
  });
});
