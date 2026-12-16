// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, waitFor, within, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { useEffect, useReducer } from "react";
import { beforeEach, afterEach, describe, expect, it, onTestFinished, vi } from "vitest";

import { board, card, choose, columnsOfExample, PROGRESS, REFUSED, serve } from "@/test/kanban-kit";
import { failing, readAnew, router } from "@/test/kanban-state";
import { browserOffline, browserOnline } from "@/test/offline";

// The readings anew of the writes lost the Kanban makes (US-2240), counted by mounts
// (`@/test/kanban-state`). The gestures of the cards are in `kanban.dom.test.tsx`.
vi.mock("@/components/commands/outcome-notice", async (original) => {
  const actual = await original<typeof import("@/components/commands/outcome-notice")>();
  const { readAnew } = await import("@/test/kanban-state");
  return {
    ...actual,
    useReadAnew: (...asked: Parameters<typeof actual.useReadAnew>) => {
      const [, wake] = useReducer((count: number) => count + 1, 0);
      useEffect(() => {
        readAnew.mounts += 1;
        readAnew.watchers.add(wake);
        return () => {
          readAnew.watchers.delete(wake);
        };
      }, []);
      const reading = actual.useReadAnew(...asked);
      return reading || (readAnew.held && asked[0]?.kind === "unreachable");
    },
  };
});
vi.mock("@/api/server", async () => {
  const { server } = await import("@/test/kanban-state");
  return { serverClient: () => server.client };
});
vi.mock("@/api/actions/nodes", async (original) => {
  const actual = await original<typeof import("@/api/actions/nodes")>();
  const { failing } = await import("@/test/kanban-state");
  return {
    ...actual,
    setTaskProgress: (...asked: Parameters<typeof actual.setTaskProgress>) =>
      failing.on
        ? Promise.reject(new TypeError("Failed to fetch"))
        : actual.setTaskProgress(...asked),
  };
});
vi.mock("next/navigation", async (original) => {
  const { router } = await import("@/test/kanban-state");
  return {
    ...(await original<typeof import("next/navigation")>()),
    useRouter: () => router,
    usePathname: () => "/projects/p/revisions/r/kanban",
    useSearchParams: () => new URLSearchParams(),
  };
});

beforeEach(() => {
  router.refresh.mockReset();
  failing.on = false;
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(Date.UTC(2026, 5, 3, 10, 0, 0)));
});

afterEach(() => {
  vi.useRealTimers();
});

beforeEach(browserOffline);

describe("the readings anew of the writes lost of the Kanban", () => {
  it("mounts the reading anew of a write lost once sent once for the board, not in each card, and reads the tasks anew once per write lost [US-3400]", async () => {
    onTestFinished(browserOnline());
    failing.on = true;
    serve({});
    const columns = columnsOfExample("startable_tasks");
    const cards = Object.values(columns).flat().length;
    const { again } = board(columns);
    expect(cards).toBeGreaterThan(3);
    // The state the counts start from, not a proof: no reading is mounted while nothing is lost,
    // and it holds as well for a reading mounted by each card. The proof is the two counts below.
    readAnew.mounts = 0;
    // Rendered again, not mounted again: a mounting per render would skew the count of 1 below.
    again(columns);

    await choose("Études de détail", "Rouvrir");
    expect(await within(card("Études de détail")).findByRole("alert")).toHaveTextContent(
      "a pu aboutir",
    );
    expect(router.refresh).toHaveBeenCalledTimes(1);
    // One reading mounted for the write lost, not one per card.
    expect(readAnew.mounts).toBe(1);

    // Another write lost, on another card: the tasks are read anew once more, not twice.
    await choose("Réception usine", /^Terminer/);
    await userEvent.click(
      within(card("Réception usine")).getByRole("button", { name: "Terminer" }),
    );
    await expect.poll(() => router.refresh).toHaveBeenCalledTimes(2);
    expect(readAnew.mounts).toBe(2);
    await within(card("Réception usine")).findByRole("alert");
    await expect.poll(() => screen.queryByText(/Relecture de l’écran/)).toBeNull();
  });

  it("keeps the card of a write lost waiting for its own reading when another write is lost or refused meanwhile [US-3400]", async () => {
    onTestFinished(browserOnline());
    readAnew.held = true;
    onTestFinished(() => {
      readAnew.held = false;
    });
    failing.on = true;
    serve({});
    board();
    await choose("Études de détail", "Rouvrir");
    await within(card("Études de détail")).findByRole("alert");
    expect(card("Études de détail")).toHaveAttribute("draggable", "false");
    // Another write lost, on another card, while the first reading is held: the first waits on.
    await choose("Réception des études", "Rouvrir");
    await within(card("Réception des études")).findByRole("alert");
    expect(card("Études de détail")).toHaveAttribute("draggable", "false");
    // Another write, on a third card, refused by the API (409) while the first reading is held: the
    // first still waits on, the refusal being told on the card it was made on.
    failing.on = false;
    serve({ [PROGRESS]: REFUSED });
    await choose("Revue de conception", "Rouvrir");
    const refusal = await within(card("Revue de conception")).findByRole("alert");
    // The refusal is told, not a write lost: the text of the API's answer, not the one of a loss.
    expect(refusal).toHaveTextContent("ne permet pas cette opération");
    expect(refusal).not.toHaveTextContent("a pu aboutir");
    expect(card("Études de détail")).toHaveAttribute("draggable", "false");
    await act(async () => {
      readAnew.held = false;
      for (const wake of readAnew.watchers) wake();
      await Promise.resolve();
    });
    await waitFor(() => {
      expect(card("Études de détail")).toHaveAttribute("draggable", "true");
    });
  });
});
