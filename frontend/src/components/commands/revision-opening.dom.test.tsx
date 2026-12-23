// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The opening of the current revision from the card of the history (`CreateRevisionCommand`): a
 * background task since EP-45 (`revision_open`, US-4910), which the command hands to the tracker of
 * the shell, waits for, and whose revision it opens once it has succeeded.
 */
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Project } from "@/components/context/reading";
import { RevisionHistory, revisionCreation } from "@/components/revisions/revision-history";
import { STORAGE_KEY, type KeptTask } from "@/components/tasks/storage";
import { POLL_INTERVAL } from "@/components/tasks/task-entry";
import { TaskPanel, TasksButton, TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectCommandRule } from "@/test/command-rule";
import { rejectingReading } from "@/test/rejecting-reading";
import { example, type FakeAnswers, type FakeClient, fakeClient, held } from "@/test/fixtures";
import { closeTasks, tasksRegion } from "@/test/task-panel";
import type { ProjectContext } from "@/navigation/context";

// The server of Next, as far as the command needs it: the fake back behind serverClient, and the
// router that leads the screen.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
const router = vi.hoisted(() => ({ refresh: vi.fn(), push: vi.fn(), replace: vi.fn() }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/revisions",
  useSearchParams: () => new URLSearchParams(),
}));

type Problem = components["schemas"]["Problem"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const CONTEXT: ProjectContext = {
  projectId: PROJECT,
  revisionId: "01926f3a-7c00-7000-8000-000000000102",
  revisionInPath: true,
  parameters: new URLSearchParams(),
};
const CREATED = "01926f3a-7c00-7000-8000-000000000103";
const REVISIONS = `/projects/${PROJECT}/revisions`;
const CREATE = "POST /projects/{project_id}/revisions";
const READ = "GET /projects/{project_id}/revisions/{revision_id}";
const TASK = "GET /tasks/{task_id}";
const RESULT = "GET /tasks/{task_id}/result";
const OPEN_COMMAND = "Ouvrir une révision en cours";

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** Render, in French, what a screen of the revisions shows. */
function show(children: ReactNode) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      <main>{children}</main>
    </NextIntlClientProvider>,
  );
}

/** The card of the history, whose principal command opens the current revision of the project. */
function opening(project = "project") {
  return (
    <RevisionHistory
      revisions={[]}
      context={CONTEXT}
      projectLockVersion={3}
      hasActivities={false}
      permissions={[]}
      creation={revisionCreation(example(project) as Project)}
    />
  );
}

/** Press the command of the opening, then the confirmation its form asks. */
async function openRevision() {
  await userEvent.click(screen.getByRole("button", { name: OPEN_COMMAND }));
  await userEvent.click(screen.getByRole("button", { name: "Ouvrir la révision" }));
}

/** The refusal (409) of an example of the contract, as the fake back answers it. */
function refused(name: string) {
  return { problem: { ...(example(name) as Problem), status: 409 as const } };
}

/** The calls the fake back received for an operation, their bodies. */
function bodies(client: FakeClient, route: string): unknown[] {
  return client.calls.filter((call) => call.route === route).map((call) => call.body);
}

/** Let the time of one read of a task go by. */
async function tick() {
  await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL));
}

beforeEach(() => {
  router.push.mockClear();
  router.refresh.mockReset();
  router.replace.mockClear();
  server.client = undefined;
});

describe("the opening of the current revision", () => {
  /** The card of the history, in the shell that follows the tasks. */
  function followed(project = "project_without_current_revision") {
    return (
      <TaskTracker>
        <TasksButton />
        <TaskPanel />
        {opening(project)}
      </TaskTracker>
    );
  }

  /** The command of the opening, as the card of the history offers it. */
  function openCommand(): HTMLElement {
    return screen.getByRole("button", { name: OPEN_COMMAND });
  }

  /** Expect the command to wait, inert and saying so. */
  function expectWaiting(command: HTMLElement) {
    expect(command).toHaveAttribute("aria-busy", "true");
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command.querySelector("[data-waiting]")).not.toBeNull();
  }

  /** Expect the command given back. */
  function expectGivenBack(command: HTMLElement) {
    expect(command).not.toHaveAttribute("aria-busy", "true");
    expect(command).not.toHaveAttribute("aria-disabled");
    expect(command.querySelector("[data-waiting]")).toBeNull();
  }

  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    window.sessionStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("is offered as the project lists it, hands the opening to the worker and leads to the revision its task opened, read where the task designates it [WF-REV-0010-A] [US-4910]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: ["task_open_running", "task_open_succeeded"],
      [READ]: "revision_created",
    });
    show(followed());
    // The principal command of the card of the history, filled; the others outlined
    // (WF-IHM-0090-A).
    expectCommandRule(document.body);
    await openRevision();

    expect(bodies(client, CREATE)).toEqual([{ apply_rate_update: false }]);
    // The request answers the task at once: nothing is led to before the task has succeeded.
    expect(router.push).not.toHaveBeenCalled();
    await tick();
    expect(router.push).not.toHaveBeenCalled();
    await tick();
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(`${REVISIONS}?revision_id=${CREATED}`);
    });
    // The revision is read by `getRevision`, at the address the result of the task designates.
    const read = client.calls.find((call) => call.route === READ);
    expect(read?.path).toBe(
      "/projects/01926f3a-7c00-7000-8000-000000000003/revisions/01926f3a-7c00-7000-8000-000000000103",
    );
    expect(client.calls.map((call) => call.route)).not.toContain(RESULT);
  });

  it("gives the command back and tells the failure when the action that reads the revision opened is rejected [WF-ARC-0090-A] [US-4910]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_open_succeeded",
      [READ]: "revision_created",
    });
    server.client = rejectingReading(client);
    show(followed());
    await openRevision();
    await tick();
    expect(await screen.findByRole("alert")).toHaveTextContent(/injoignable/);
    expect(router.push).not.toHaveBeenCalled();
    expectGivenBack(openCommand());
  });

  it("gives the command back and tells it when the task succeeded designates no revision [WF-ARC-0090-A] [US-4910]", async () => {
    serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_succeeded",
    });
    show(followed());
    await openRevision();
    await tick();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      CATALOGUES.fr.revisionCommands.openedNoResult,
    );
    expect(router.push).not.toHaveBeenCalled();
    expectGivenBack(openCommand());
  });

  it("takes the alert of an opening without result away when the notice is dismissed by the keyboard, and gives the focus back to the command [WF-ARC-0090-A]", async () => {
    serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_succeeded",
    });
    show(followed());
    await openRevision();
    await tick();
    (await screen.findByRole("button", { name: "Fermer l’avis" })).focus();
    await userEvent.keyboard("{Enter}");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(openCommand()).toHaveFocus();
  });

  it("takes the alert of an opening without result away when the command is run again [WF-ARC-0090-A]", async () => {
    serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_succeeded",
    });
    show(followed());
    await openRevision();
    await tick();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      CATALOGUES.fr.revisionCommands.openedNoResult,
    );
    await openRevision();
    expect(screen.queryByText(CATALOGUES.fr.revisionCommands.openedNoResult)).toBeNull();
  });

  it("tells the refusal of the reading of the revision opened (404), leads nowhere and gives the command back [WF-ARC-0090-A] [US-4910]", async () => {
    serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_open_succeeded",
      [READ]: {
        problem: {
          code: "NOT_FOUND" as const,
          status: 404 as const,
          correlation_id: "01926f3a-7c00-7000-8000-000000001773",
        },
      },
    });
    show(followed());
    await openRevision();
    await tick();
    expect(await screen.findByRole("alert")).toHaveTextContent(/Introuvable/);
    expect(router.push).not.toHaveBeenCalled();
    expectGivenBack(openCommand());
  });

  it("leads nowhere when the screen is left before the reading of the revision answers [WF-ARC-0090-A] [US-4910]", async () => {
    const release = held();
    const client = fakeClient(
      {
        [CREATE]: { example: "task_open_queued", status: 202 },
        [TASK]: "task_open_succeeded",
        [READ]: "revision_created",
      },
      { hold: (route) => (route === READ ? release.until : undefined) },
    );
    server.client = client;
    const { unmount } = show(followed());
    await openRevision();
    await tick();
    await waitFor(() => {
      expect(client.calls.map((call) => call.route)).toContain(READ);
    });
    unmount();
    release.release();
    await tick();
    expect(router.push).not.toHaveBeenCalled();
  });

  it("only waits when it is found running at mount: it follows nothing, and leads to no revision at the end of the task [WF-IHM-0080-A] [US-4910]", async () => {
    const kept: KeptTask[] = [
      {
        key: "01926f3a-7c00-7000-8000-000000000931",
        task_id: "01926f3a-7c00-7000-8000-000000000931",
        kind: "revision_open",
        status: "running",
        subject: "Projet",
        aim: `revision_open/${PROJECT}`,
      },
    ];
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(kept));
    const client = serve({ [TASK]: ["task_open_running", "task_open_succeeded"] });
    show(followed());
    await waitFor(() => {
      expectWaiting(openCommand());
    });
    await tick();
    await tick();
    await waitFor(() => {
      expectGivenBack(openCommand());
    });
    expect(router.push).not.toHaveBeenCalled();
    expect(client.calls.map((call) => call.route)).not.toContain(READ);
    // Nothing went wrong: the end of a task it only waited for tells no failure.
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("asks no description: the dialogue keeps its confirmation, and sends none [US-4220]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_open_running",
    });
    show(followed());
    await userEvent.click(openCommand());
    const form = screen.getByRole("form", { name: OPEN_COMMAND });
    expect(within(form).queryByRole("textbox")).toBeNull();
    expect(within(form).queryByText(/Description de la révision/)).toBeNull();
    expect(form).toHaveTextContent("Sa description s’écrit au marquage");
    await userEvent.click(within(form).getByRole("button", { name: "Ouvrir la révision" }));
    expect(bodies(client, CREATE)).toEqual([{ apply_rate_update: false }]);
  });

  it("waits while its task runs, the same way as a command that starts a task, opens no second revision on a second press, and is given back at its end [WF-IHM-0080-A] [WF-ARC-0090-A] [US-4910]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: ["task_open_running", "task_open_succeeded"],
      [READ]: "revision_created",
    });
    show(followed());
    await openRevision();
    // The form is closed once the request has answered: the task runs, and the command waits.
    await waitFor(() => {
      expect(screen.queryByRole("form", { name: OPEN_COMMAND })).toBeNull();
    });
    expectWaiting(openCommand());
    await userEvent.click(openCommand());
    expect(screen.queryByRole("form", { name: OPEN_COMMAND })).toBeNull();
    expect(bodies(client, CREATE)).toHaveLength(1);
    // The tracker of the shell follows it, by its kind.
    expect(tasksRegion()).toHaveTextContent("Ouverture d’une révision");
    closeTasks();
    await tick();
    await tick();
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(`${REVISIONS}?revision_id=${CREATED}`);
    });
    expectGivenBack(openCommand());
    expect(bodies(client, CREATE)).toHaveLength(1);
  });

  it("shows the progress of its task step by step, the revision opening only at the end [WF-ARC-0090-A] [WF-REV-0010-A] [US-4910]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: ["task_open_running", "task_open_succeeded"],
      [READ]: "revision_created",
    });
    show(followed());
    await openRevision();
    // The request answers its task at once, not begun: the bar is there, at its first step.
    const tasks = tasksRegion();
    const queued = within(tasks).getByRole("progressbar", { name: /Ouverture d’une révision/ });
    expect(queued).toBeVisible();
    expect(queued).toHaveAttribute("aria-valuenow", "0");
    // One read later the task has moved by a step: the bar reads its progress, the task is running.
    await tick();
    const progress = within(tasksRegion()).getByRole("progressbar", {
      name: /Ouverture d’une révision/,
    });
    expect(progress).toHaveAttribute("aria-valuenow", "40");
    expect(within(tasksRegion()).getByText("En cours")).toBeVisible();
    // The revision is not opened yet while it runs.
    closeTasks();
    expect(router.push).not.toHaveBeenCalled();
    expect(client.calls.map((call) => call.route)).not.toContain(READ);
    await tick();
    expect(screen.getByRole("log").textContent).toContain("Tâche terminée");
    await waitFor(() => {
      expect(router.push).toHaveBeenCalledWith(`${REVISIONS}?revision_id=${CREATED}`);
    });
    expect(within(tasksRegion()).queryByRole("progressbar")).toBeNull();
  });

  it("tells the failure of its task with its code, leads nowhere, and gives the command back to ask the opening again [WF-ARC-0090-A] [US-4910]", async () => {
    const client = serve({
      [CREATE]: { example: "task_open_queued", status: 202 },
      [TASK]: "task_open_horizon_exceeded",
    });
    show(followed());
    await openRevision();
    await tick();
    await waitFor(() => {
      expect(tasksRegion()).toHaveTextContent(CATALOGUES.fr.errors.PROJECT_HORIZON_EXCEEDED);
    });
    expect(within(tasksRegion()).getByText("Échouée")).toBeVisible();
    closeTasks();
    expect(router.push).not.toHaveBeenCalled();
    expect(client.calls.map((call) => call.route)).not.toContain(READ);
    // Given back: the opening is asked again from the command.
    expectGivenBack(openCommand());
    await openRevision();
    expect(bodies(client, CREATE)).toHaveLength(2);
  });

  it("gives its button back once the server refused the opening, to ask it again [WF-IHM-0080-A] (#3103)", async () => {
    // A refusal gives the button back at once.
    const client = serve({
      [CREATE]: [
        {
          problem: {
            code: "STATE_FORBIDS_OPERATION" as const,
            status: 409 as const,
            params: { missing_condition: "no_current_revision" },
          },
        },
        { example: "task_open_queued", status: 202 },
      ],
      [TASK]: "task_open_running",
    });
    show(followed());
    await userEvent.click(openCommand());
    const create = screen.getByRole("button", { name: "Ouvrir la révision" });
    await userEvent.click(create);
    await screen.findByRole("alert");
    expect(create).toHaveAttribute("aria-busy", "false");
    expect(create).not.toHaveAttribute("aria-disabled");
    await userEvent.click(create);
    expect(bodies(client, CREATE)).toHaveLength(2);
  });

  it("is refused while a revision is current: unavailable, naming its condition, and nothing is asked [WF-REV-0010-A]", async () => {
    const client = serve({});
    show(opening());
    const create = screen.getByRole("button", { name: "Ouvrir une révision en cours" });
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAccessibleDescription(/^Condition non remplie\s: /);
    await userEvent.click(create);
    expect(client.calls).toHaveLength(0);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("tells the refusal of a second current revision the server opposes anyway [WF-REV-0010-A]", async () => {
    serve({
      [CREATE]: {
        problem: {
          code: "STATE_FORBIDS_OPERATION" as const,
          status: 409 as const,
          params: { missing_condition: "no_current_revision" },
        },
      },
    });
    show(opening("project_without_current_revision"));
    await openRevision();
    expect((await screen.findByRole("alert")).textContent).toContain("aucune révision en cours");
    expect(router.push).not.toHaveBeenCalled();
  });

  it("tells the refusal of an opening while a task of the project runs, naming the condition, and queues nothing [WF-REV-0010-A] [US-4910]", async () => {
    serve({ [CREATE]: refused("revision_create_background_running") });
    show(opening("project_without_current_revision"));
    await openRevision();
    expect((await screen.findByRole("alert")).textContent).toContain(
      CATALOGUES.fr.enums.CommandCondition.no_background_task_running,
    );
    expect(router.push).not.toHaveBeenCalled();
  });
});
