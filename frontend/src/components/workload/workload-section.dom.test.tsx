// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { roomForCharts } from "@/test/chart-room";
import { example } from "@/test/fixtures";

import type { WorkloadPlan } from "./workload-chart";
import { WorkloadSection, type WorkloadSectionProps } from "./workload-section";

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined }),
  usePathname: () => "/workload",
  useSearchParams: () => new URLSearchParams(),
}));

type Revision = components["schemas"]["Revision"];
type OrgNode = components["schemas"]["OrgNode"];

const MARKED = (example("revisions_marked") as { items: Revision[] }).items;
const ORG_NODE = "01926f3a-7c00-7000-8000-000000000471";

/** The section, in English, asked on what the address names. */
function section(asked: WorkloadSectionProps["asked"]) {
  return (
    <NextIntlClientProvider locale="en" messages={CATALOGUES.en} timeZone="UTC">
      <WorkloadSection
        workload={{ kind: "read", data: example("workload_marked_remaining") as WorkloadPlan }}
        asked={asked}
        bases={["reference_budget", "marked_remaining", "current_remaining"]}
        marked={MARKED}
        orgNodes={example("org_nodes") as OrgNode[]}
        project={{ label: "Projet", code: "PRJ-001" }}
        shown={undefined}
      />
    </NextIntlClientProvider>
  );
}

roomForCharts();

describe("the lists of the workload follow the address [US-3820]", () => {
  it("show what the address names after the history goes back, not what was chosen before (FPL-08)", () => {
    const marked = MARKED[0]?.revision_id ?? "";
    const { rerender } = render(
      section({ basis: "marked_remaining", revision: marked, orgNode: ORG_NODE }),
    );
    expect(screen.getByLabelText("Basis")).toHaveValue("marked_remaining");
    expect(screen.getByLabelText("Marked revision")).toHaveValue(marked);
    expect(screen.getByLabelText("Organisation node and its descendants")).toHaveValue(ORG_NODE);
    // « Previous »: the address names no choice any more.
    rerender(section({ basis: "current_remaining", revision: undefined, orgNode: undefined }));
    expect(screen.getByLabelText("Basis")).toHaveValue("");
    expect(screen.getByLabelText("Marked revision")).toHaveValue("");
    expect(screen.getByLabelText("Organisation node and its descendants")).toHaveValue("");
  });
});
