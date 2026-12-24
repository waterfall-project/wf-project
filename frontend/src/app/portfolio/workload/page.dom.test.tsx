// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { type FakeClient, fakeClient } from "@/test/fixtures";
import { roomForCharts } from "@/test/chart-room";

import PortfolioWorkloadPage from "./page";

// The button « Exporter » of the aggregated workload, as the page wires it from its address:
// the fake back receives the request the click sends.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({
  serverClient: () => server.client,
  isMockAuthentication: () => false,
}));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined, prefetch: () => undefined }),
  usePathname: () => "/portfolio/workload",
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const NODE = "01926f3a-7c00-7000-8000-000000000470";
const PORTFOLIO_EXPORT = "POST /portfolio/exports";

const SHOWN = window.location.href;
let client: FakeClient;

roomForCharts();

beforeEach(() => {
  window.sessionStorage.clear();
  client = fakeClient({
    "GET /me": "me",
    "GET /portfolio/workload": "portfolio_workload",
    "GET /reference/org-nodes": "org_nodes",
    [PORTFOLIO_EXPORT]: { example: "task_portfolio_export_queued", status: 202 },
  });
  server.client = client;
});

afterEach(() => {
  window.history.replaceState(null, "", SHOWN);
});

/** Show the page at the address given, in the shell of the tasks. */
async function show(search: Record<string, string> = {}) {
  const page = await PortfolioWorkloadPage({ searchParams: Promise.resolve(search) });
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TaskTracker>{page}</TaskTracker>
    </NextIntlClientProvider>,
  );
}

describe("the button « Exporter » of the aggregated workload of the portfolio", () => {
  it("asks the detail on the perimeter and the horizon of the address, the node and the date included", async () => {
    await show({
      states: "in_progress",
      as_of: "2026-05-31",
      org_node_id: NODE,
      horizon_months: "12",
      under_load_threshold: "0.3",
    });
    await userEvent.click(
      screen.getByRole("button", {
        name: `Exporter : ${CATALOGUES.fr.enums.ExportKind.portfolio_workload_detail}`,
      }),
    );
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PORTFOLIO_EXPORT)).toHaveLength(1);
    });
    const [call] = client.calls.filter((each) => each.route === PORTFOLIO_EXPORT);
    // The horizon and the threshold are those the server retained, read from its answer.
    expect(call?.body).toEqual({
      kind: "portfolio_workload_detail",
      states: ["in_progress"],
      as_of: "2026-05-31",
      org_node_id: NODE,
      horizon_months: 6,
      under_load_threshold: "0.5",
    });
  });

  it("is offered on the default perimeter, which names nothing", async () => {
    await show();
    await userEvent.click(
      screen.getByRole("button", {
        name: `Exporter : ${CATALOGUES.fr.enums.ExportKind.portfolio_workload_detail}`,
      }),
    );
    await waitFor(() => {
      expect(client.calls.filter((call) => call.route === PORTFOLIO_EXPORT)).toHaveLength(1);
    });
    const [call] = client.calls.filter((each) => each.route === PORTFOLIO_EXPORT);
    expect(call?.body).toEqual({
      kind: "portfolio_workload_detail",
      horizon_months: 6,
      under_load_threshold: "0.5",
    });
  });
});
