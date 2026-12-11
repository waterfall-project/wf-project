// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { Revision } from "@/components/context/read-only";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeAnswers, fakeClient } from "@/test/fixtures";

import { portfolioExportView, projectBreakdownExportView } from "./breakdown-export";
import { ExportMenu } from "./export-menu";

// The button « Exporter » of the three monthly breakdown tables (US-4270), on the server of Next as
// far as the request needs it.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), prefetch: vi.fn() }),
  usePathname: () => window.location.pathname,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const PROJECT_EXPORT = "POST /projects/{project_id}/exports";
const PORTFOLIO_EXPORT = "POST /portfolio/exports";
const MARKED = "01926f3a-7c00-7000-8000-000000000103";
const NODE = "01926f3a-7c00-7000-8000-000000000301";
const SHOWN = window.location.href;

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers) {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** The menu of a view, in the shell of the tasks. */
function open(menu: ReturnType<typeof portfolioExportView>["menu"]) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <TaskTracker>
        <ExportMenu {...menu} />
      </TaskTracker>
    </NextIntlClientProvider>,
  );
}

beforeEach(() => {
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/projects/p/revisions/r/spending");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", SHOWN);
});

describe("the button « Exporter » of a monthly breakdown table [US-4270]", () => {
  it("asks the detail of the spending projection with the reading the screen holds, on the marked revision of its basis [WF-IHM-0130-A]", async () => {
    const client = serve({ [PROJECT_EXPORT]: { example: "task_export_queued", status: 202 } });
    const view = projectBreakdownExportView(example("revision") as Revision, "spending_detail", {
      basis: "marked_remaining",
      markedRevision: MARKED,
      paymentDelays: true,
      subproject: "unassigned",
    });
    if (view === undefined) {
      throw new Error("no export listed");
    }
    open(view.menu);
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      CATALOGUES.fr.enums.ExportKind.spending_detail,
    ]);
    await userEvent.click(screen.getByRole("menuitem"));
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        {
          kind: "spending_detail",
          revision_id: MARKED,
          reading: { basis: "marked_remaining", payment_delays: true, subproject_id: "unassigned" },
        },
      ]);
    });
  });

  it("asks the detail of the workload of a project with its basis and its node of organisation [WF-IHM-0130-A]", async () => {
    const client = serve({ [PROJECT_EXPORT]: { example: "task_export_queued", status: 202 } });
    const revision = example("revision") as Revision;
    const view = projectBreakdownExportView(revision, "workload_detail", {
      basis: "current_remaining",
      orgNode: NODE,
    });
    if (view === undefined) {
      throw new Error("no export listed");
    }
    open(view.menu);
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem"));
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        {
          kind: "workload_detail",
          revision_id: revision.revision_id,
          reading: { basis: "current_remaining", org_node_id: NODE },
        },
      ]);
    });
  });

  it("asks the detail of the aggregated workload of the portfolio, which has no revision, with the parameters of its view [WF-IHM-0130-A]", async () => {
    const client = serve({
      [PORTFOLIO_EXPORT]: { example: "task_portfolio_export_queued", status: 202 },
    });
    const request = {
      states: ["in_progress", "pricing"],
      as_of: "2026-05-31",
      org_node_id: NODE,
      horizon_months: 12,
      under_load_threshold: "0.3",
    } as const;
    open(portfolioExportView({ ...request, states: [...request.states] }).menu);
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      CATALOGUES.fr.enums.ExportKind.portfolio_workload_detail,
    ]);
    await userEvent.click(screen.getByRole("menuitem"));
    await waitFor(() => {
      expect(client.calls.map((call) => [call.route, call.body])).toEqual([
        [PORTFOLIO_EXPORT, { ...request, kind: "portfolio_workload_detail" }],
      ]);
    });
  });

  it("is offered to whoever the revision lists the export to, and to no one else [WF-IHM-0090]", () => {
    const revision = structuredClone(example("revision") as Revision);
    const unlisted = {
      ...revision,
      available_commands: revision.available_commands.filter(
        (command) => command.command !== "export_estimate",
      ),
    };
    expect(
      projectBreakdownExportView(unlisted, "spending_detail", { basis: "current_remaining" }),
    ).toBeUndefined();
    expect(
      projectBreakdownExportView(undefined, "workload_detail", { basis: "current_remaining" }),
    ).toBeUndefined();
  });
});
