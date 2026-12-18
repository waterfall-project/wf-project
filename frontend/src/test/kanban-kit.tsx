// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";

import { Kanban } from "@/components/remaining/kanban";
import {
  columnsOf,
  type KanbanColumns,
  type StartableTasks,
} from "@/components/remaining/kanban-cards";
import { CATALOGUES } from "@/i18n/catalogues";
import { TIME_ZONE } from "@/i18n/format";

import { example, type FakeAnswers, type FakeClient, fakeClient, type Problem } from "./fixtures";
import { server } from "./kanban-state";

// The gestures of the cards, as the Kanban tests play them (`kanban.dom.test.tsx`,
// `kanban-read-anew.dom.test.tsx`): the cards are those the contract lists (`startable_tasks`), the
// answers of the gestures its examples, and the fake back keeps nothing — it answers the example
// whatever was sent, so that what a gesture sends is read in the calls it records, and what the
// screen does with the answer in the card it shows.

export const PROGRESS =
  "PUT /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/progress" as const;
export const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
export const REMAINING = `/projects/${STRUCTURE.project_id}/revisions/${STRUCTURE.revision_id}/remaining`;
export const REFUSED = {
  problem: example("task_reopen_not_started_refused") as Problem & { status: 409 },
};

/** The first cards of each column of an example, enough for every gesture, few enough for speed. */
export function columnsOfExample(name: string): KanbanColumns {
  const all = columnsOf(example(name) as StartableTasks);
  return {
    not_started: all.not_started.slice(0, 4),
    started: all.started.slice(0, 4),
    completed: all.completed.slice(0, 4),
  };
}

/** Serve the fake back, the calls of the progress held until `hold` settles when it is given. */
export function serve(answers: FakeAnswers, hold?: Promise<unknown>): FakeClient {
  const client = fakeClient(answers, { hold: (route) => (route === PROGRESS ? hold : undefined) });
  server.client = client;
  return client;
}

/** Render the Kanban in French, as the shell hands its texts to a screen. */
export function board(columns: KanbanColumns = columnsOfExample("startable_tasks")) {
  const tree = (shown: KanbanColumns) => (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone={TIME_ZONE}>
      <Kanban
        columns={shown}
        structure={STRUCTURE}
        remaining={REMAINING}
        filters={{ text: "", ready: false }}
      />
    </NextIntlClientProvider>
  );
  const rendered = render(tree(columns));
  return {
    ...rendered,
    again: (shown: KanbanColumns) => {
      rendered.rerender(tree(shown));
    },
  };
}

/** A column of the Kanban, by its title. */
export function column(name: string): HTMLElement {
  return screen.getByRole("region", { name });
}

/** The card of a task, by its label, wherever it is. */
export function card(label: string): HTMLElement {
  const found = screen.getByText(label, { selector: "span" }).closest("li");
  if (found === null) {
    throw new Error(`no card for ${label}`);
  }
  return found;
}

/** The names of the cards of a column, in order. */
export function labels(name: string): string[] {
  return within(column(name))
    .queryAllByRole("listitem")
    .map((each) => within(each).getByText(/./, { selector: "span.font-medium" }).textContent);
}

/** Choose a card by a click, and open the menu of its gestures. */
export async function openMenu(label: string) {
  const user = userEvent.setup();
  await user.click(card(label));
  await user.click(
    within(card(label)).getByRole("button", { name: `Gestes de la tâche ${label}` }),
  );
  return user;
}

/** Make a gesture of the menu of a card. */
export async function choose(label: string, gesture: string | RegExp) {
  const user = await openMenu(label);
  await user.click(await screen.findByRole("menuitem", { name: gesture }));
  return user;
}

/** The body of the gestures the fake back received. */
export function written(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === PROGRESS).map((call) => call.body);
}
