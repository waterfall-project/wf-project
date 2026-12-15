// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { example } from "@/test/fixtures";

import { ACCOUNT_PAGES, findAccountPage } from "./account";
import { crumbsOf } from "./breadcrumbs";
import { readContext } from "./context";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";

type Account = components["schemas"]["UserSelf"];

/**
 * The steps of an address, its context read as the shell reads it, for a session of the contract.
 */
function steps(address: string, session = "me") {
  const [pathname = "", query = ""] = address.split("?");
  const { permissions } = example(session) as Account;
  const search = new URLSearchParams(query);
  return crumbsOf(pathname, readContext(pathname, search), permissions, search.get("basis"));
}

describe("the breadcrumb", () => {
  it("sits the home, which is the list of projects, at the root [US-3790]", () => {
    expect(steps("/")).toEqual([{ kind: "label", label: "functionGroups.projectList" }]);
    expect(steps("/?is_contributor=false")).toEqual([
      { kind: "label", label: "functionGroups.projectList" },
    ]);
  });

  it("sits a function outside any project in its block of the FBS, which has no page", () => {
    expect(steps("/portfolio/projects?as_of=2026-05-31")).toEqual([
      { kind: "label", label: "functionGroups.portfolio" },
      { kind: "label", label: "functions.portfolioProjects" },
    ]);
  });

  it("sits a function of a project in the list of projects and in the project, whose page keeps the context", () => {
    const projects = { kind: "label", label: "functionGroups.projectList", href: "/" };
    expect(steps(`/projects/${PROJECT}/revisions/${REVISION}/risks?as_of=2026-05-31`)).toEqual([
      projects,
      {
        kind: "project",
        projectId: PROJECT,
        href: `/projects/${PROJECT}?revision_id=${REVISION}&as_of=2026-05-31`,
      },
      { kind: "label", label: "functions.risks" },
    ]);
    expect(steps(`/projects/${PROJECT}/lifecycle`)).toEqual([
      projects,
      { kind: "project", projectId: PROJECT, href: `/projects/${PROJECT}` },
      { kind: "label", label: "functions.lifecycle" },
    ]);
  });

  it("sits a leaf after its function, a link to its screen in the same context", () => {
    expect(
      steps(
        `/projects/${PROJECT}/revisions/${REVISION}/workload?as_of=2026-05-31&basis=reference_budget`,
      ),
    ).toEqual([
      { kind: "label", label: "functionGroups.projectList", href: "/" },
      {
        kind: "project",
        projectId: PROJECT,
        href: `/projects/${PROJECT}?revision_id=${REVISION}&as_of=2026-05-31`,
      },
      {
        kind: "label",
        label: "functions.estimate",
        href: `/projects/${PROJECT}/revisions/${REVISION}/estimate?as_of=2026-05-31`,
      },
      { kind: "label", label: "functions.workload" },
    ]);
  });

  it("sits the workload and the spending projection under the remaining to commit on its basis, under the estimate on any other or none, an unknown basis being the remaining [US-4650]", () => {
    const at = (leaf: string, query: string) =>
      steps(`/projects/${PROJECT}/revisions/${REVISION}/${leaf}${query}`).slice(2);
    expect(at("workload", "?basis=current_remaining")).toEqual([
      {
        kind: "label",
        label: "functions.remaining",
        href: `/projects/${PROJECT}/revisions/${REVISION}/remaining`,
      },
      { kind: "label", label: "functions.workload" },
    ]);
    expect(at("spending", "?basis=xyz")[0]).toMatchObject({ label: "functions.remaining" });
    for (const query of ["?basis=reference_budget", "?basis=marked_remaining"]) {
      expect(at("workload", query)[0]).toMatchObject({ label: "functions.estimate" });
    }
    // An address with no basis is read as the screen reads it: on the remaining.
    expect(at("workload", "")[0]).toMatchObject({ label: "functions.remaining" });
    // A leaf of the remaining that is no link keeps its function whatever the basis.
    expect(at("kanban", "?basis=reference_budget")[0]).toMatchObject({
      label: "functions.remaining",
    });
  });

  it("sits the page of a project and of a revision, which are no function, in the list of projects", () => {
    const projects = { kind: "label", label: "functionGroups.projectList", href: "/" };
    expect(steps(`/projects/${PROJECT}`)).toEqual([
      projects,
      { kind: "project", projectId: PROJECT },
    ]);
    expect(steps(`/projects/${PROJECT}/revisions/${REVISION}`)).toEqual([
      projects,
      {
        kind: "project",
        projectId: PROJECT,
        href: `/projects/${PROJECT}?revision_id=${REVISION}`,
      },
      { kind: "label", label: "breadcrumbs.revision" },
    ]);
  });

  it("sits the settings of the actual costs, a function of the settings block, directly in the block, the correspondence being their section [WF-REF-0190-A, WF-INTF-0020-A]", () => {
    expect(steps("/reference/costs/actual-cost-mapping")).toEqual([
      { kind: "label", label: "functionGroups.applicationSettings" },
      { kind: "label", label: "functions.actualCostSettings" },
    ]);
  });

  it("sits the imports and exports after the planning, whose leaf they are", () => {
    expect(steps(`/projects/${PROJECT}/revisions/${REVISION}/exchanges?import=i`)).toEqual([
      { kind: "label", label: "functionGroups.projectList", href: "/" },
      {
        kind: "project",
        projectId: PROJECT,
        href: `/projects/${PROJECT}?revision_id=${REVISION}`,
      },
      {
        kind: "label",
        label: "functions.planning",
        href: `/projects/${PROJECT}/revisions/${REVISION}/planning`,
      },
      { kind: "label", label: "functions.exchanges" },
    ]);
  });

  it("names the planning without a link to a costing engineer who does not read it, on the imports and exports (#521)", () => {
    const exchanges = `/projects/${PROJECT}/revisions/${REVISION}/exchanges`;
    expect(steps(exchanges, "me_estimator")[2]).toEqual({
      kind: "label",
      label: "functions.planning",
    });
    // The workload, a leaf of the estimate the estimator reads: its function is a link.
    expect(
      steps(
        `/projects/${PROJECT}/revisions/${REVISION}/workload?basis=reference_budget`,
        "me_estimator",
      )[2],
    ).toEqual({
      kind: "label",
      label: "functions.estimate",
      href: `/projects/${PROJECT}/revisions/${REVISION}/estimate`,
    });
  });

  it("sits a function of a project whose address names none in its block alone", () => {
    expect(steps("/projects/a.b/lifecycle")).toEqual([
      { kind: "label", label: "functionGroups.projectList" },
      { kind: "label", label: "functions.lifecycle" },
    ]);
  });

  it("sits the pages of the account in the account", () => {
    expect(steps("/account")).toEqual([{ kind: "label", label: "accountMenu.account" }]);
    expect(steps("/account/avatar")).toEqual([
      { kind: "label", label: "accountMenu.account", href: "/account" },
      { kind: "label", label: "accountMenu.avatar" },
    ]);
  });

  it("has no step for an address that leads nowhere", () => {
    expect(steps("/admin/nobody")).toEqual([]);
    expect(steps("/account/nobody")).toEqual([]);
  });
});

describe("the pages of the account", () => {
  it("are found by their route, and by it alone", () => {
    for (const entry of ACCOUNT_PAGES) {
      expect(findAccountPage(entry.route)).toBe(entry);
    }
    expect(findAccountPage("/account/")).toBeUndefined();
  });
});
