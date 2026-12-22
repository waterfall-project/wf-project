// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Revision } from "@/components/context/read-only";
import { EndCards } from "@/components/tasks/end-cards";
import { POLL_INTERVAL } from "@/components/tasks/task-entry";
import { TaskPanel, TasksButton, TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { heldFrames } from "@/test/download-frames";
import { expectAccessible } from "@/test/axe";
import { example, type FakeAnswers, fakeClient } from "@/test/fixtures";

import { exportMenuView } from "./exchanges-link";
import { ExportMenu } from "./export-menu";

// The button « Exporter » of a grid (US-4260), on the server of Next as far as the export needs it.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn(), prefetch: vi.fn() }),
  usePathname: () => window.location.pathname,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const STRUCTURE = "01926f3a-7c00-7000-8000-000000000201";
const EXPORT = "POST /projects/{project_id}/exports";
const TASK = "GET /tasks/{task_id}";
const ESTIMATE = "Exporter : Devis";
const SHOWN = window.location.href;

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers) {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

type StructureKind = components["schemas"]["StructureKind"];
type Nature = "ms_project_schedule" | "estimate";

/** The shell around the menu of a nature on a revision. */
function shell(kind: Nature, revision: Revision | undefined, structureKind?: StructureKind) {
  const view = exportMenuView(revision, kind, STRUCTURE, structureKind);
  if (view === undefined) {
    throw new Error("no export listed");
  }
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <TaskTracker>
        <TasksButton />
        <TaskPanel />
        <ExportMenu {...view.menu} />
        <EndCards />
      </TaskTracker>
    </NextIntlClientProvider>
  );
}

/** The menu of a nature on a revision, in the shell. */
function open(kind: Nature, revision: Revision | undefined, structureKind?: StructureKind) {
  return render(shell(kind, revision, structureKind));
}

/** The revision, its export of the estimate listed unavailable for a condition. */
function lacking(): Revision {
  const revision = structuredClone(example("revision") as Revision);
  for (const command of revision.available_commands) {
    if (command.command === "export_estimate") {
      command.is_available = false;
      command.missing_conditions = ["revision_marked"];
    }
  }
  return revision;
}

let frames: readonly HTMLIFrameElement[] = [];

beforeEach(() => {
  frames = heldFrames();
  vi.useFakeTimers({ shouldAdvanceTime: true });
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/projects/p/revisions/r/estimate");
});

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", SHOWN);
  vi.useRealTimers();
});

describe("the button « Exporter » of a grid [US-4260]", () => {
  it("offers in its menu the formats the service lists for the grid, and asks the one chosen for the structure read", async () => {
    const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
    open("ms_project_schedule", example("revision") as Revision);
    const trigger = screen.getByRole("button", { name: "Exporter" });
    expect(trigger).toHaveAttribute("aria-haspopup", "menu");
    await userEvent.click(trigger);
    expect(screen.getAllByRole("menuitem")).toHaveLength(2);
    const items = screen.getAllByRole("menuitem").map((item) => item.textContent);
    expect(items).toEqual([
      CATALOGUES.fr.enums.ExportKind.ms_project_schedule,
      CATALOGUES.fr.enums.ExportKind.task_tree_image,
    ]);
    await expectAccessible(document.body);
    await userEvent.click(screen.getByRole("menuitem", { name: /MS Project/ }));
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        { kind: "ms_project_schedule", revision_id: REVISION, structure_id: STRUCTURE },
      ]);
    });
  });

  it("waits, saying so, until the task ends, and downloads the file by itself once it has succeeded", async () => {
    const client = serve({
      [EXPORT]: { example: "task_export_queued", status: 202 },
      [TASK]: "task_export_succeeded",
    });
    open("estimate", example("revision") as Revision);
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: ESTIMATE })).toHaveAttribute("aria-busy", "true");
    });
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL));
    await waitFor(() => {
      expect(client.calls.some((call) => call.route === TASK)).toBe(true);
    });
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL));
    await waitFor(() => {
      expect(frames).toHaveLength(1);
    });
    expect(frames[0]?.getAttribute("src")).toContain("/result");
  });

  it("tells a refusal on the spot, under the button", async () => {
    serve({ [EXPORT]: { problem: { code: "PERMISSION_MISSING", status: 403 } } });
    open("estimate", example("revision") as Revision);
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      CATALOGUES.fr.errors.PERMISSION_MISSING,
    );
  });

  it("is offered on a revision marked, which lists its exports", () => {
    serve({});
    open("estimate", example("revision_marked") as Revision);
    expect(screen.getByRole("button", { name: ESTIMATE })).toBeVisible();
  });

  it("says what an export lacks when it is listed unavailable, and asks nothing", async () => {
    const client = serve({});
    open("estimate", lacking());
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(await screen.findByRole("alert")).toHaveTextContent("révision marquée");
    expect(client.calls).toEqual([]);
    await expectAccessible(document.body);
  });

  it("dismisses the lack it told, and drops it when the page read anew lists the format available", async () => {
    serve({});
    const { rerender } = open("estimate", lacking());
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(await screen.findByRole("alert")).toHaveTextContent("révision marquée");
    await userEvent.click(screen.getByRole("button", { name: CATALOGUES.fr.outcome.dismiss }));
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(await screen.findByRole("alert")).toBeVisible();
    rerender(shell("estimate", example("revision") as Revision));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("does not open while an export is awaited, the button saying it is inert", async () => {
    const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
    open("ms_project_schedule", example("revision") as Revision);
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem", { name: /MS Project/ }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Exporter" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
    });
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    expect(screen.queryByRole("menuitem")).toBeNull();
    expect(client.calls).toHaveLength(1);
  });
});

describe("the button « Exporter » of one format asks it without a menu [US-4660]", () => {
  it("asks the only format on the press, names it for the screen reader and in its tooltip [US-4660]", async () => {
    const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
    open("estimate", example("revision") as Revision);
    const button = screen.getByRole("button", { name: ESTIMATE });
    expect(screen.queryByRole("button", { name: "Exporter" })).toBeNull();
    expect(button).not.toHaveAttribute("aria-haspopup");
    await userEvent.hover(button);
    expect(await screen.findByRole("tooltip")).toHaveTextContent("Demande le fichier « Devis »");
    await userEvent.click(button);
    expect(screen.queryByRole("menuitem")).toBeNull();
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        { kind: "estimate", revision_id: REVISION, structure_id: STRUCTURE },
      ]);
    });
    await expectAccessible(document.body);
  });

  it("keeps its wheel while the export is awaited, and asks nothing twice [US-4660]", async () => {
    const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
    open("estimate", example("revision") as Revision);
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: ESTIMATE })).toHaveAttribute("aria-busy", "true");
    });
    expect(document.querySelector("[data-waiting]")).not.toBeNull();
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(client.calls).toHaveLength(1);
  });

  it("says under the button, at the press, what the only format lacks, and asks nothing [US-4660] [WF-IHM-0090]", async () => {
    const client = serve({});
    open("estimate", lacking());
    await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
    expect(await screen.findByRole("alert")).toHaveTextContent("révision marquée");
    expect(client.calls).toEqual([]);
  });
});

describe("the button « Exporter » of the grid of an amendment offers the estimate whole or filtered [US-4950]", () => {
  const WHOLE = "Devis — tout le projet avec l’avenant";
  const CHANGES = "Devis — ce que l’avenant change";

  it("offers two entries in a menu, and asks the whole export without the option [US-4950] [WF-INTF-0110-A]", async () => {
    const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
    open("estimate", example("revision") as Revision, "amendment");
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    expect(screen.getAllByRole("menuitem").map((item) => item.textContent)).toEqual([
      WHOLE,
      CHANGES,
    ]);
    await expectAccessible(document.body);
    await userEvent.click(screen.getByRole("menuitem", { name: WHOLE }));
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        { kind: "estimate", revision_id: REVISION, structure_id: STRUCTURE },
      ]);
    });
  });

  it("asks what the amendment changes with `filtered`, as the same background export [US-4950] [WF-INTF-0110-A]", async () => {
    const client = serve({
      [EXPORT]: { example: "task_export_queued", status: 202 },
      [TASK]: "task_export_succeeded",
    });
    open("estimate", example("revision") as Revision, "amendment");
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem", { name: CHANGES }));
    await waitFor(() => {
      expect(client.calls.map((call) => call.body)).toEqual([
        { kind: "estimate", revision_id: REVISION, structure_id: STRUCTURE, filtered: true },
      ]);
    });
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Exporter" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
    });
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL * 2));
    await waitFor(() => {
      expect(frames).toHaveLength(1);
    });
    const end = await screen.findByRole("log");
    expect(within(end).getByText(`Tâche terminée : Export « ${CHANGES} ».`)).toBeInTheDocument();
  });

  it("keeps the subject « Devis » on the card of the whole entry [US-4950] [WF-INTF-0110-A]", async () => {
    serve({
      [EXPORT]: { example: "task_export_queued", status: 202 },
      [TASK]: "task_export_succeeded",
    });
    open("estimate", example("revision") as Revision, "amendment");
    await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
    await userEvent.click(screen.getByRole("menuitem", { name: WHOLE }));
    await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL * 2));
    const end = await screen.findByRole("log");
    expect(within(end).getByText("Tâche terminée : Export « Devis ».")).toBeInTheDocument();
  });

  it("tells, for each entry, what the unavailable export lacks, and asks nothing [US-4950] [WF-IHM-0090]", async () => {
    const client = serve({});
    open("estimate", lacking(), "amendment");
    for (const name of [CHANGES, WHOLE]) {
      await userEvent.click(screen.getByRole("button", { name: "Exporter" }));
      await userEvent.click(screen.getByRole("menuitem", { name }));
      expect(await screen.findByRole("alert")).toHaveTextContent("révision marquée");
    }
    expect(client.calls).toEqual([]);
  });

  it("keeps the one entry, with no menu and no option, on the main structure and on a risk [US-4950]", async () => {
    for (const structureKind of ["main", "risk"] as const) {
      const client = serve({ [EXPORT]: { example: "task_export_queued", status: 202 } });
      const { unmount } = open("estimate", example("revision") as Revision, structureKind);
      expect(screen.queryByRole("button", { name: "Exporter" })).toBeNull();
      await userEvent.click(screen.getByRole("button", { name: ESTIMATE }));
      await waitFor(() => {
        expect(client.calls.map((call) => call.body)).toEqual([
          { kind: "estimate", revision_id: REVISION, structure_id: STRUCTURE },
        ]);
      });
      unmount();
      window.sessionStorage.clear();
    }
  });
});
