// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import type { WorkloadPlan } from "./workload-chart";
import { type WorkloadRead, WorkloadSection, type WorkloadSectionProps } from "./workload-section";

// The address the lists read, outside the router of the browser.
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/workload",
  useSearchParams: () => new URLSearchParams(),
}));

// The mock only records the detail of the export that the section hands to the chart: it draws
// nothing of its own. The tests below prove what the section transmits; the drawing of that
// detail belongs to the tests of the chart.
const handed: string[] = [];
beforeEach(() => {
  handed.length = 0;
});
vi.mock("./workload-chart", async (original) => {
  const actual = await original<typeof import("./workload-chart")>();
  return {
    ...actual,
    WorkloadChart: (props: Parameters<typeof actual.WorkloadChart>[0]) => {
      handed.push(props.provenance.detail ?? "");
      return actual.WorkloadChart(props);
    },
  };
});

type Revision = components["schemas"]["Revision"];
type OrgNode = components["schemas"]["OrgNode"];

const WORKLOAD = example("workload_marked_remaining") as WorkloadPlan;
const MARKED = (example("revisions_marked") as { items: Revision[] }).items;
const ORG_NODES = example("org_nodes") as OrgNode[];
const ORG_NODE = "01926f3a-7c00-7000-8000-000000000471";

/** The workload of the witness project, its roles left out: an answer without a role to show. */
const EMPTY: WorkloadRead = { kind: "read", data: { ...WORKLOAD, roles: [] } };
/** The workload of the witness project, each role kept without a month: no load either. */
const MONTHLESS: WorkloadRead = {
  kind: "read",
  data: { ...WORKLOAD, roles: WORKLOAD.roles.map((role) => ({ ...role, months: [] })) },
};

/** What a section says, its tags left out, one space apart. */
function text(markup: string): string {
  return markup
    .replace(/<[^>]*>/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Render a section in English, the props of the witness project unless given. */
function section(props: Partial<WorkloadSectionProps>): string {
  const node: ReactNode = (
    <WorkloadSection
      workload={{ kind: "read", data: WORKLOAD }}
      asked={{ basis: "marked_remaining", revision: undefined, orgNode: undefined }}
      bases={["reference_budget", "marked_remaining", "current_remaining"]}
      marked={MARKED}
      orgNodes={ORG_NODES}
      project={{ label: "Modernisation du poste de commande", code: "PRJ-001" }}
      shown={undefined}
      {...props}
    />
  );
  return renderToStaticMarkup(
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      {node}
    </NextIntlClientProvider>,
  );
}

describe("the workload section", () => {
  it("is a region named by its label, not by an identifier of useId", () => {
    expect(section({})).toMatch(/^<section aria-label="Project workload"/);
  });

  it("sets its filters in its card, the choice of the basis within the section of the card [WF-IHM-0100-A]", () => {
    const page = section({});
    const card = page.indexOf('data-slot="section-card"');
    expect(card).toBeGreaterThan(-1);
    // The lists of the choice follow the address: no form of their own (FPL-08).
    expect(page).not.toContain("<form");
    expect(page.indexOf("<select")).toBeGreaterThan(card);
    expect(page.lastIndexOf("</select>")).toBeLessThan(page.lastIndexOf("</section>"));
  });

  it("says a marked revision without a version name so, never the revision under way", () => {
    const [reference, ...others] = MARKED;
    if (reference === undefined) {
      throw new Error("the example lists no marked revision");
    }
    const unnamed = { ...reference, version_name: null };
    const page = section({ marked: [unnamed, ...others] });
    expect(page).toMatch(/<option value="[^"]*101"[^>]*>Unnamed marked revision<\/option>/);
    expect(text(page)).toContain(
      "Basis: Remaining of a marked revision — revision “Unnamed marked revision”",
    );
  });

  it("names unnamed a revision of the calculation the screen did not read, under way said so", () => {
    expect(text(section({ marked: [] }))).toContain("— revision “unnamed”");
    const current = example("workload") as WorkloadPlan;
    expect(text(section({ workload: { kind: "read", data: current }, marked: [] }))).toContain(
      "— revision “Current revision”",
    );
  });

  it("says that no role has a load on the basis, or of the node filtered, rather than an empty chart", () => {
    expect(text(section({ workload: EMPTY }))).toContain("No role has a load on this basis.");
    const filtered = text(
      section({
        workload: EMPTY,
        asked: { basis: "marked_remaining", revision: undefined, orgNode: ORG_NODE },
      }),
    );
    expect(filtered).toContain(
      "No role of the node “Bureau d&#x27;études électricité” or of its descendants has a load on this basis.",
    );
    expect(filtered).not.toContain("Load by role and by month");
  });

  it("says no load when its roles have no month, rather than an empty chart", () => {
    expect(WORKLOAD.roles.length).toBeGreaterThan(0);
    const said = text(section({ workload: MONTHLESS }));
    expect(said).toContain("No role has a load on this basis.");
    expect(said).not.toContain("Load by role and by month");
  });

  it("says a node it does not know unknown rather than its identifier", () => {
    const page = text(
      section({
        workload: EMPTY,
        asked: { basis: "marked_remaining", revision: undefined, orgNode: "elsewhere" },
      }),
    );
    expect(page).toContain(
      "No role of the node “unknown node” or of its descendants has a load on this basis.",
    );
  });

  it("names no node, nor its identifier, when the nodes are not readable, in the sentence and in the detail of the export [US-3510] [WF-ADM-0110-A]", () => {
    const asked = { basis: "marked_remaining", revision: undefined, orgNode: ORG_NODE } as const;
    const none = section({ workload: EMPTY, asked, orgNodes: undefined });
    expect(text(none)).toContain(
      "No role of the node “an organisation node” or of its descendants has a load on this basis.",
    );
    expect(none).not.toContain(ORG_NODE);
    const chart = section({ asked, orgNodes: undefined });
    expect(chart).toContain("Load by role and by month");
    // The detail of the export that the section hands to the chart says the node in words, which
    // is what the absence of the identifier is a witness of (what the chart draws of it is for the
    // tests of the chart).
    expect(handed).toEqual([
      "Basis: Remaining of a marked revision · Organisation node and its descendants: an organisation node",
    ]);
    expect(handed.join()).not.toContain(ORG_NODE);
    expect(chart).not.toContain(ORG_NODE);
    expect(chart).not.toContain("unknown node");
  });

  it("lists the nodes in the order of the tree the API gives, each set in by its depth, the root not at all", () => {
    const page = section({});
    const labels = [...page.matchAll(/<option value="01926f3a[^"]*47\d"[^>]*>(.*?)<\/option>/g)];
    expect(labels.map((match) => match[1])).toEqual([
      "DT · Direction technique",
      "\u2003BE-ELEC · Bureau d&#x27;études électricité",
      "\u2003\u2003AT-CABL · Atelier de câblage",
      "\u2003ACHATS · Service des achats",
    ]);
    expect(page).toContain("Organisation node and its descendants");
  });
});
