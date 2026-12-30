// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { type render, act, fireEvent, screen, waitFor, within } from "@testing-library/react";
import { Selection } from "@tiptap/pm/state";
import type { Editor } from "@tiptap/react";
import { userEvent } from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { NodeList } from "@/components/grid/nodes";
import { example, type Problem, reshaped } from "@/test/fixtures";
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
  emptyRow,
  FILE,
  GIVEN_UP,
  grid,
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
  release,
  REMOVE,
  REVIEW,
  routes,
  sent,
  show,
  showTwo,
  STRUCTURE,
  TASK,
  type,
  typeNew,
  UNDO,
  undo,
  UP,
  writes,
} from "@/test/gesture-queue-kit";
import { APPLY } from "@/test/paste-grid";
import { address, router } from "@/test/gesture-queue-state";
import { releaseReading } from "@/test/held-reading";

// What is typed while gestures wait their turn keeps the order asked, and an undo that waits undoes
// what it was aimed at or nothing (US-5740). The gestures themselves are in
// `gesture-queue.dom.test.tsx`.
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

describe("what is typed and the undos that wait [US-5740]", () => {
  it("has the cells validated after an undo leave after it, one by one, and be shown meanwhile [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await undo();
    await type(FILE, "Dossier{Enter}");
    expect(screen.getByText("Dossier")).toBeVisible();
    await type(MILESTONE, "Recette{Enter}");
    await pause();
    expect(routes(client)).toEqual([MOVE]);
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([MOVE, UNDO, TASK, TASK]);
    expect(labels(client, TASK)).toEqual(["Dossier", "Recette"]);
  });

  it("has a cell leave at once where nothing waits, though a write is under way [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 2);
    expect(routes(client)).toEqual([MOVE, TASK]);
    await settle();
  });

  it.each([
    ["a gesture", MOVE, () => press(MILESTONE, UP)],
    ["a label typed in the empty row", CREATE, () => typeNew("Nouvelle{Enter}")],
  ])(
    "has a cell validated while %s waits leave after it, shown meanwhile, and be what the undo asked next undoes [US-5740]",
    async (_, route, ask) => {
      const { client, settle } = show(ANSWERS, false);
      writes(client, FILE);
      await press(REVIEW, UP);
      await ask();
      await type(FILE, "Dossier{Enter}");
      await press(REVIEW, "{Control>}z{/Control}");
      await pause();
      expect(routes(client)).toEqual([MOVE]);
      expect(screen.getByText("Dossier")).toBeVisible();
      await settle();
      await sent(client, 4);
      expect(routes(client)).toEqual([MOVE, route, TASK, UNDO]);
    },
  );

  it("sends the cell that waited though the gesture before it is refused [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: ["nodes_moved", REFUSED_MOVE] }, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await type(FILE, "Dossier{Enter}");
    await settle();
    await sent(client, 3);
    expect(routes(client)).toEqual([MOVE, MOVE, TASK]);
    expect(labels(client, TASK)).toEqual(["Dossier"]);
  });

  it.each([
    [
      "shows another structure",
      (view: ReturnType<typeof render>) => {
        view.rerender(grid(planning, 1, AMENDMENT));
      },
    ],
    [
      "is gone",
      (view: ReturnType<typeof render>) => {
        view.unmount();
      },
    ],
  ])(
    "sends the cells that waited behind a gesture once the grid %s, the gesture forgotten [US-5740]",
    async (_, leave) => {
      const { client, view, settle } = show(ANSWERS, false);
      await press(REVIEW, UP);
      await press(MILESTONE, UP);
      await type(FILE, "Dossier{Enter}");
      await type(DESKS, "Pupitres{Enter}");
      leave(view);
      await sent(client, 3);
      await settle();
      await pause();
      expect(routes(client)).toEqual([MOVE, TASK, TASK]);
      expect(labels(client, TASK)).toEqual(["Dossier", "Pupitres"]);
      expect(client.calls[1]?.path).toContain(STRUCTURE.structure_id);
    },
  );

  it("shows the cell that waits though the grid is read at another address, and sends it from the row read there [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await type(FILE, "Dossier{Enter}");
    address.query = "q=o";
    const nodes = readAnew([DESKS, REVIEW, MILESTONE, FILE]);
    view.rerender(
      grid({
        ...nodes,
        items: nodes.items.map((node) =>
          node.node_id === id(FILE) ? { ...node, lock_version: 41 } : node,
        ),
      }),
    );
    expect(screen.getByText("Dossier")).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
    await settle();
    await sent(client, 3);
    expect(bodyAt(client, 2)).toMatchObject({ label: "Dossier", lock_version: 41 });
  });

  it("tells the cell that waited behind the deletion of its row refused [US-5740]", async () => {
    const gone = { problem: { code: "NOT_FOUND", status: 404 } } as const;
    const { client, answer } = show({ ...ANSWERS, [TASK]: gone });
    await press(REVIEW, UP);
    await press(FILE, REMOVE);
    await type(FILE, "Dossier{Enter}");
    await answer();
    await read([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
    await sent(client, 2);
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    await read([DETAIL, REVIEW, DESKS, MILESTONE]);
    await sent(client, 3);
    expect(routes(client)).toEqual([MOVE, DELETE, TASK]);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Introuvable/);
  });

  it("sends the cell that waited though the grid shows another structure, the undo forgotten [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await undo();
    await type(FILE, "Dossier{Enter}");
    view.rerender(grid(planning, 1, AMENDMENT));
    await settle();
    await sent(client, 2);
    await pause();
    expect(routes(client)).toEqual([MOVE, TASK]);
    expect(client.calls[1]?.path).toContain(STRUCTURE.structure_id);
  });

  it("creates a label typed after a gesture that waits after it, and undoes it by the undo asked next [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await typeNew("Nouvelle{Enter}");
    await undo();
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([MOVE, MOVE, CREATE, UNDO]);
  });

  it("undoes each label typed by the undo asked after it [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await typeNew("Premiere{Enter}");
    await sent(client, 1);
    await undo();
    await typeNew("Seconde{Enter}");
    await undo();
    await settle();
    await sent(client, 4);
    expect(routes(client)).toEqual([CREATE, UNDO, CREATE, UNDO]);
    expect(labels(client, CREATE)).toEqual(["Premiere", "Seconde"]);
  });

  it("keeps a label refused, and those behind it, without holding the other gestures [US-5740]", async () => {
    const refusal = {
      problem: example("node_create_after_not_sibling") as Problem & { status: 422 },
    };
    const { client, settle } = show(
      { ...ANSWERS, [CREATE]: [refusal, { example: "node_created", status: 201 }] },
      false,
    );
    await typeNew("Premiere{Enter}");
    await sent(client, 1);
    await typeNew("Seconde{Enter}");
    await press(REVIEW, UP);
    await settle();
    await sent(client, 2);
    expect(routes(client)).toEqual([CREATE, MOVE]);
    expect(emptyRow()).toHaveTextContent("Premiere");
    expect(emptyRow()).toHaveTextContent("1 libellé attend la ressaisie de celui-ci.");
    await typeNew("{Enter}{Enter}");
    await sent(client, 4);
    expect(labels(client, CREATE)).toEqual(["Premiere", "Premiere", "Seconde"]);
  });
});

describe("an undo behind a gesture that writes nothing [US-5740]", () => {
  it("is given up when that gesture is refused, which is said, the others going on [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] }, false);
    await press(REVIEW, UP);
    await undo();
    await press(MILESTONE, UP);
    await settle();
    await screen.findByText(`« ${labelOf(MILESTONE)} » montée d’un rang.`);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, MOVE]);
    // Asked again, nothing waiting, it is done at once, and what was said goes.
    await undo();
    await sent(client, 3);
    expect(client.calls[2]?.route).toBe(UNDO);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });

  it("is given up when the cell entered before it is refused, the cell validated after it leaving [US-5740]", async () => {
    const refusal = {
      problem: example("node_create_after_not_sibling") as Problem & { status: 422 },
    };
    const { client, settle } = show({ ...ANSWERS, [TASK]: [refusal, "task_attached"] }, false);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 1);
    await undo();
    await type(MILESTONE, "Recette{Enter}");
    await settle();
    await sent(client, 2);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([TASK, TASK]);
  });

  it("is given up when that gesture finds its row gone [US-5740]", async () => {
    const { client, answer } = show();
    await press(FILE, REMOVE);
    await press(FILE, UP);
    await undo();
    await answer();
    await read([DETAIL, DESKS, REVIEW, MILESTONE]);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    // The gesture given up before it stays told beside it.
    expect(screen.getByText(/« Monter » n’a pas été fait/)).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });

  it("is given up when that gesture is no longer offered [US-5740]", async () => {
    const { client, answer } = show();
    await press(DESKS, UP);
    await press(DESKS, UP);
    await undo();
    await answer();
    await read([DESKS, DETAIL, REVIEW, MILESTONE, FILE]);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("is given up when the dialog of that gesture is closed, not validated [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await undo();
    await settle();
    const dialog = await screen.findByRole("dialog", { name: "Insérer au-dessous" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("is given up when the paste before it is abandoned [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await act(async () => {
      cellOf(DESKS).focus();
      await userEvent.paste("Dossier de recette\n");
    });
    await undo();
    await settle();
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.keyboard("{Escape}");
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    expect(routes(client)).toEqual([MOVE, PREVIEW]);
  });

  it("is given up when the paste before it is confirmed, and every row refused in turn [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [APPLY]: "paste_applied" }, false);
    reshaped(client, APPLY, (answer) => ({
      ...answer,
      rejected: [0, 1, 2].map((row) => ({ row, code: "INACTIVE_REFERENCE_OBJECT" as const })),
    }));
    await press(REVIEW, UP);
    await act(async () => {
      cellOf(DESKS).focus();
      await userEvent.paste("Dossier\nPlan\nEssais\n");
    });
    await undo();
    await settle();
    const dialog = await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.click(within(dialog).getByRole("button", { name: "Appliquer le collage" }));
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, PREVIEW, APPLY]);
  });

  it("is done when it was aimed at a gesture asked since, which wrote, the one behind it given up [US-5740]", async () => {
    const { client, settle } = show({ ...ANSWERS, [MOVE]: [REFUSED_MOVE, "nodes_moved"] }, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await undo();
    await undo();
    await settle();
    await sent(client, 3);
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, MOVE, UNDO]);
  });

  it("is done when the gesture refused came before the cell it was aimed at, under way still [US-5740]", async () => {
    const { client, first, second } = showTwo({ ...ANSWERS, [MOVE]: [REFUSED_MOVE] });
    writes(client, FILE);
    await press(REVIEW, UP);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 2);
    await undo();
    await release(first);
    await screen.findByRole("alert");
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
    await release(second);
    await sent(client, 3);
    expect(routes(client)).toEqual([MOVE, TASK, UNDO]);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });

  it.each([
    ["the first of two is refused, the last one written", MILESTONE, [TASK, TASK, UNDO]],
    ["the last of two is refused, the first one written", FILE, [TASK, TASK]],
  ])("is judged by the last cell under way when %s [US-5740]", async (_, written, expected) => {
    const { client, first, second } = showTwo(ANSWERS);
    writes(client, written);
    await type(FILE, "Dossier{Enter}");
    await type(MILESTONE, "Recette{Enter}");
    await sent(client, 2);
    await undo();
    // The one written answers first: the refusal comes on what is known done already.
    await release(written === FILE ? first : second);
    await release(written === FILE ? second : first);
    await screen.findAllByRole("alert");
    await pause();
    expect(routes(client)).toEqual(expected);
    expect(screen.queryByText(GIVEN_UP) === null).toBe(written === MILESTONE);
  });

  it("is given up when the cell before it, at its turn, finds its value written already [US-5740]", async () => {
    const { client, answer } = show();
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await type(FILE, "Dossier{Enter}");
    await undo();
    await answer();
    /** The rows read anew, the label typed already written by somebody else. */
    const written = async () => {
      const nodes = readAnew([DETAIL, REVIEW, DESKS, MILESTONE, FILE]);
      await act(async () => {
        releaseReading(
          grid({
            ...nodes,
            items: nodes.items.map((node) =>
              node.node_id === id(FILE)
                ? ({ ...node, task: { ...node.task, label: "Dossier" } } as typeof node)
                : node,
            ),
          }),
        );
        await Promise.resolve();
      });
    };
    await written();
    await waitFor(() => {
      expect(router.refresh).toHaveBeenCalledTimes(2);
    });
    await written();
    expect(await screen.findByText(GIVEN_UP)).toBeVisible();
    await pause();
    expect(routes(client)).toEqual([MOVE, MOVE]);
  });

  it("is done when a duplication asked before the cell it was aimed at is abandoned [US-5740]", async () => {
    const { client, settle } = show(
      { ...ANSWERS, [PREVIEW]: "paste_plan_unknown_category" },
      false,
    );
    writes(client, FILE);
    fireEvent.keyDown(cellOf(REVIEW), { key: "d", ctrlKey: true });
    await sent(client, 1);
    await type(FILE, "Dossier{Enter}");
    await sent(client, 2);
    await pause();
    await undo();
    await settle();
    await screen.findByRole("dialog", { name: "Coller depuis un tableur" });
    await userEvent.keyboard("{Escape}");
    await sent(client, 3);
    expect(routes(client)).toEqual([PREVIEW, TASK, UNDO]);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });

  it("is done behind gestures that wrote, and nothing is said given up [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await press(MILESTONE, UP);
    await undo();
    await settle();
    await sent(client, 3);
    expect(routes(client)).toEqual([MOVE, MOVE, UNDO]);
    expect(screen.queryByText(GIVEN_UP)).toBeNull();
  });
});

describe("what is half typed keeps the focus [US-5740]", () => {
  it("leaves the field of an entry open while a duplication applies, and writes nothing of it [US-5740]", async () => {
    const copy = {
      ...planning.items[REVIEW],
      node_id: "01926f3a-7c00-7000-8000-000000009999",
    } as NodeList["items"][number];
    const { client, view, settle } = show(
      {
        ...ANSWERS,
        [PREVIEW]: "paste_plan_inserting_reordered",
        [APPLY]: "paste_applied",
      },
      false,
    );
    reshaped(client, APPLY, (answer) => ({ ...answer, nodes: [copy] }));
    fireEvent.keyDown(cellOf(REVIEW), { key: "d", ctrlKey: true });
    await sent(client, 1);
    await type(FILE, "Dos");
    await settle();
    await sent(client, 2);
    await pause();
    view.rerender(grid({ ...planning, items: [...planning.items, copy] }));
    await pause();
    expect(routes(client)).toEqual([PREVIEW, APPLY]);
    expect(screen.getByDisplayValue("Dos")).toHaveFocus();
    // Abandoned, not put off: the entry closed, the rows read anew do not take the focus there.
    fireEvent.keyDown(screen.getByDisplayValue("Dos"), { key: "Escape" });
    await pause();
    view.rerender(grid({ ...planning, items: [...planning.items, copy] }));
    await pause();
    expect(cellOf(FILE)).toHaveFocus();
  });

  it("leaves the label typed in the empty row while a duplication applies, and creates nothing of it [US-5740]", async () => {
    const copy = {
      ...planning.items[REVIEW],
      node_id: "01926f3a-7c00-7000-8000-000000009999",
    } as NodeList["items"][number];
    const { client, view, settle } = show(
      {
        ...ANSWERS,
        [PREVIEW]: "paste_plan_inserting_reordered",
        [APPLY]: "paste_applied",
      },
      false,
    );
    reshaped(client, APPLY, (answer) => ({ ...answer, nodes: [copy] }));
    fireEvent.keyDown(cellOf(REVIEW), { key: "d", ctrlKey: true });
    await sent(client, 1);
    await typeNew("Nou");
    await settle();
    await sent(client, 2);
    await pause();
    view.rerender(grid({ ...planning, items: [...planning.items, copy] }));
    await pause();
    expect(routes(client)).toEqual([PREVIEW, APPLY]);
    expect(screen.getByDisplayValue("Nou")).toHaveFocus();
  });

  it("opens no dialog while the description is typed, and saves nothing of it before [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await userEvent.click(screen.getByRole("button", { name: "Détails" }));
    const text = await screen.findByRole("textbox", { name: "Description de la tâche" });
    await userEvent.click(text);
    const { editor } = text as unknown as { editor: Editor };
    act(() => {
      editor.view.dispatch(
        editor.state.tr.insertText("Dos", Selection.atEnd(editor.state.doc).from),
      );
    });
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(routes(client)).toEqual([MOVE]);
    expect(text).toHaveFocus();
    // The link form is part of the editor: the address typed there is not interrupted either,
    // though leaving the text has saved it.
    await userEvent.click(screen.getByRole("button", { name: "Lien" }));
    await sent(client, 2);
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("textbox", { name: "Adresse du lien" })).toHaveFocus();
    // Left for the grid: the dialog of the insertion opens.
    await act(async () => {
      cellOf(FILE).focus();
      await Promise.resolve();
    });
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([MOVE, TASK]);
  });

  it("keeps the queue held while the focus of the editor only seems to leave [US-5740]", async () => {
    const { client, settle } = show(ANSWERS, false);
    await press(REVIEW, UP);
    await choose(DESKS, "Insérer au-dessous");
    await userEvent.click(screen.getByRole("button", { name: "Détails" }));
    const text = await screen.findByRole("textbox", { name: "Description de la tâche" });
    await userEvent.click(text);
    await settle();
    await pause();
    // The window left: no element is named next, and the focus of the document has not moved.
    fireEvent.focusOut(text);
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    // The label of the address, pressed, then the form closed by its button of the toolbar.
    await userEvent.click(screen.getByRole("button", { name: "Lien" }));
    const address = screen.getByRole("textbox", { name: "Adresse du lien" });
    await userEvent.click(screen.getByText("Adresse du lien"));
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(address).toHaveFocus();
    // A button of the form takes no focus, as in Safari; a field is pressed as ever.
    const form = screen.getByRole("group", { name: "Adresse du lien" });
    expect(fireEvent.mouseDown(within(form).getByRole("button", { name: "Annuler" }))).toBe(false);
    expect(fireEvent.mouseDown(address)).toBe(true);
    await userEvent.click(screen.getByRole("button", { name: "Lien" }));
    await waitFor(() => {
      expect(text).toHaveFocus();
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    // Left for the body: the dialog opens.
    act(() => {
      text.blur();
    });
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([MOVE]);
  });

  it("holds nothing any more once the row described is gone, its field never left [US-5740]", async () => {
    const { client, view, settle } = show(ANSWERS, false);
    await press(FILE, REMOVE);
    await choose(DESKS, "Insérer au-dessous");
    await userEvent.click(cellOf(FILE));
    await userEvent.click(screen.getByRole("button", { name: "Détails" }));
    await userEvent.click(await screen.findByRole("textbox", { name: "Description de la tâche" }));
    await settle();
    await pause();
    expect(screen.queryByRole("dialog")).toBeNull();
    view.rerender(grid(readAnew([DETAIL, DESKS, REVIEW, MILESTONE])));
    expect(await screen.findByRole("dialog", { name: "Insérer au-dessous" })).toBeVisible();
    expect(routes(client)).toEqual([DELETE]);
  });
});
