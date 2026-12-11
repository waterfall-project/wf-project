// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type Problem,
} from "@/test/fixtures";
import { roomForCharts } from "@/test/chart-room";

import SpendingPage from "./page";

// The button « Exporter » of the spending projection, as the page wires it from its address
// (US-4270, WF-IHM-0130-A): the fake back receives the request the click sends.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/headers", () => ({
  headers: () => Promise.resolve(new Headers({ "accept-language": "fr-FR" })),
}));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: () => undefined, refresh: () => undefined, prefetch: () => undefined }),
  usePathname: () => window.location.pathname,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const MARKED = "01926f3a-7c00-7000-8000-000000000101";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const SPENDING_ROUTE = "GET /projects/{project_id}/spending";
const PROJECT_EXPORT = "POST /projects/{project_id}/exports";

const SHOWN = window.location.href;
let client: FakeClient;

/** Serve the fake back with its usual answers, those given taking the place of the usual. */
function serve(more: FakeAnswers = {}) {
  client = fakeClient({
    "GET /me": "me",
    "GET /projects/{project_id}": "project",
    "GET /projects/{project_id}/subprojects": "subprojects",
    "GET /projects/{project_id}/revisions/{revision_id}": "revision",
    [SPENDING_ROUTE]: "spending",
    "GET /projects/{project_id}/revisions": "revisions_marked",
    [PROJECT_EXPORT]: { example: "task_export_queued", status: 202 },
    ...more,
  });
  server.client = client;
}

/** The bodies of the exports the fake back received. */
function exported() {
  return client.calls.filter((call) => call.route === PROJECT_EXPORT).map((call) => call.body);
}

/** Show the page at the address given, in the shell of the tasks. */
async function show(search: Record<string, string> = {}) {
  const page = await SpendingPage({
    params: Promise.resolve({ projectId: PROJECT, revisionId: REVISION }),
    searchParams: Promise.resolve(search),
  });
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <TaskTracker>{page}</TaskTracker>
    </NextIntlClientProvider>,
  );
}

roomForCharts();

beforeEach(() => {
  window.sessionStorage.clear();
});

afterEach(() => {
  window.history.replaceState(null, "", SHOWN);
});

describe("the button « Exporter » of the spending projection [US-4270]", () => {
  it("asks the detail on the reading the address holds: marked revision, date of payment, sub-project [WF-IHM-0130-A]", async () => {
    serve({ [SPENDING_ROUTE]: "spending_marked_remaining" });
    await show({
      basis: "marked_remaining",
      spending_revision: MARKED,
      payment_delays: "true",
      subproject_id: SUBPROJECT,
    });
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem"));
    await waitFor(() => {
      expect(exported()).toEqual([
        {
          kind: "spending_detail",
          revision_id: MARKED,
          reading: { basis: "marked_remaining", payment_delays: true, subproject_id: SUBPROJECT },
        },
      ]);
    });
  });

  it("asks the remaining of the revision under way, with no date of payment nor sub-project, by default [WF-IHM-0130-A]", async () => {
    serve();
    await show();
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem"));
    await waitFor(() => {
      expect(exported()).toEqual([
        { kind: "spending_detail", revision_id: REVISION, reading: { basis: "current_remaining" } },
      ]);
    });
  });

  it("has no button when the projection is refused to the caller [WF-IHM-0130-A]", async () => {
    serve({
      [SPENDING_ROUTE]: { problem: example("spending_no_reference") as Problem & { status: 409 } },
    });
    await show({ basis: "reference_budget" });
    expect(screen.queryByRole("button", { name: "Exporter" })).toBeNull();
  });

  it("has no button when the revision does not list the export to the caller [WF-IHM-0090]", async () => {
    const revision = structuredClone(
      example("revision") as { available_commands: { command: string }[] },
    );
    revision.available_commands = revision.available_commands.filter(
      (command) => command.command !== "export_estimate",
    );
    // The example of the contract, without the command: the contract types no JSON body to give.
    serve({
      "GET /projects/{project_id}/revisions/{revision_id}": {
        body: JSON.stringify(revision),
        type: "application/json",
        status: 200,
      },
    } as unknown as FakeAnswers);
    await show();
    expect(screen.queryByRole("button", { name: "Exporter" })).toBeNull();
  });
});
