// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { example, reached, type Problem } from "@/test/fixtures";
import {
  AMENDMENT,
  ANSWERS,
  bodyAt,
  cellOf,
  choose,
  CREATE,
  DELETE,
  DESKS,
  DETAIL,
  DOWN,
  FILE,
  grid,
  handleOf,
  id,
  labelOf,
  labels,
  MILESTONE,
  MOVE,
  pause,
  planning,
  press,
  PREVIEW,
  queuePage,
  read,
  readAnew,
  REFUSED_MOVE,
  REMOVE,
  REVIEW,
  routes,
  sent,
  show,
  STUDIES,
  TASK,
  type,
  typeNew,
  UP,
  UP_KEY,
} from "@/test/gesture-queue-kit";
import { router } from "@/test/gesture-queue-state";

// The gestures asked while the write of another, or the reading anew it asks, is under way: they
// wait their turn (US-5740). What is typed meanwhile, and the undos given up, are in
// `gesture-queue-typed.dom.test.tsx`.
vi.mock("@/api/server", async () => {
  const { server } = await import("@/test/gesture-queue-state");
  return { serverClient: () => server.client };
});
vi.mock("next/navigation", async (original) => {
  const { address, router } = await import("@/test/gesture-queue-state");
  return {
    ...(await original<typeof import("next/navigation")>()),
    useRouter: () => router,
    usePathname: () => "/projects/p/revisions/r/planning",
    useSearchParams: () => new URLSearchParams(address.query),
  };
});

queuePage();

describe("the gestures asked while another is written, or read anew [US-5740]", () => {
  it("are each sent in the order asked, once the one before is read anew, from its version and the rows it left [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    // While the move is written, a second; while it is read anew, a third.
    await press(REVIEW, DOWN);
    await answer();
    await press(FILE, REMOVE);
    expect(routes(client)).toEqual([MOVE]);

    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    await sent(client, 2);
    // Down from under « Pupitres opérateurs », which the first move put above it.
    expect(bodyAt(client, 1)).toEqual({
      node_ids: [id(REVIEW)],
      parent_id: id(STUDIES),
      after_node_id: id(DESKS),
      lock_version: reached("nodes_moved"),
    });
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    expect(routes(client)).toEqual([MOVE, MOVE]);

    await read([DETAIL, DESKS, REVIEW, MILESTONE, FILE]);
    await sent(client, 3);
    expect(client.calls[2]?.route).toBe(DELETE);
    expect(client.calls[2]?.path).toContain(id(FILE));
    await screen.findByText(`« ${labelOf(FILE)} » supprimée.`);
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(3);
  });

  it("are given up when their row is gone, which is said, the next going on [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await press(REVIEW, UP);
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({
      node_ids: [id(DESKS)],
      after_node_id: id(REVIEW),
      lock_version: reached("node_deleted"),
    });
    // The gesture done after it does not clear what was said of the one given up.
    await screen.findByText(`« ${labelOf(REVIEW)} » montée d’un rang.`);
    expect(
      screen.getByText(
        `« Monter » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
  });

  it("give up a paste whose row is gone, no preview asked [US-5740]", async () => {
    const { client, answer } = show({ ...ANSWERS, [PREVIEW]: "paste_plan" });
    await press(FILE, REMOVE);
    await act(async () => {
      cellOf(FILE).focus();
      await userEvent.paste("Dossier de recette\n");
    });
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    expect(
      await screen.findByText(
        `« Coller » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("open their dialog at their turn, and hold the next until it is closed, abandoned [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await press(MILESTONE, UP);
    expect(screen.queryByRole("dialog")).toBeNull();
    await answer();
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    expect(routes(client)).toEqual([MOVE]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({
      node_ids: [id(DESKS)],
      after_node_id: id(MILESTONE),
      lock_version: reached("nodes_moved"),
    });
  });

  it("leave told what was given up before their dialog opened, once it writes [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await choose(DESKS, "Insérer au-dessous");
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    fireEvent.change(within(dialog).getByRole("textbox", { name: "Libellé" }), {
      target: { value: "Essais" },
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await screen.findByText("« Essais » créée.");
    expect(routes(client)).toEqual([DELETE, CREATE]);
    expect(
      screen.getByText(
        `« Monter » n’a pas été fait : la ligne « ${labelOf(FILE)} » n’est plus dans la grille.`,
      ),
    ).toBeVisible();
  });

  it("open their dialog at their turn, and hold the next until what it writes is read anew [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await press(MILESTONE, UP);
    await answer();
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    fireEvent.change(within(dialog).getByRole("textbox", { name: "Libellé" }), {
      target: { value: "Essais" },
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    expect(routes(client)).toEqual([MOVE, CREATE]);
    expect(bodyAt(client, 1)).toMatchObject({ after_node_id: id(DESKS) });
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    await sent(client, 3);
    expect(bodyAt(client, 2)).toMatchObject({ lock_version: reached("node_created") });
  });

  it("go on after a refusal, which stays told [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] });
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    expect(client.calls).toHaveLength(1);
    await settle();
    await sent(client, 2);
    // Nothing was written by the first: the second leaves from the same version.
    expect(bodyAt(client, 1)).toMatchObject({ node_ids: [id(REVIEW)], lock_version: 1 });
    await screen.findByText(`« ${labelOf(MILESTONE)} » montée d’un rang.`);
    expect(screen.getByRole("alert")).toBeVisible();
  });

  it("wait, after a refusal of a version gone stale, for the page read anew, and leave from its version [US-5740]", async () => {
    const stale = { problem: example("node_delete_stale") as Problem & { status: 412 } };
    const { client, answer } = show({ ...ANSWERS, [MOVE]: [stale, "nodes_moved"] });
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await answer();
    expect(routes(client)).toEqual([MOVE]);
    await read([MILESTONE, DETAIL, REVIEW, DESKS, FILE], 4);
    // Moved first meanwhile by somebody else, the milestone goes no higher: it is said, and the
    // refusal of the move before stays told.
    await screen.findByText(
      `« Monter » n’est plus possible sur « ${labelOf(MILESTONE)} » : rien n’a été fait.`,
    );
    expect(client.calls).toHaveLength(1);
    expect(screen.getByRole("alert")).toBeVisible();
    // Nothing waits any more: the move is sent at once.
    act(() => {
      cellOf(FILE).focus();
    });
    fireEvent.keyDown(cellOf(FILE), UP_KEY);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toMatchObject({ lock_version: 4 });
  });

  it("act on the rows of their selection that remain, in the order then shown [US-5740]", async () => {
    const { client, answer } = show();
    await press(DESKS, REMOVE);
    fireEvent.click(handleOf(DESKS));
    fireEvent.click(handleOf(MILESTONE), { shiftKey: true });
    await press(REVIEW, UP);
    await answer();
    await read([DETAIL, MILESTONE, REVIEW, FILE]);
    await sent(client, 2);
    expect(bodyAt(client, 1)).toEqual({
      node_ids: [id(DETAIL)],
      parent_id: id(STUDIES),
      after_node_id: id(REVIEW),
      lock_version: reached("node_deleted"),
    });
  });

  it("are one for a key held down [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, UP);
    await act(async () => {
      fireEvent.keyDown(cellOf(FILE), UP_KEY);
      fireEvent.keyDown(cellOf(FILE), { ...UP_KEY, repeat: true });
      fireEvent.keyDown(cellOf(FILE), { ...UP_KEY, repeat: true });
      await Promise.resolve();
    });
    await answer();
    await read([DETAIL, DESKS, REVIEW, FILE, MILESTONE]);
    await sent(client, 2);
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    await read([DETAIL, DESKS, FILE, REVIEW, MILESTONE]);
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(2);
    // The cell the gestures were asked from is still the active one.
    expect(cellOf(FILE)).toHaveFocus();
  });

  it("are forgotten with the grid, once it is gone [US-5740]", async () => {
    const { client, view, settle } = show();
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    view.unmount();
    await settle();
    expect(client.calls).toHaveLength(1);
  });

  it("are forgotten with the structure they were asked in, once the grid shows another [US-5740]", async () => {
    const { client, view, settle } = show();
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    view.rerender(grid(planning, 1, AMENDMENT));
    await settle();
    await waitFor(() => {
      expect(screen.getByRole("treegrid")).toHaveAttribute("aria-busy", "false");
    });
    expect(client.calls).toHaveLength(1);
    expect(router.refresh).not.toHaveBeenCalled();
  });
});

describe("an entry open while gestures wait [US-5740]", () => {
  it.each([
    ["an insertion", "Insérer au-dessous", () => choose(DESKS, "Insérer au-dessous")],
    [
      "the deletion of a summary",
      `Supprimer « ${labelOf(STUDIES)} » ?`,
      () => press(STUDIES, REMOVE),
    ],
    [
      "the preview of a paste",
      "Coller depuis un tableur",
      async () => {
        await act(async () => {
          cellOf(DESKS).focus();
          await userEvent.paste("Dossier de recette\n");
        });
      },
    ],
  ])(
    "keeps its field: the dialog of %s opens once it is validated, and nothing half typed is written [US-5740]",
    async (_, name, ask) => {
      const { client, settle } = show(ANSWERS, false);
      await press(REVIEW, UP);
      await ask();
      await type(FILE, "Dos");
      await settle();
      await screen.findByText(`« ${labelOf(REVIEW)} » montée d’un rang.`);
      await pause();
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(routes(client)).toEqual([MOVE]);
      await userEvent.keyboard("sier{Enter}");
      const dialog = await screen.findByRole("dialog", { name });
      // The cell validated keeps its place, behind the gesture whose dialog this is.
      expect(labels(client, TASK)).toEqual([]);
      expect(dialog).toBeVisible();
      await userEvent.keyboard("{Escape}");
      await waitFor(() => {
        expect(labels(client, TASK)).toEqual(["Dossier"]);
      });
    },
  );

  it("lets the dialog open once it is abandoned, with nothing written [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("keeps the field of the empty row too [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await typeNew("Ess");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("ais{Enter}");
    // The label takes its turn behind the insertion asked before it.
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    expect(routes(client)).toEqual([MOVE]);
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await waitFor(() => {
      expect(labels(client, CREATE)).toEqual(["Essais"]);
    });
  });

  it("holds nothing any more once its row is gone, neither validated nor abandoned [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(FILE, REMOVE);
    await choose(DESKS, "Insérer au-dessous");
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    view.rerender(grid(readAnew([DETAIL, DESKS, REVIEW, MILESTONE])));
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("keeps its field while a duplication asked before it is refused, whose preview then opens [US-5740]", async () => {
    const { client, settle } = show(
      { ...ANSWERS, [PREVIEW]: "paste_plan_unknown_category" },
      false,
    );
    fireEvent.keyDown(cellOf(REVIEW), { key: "d", ctrlKey: true });
    await sent(client, 1);
    await type(FILE, "Dos");
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByRole("dialog", { name: "Coller depuis un tableur" })).toBeVisible();
    expect(routes(client)).toEqual([PREVIEW]);
  });
});

describe("a gesture that waits on a row folded away meanwhile [US-5740]", () => {
  /** Fold « Études », its sub-tasks no longer shown. */
  async function fold() {
    fireEvent.keyDown(cellOf(STUDIES), {
      key: "_",
      code: "Minus",
      altKey: true,
      shiftKey: true,
    });
    await waitFor(() => {
      expect(() => cellOf(DESKS)).toThrow();
    });
  }

  it("is pasted on that row, among those the grid has [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await act(async () => {
      cellOf(DESKS).focus();
      await userEvent.paste("Dossier de recette\nPlan de recette\n");
    });
    await fold();
    await settle();
    await sent(client, 2);
    expect(client.calls[1]?.route).toBe(PREVIEW);
    expect(bodyAt(client, 1)).toMatchObject({ target_node_id: id(DESKS) });
    expect(screen.queryByText(/« Coller » n’a pas été fait/)).toBeNull();
  });

  it("is duplicated after that row [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(DESKS, "{Control>}d{/Control}");
    await fold();
    await settle();
    await waitFor(() => {
      expect(routes(client)).toContain(PREVIEW);
    });
    expect(bodyAt(client, 1)).toMatchObject({
      target_node_id: id(DESKS),
      source: { node_ids: [id(DESKS)] },
    });
  });
});
