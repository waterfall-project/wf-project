// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { useEffect } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Outcome } from "@/api/problem";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import { GridReading, StructureSummary, useGridReading, useReadVersion } from "./grid-reading";
import type { GridNode, NodeList, NodesRead } from "./nodes";

// The carrier of the reading of a grid (US-5740): which of the page and of the nodes read alone is
// shown, whatever the order they come in. The gestures that ask it are proved by
// `structure-reread.dom.test.tsx`.
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
}));

// The cards of the screen, asked to be read anew.
const askCards = vi.hoisted(() => vi.fn());
vi.mock("./cards-reading", () => ({ useAskCards: () => askCards }));

type Answered = Outcome<NodesRead<GridNode>>;
const LIST = example("nodes_planning") as NodeList;
const EMPTY = example("nodes_empty") as NodeList;

/** A reading of the nodes that counts as many tasks, which tells it from another. */
function read(tasks: number, list: NodeList = LIST): NodesRead<GridNode> {
  return {
    nodes: { items: list.items, totals: { ...list.totals, task_count: tasks } },
    scheduledAt: `calculated-${tasks.toString()}`,
  };
}

/** The readings asked, each answered when the test says so. */
let asked: { answer: (outcome: Answered) => void; reject: (error: unknown) => void }[] = [];
/** How the grid reads anew, as last rendered. */
let reread: ((version: number | undefined) => void) | undefined;

interface Page {
  readonly id: string;
  readonly tasks: number;
  readonly version?: number;
  readonly structure?: string;
  readonly whole?: boolean;
  readonly list?: NodeList;
}

/** What a grid shows of its reading. */
function Grid({ page }: { readonly page: Page }) {
  const { nodes, scheduledAt, rereads } = useGridReading<GridNode>(
    {
      id: page.id,
      structure: { project_id: "p", revision_id: "r", structure_id: page.structure ?? "s" },
      version: page.version ?? 1,
      nodes: read(page.tasks, page.list).nodes,
      whole: page.whole ?? false,
    },
    () =>
      new Promise((answer, reject) => {
        asked.push({ answer, reject });
      }),
  );
  useEffect(() => {
    reread = rereads?.read;
  });
  return (
    <>
      <output aria-label="grid">
        {`${nodes.totals.task_count.toString()} ${scheduledAt ?? "page"} ${rereads?.reading === true ? "busy" : "idle"}`}
      </output>
      <output aria-label="version">
        {useReadVersion(page.structure ?? "s", page.version ?? 1)}
      </output>
    </>
  );
}

/** The screen of a page read: its header and its grid, one for each structure, as the page has. */
function view(page: Page) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <GridReading>
        <p data-testid="summary">
          <StructureSummary
            page={page.id}
            grid="planning"
            label="Devis"
            totals={read(page.tasks, page.list).nodes.totals}
          />
        </p>
        <Grid key={page.structure} page={page} />
      </GridReading>
    </NextIntlClientProvider>
  );
}

const grid = () => screen.getByLabelText("grid").textContent;
const summary = () => screen.getByTestId("summary").textContent;

/** Read the nodes alone, as a gesture that reached a version does. */
function gesture(version: number) {
  act(() => {
    reread?.(version);
  });
}

/** Answer a reading asked. */
async function answer(index: number, outcome: Answered) {
  await act(async () => {
    asked[index]?.answer(outcome);
    await Promise.resolve();
  });
}
const done = (tasks: number, list?: NodeList): Answered => ({
  kind: "done",
  data: read(tasks, list),
});

beforeEach(() => {
  asked = [];
  reread = undefined;
  router.refresh.mockReset();
  askCards.mockReset();
});

describe("the reading a grid shows once a gesture is written", () => {
  it("shows the nodes read alone, their totals in the header and the instant of their dates, busy until then [US-5740]", async () => {
    render(view({ id: "a", tasks: 6 }));
    expect(grid()).toBe("6 page idle");
    gesture(2);
    expect(grid()).toBe("6 page busy");
    await answer(0, done(7));
    expect(grid()).toBe("7 calculated-7 idle");
    expect(summary()).toBe("Devis · 7 tâches");
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("asks the cards of the screen once the nodes are shown, the page that brings them not being read [US-5740]", async () => {
    render(view({ id: "a", tasks: 6 }));
    gesture(2);
    expect(askCards).not.toHaveBeenCalled();
    await answer(0, done(7));
    expect(askCards).toHaveBeenCalledTimes(1);
  });

  it("puts a page read whole in the place of the nodes read before it [US-5740]", async () => {
    const { rerender } = render(view({ id: "a", tasks: 6 }));
    gesture(2);
    await answer(0, done(7));
    rerender(view({ id: "b", tasks: 3, version: 2 }));
    expect(grid()).toBe("3 page idle");
    expect(summary()).toBe("Devis · 3 tâches");
  });

  it("shows nowhere the nodes that come after another page of the grid — a sort, a filter — took the place of theirs [US-5740]", async () => {
    const { rerender } = render(view({ id: "a", tasks: 6 }));
    gesture(2);
    rerender(view({ id: "b", tasks: 3, version: 2 }));
    await answer(0, done(7));
    expect(grid()).toBe("3 page idle");
    expect(summary()).toBe("Devis · 3 tâches");
  });

  it("shows nowhere the nodes of a structure left since, nor its version [US-5740]", async () => {
    const { rerender } = render(view({ id: "a", tasks: 6, structure: "s" }));
    gesture(9);
    rerender(view({ id: "b", tasks: 4, structure: "other" }));
    await answer(0, done(7));
    expect(grid()).toBe("4 page idle");
    expect(screen.getByLabelText("version")).toHaveTextContent(/^1$/);
    expect(asked).toHaveLength(1);
  });

  it("keeps the last reading asked when the one before it answers last [US-5740]", async () => {
    render(view({ id: "a", tasks: 6 }));
    gesture(2);
    gesture(3);
    await answer(1, done(8));
    await answer(0, done(7));
    expect(grid()).toBe("8 calculated-8 idle");
  });

  it("reads the nodes anew, once, over a page read before the gesture was written and shown after it [US-5740]", async () => {
    const { rerender } = render(view({ id: "a", tasks: 6 }));
    gesture(2);
    await answer(0, done(7));
    rerender(view({ id: "b", tasks: 5, version: 1 }));
    expect(grid()).toBe("5 page busy");
    expect(asked).toHaveLength(2);
    await answer(1, done(8));
    expect(grid()).toBe("8 calculated-8 idle");
    expect(asked).toHaveLength(2);
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("gives the version the gesture reached to the commands of the screen, which the page does not say [US-5740]", () => {
    render(view({ id: "a", tasks: 6, version: 4 }));
    expect(screen.getByLabelText("version")).toHaveTextContent(/^4$/);
    gesture(5);
    expect(screen.getByLabelText("version")).toHaveTextContent(/^5$/);
  });
});

describe("the page read whole in the place of the nodes", () => {
  it.each([
    ["refused", { kind: "unreachable" } as const],
    ["empty, the last row gone", done(0, EMPTY)],
  ])("reads it when the reading of the nodes comes %s [US-5740]", async (_, outcome) => {
    render(view({ id: "a", tasks: 6 }));
    gesture(2);
    await answer(0, outcome);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(grid()).toBe("6 page idle");
  });

  it("reads it when the reading of the nodes is lost [US-5740]", async () => {
    render(view({ id: "a", tasks: 6 }));
    gesture(2);
    await act(async () => {
      asked[0]?.reject(new TypeError("Failed to fetch"));
      await Promise.resolve();
    });
    expect(router.refresh).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["shows no row yet", { list: EMPTY }],
    ["is compared, or its structure updated first", { whole: true }],
  ])("reads it at once when the grid %s [US-5740]", (_, page) => {
    render(view({ id: "a", tasks: 0, ...page }));
    gesture(2);
    expect(router.refresh).toHaveBeenCalledTimes(1);
    expect(asked).toHaveLength(0);
  });
});
