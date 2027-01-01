// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { type ReactElement, type ReactNode, Suspense } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type EstimateIndicators, EstimateSummary } from "@/components/estimate/estimate-summary";
import type { CardsSource } from "@/components/indicator-cards";
import { CATALOGUES } from "@/i18n/catalogues";
import {
  example,
  type FakeClient,
  fakeClient,
  held,
  type Problem,
  unreachable,
} from "@/test/fixtures";
import { SHOWN } from "@/test/grid-preferences";
import { estimateReference } from "@/test/reference";

import { CardsReading, ReadCardsAnew, useAskCards } from "./cards-reading";
import { EstimateGrid } from "./estimate-grid";
import type { NodeList, NodeSortColumn } from "./nodes";
import type { GridQuery } from "./query";

// The cards of the indicators of a screen read anew once the writes of its grid answered (US-3920,
// FCO-01, decision 7 of EP-34): by the server action, never by the page read anew. The server of
// Next, as far as the grid needs it; the action renders the cards of another example of the
// contract than those the page rendered, as the service would once the entry is written.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const action = vi.hoisted(() => ({ read: vi.fn<(source: CardsSource) => Promise<ReactNode>>() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("@/api/actions/indicator-cards", () => ({ readIndicatorCards: action.read }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r/estimate",
  useSearchParams: () => new URLSearchParams(),
}));

const NO_QUERY: GridQuery<NodeSortColumn> = { sort: undefined, search: undefined, size: undefined };
const NODES = "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes";
const LINE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/estimate-line";
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};
const SOURCE: CardsSource = {
  kind: "estimate",
  projectId: STRUCTURE.project_id,
  revisionId: STRUCTURE.revision_id,
  scope: null,
};

// The current revision of the witness, its line « Câblage sur site », which the write answers.
const nodes = example("comparison_current") as NodeList;
const WIRING = nodes.items.findIndex((node) => node.estimate_line?.label === "Câblage sur site");
const ASSISTANCE = nodes.items.findIndex(
  (node) => node.estimate_line?.label === "Assistance aux essais de câblage",
);

/** The cards of the estimate on an example of its indicators, as the server renders them. */
function cards(name: "estimate_indicators" | "estimate_indicators_breakdown"): ReactElement {
  return (
    <EstimateSummary
      indicators={example(name) as EstimateIndicators}
      missingRates={[]}
      permissions={[]}
      currency={undefined}
    />
  );
}

/** The total of the cards the page rendered, and of those the action renders. */
const READ = /Total du devis\s*70\s718\s198,69/;
const ANEW = /Total du devis\s*70\s313\s565,61/;

/** Serve the fake back, a write of a line held until let go when asked, and give it back. */
function serve(hold?: Promise<void>): FakeClient {
  const client = fakeClient(
    { [LINE]: "estimate_line_redated" },
    { hold: (route, index) => (route === LINE && index === 0 ? hold : undefined) },
  );
  server.client = client;
  return client;
}

/** The screen of the estimate as the page lays it out: its cards, then its grid. */
function estimateScreen(content: Promise<ReactNode>, comparing = false): ReactNode {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <CardsReading>
        <Suspense fallback={null}>
          <ReadCardsAnew content={content} source={SOURCE} />
        </Suspense>
        <EstimateGrid
          nodes={nodes}
          structure={STRUCTURE}
          structureVersion={1}
          reference={estimateReference()}
          editable
          tasksEditable
          query={NO_QUERY}
          filters={{}}
          preferences={SHOWN}
          base={comparing ? "base" : undefined}
        />
      </CardsReading>
    </NextIntlClientProvider>
  );
}

/** The cell of a row, by its index among the rows of the answer, and of a column, by its key. */
function cell(row: number, column: string): HTMLElement {
  const found = screen
    .getByRole("treegrid")
    .querySelector<HTMLElement>(`td[data-row="${row.toString()}"][data-column="${column}"]`);
  if (found === null) {
    throw new Error(`no cell ${column} in the row ${row.toString()}`);
  }
  return found;
}

/** The region of the cards of the estimate. */
function estimateCards(): HTMLElement {
  return screen.getByRole("region", { name: "Indicateurs du devis" });
}

/**
 * Render a screen, inside `act`, awaited — its cards suspend as they are first read —, past the
 * delay by which React throttles the reveal of a boundary that showed its fallback.
 */
async function mount(node: ReactNode) {
  let mounted: ReturnType<typeof render> | undefined;
  await act(async () => {
    mounted = render(node);
    await new Promise((done) => setTimeout(done, 350));
  });
  if (mounted === undefined) {
    throw new Error("nothing rendered");
  }
  const { rerender } = mounted;
  return {
    rerender: async (again: ReactNode) => {
      await act(async () => {
        rerender(again);
        await new Promise((done) => setTimeout(done, 350));
      });
    },
  };
}

/** Wait for the cards of the estimate to say a total. */
async function shows(total: RegExp): Promise<void> {
  await vi.waitFor(() => {
    expect(estimateCards()).toHaveTextContent(total);
  });
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  router.refresh.mockReset();
  action.read.mockReset();
  action.read.mockResolvedValue(cards("estimate_indicators_breakdown"));
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the cards of a screen read anew once the writes of its grid answered", () => {
  it("renders the cards anew by the server action once the write answered, the page not read anew, the cursor where it was (FCO-01) [US-3920]", async () => {
    serve();
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    expect(estimateCards()).toHaveTextContent(READ);
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    await vi.waitFor(() => {
      expect(estimateCards()).toHaveTextContent(ANEW);
    });
    expect(action.read).toHaveBeenCalledTimes(1);
    expect(action.read).toHaveBeenCalledWith(SOURCE);
    expect(router.refresh).not.toHaveBeenCalled();
    // The answer of the write in its row, and the cursor on the cell it moved to as it was
    // validated, kept through the cards rendered anew.
    expect(cell(WIRING, "reestimated_amount")).toHaveTextContent(/9\s639,40/);
    expect(cell(ASSISTANCE, "hours")).toHaveFocus();
  });

  it("waits for every write under way, and asks the cards once [US-3920]", async () => {
    const answer = held();
    serve(answer.until);
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    cell(WIRING, "quantity").focus();
    await userEvent.keyboard("2{Enter}");
    expect(action.read).not.toHaveBeenCalled();
    await act(async () => {
      answer.release();
      await answer.until;
    });
    await vi.waitFor(() => {
      expect(estimateCards()).toHaveTextContent(ANEW);
    });
    expect(action.read).toHaveBeenCalledTimes(1);
  });

  it("asks the cards of a write the service refused no more than of one it could not send [US-3920]", async () => {
    server.client = fakeClient({
      [LINE]: { problem: example("estimate_line_without_hours") as Problem & { status: 422 } },
    });
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    await screen.findByRole("alert");
    expect(action.read).not.toHaveBeenCalled();
  });

  it("asks the cards of a write that is rejected no more [US-3920]", async () => {
    server.client = unreachable();
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    await screen.findByRole("alert");
    expect(action.read).not.toHaveBeenCalled();
  });

  it("asks the cards of a block pasted and applied [US-3920]", async () => {
    server.client = fakeClient({
      [`POST ${NODES}/paste-preview`]: "paste_plan",
      [`POST ${NODES}/paste`]: "paste_applied",
    });
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    cell(WIRING, "label").focus();
    await userEvent.paste("Étude\n");
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(
      await within(dialog).findByRole("button", { name: "Appliquer le collage" }),
    );
    await waitFor(() => {
      expect(action.read).toHaveBeenCalledTimes(1);
    });
    expect(action.read).toHaveBeenCalledWith(SOURCE);
  });

  it("asks nothing of a grid compared to a base, which reads its whole screen anew, its cards with it [US-3920]", async () => {
    serve();
    await mount(estimateScreen(Promise.resolve(cards("estimate_indicators")), true));
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    expect(action.read).not.toHaveBeenCalled();
  });

  it("asks no cards of a write done while the grid was compared, once the comparison is lifted [US-3920]", async () => {
    // #5613: the screen read anew brought the cards with that write; a write refused next, the
    // comparison lifted, has nothing to ask.
    server.client = fakeClient({
      [LINE]: [
        "estimate_line_redated",
        { problem: example("estimate_line_without_hours") as Problem & { status: 422 } },
      ],
    });
    const { rerender } = await mount(
      estimateScreen(Promise.resolve(cards("estimate_indicators")), true),
    );
    cell(WIRING, "hours").focus();
    await userEvent.keyboard("121{Enter}");
    await vi.waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(1);
    });
    await rerender(estimateScreen(Promise.resolve(cards("estimate_indicators"))));
    cell(WIRING, "quantity").focus();
    await userEvent.keyboard("2{Enter}");
    await screen.findByRole("alert");
    expect(action.read).not.toHaveBeenCalled();
  });
});

/** A command that asks the cards of its screen to be read anew, as a grid does. */
function Asking() {
  const ask = useAskCards();
  return (
    <button type="button" onClick={() => ask?.()}>
      {"ask"}
    </button>
  );
}

/** The cards alone, read on a content, and a command that asks them anew. */
function alone(content: Promise<ReactNode>): ReactNode {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <CardsReading>
        <Suspense fallback={null}>
          <ReadCardsAnew content={content} source={SOURCE} />
        </Suspense>
        <Asking />
      </CardsReading>
    </NextIntlClientProvider>
  );
}

describe("the cards rendered anew, and the page read again", () => {
  it("shows the cards of a later reading of the page in place of those the action rendered [US-3920]", async () => {
    const { rerender } = await mount(alone(Promise.resolve(cards("estimate_indicators"))));
    await shows(READ);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    await shows(ANEW);
    await rerender(alone(Promise.resolve(cards("estimate_indicators"))));
    await shows(READ);
  });

  it("drops the cards an action renders once the page brought a later reading [US-3920]", async () => {
    const late = held();
    action.read.mockImplementation(async () => {
      await late.until;
      return cards("estimate_indicators_breakdown");
    });
    const { rerender } = await mount(alone(Promise.resolve(cards("estimate_indicators"))));
    await shows(READ);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    await rerender(alone(Promise.resolve(cards("estimate_indicators"))));
    await act(async () => {
      late.release();
      await late.until;
    });
    expect(estimateCards()).toHaveTextContent(READ);
  });

  it("keeps the cards as they were when the action is rejected [US-3920]", async () => {
    action.read.mockRejectedValue(new Error("the API out of reach"));
    await mount(alone(Promise.resolve(cards("estimate_indicators"))));
    await shows(READ);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    await act(async () => {
      await Promise.resolve();
    });
    expect(action.read).toHaveBeenCalledTimes(1);
    expect(estimateCards()).toHaveTextContent(READ);
  });

  it("takes the cards of the last ask alone [US-3920]", async () => {
    const first = held();
    action.read
      .mockImplementationOnce(async () => {
        await first.until;
        return cards("estimate_indicators");
      })
      .mockResolvedValueOnce(cards("estimate_indicators_breakdown"));
    await mount(alone(Promise.resolve(cards("estimate_indicators"))));
    await shows(READ);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    await shows(ANEW);
    await act(async () => {
      first.release();
      await first.until;
    });
    expect(estimateCards()).toHaveTextContent(ANEW);
  });
});
