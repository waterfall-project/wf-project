// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Selection } from "@tiptap/pm/state";
import type { Editor } from "@tiptap/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import type { Revision } from "@/components/context/read-only";
import { AccountMenu } from "@/components/shell/account-menu";
import { POLL_INTERVAL } from "@/components/tasks/task-entry";
import { TaskPanel, TasksButton, TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { atCommit } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  held,
  refusedConnection,
} from "@/test/fixtures";
import { heldLink } from "@/test/held-link";
import { holdReading, Reading, releaseReading } from "@/test/held-reading";
import { closeTasks, tasksRegion } from "@/test/task-panel";

import { RevisionCommands } from "./object-commands";

import type { ProjectContext } from "@/navigation/context";

type Problem = components["schemas"]["Problem"];
type PermissionCode = components["schemas"]["PermissionCode"];

// The server of Next, as far as the marking needs it: the fake back behind serverClient.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
// The router of Next, as far as a notice needs it: the refresh that reads the screen anew.
const router = vi.hoisted(() => ({ refresh: vi.fn() }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/revisions",
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const CONTEXT: ProjectContext = {
  projectId: PROJECT,
  revisionId: REVISION,
  revisionInPath: true,
  parameters: new URLSearchParams(),
};
const MARK = "POST /projects/{project_id}/revisions/{revision_id}/mark";
const TASK = "GET /tasks/{task_id}";
const PREFERENCES = "PATCH /me/preferences";

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/**
 * The commands of a revision of the contract, within the shell that follows the tasks, beside
 * what else the screen offers.
 */
function open(name = "revision", beside?: ReactNode) {
  return render(<Reading>{revisionCommands(name, beside)}</Reading>);
}

/** What `open` renders, within the reading the tests may hold (`held-reading.tsx`). */
function revisionCommands(
  name: string,
  beside?: ReactNode,
  description?: string,
  lastMarked?: { revisionId: string; versionName: string },
  permissions?: PermissionCode[],
  locale: "fr" | "en" = "fr",
) {
  return (
    <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
      <TaskTracker>
        <TasksButton />
        <TaskPanel />
        <main>
          {beside}
          <RevisionCommands
            revision={{
              ...(example(name) as Revision),
              ...(description === undefined ? {} : { description }),
            }}
            context={CONTEXT}
            lastMarked={lastMarked}
            permissions={permissions}
          />
        </main>
      </TaskTracker>
    </NextIntlClientProvider>
  );
}

/** The command of marking. */
function markCommand() {
  return screen.getByRole("button", { name: "Marquer la révision" });
}

/** Open the entry of the version name, type one, and mark. */
async function mark(versionName: string) {
  await userEvent.click(markCommand());
  if (versionName !== "") {
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), versionName);
  }
  await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
}

/**
 * Write a text in the editor of Markdown named so, in one transaction of the writer (happy-dom has
 * no caret to type with); the editor is loaded on demand, so it is waited for.
 */
async function write(name: string, text: string) {
  const field = await screen.findByRole("textbox", { name });
  const { editor } = field as unknown as { editor: Editor };
  act(() => {
    editor.view.dispatch(editor.state.tr.insertText(text, Selection.atEnd(editor.state.doc).from));
  });
}

/** Let the time of one read of the task go by, and the read be answered. */
async function tick() {
  await act(() => vi.advanceTimersByTimeAsync(POLL_INTERVAL));
}

/** The bodies sent to mark the revision. */
function marks(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === MARK).map((call) => call.body);
}

beforeEach(() => {
  router.refresh.mockClear();
  vi.useFakeTimers({ shouldAdvanceTime: true });
  window.sessionStorage.clear();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("the marking of a revision", () => {
  it("leaves the screen usable while a revision is marked, and presents its progress [WF-IHM-0080-A]", async () => {
    // Le marquage d'une révision de dix mille objets laisse l'écran utilisable et présente son
    // avancement. Ten thousand objects mean nothing to the fake back, which answers the
    // example at once: their weight is the worker's. What the screen does of it is the same
    // whatever their number — the hand back as soon as the task is queued, and the progress
    // the API reports as it reads, running then succeeded.
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: ["task_running", "task_succeeded"],
      [PREFERENCES]: "preferences",
    });
    const user = example("me") as components["schemas"]["UserSelf"];
    open("revision", <AccountMenu account={user} language="default" theme="default" />);

    await mark("V2");
    expect(client.calls.find((call) => call.route === MARK)?.path).toBe(
      `/projects/${PROJECT}/revisions/${REVISION}/mark`,
    );
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4 }]);
    // The hand is back at once: the form has closed, the focus is on the command again.
    expect(screen.queryByRole("form", { name: "Marquer la révision" })).toBeNull();
    expect(markCommand()).toHaveFocus();

    const tasks = tasksRegion();
    await tick();
    const progress = within(tasks).getByRole("progressbar", {
      name: "Marquage d’une révision «\u00A0V2\u00A0»",
    });
    expect(progress).toHaveAttribute("aria-valuenow", "40");
    expect(within(tasks).getByText("En cours")).toBeVisible();

    // While the task runs, nothing of the screen is withheld — the panel read closed again —: no
    // dialog, nothing inert or disabled, and the user goes on — here, choosing the language of
    // the interface and applying it, which the server records while the revision is marked.
    closeTasks();
    expect(document.querySelector("[aria-modal], [inert], :disabled")).toBeNull();
    const account = screen.getByRole("button", { name: "Compte de Camille Martin, CM" });
    await userEvent.click(account);
    await userEvent.click(screen.getByRole("menuitem", { name: /^Langue/ }));
    await userEvent.click(await screen.findByRole("menuitemradio", { name: "English" }));
    await waitFor(() => {
      expect(account).toHaveFocus();
    });
    expect(
      client.calls.filter((call) => call.route === PREFERENCES).map((call) => call.body),
    ).toEqual([{ language: "en" }]);
    expect(within(tasksRegion()).getByRole("progressbar")).toHaveAttribute("aria-valuenow", "40");

    await tick();
    expect(screen.getByRole("log").textContent).toBe(
      "Tâche terminée\u00A0: Marquage d’une révision «\u00A0V2\u00A0».",
    );
    expect(within(tasksRegion()).queryByRole("progressbar")).toBeNull();
    expect(client.calls.filter((call) => call.route === TASK)).toHaveLength(2);
  });

  it("keeps the marking pressed inert and saying it waits, until its request then its task have answered, a second press running nothing [WF-IHM-0080-A]", async () => {
    // Le marquage d'une révision de dix mille objets laisse l'écran utilisable et présente son
    // avancement : the button pressed says the marking is under way, where it was pressed (#3103).
    const answer = held();
    const { until } = answer;
    const client = fakeClient(
      {
        [MARK]: { example: "task_mark_queued", status: 202 },
        [TASK]: ["task_running", "task_succeeded"],
      },
      { hold: (route) => (route === MARK ? until : undefined) },
    );
    server.client = client;
    open();
    await userEvent.click(markCommand());
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    const submit = screen.getByRole("button", { name: /^Marquer$/ });
    await userEvent.click(submit);
    // The request under way: the button keeps its name, says it waits, and runs nothing more.
    expect(submit).toHaveAttribute("aria-busy", "true");
    expect(submit).toHaveAttribute("aria-disabled", "true");
    expect(submit.querySelector("[data-waiting]")).not.toBeNull();
    await userEvent.click(submit);
    expect(marks(client)).toHaveLength(1);

    await act(async () => {
      answer.release();
      await until;
    });
    // The task handed over runs: the command waits for it, and opens nothing.
    const command = markCommand();
    await waitFor(() => {
      expect(command).toHaveAttribute("aria-busy", "true");
    });
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command.querySelector("[data-waiting]")).not.toBeNull();
    await userEvent.click(command);
    expect(screen.queryByRole("form")).toBeNull();
    await tick();
    expect(command).toHaveAttribute("aria-busy", "true");

    // Ended: the command is given back, and the screen of the revisions is read anew, once.
    await tick();
    expect(command).toHaveAttribute("aria-busy", "false");
    expect(command).not.toHaveAttribute("aria-disabled");
    expect(command.querySelector("[data-waiting]")).toBeNull();
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(marks(client)).toHaveLength(1);
  });

  it("gives the marking back to the screen that pressed it once its task has failed, and the same marking runs again [WF-IHM-0080-A]", async () => {
    // L'échec d'un traitement de fond est signalé avec son motif, et le même traitement peut être
    // relancé : the failure gives the button back to the screen that started it.
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: ["task_running", "task_failed"],
    });
    open();
    await mark("V2");
    await tick();
    expect(markCommand()).toHaveAttribute("aria-busy", "true");
    await tick();
    expect(within(tasksRegion()).getByText("Échouée")).toBeVisible();
    closeTasks();
    expect(markCommand()).toHaveAttribute("aria-busy", "false");
    expect(markCommand()).not.toHaveAttribute("aria-disabled");
    await mark("V2");
    expect(marks(client)).toEqual([
      { version_name: "V2", lock_version: 4 },
      { version_name: "V2", lock_version: 4 },
    ]);
  });

  it("opens the entry of the version name, which takes the focus, and closes it again", async () => {
    serve({});
    const { container } = open();
    const command = markCommand();
    expect(command).toHaveAttribute("aria-expanded", "false");
    expect(command).not.toHaveAttribute("aria-controls");

    await userEvent.click(command);
    const form = screen.getByRole("form", { name: "Marquer la révision" });
    expect(command).toHaveAttribute("aria-expanded", "true");
    expect(command).toHaveAttribute("aria-controls", form.id);
    expect(within(form).getByRole("textbox", { name: "Nom de version" })).toHaveFocus();
    await expectAccessible(container);

    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    expect(screen.queryByRole("form")).toBeNull();
    expect(command).toHaveFocus();

    await userEvent.click(command);
    await userEvent.click(command);
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("requires the version name, and asks nothing of the API without one", async () => {
    const client = serve({});
    open();
    await mark("");
    const field = screen.getByRole("textbox", { name: "Nom de version" });
    expect(screen.getByRole("alert").textContent).toBe("Le nom de version est obligatoire.");
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Le nom de version est obligatoire.");
    expect(field).toHaveFocus();

    // Spaces are no name either; typing takes the notice away.
    await userEvent.type(field, "   ");
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    expect(screen.getByRole("alert")).toBeVisible();
    expect(client.calls).toEqual([]);
  });

  it("takes the description in the editor of Markdown, and sends it as written with the marking [WF-REV-0090-A]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    open();
    await userEvent.click(markCommand());
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    await write("Description (facultative)", "Taux 2026");
    expect(screen.getByRole("toolbar", { name: "Mise en forme" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    const [body] = marks(client) as { description?: string }[];
    // Written after the template, which the editor started on.
    expect(body?.description).toMatch(/^## Objet de la version/);
    expect(body?.description?.trimEnd().endsWith("Taux 2026")).toBe(true);
  });

  it("opens the editor on a template of five paragraphs, by language [US-4220]", async () => {
    open();
    await userEvent.click(markCommand());
    const field = await screen.findByRole("textbox", { name: "Description (facultative)" });
    const titles = [...field.querySelectorAll("h2")].map((h) => h.textContent);
    expect(titles).toEqual([
      "Objet de la version",
      "Planning",
      "Chiffrage",
      "Risques et avenants",
      "Points ouverts",
    ]);
    expect(
      CATALOGUES.en.markRevision.template
        .split("\n")
        .filter((line) => line !== "")
        .map((line) => line.replace(/^## /, "")),
    ).toEqual([
      "Purpose of the version",
      "Planning",
      "Costing",
      "Risks and amendments",
      "Open points",
    ]);
    expect(CATALOGUES.en.markRevision.template.match(/^## /gm)).toHaveLength(5);
  });

  it("does not save a template left intact: the revision is marked without description [US-4220]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    open();
    await mark("V2");
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4 }]);
  });

  it("takes over a description kept at the opening, in place of the template [US-4220]", async () => {
    render(<Reading>{revisionCommands("revision", undefined, "Reprise des taux")}</Reading>);
    await userEvent.click(markCommand());
    const field = await screen.findByRole("textbox", { name: "Description (facultative)" });
    expect(field).toHaveTextContent("Reprise des taux");
    expect(field).not.toHaveTextContent("Objet de la version");
  });

  it("marks a description kept without sending it again [US-4220] [WF-REV-0090]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    render(<Reading>{revisionCommands("revision", undefined, "Reprise des taux")}</Reading>);
    await mark("V2");
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4 }]);
  });

  it("sends null for a description kept and erased [US-4220] [WF-REV-0090]", async () => {
    const erased = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    render(<Reading>{revisionCommands("revision", undefined, "Reprise des taux")}</Reading>);
    await userEvent.click(markCommand());
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    const field = await screen.findByRole("textbox", { name: "Description (facultative)" });
    const { editor } = field as unknown as { editor: Editor };
    act(() => {
      editor.commands.clearContent(true);
    });
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    expect(marks(erased)).toEqual([{ version_name: "V2", lock_version: 4, description: null }]);
  });

  it("freezes the template at the opening: a language changed meanwhile does not save it [US-4220]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    const view = render(<Reading>{revisionCommands("revision")}</Reading>);
    await userEvent.click(markCommand());
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    await screen.findByRole("textbox", { name: "Description (facultative)" });
    view.rerender(
      <Reading>
        {revisionCommands("revision", undefined, undefined, undefined, undefined, "en")}
      </Reading>,
    );
    await userEvent.click(screen.getByRole("button", { name: /^Mark$/ }));
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4 }]);
  });

  describe("the link to compare, in the first grid the session may read [US-4220] [WF-REV-0080]", () => {
    const BASE = "01926f3a-7c00-7000-8000-000000000101";

    async function linkWith(permissions: PermissionCode[]) {
      render(
        <Reading>
          {revisionCommands(
            "revision",
            undefined,
            undefined,
            { revisionId: BASE, versionName: "V1" },
            permissions,
          )}
        </Reading>,
      );
      await userEvent.click(markCommand());
      return screen.queryByRole("link", { name: "Comparer avec la version V1" });
    }

    it("leads to the planning, in another tab, the revision as base, and says what changed since", async () => {
      const link = await linkWith(["planning.read", "estimate.read", "remaining.read"]);
      expect(link).toHaveAttribute("target", "_blank");
      const href = link?.getAttribute("href") ?? "";
      expect(href).toContain("/planning");
      expect(href).toContain(`base_revision_id=${BASE}`);
      expect(screen.getByText("Ce qui a changé depuis la version V1.")).toBeInTheDocument();
    });

    it("leads to the estimate without the permission of the planning", async () => {
      const href = (await linkWith(["estimate.read", "remaining.read"]))?.getAttribute("href");
      expect(href).toContain("/estimate");
      expect(href).toContain(`base_revision_id=${BASE}`);
    });

    it("leads to the remaining to commit when it is the only grid readable", async () => {
      const href = (await linkWith(["remaining.read"]))?.getAttribute("href");
      expect(href).toContain("/remaining");
    });

    it("is absent when no grid that compares is readable", async () => {
      expect(await linkWith(["risks.read"])).toBeNull();
    });

    it("is absent without any permission", async () => {
      expect(await linkWith([])).toBeNull();
    });
  });

  it("offers no link without a marked revision, and says what the first version holds [US-4220]", async () => {
    open();
    await userEvent.click(markCommand());
    expect(screen.queryByRole("link", { name: /Comparer avec la version/ })).toBeNull();
    expect(screen.getByText(/Ce que porte cette première version/)).toBeInTheDocument();
  });

  it("writes back, with the marking, the title, the list and the link the description kept holds, once it is modified [WF-REV-0090-A]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    render(
      <Reading>
        {revisionCommands(
          "revision",
          undefined,
          "## Taux\n\n- [la note](https://example.com/note)",
        )}
      </Reading>,
    );
    await userEvent.click(markCommand());
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    await write("Description (facultative)", "!");
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    const [body] = marks(client) as { description?: string }[];
    expect(body?.description).toBe("## Taux\n\n- [la note](https://example.com/note)!");
  });

  it("starts the editor on the description kept at the opening, and sends none when it is left as it was, so that the marking carries it over [WF-REV-0090-A]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    render(<Reading>{revisionCommands("revision", undefined, "Reprise des **taux**")}</Reading>);
    await userEvent.click(markCommand());
    const field = await screen.findByRole("textbox", { name: "Description (facultative)" });
    expect(field.querySelector("strong")).toHaveTextContent("taux");
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4 }]);
  });

  it("sends a null description when the one kept is erased, and gives the focus to the editor from its label [WF-REV-0090-A]", async () => {
    const client = serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: "task_running",
    });
    render(<Reading>{revisionCommands("revision", undefined, "Reprise des **taux**")}</Reading>);
    await userEvent.click(markCommand());
    const field = await screen.findByRole("textbox", { name: "Description (facultative)" });
    await userEvent.click(screen.getByText("Description (facultative)", { selector: "label" }));
    expect(field).toHaveFocus();
    const { editor } = field as unknown as { editor: Editor };
    act(() => {
      editor.commands.clearContent(true);
    });
    await userEvent.type(screen.getByRole("textbox", { name: "Nom de version" }), "V2");
    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    expect(marks(client)).toEqual([{ version_name: "V2", lock_version: 4, description: null }]);
  });

  it("tells a version name already taken, and follows no task", async () => {
    // The name is held by the reference, a marked revision the form does not name.
    serve({
      [MARK]: {
        problem: {
          code: "ALREADY_EXISTS",
          status: 409,
          fields: [
            {
              pointer: "/version_name",
              code: "ALREADY_EXISTS",
              params: { conflicting_object_id: "01926f3a-7c00-7000-8000-000000000101" },
            },
          ],
        },
      },
    });
    open();
    // Whether the entry was still busy in the commit that told the refusal: the request over, never
    // while it holds a press (#1484).
    const busyWhenTold = atCommit(
      document.body,
      () => screen.queryByRole("alert") !== null,
      () => screen.getByRole("form", { name: "Marquer la révision" }).getAttribute("aria-busy"),
    );
    await mark("V1");
    expect((await screen.findByRole("alert")).textContent).toBe("Cet élément existe déjà.");
    expect(busyWhenTold.stop()).toEqual(["false"]);
    const tasks = tasksRegion();
    expect(within(tasks).queryByRole("list")).toBeNull();
  });

  it("offers to reload a revision changed since it was read, and reloads it", async () => {
    serve({ [MARK]: { problem: { code: "STALE_LOCK_VERSION", status: 412 } } });
    open();
    await mark("V2");
    const alert = screen.getByRole("alert");
    await userEvent.click(within(alert).getByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("says the API is out of reach, and keeps the name typed", async () => {
    server.client = createApiClient({
      address: "http://unreachable.invalid",
      fetch: () => Promise.reject(refusedConnection()),
    });
    open();
    await mark("V2");
    expect(screen.getByRole("alert").textContent).toBe(
      "Le service est injoignable\u202F; réessayez dans un instant.",
    );
    expect(screen.getByRole("textbox", { name: "Nom de version" })).toHaveValue("V2");
  });

  it("holds its command too, until the page has been read anew after a marking whose connection was lost once sent, so that the entry closed cannot open again before (US-2240)", async () => {
    const lost = new TypeError("fetch failed", {
      cause: Object.assign(new Error("other side closed"), { code: "UND_ERR_SOCKET" }),
    });
    const send = vi.fn(() => Promise.reject(lost));
    server.client = createApiClient({ address: "http://localhost:4010", fetch: send });
    holdReading(router.refresh);
    open();
    await mark("V2");
    expect(await screen.findByRole("alert")).toHaveTextContent("l’opération a pu aboutir");
    expect(router.refresh).toHaveBeenCalledOnce();
    const submit = screen.getByRole("button", { name: /^Marquer$/ });
    expect(submit).toHaveAttribute("aria-disabled", "true");
    // The command waits as the entry does: pressed, it neither closes nor opens anything.
    expect(markCommand()).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(markCommand());
    expect(markCommand()).toHaveAttribute("aria-expanded", "true");

    // The entry closed by Cancel while the page is read anew: the command stays held, opens
    // nothing, and the notice that the marking may have been done stays told (#3443).
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Annuler" }));
      await Promise.resolve();
    });
    expect(screen.queryByRole("form")).toBeNull();
    expect(markCommand()).toHaveAttribute("aria-expanded", "false");
    expect(markCommand()).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("l’opération a pu aboutir");
    await userEvent.click(markCommand());
    expect(screen.queryByRole("form")).toBeNull();
    expect(markCommand()).toHaveAttribute("aria-expanded", "false");

    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
    expect(markCommand()).not.toHaveAttribute("aria-disabled");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(send).toHaveBeenCalledOnce();
    // Given back, the command opens the entry again.
    await userEvent.click(markCommand());
    expect(markCommand()).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("form")).toBeVisible();
  });

  it("holds a link clicked while the marking is written, and does not follow it when the API refuses it; the command and « Annuler » run nothing meanwhile [US-3830]", async () => {
    const answer = held();
    server.client = fakeClient(
      { [MARK]: { problem: { code: "PERMISSION_MISSING", status: 403 } } },
      answer.timing,
    );
    open();
    const link = heldLink();
    try {
      await mark("V2");
      link.click();
      expect(link.followed).not.toHaveBeenCalled();
      // The write under way: the command and « Annuler » are inactive, and the form stays.
      expect(markCommand()).toHaveAttribute("aria-disabled", "true");
      expect(markCommand()).toHaveAttribute("aria-busy", "true");
      const cancel = screen.getByRole("button", { name: "Annuler" });
      expect(cancel).toHaveAttribute("aria-disabled", "true");
      await userEvent.click(cancel);
      await userEvent.click(markCommand());
      expect(screen.getByRole("form", { name: "Marquer la révision" })).toBeInTheDocument();

      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
      expect(await screen.findByRole("alert")).toHaveTextContent(
        CATALOGUES.fr.errors.PERMISSION_MISSING,
      );
      expect(link.followed).not.toHaveBeenCalled();
      expect(markCommand()).not.toHaveAttribute("aria-disabled");
      expect(screen.getByRole("button", { name: "Annuler" })).not.toHaveAttribute("aria-disabled");
    } finally {
      link.remove();
    }
  });

  it("follows a link clicked while the marking is written once the API has accepted it [US-3830]", async () => {
    const answer = held();
    server.client = fakeClient(
      { [MARK]: { example: "task_mark_queued", status: 202 }, [TASK]: ["task_running"] },
      answer.timing,
    );
    open();
    const link = heldLink();
    try {
      await mark("V2");
      link.click();
      expect(link.followed).not.toHaveBeenCalled();
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
      await waitFor(() => {
        expect(link.followed).toHaveBeenCalledOnce();
      });
      await waitFor(() => {
        expect(screen.queryByRole("form")).toBeNull();
      });
    } finally {
      link.remove();
    }
  });

  it("announces the notice of a marking that may have been done from the one live region, which stays the same node when the entry closes while the page is read anew [US-3830]", async () => {
    const lost = new TypeError("fetch failed", {
      cause: Object.assign(new Error("other side closed"), { code: "UND_ERR_SOCKET" }),
    });
    server.client = createApiClient({
      address: "http://localhost:4010",
      fetch: vi.fn(() => Promise.reject(lost)),
    });
    holdReading(router.refresh);
    open();
    await mark("V2");
    const alert = await screen.findByRole("alert");
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(alert).toHaveTextContent("l’opération a pu aboutir");
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Annuler" }));
      await Promise.resolve();
    });
    expect(screen.queryByRole("form")).toBeNull();
    // The entry closed: the very element of the first announcement is still there, announced once.
    expect(screen.getAllByRole("alert")).toEqual([alert]);
    expect(alert.isConnected).toBe(true);
    await act(async () => {
      releaseReading();
      await Promise.resolve();
    });
  });

  it("tells a marking the database interrupted as the refusal to try again it is, never a component down, and marks once sent again [US-4120]", async () => {
    const interrupted = { ...(example("write_interrupted") as Problem), status: 503 as const };
    const client = serve({
      [MARK]: [{ problem: interrupted }, { example: "task_mark_queued", status: 202 }],
      [TASK]: ["task_running"],
    });
    open();
    await mark("V2");
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(CATALOGUES.fr.errors.WRITE_INTERRUPTED);
    expect(alert).not.toHaveTextContent(CATALOGUES.fr.errors.COMPONENT_UNAVAILABLE);
    expect(alert).not.toHaveTextContent(CATALOGUES.fr.errors.INTERNAL_ERROR);
    expect(alert).not.toHaveTextContent("injoignable");
    // Nothing was written: the entry stays, with the version name typed, to send it again.
    expect(screen.getByRole("textbox", { name: "Nom de version" })).toHaveValue("V2");
    expect(markCommand()).not.toHaveAttribute("aria-disabled");

    await userEvent.click(screen.getByRole("button", { name: /^Marquer$/ }));
    await waitFor(() => {
      expect(screen.queryByRole("form")).toBeNull();
    });
    const [first, second] = marks(client);
    expect(second).toEqual(first);
  });

  it("opens nothing on a marked revision, where the marking is unavailable", async () => {
    serve({});
    open("revision_marked");
    const command = markCommand();
    expect(command).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(command);
    expect(command).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("form")).toBeNull();
  });
});

describe("the marking whose task fails for own estimates out of date [US-3140] [WF-RIS-0070-A]", () => {
  // An earlier test held the reading of the screen: the refresh that follows an end reads at once.
  beforeEach(() => {
    router.refresh.mockReset();
  });

  /**
   * The commands of the revision, shown or not: the screen left and come back to while a task runs.
   */
  function screenOf(shown: boolean) {
    return (
      <Reading>
        <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
          <TaskTracker>
            <TasksButton />
            <TaskPanel />
            <main>
              {shown ? (
                <RevisionCommands revision={example("revision") as Revision} context={CONTEXT} />
              ) : null}
            </main>
          </TaskTracker>
        </NextIntlClientProvider>
      </Reading>
    );
  }

  /** The risks named, in the alert the command tells them in. */
  async function named() {
    return screen.findByRole("alert", { name: "Chiffrages des risques à mettre à jour" });
  }

  it("names the risks the task failed on and leads to the detail of each, beside the command that started it", async () => {
    serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: ["task_running", "task_mark_own_estimates_failed"],
    });
    open();
    await mark("V2");
    await tick();
    await tick();
    const alert = await named();
    expect(within(alert).getByText(/Risque de reprise du câblage/)).toBeVisible();
    expect(
      within(alert).getByRole("link", {
        name: "Ouvrir le chiffrage du risque « Risque de reprise du câblage »",
      }),
    ).toHaveAttribute(
      "href",
      `/projects/${PROJECT}/revisions/${REVISION}/risks?risk=01926f3a-7c00-7000-8000-000000000751`,
    );
  });

  it("names them too once the screen is shown again while the task runs, the task found by its aim", async () => {
    serve({
      [MARK]: { example: "task_mark_queued", status: 202 },
      [TASK]: ["task_running", "task_mark_own_estimates_failed"],
    });
    const view = render(screenOf(true));
    await mark("V2");
    await tick();
    view.rerender(screenOf(false));
    view.rerender(screenOf(true));
    expect(
      screen.queryByRole("alert", { name: "Chiffrages des risques à mettre à jour" }),
    ).toBeNull();
    await tick();
    const alert = await named();
    expect(
      within(alert).getByRole("link", {
        name: "Ouvrir le chiffrage du risque « Risque de reprise du câblage »",
      }),
    ).toBeVisible();
  });
});
