// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { ROW_SHADE } from "@/components/grid/row-selection";
import { type CommandOffer, findOffer } from "@/components/commands/offer";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectCommandRule } from "@/test/command-rule";
import { expectAccessible } from "@/test/axe";
import { atCommit, atFocus } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
} from "@/test/fixtures";
import { browserOffline } from "@/test/offline";

import type { BreakdownKind, WorkBreakdown } from "./settings-grids";
import { WorkBreakdownList } from "./settings-lists";

// The server of Next, as far as the grid needs it: the fake back, the page read anew once the work
// breakdown is written, the address it reads.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// A write whose server action rejects once `until` settles — the API out of reach, as `fetch`
// rejects in the browser —; none, and the action asks the fake back.
const failing = vi.hoisted((): { until: Promise<void> | undefined } => ({ until: undefined }));
vi.mock("@/api/actions/projects", async (original) => {
  const actual = await original<typeof import("@/api/actions/projects")>();
  return {
    ...actual,
    setWorkBreakdown: async (...asked: Parameters<typeof actual.setWorkBreakdown>) => {
      if (failing.until === undefined) {
        return actual.setWorkBreakdown(...asked);
      }
      await failing.until;
      throw new TypeError("Failed to fetch");
    },
  };
});
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/settings",
  useSearchParams: () => new URLSearchParams(),
}));

type Problem = components["schemas"]["Problem"];
type Project = components["schemas"]["Project"];

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const SET = "PUT /projects/{project_id}/work-breakdown";
const AVAILABLE: CommandOffer = { is_available: true, missing_conditions: [] };
const WHOLE = example("work_breakdown") as WorkBreakdown;
const PACKAGE = "Lot 1";
const ITEM = "Poste 1.1";
const DELIVERABLE = "Procès-verbal de réception usine des armoires";
const ADDED = "Poste 1.2";
// The label of the lot and of the post of the default work breakdown.
const START = "Rénovation du poste de livraison";

/** An element of the witness, by the end of its identifier. */
const id = (number: number) => `01926f3a-7c00-7000-8000-000000000${String(number)}`;

/** A label between French quotes, as the catalogue writes it. */
const quoted = (label: string) => `«\u00a0${label}\u00a0»`;

/** The same, as a matcher of text reads it, its spaces normalised. */
const read = (label: string) => `« ${label} »`;

/** The work breakdown of the witness as `setWorkBreakdown` writes it, an element changed or not. */
function witness(items: unknown[] = [writtenItem()]) {
  return { work_packages: [{ work_package_id: id(711), label: PACKAGE, order_items: items }] };
}

/** The order item of the witness as `setWorkBreakdown` writes it. */
function writtenItem(label = ITEM, deliverables: unknown[] = [writtenDeliverable()]) {
  return { order_item_id: id(712), label, deliverables };
}

/** The deliverable of the witness as `setWorkBreakdown` writes it. */
function writtenDeliverable() {
  return { deliverable_id: id(713), label: DELIVERABLE };
}

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient({ [SET]: "work_breakdown_saved", ...answers }, timing);
  server.client = client;
  return client;
}

/**
 * The work breakdown of the witness, in French, read whole unless another reading is shown; `whole`
 * is the one the page read whole besides, which a gesture starts from.
 */
function list(
  offer: CommandOffer = AVAILABLE,
  shown: WorkBreakdown = WHOLE,
  kinds: readonly BreakdownKind[] = [],
  whole: WorkBreakdown = WHOLE,
) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <WorkBreakdownList
          breakdown={shown}
          project={PROJECT}
          kinds={kinds}
          editing={{ project: PROJECT, offer, counter: shown.lock_version, whole }}
        />
      </PendingAddress>
    </NextIntlClientProvider>
  );
}

/** The grid of the work breakdown. */
function grid(): HTMLElement {
  return screen.getByRole("treegrid", { name: "Lotissement" });
}

/** The status that says what the last write did: the commands' and the gestures' each have one. */
function told(): HTMLElement {
  const said = screen.getAllByRole("status").find((status) => status.textContent !== "");
  if (said === undefined) {
    throw new Error("no status says anything");
  }
  return said;
}

/** The labels of the rows of the grid, and its totals. */
function shown(): string[] {
  const rows = within(grid()).getAllByRole("row");
  return [
    ...rows
      .slice(1, -1)
      .map((row) => row.querySelector('[data-column="label"]')?.textContent ?? ""),
    rows.at(-1)?.textContent ?? "",
  ];
}

/** The bodies of the work breakdowns written. */
function written(client: FakeClient): unknown[] {
  return client.calls.filter((call) => call.route === SET).map((call) => call.body);
}

/** The cell of the label of a row, made the active one. */
async function activate(label: string, nth = 0): Promise<HTMLElement> {
  const cell = within(grid()).getAllByText(label)[nth]?.closest("td") ?? null;
  if (cell === null) {
    throw new Error(`no cell holds ${label}`);
  }
  await userEvent.click(cell);
  return cell;
}

/** Open the menu of the cell of a row from the keyboard, and press one of its commands. */
async function fromMenu(label: string, command: string, nth = 0): Promise<void> {
  await activate(label, nth);
  await userEvent.keyboard("{Shift>}{F10}{/Shift}");
  const menu = screen.getByRole("menu", { name: "Menu de la cellule" });
  await userEvent.click(within(menu).getByRole("menuitem", { name: command }));
}

/** Type a label in the dialog open, and send it. */
async function enter(label: string): Promise<HTMLElement> {
  const dialog = screen.getByRole("dialog");
  const field = within(dialog).getByRole("textbox", { name: "Libellé" });
  await userEvent.clear(field);
  await userEvent.type(field, label);
  await userEvent.click(within(dialog).getByRole("button", { name: /^(Créer|Enregistrer)$/ }));
  return dialog;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  sessionStorage.clear();
  forgetMessages();
});

afterEach(() => {
  failing.until = undefined;
  vi.restoreAllMocks();
  refresh.mockClear();
  router.refresh.mockClear();
  router.push.mockClear();
});

beforeEach(browserOffline);

describe("the work breakdown edited in its grid", () => {
  it("adds an order item without a deliverable beside one that has none, and sends the work breakdown whole with both, the new one without an identifier [WF-PRJ-0020-A]", async () => {
    // Un poste peut être créé sans livrable. The default work breakdown: a lot, and a post that
    // holds no deliverable.
    const client = serve();
    const start = example("work_breakdown_default") as WorkBreakdown;
    render(list(AVAILABLE, start, [], start));
    expect(shown()).toEqual([START, START, "1 lot et 1 poste"]);
    await fromMenu(START, `Ajouter un poste au lot ${quoted(START)}`);
    await enter(ADDED);
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([
      {
        work_packages: [
          {
            work_package_id: id(714),
            label: START,
            order_items: [
              { order_item_id: id(715), label: START, deliverables: [] },
              { label: ADDED, deliverables: [] },
            ],
          },
        ],
        lock_version: 1,
      },
    ]);
  });

  it("has no accessibility violation in the dialog that adds an element", async () => {
    serve();
    render(list());
    await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
    expect(screen.getByRole("dialog")).toHaveAccessibleName(
      `Nouveau poste du lot ${quoted(PACKAGE)}`,
    );
    await expectAccessible(screen.getByRole("dialog"));
  });

  it("adds an order item from the menu of a cell, sends the work breakdown whole with it and no identifier, and shows the reading answered", async () => {
    const client = serve();
    render(list());
    await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
    await enter(ADDED);
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    // The marks of the reading are not written; the element added has no identifier.
    expect(written(client)).toEqual([
      {
        ...witness([writtenItem(), { label: ADDED, deliverables: [] }]),
        lock_version: 1,
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    // The reading answered, as the server gives it: the order item with its identifier and the
    // deliverable it holds there.
    expect(shown()).toEqual([
      PACKAGE,
      ITEM,
      DELIVERABLE,
      ADDED,
      "Procès-verbal de mise en service",
      "1 lot, 2 postes et 2 livrables",
    ]);
    expect(told()).toHaveTextContent(`Poste ${read(ADDED)} ajouté.`);
    expect(within(grid()).getByText(PACKAGE).closest("td")).toHaveFocus();
  });

  it("names the dialog of a deliverable added under an order item by the order item, as the menu of its cell does", async () => {
    serve();
    render(list());
    await fromMenu(ITEM, `Ajouter un livrable au poste ${quoted(ITEM)}`);
    expect(screen.getByRole("dialog")).toHaveAccessibleName(
      `Nouveau livrable du poste ${quoted(ITEM)}`,
    );
  });

  it("adds a work package and renames an element from the bar of the grid, on the row of the active cell", async () => {
    const client = serve({ [SET]: ["work_breakdown_saved", "work_breakdown_saved"] });
    render(list());
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    await userEvent.click(create);
    expect(screen.getByRole("dialog")).toHaveAccessibleName("Nouveau lot");
    await enter("Études");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(create).toHaveFocus();
    await activate(ITEM);
    await userEvent.click(
      screen.getByRole("button", { name: `Renommer le poste ${quoted(ITEM)}` }),
    );
    expect(screen.getByRole("textbox", { name: "Libellé" })).toHaveValue(ITEM);
    await enter("Armoires de commande");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)).toEqual([
      {
        work_packages: [...witness().work_packages, { label: "Études", order_items: [] }],
        lock_version: 1,
      },
      // The second gesture starts from the reading the first one answered, and its counter.
      {
        work_packages: [
          {
            ...witness([
              writtenItem("Armoires de commande"),
              {
                order_item_id: id(716),
                label: ADDED,
                deliverables: [
                  { deliverable_id: id(717), label: "Procès-verbal de mise en service" },
                ],
              },
            ]).work_packages[0],
          },
        ],
        lock_version: 2,
      },
    ]);
    expect(told()).toHaveTextContent(`Poste renommé ${read("Armoires de commande")}.`);
  });

  it("marks the row of the active cell by data-active-row, and the bar acts on that row, the focus on the bar [US-3690]", async () => {
    serve();
    render(list());
    const marked = () =>
      within(grid())
        .getAllByRole("row")
        .filter((row) => row.hasAttribute("data-active-row"));
    const cell = await activate(ITEM);
    const row = cell.closest("tr");
    expect(marked()).toEqual([row]);
    // The focus goes to the bar: the mark stays on the same row.
    const add = screen.getByRole("button", {
      name: `Ajouter un livrable au poste ${quoted(ITEM)}`,
    });
    add.focus();
    expect(add).toHaveFocus();
    expect(cell).not.toHaveFocus();
    expect(marked()).toEqual([row]);
    expect(row).toHaveClass(ROW_SHADE);
    // The command acts on the marked row.
    await userEvent.click(
      screen.getByRole("button", { name: `Renommer le poste ${quoted(ITEM)}` }),
    );
    expect(screen.getByRole("textbox", { name: "Libellé" })).toHaveValue(ITEM);
  });

  it.each([
    ["Ajouter un livrable au poste", "Ajoute un poste à ce lot, ou un livrable à ce poste."],
    ["Renommer le poste", "Change le libellé de cet élément du lotissement."],
    ["Supprimer le poste", "Supprime cet élément du lotissement, avec ce qu’il contient."],
  ])("names the row marked in the tooltip of « %s » [US-3690]", async (command, help) => {
    serve();
    render(list());
    await activate(ITEM);
    // A key first: after a click, a focus no key preceded opens no tooltip (radix-ui 1.10).
    await userEvent.keyboard("{Shift}");
    const button = screen.getByRole("button", { name: `${command} ${quoted(ITEM)}` });
    act(() => {
      button.focus();
    });
    // The tooltip describes the button by its help; its text names the row marked, then says it.
    const tooltip = await screen.findByRole("tooltip");
    expect(tooltip).toHaveTextContent(help);
    // (Radix repeats the help in the copy it hides for the screen readers.)
    const shown = document.querySelector('[data-slot="tooltip-content"]');
    expect((shown?.textContent ?? "").replace(/\s+/g, " ")).toBe(
      `${command} ${read(ITEM)}${help}${help}`,
    );
  });

  it.each([
    [
      PACKAGE,
      `le lot ${quoted(PACKAGE)}`,
      "Le lot, ses postes et leurs livrables seront supprimés. Les tâches de la révision en cours qui portent le lot ou l’un de ses postes restent et perdent leur rattachement\u00a0; les révisions marquées le gardent.",
      { work_packages: [] },
      `Lot ${read(PACKAGE)} supprimé.`,
    ],
    [
      ITEM,
      `le poste ${quoted(ITEM)}`,
      "Le poste et ses livrables seront supprimés. Les tâches de la révision en cours qui portent le poste restent et perdent leur rattachement\u00a0; les révisions marquées le gardent.",
      witness([]),
      `Poste ${read(ITEM)} supprimé.`,
    ],
    [
      DELIVERABLE,
      `le livrable ${quoted(DELIVERABLE)}`,
      "Le livrable sera supprimé.",
      witness([writtenItem(ITEM, [])]),
      `Livrable ${read(DELIVERABLE)} supprimé.`,
    ],
  ])(
    "confirms the deletion of « %s », saying what goes with it, then sends the work breakdown without it",
    async (label, element, hint, sent, said) => {
      const client = serve();
      render(list());
      await fromMenu(label, `Supprimer ${element}`);
      const confirmation = screen.getByRole("dialog", { name: `Supprimer ${element}\u00a0?` });
      expect(confirmation).toHaveAccessibleDescription(hint);
      expect(client.calls).toEqual([]);
      await userEvent.click(within(confirmation).getByRole("button", { name: "Supprimer" }));
      await vi.waitFor(() => {
        expect(told()).toHaveTextContent(said);
      });
      expect(written(client)).toEqual([{ ...sent, lock_version: 1 }]);
      expect(screen.queryByRole("dialog")).toBeNull();
    },
  );

  it("refuses an empty label before asking, at its field", async () => {
    const client = serve();
    render(list());
    await userEvent.click(screen.getByRole("button", { name: "Nouveau lot" }));
    await enter(" ");
    const field = screen.getByRole("textbox", { name: "Libellé" });
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Une valeur est requise.");
    expect(field).toHaveFocus();
    expect(client.calls).toEqual([]);
  });

  it.each([["work_breakdown_label_required", "Une valeur est requise."]])(
    "says at the field of the dialog a refusal %s that points at the element it adds, the dialog kept",
    async (refusal, sentence) => {
      serve({ [SET]: { problem: example(refusal) as Problem & { status: 422 } } });
      render(list());
      await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
      const dialog = await enter(ADDED);
      const field = within(dialog).getByRole("textbox", { name: "Libellé" });
      // The focus comes after the commit that says the refusal at the field (#1484).
      await vi.waitFor(() => {
        expect(field).toHaveFocus();
      });
      expect(field).toHaveAttribute("aria-invalid", "true");
      expect(field).toHaveAccessibleDescription(sentence);
      expect(within(dialog).queryByRole("alert")).toBeNull();
      expect(refresh).not.toHaveBeenCalled();
    },
  );

  it("says outside the label a refusal that points at the identifier of the element it renames, not named as another element", async () => {
    // « Poste 1.2 », the second post of the work breakdown saved, renamed; the server refuses its
    // identifier, which the user cannot correct in the label.
    const saved = example("work_breakdown_saved") as WorkBreakdown;
    serve({
      [SET]: { problem: example("work_breakdown_unknown_item") as Problem & { status: 422 } },
    });
    render(list(AVAILABLE, saved, [], saved));
    await fromMenu(ADDED, `Renommer le poste ${quoted(ADDED)}`);
    const dialog = await enter("Armoires de commande");
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    expect(within(dialog).getByRole("textbox", { name: "Libellé" })).not.toHaveAttribute(
      "aria-invalid",
    );
    expect(within(dialog).queryByText(/^Poste «/)).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("notes once a refusal said at the field of the dialog, its rest told under it, the field described by its refusal as it takes the focus", async () => {
    serve({
      [SET]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            { pointer: "/work_packages/0/order_items/1/label", code: "VALUE_REQUIRED" },
            { pointer: "/lock_version", code: "VALUE_REQUIRED" },
          ],
        },
      },
    });
    render(list());
    await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
    const dialog = screen.getByRole("dialog");
    const field = within(dialog).getByRole("textbox", { name: "Libellé" });
    await userEvent.type(field, ADDED);
    // Described by its refusal as it takes the focus, never before the commit that says it (#1484).
    const focusing = atFocus(field);
    await userEvent.click(within(dialog).getByRole("button", { name: "Créer" }));
    await vi.waitFor(() => {
      expect(field).toHaveFocus();
    });
    expect(focusing.stop()).toEqual(["Une valeur est requise."]);
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(within(dialog).getByRole("alert")).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides.",
        // The two fields refused for the same reason: the reason said once (#1181).
        detail: "Une valeur est requise.",
        object: ADDED,
      }),
    ]);
  });

  it("says at the field only the first refusal of the label of the element the dialog writes, the second kept in the history of the messages", async () => {
    serve({
      [SET]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [
            { pointer: "/work_packages/0/order_items/1/label", code: "VALUE_REQUIRED" },
            { pointer: "/work_packages/0/order_items/1/label", code: "VALUE_TOO_LONG" },
          ],
        },
      },
    });
    render(list());
    await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
    const dialog = await enter(ADDED);
    const field = within(dialog).getByRole("textbox", { name: "Libellé" });
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Une valeur est requise.");
    expect(within(dialog).queryByText(/^Poste «/)).toBeNull();
    // The second refusal of the label is out of the field: the notice under the dialog says only
    // the generic sentence, and both reasons are kept in the history of the messages.
    expect(field).not.toHaveAccessibleDescription(/trop longue/);
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        detail: "Une valeur est requise. La valeur est trop longue.",
      }),
    ]);
  });

  it("names the element a refusal points at when it is not the one the dialog writes", async () => {
    // The order item added first; then « Poste 1.1 » renamed, the server refusing the order item
    // added after it, sent with the identifier « Poste 1.1 » bears.
    serve({
      [SET]: [
        "work_breakdown_saved",
        { problem: example("work_breakdown_duplicate_item") as Problem & { status: 422 } },
      ],
    });
    render(list());
    await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
    await enter(ADDED);
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    await fromMenu(ITEM, `Renommer le poste ${quoted(ITEM)}`);
    const dialog = await enter("Armoires de commande");
    const alerts = await within(dialog).findAllByRole("alert");
    expect(alerts.map((alert) => alert.textContent)).toEqual([
      expect.stringContaining("Les données saisies ne sont pas valides."),
      `Poste ${quoted(ADDED)}\u00a0: Cet élément figure déjà plus haut dans le lotissement saisi\u00a0: chacun ne s’écrit qu’une fois.`,
    ]);
    expect(within(dialog).getByRole("textbox", { name: "Libellé" })).not.toHaveAttribute(
      "aria-invalid",
    );
  });

  it("says under the dialog a write the server refuses while a background task runs, naming the condition [WF-IHM-0090-A]", async () => {
    // No Vérif carries this case: the body of WF-IHM-0090-A does, for a command a state of the
    // project makes momentarily impossible (the gap is open in #1687).
    serve({
      [SET]: { problem: example("work_breakdown_background_task") as Problem & { status: 409 } },
    });
    render(list());
    await userEvent.click(screen.getByRole("button", { name: "Nouveau lot" }));
    // Whether the dialog was still busy in the commit that told the refusal: the request over,
    // never while it holds a press (#1484).
    const opened = screen.getByRole("dialog");
    const busyWhenTold = atCommit(
      opened,
      () => within(opened).queryByRole("alert") !== null,
      () => opened.querySelector('button[type="submit"]')?.getAttribute("aria-busy") ?? null,
    );
    const dialog = await enter("Études");
    expect(await within(dialog).findByRole("alert")).toBeInTheDocument();
    expect(busyWhenTold.stop()).toEqual(["false"]);
    expect(within(dialog).getByRole("alert")).toHaveTextContent(
      "L’état actuel ne permet pas cette opération. Condition non remplie : aucun traitement de fond en cours sur l’objet.",
    );
    expect(screen.getByRole("dialog")).toBe(dialog);
  });

  it("says the version stale under the dialog, with the offer to read the page anew", async () => {
    serve({
      [SET]: { problem: example("work_breakdown_stale") as Problem & { status: 412 } },
    });
    render(list());
    await userEvent.click(screen.getByRole("button", { name: "Nouveau lot" }));
    const dialog = await enter("Études");
    expect(await within(dialog).findByRole("alert")).toHaveTextContent(
      "Quelqu’un a modifié cette donnée entre-temps",
    );
    await userEvent.click(within(dialog).getByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("sends nothing and says so when the element a gesture is about is not in the work breakdown read whole", async () => {
    // The grid shows a reading filtered that holds « Poste 1.1 »; the work breakdown read whole,
    // from which a gesture starts, no longer does (the default one).
    const client = serve();
    render(
      list(
        AVAILABLE,
        example("work_breakdown_order_items") as WorkBreakdown,
        ["order_item"],
        example("work_breakdown_default") as WorkBreakdown,
      ),
    );
    await activate(ITEM);
    await userEvent.click(
      screen.getByRole("button", { name: `Renommer le poste ${quoted(ITEM)}` }),
    );
    await enter("Armoires de commande");
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(client.calls).toEqual([]);
    expect(told()).toHaveTextContent(
      `Le poste ${read(ITEM)} n’est plus dans le lotissement lu : rien n’a été envoyé. Rechargez la page.`,
    );
  });

  it.each([
    ["stale", "work_breakdown_stale", "Quelqu’un a modifié cette donnée entre-temps", DELIVERABLE],
    [
      "refused for another element",
      "work_breakdown_duplicate_item",
      `Poste ${quoted(ADDED)}\u00a0: Cet élément figure déjà plus haut dans le lotissement saisi`,
      "Procès-verbal de mise en service",
    ],
  ])(
    "says above the grid a deletion the server refuses (%s), the confirmation closed, the work breakdown unchanged",
    async (_case, refusal, said, label) => {
      const saved = example("work_breakdown_saved") as WorkBreakdown;
      const client = serve({ [SET]: { problem: example(refusal) as Problem & { status: 412 } } });
      render(list(AVAILABLE, saved, [], saved));
      await fromMenu(label, `Supprimer le livrable ${quoted(label)}`);
      await userEvent.click(
        within(screen.getByRole("dialog")).getByRole("button", { name: "Supprimer" }),
      );
      await vi.waitFor(() => {
        expect(screen.queryByRole("dialog")).toBeNull();
      });
      expect(written(client)).toHaveLength(1);
      expect(screen.getAllByRole("alert").map((alert) => alert.textContent)).toContainEqual(
        expect.stringContaining(said),
      );
      expect(within(grid()).getByText(label)).toBeInTheDocument();
    },
  );

  it("creates a work package from a filled button in the header of its card, and keeps the bar of the grid for the commands on a row [US-3800] [#3546]", () => {
    serve();
    const { container } = render(list());
    const card = screen.getByRole("region", { name: "Lotissement" });
    const create = within(card).getByRole("button", { name: "Nouveau lot" });
    expect(create.closest('[data-slot="section-card-principal"]')).toHaveAttribute(
      "data-does",
      "create",
    );
    expect(create.closest('[data-slot="section-card-commands"]')).not.toBeNull();
    // The bar of the grid does not repeat it.
    expect(
      within(card.querySelector<HTMLElement>("[data-grid-toolbar]") ?? card).queryByRole("button", {
        name: "Nouveau lot",
      }),
    ).toBeNull();
    expectCommandRule(container);
  });

  it("presents the commands of the bar on a row unavailable while no row is active, and says to select one [US-3800] [#3546]", async () => {
    serve();
    render(list());
    // The header row of the grid is active: no element to act on.
    await activate(PACKAGE);
    await userEvent.keyboard("{ArrowUp}");
    const bar = screen
      .getByRole("region", { name: "Lotissement" })
      .querySelector("[data-grid-toolbar]");
    const names = ["Ajouter un élément", "Renommer", "Supprimer"];
    for (const name of names) {
      const command = within(bar as HTMLElement).getByRole("button", { name });
      expect(command).toHaveAttribute("aria-disabled", "true");
      expect(command).toHaveAccessibleDescription("Sélectionnez d’abord une ligne du lotissement.");
      await userEvent.click(command);
      expect(screen.queryByRole("dialog")).toBeNull();
    }
    // A row made active: the commands name it and open.
    await activate(PACKAGE);
    const rename = screen.getByRole("button", { name: `Renommer le lot ${quoted(PACKAGE)}` });
    expect(rename).not.toHaveAttribute("aria-disabled");
    expect(within(bar as HTMLElement).queryByRole("button", { name: "Renommer" })).toBeNull();
    await userEvent.click(rename);
    expect(screen.getByRole("dialog")).toBeVisible();
  });

  it("offers its creation in an empty work breakdown, which says it holds no order item", () => {
    serve();
    render(list(AVAILABLE, { ...WHOLE, work_packages: [] }));
    expect(screen.getByRole("button", { name: "Nouveau lot" })).toBeVisible();
    expect(within(grid()).getByText("Aucun poste")).toBeInTheDocument();
  });

  it("writes from the work breakdown read whole while the grid shows a reading filtered, which keeps its rows and counts what it retains", async () => {
    const client = serve();
    render(list(AVAILABLE, example("work_breakdown_order_items") as WorkBreakdown, ["order_item"]));
    // The work package is there for the context of its order item: the totals count the order
    // item alone (#574).
    expect(shown()).toEqual([PACKAGE, ITEM, "1 poste"]);
    await activate(ITEM);
    await userEvent.click(
      screen.getByRole("button", { name: `Renommer le poste ${quoted(ITEM)}` }),
    );
    await enter("Armoires de commande");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(1);
    });
    expect(written(client)).toEqual([
      { ...witness([writtenItem("Armoires de commande")]), lock_version: 1 },
    ]);
    expect(shown()).toEqual([PACKAGE, ITEM, "1 poste"]);
  });

  it("keeps its commands waiting while a write of the dialog closed is under way, then opens on the counter the answer brings (#661, #734) [US-4810]", async () => {
    const { timing, release } = held();
    const client = serve({}, timing);
    render(list());
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    await userEvent.click(create);
    const dialog = await enter("Études");
    await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // Opened anew now, a dialog would write from the counter 1, which the answer replaces: the
    // command, which has the focus back, waits and says why.
    expect(create).toHaveFocus();
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAttribute("aria-busy", "true");
    // The focus given back opens no tooltip (US-4810): the condition alone describes the command.
    expect(screen.queryByRole("tooltip")).toBeNull();
    expect(create).toHaveAccessibleDescription(CATALOGUES.fr.reference.form.writing);
    await userEvent.click(create);
    expect(screen.queryByRole("dialog")).toBeNull();
    release();
    expect(await screen.findByText(`Lot ${read("Études")} ajouté.`)).toBeInTheDocument();
    expect(create).not.toHaveAttribute("aria-disabled");
    await userEvent.click(create);
    await enter("Essais");
    await vi.waitFor(() => {
      expect(written(client)).toHaveLength(2);
    });
    expect(written(client)[1]).toMatchObject({ lock_version: 2 });
  });

  it.each([
    ["answered", {}, "status", `Poste ${quoted(ADDED)} ajouté.`],
    [
      "refused",
      { [SET]: { problem: example("work_breakdown_label_required") as Problem & { status: 422 } } },
      "alert",
      `Poste ${quoted(ADDED)}\u00a0: Une valeur est requise.`,
    ],
    ["rejected, the API out of reach", {}, "alert", "Le service est injoignable"],
  ] satisfies [string, FakeAnswers, "status" | "alert", string][])(
    "frees its commands once a write of the dialog closed is %s, says it above the grid, and opens a dialog again (#734)",
    async (outcome, answers, role, said) => {
      const { timing, until, release } = held();
      failing.until = outcome.startsWith("rejected") ? until : undefined;
      const client = serve(answers, timing);
      render(list());
      await fromMenu(PACKAGE, `Ajouter un poste au lot ${quoted(PACKAGE)}`);
      const dialog = await enter(ADDED);
      await userEvent.click(within(dialog).getByRole("button", { name: "Annuler" }));
      const create = screen.getByRole("button", { name: "Nouveau lot" });
      expect(create).toHaveAttribute("aria-disabled", "true");
      release();
      await vi.waitFor(() => {
        expect(screen.getAllByRole(role).map((region) => region.textContent)).toContainEqual(
          expect.stringContaining(said),
        );
      });
      // A server action rejected asked nothing of the fake back.
      expect(written(client)).toHaveLength(outcome.startsWith("rejected") ? 0 : 1);
      await vi.waitFor(() => {
        expect(create).not.toHaveAttribute("aria-disabled");
      });
      await userEvent.click(create);
      expect(screen.getByRole("dialog", { name: "Nouveau lot" })).toBeVisible();
    },
  );

  /**
   * Check the bar and the menu present their commands unavailable, saying `said`, and open nothing.
   */
  async function expectUnavailable(said: string) {
    const create = screen.getByRole("button", { name: "Nouveau lot" });
    expect(create).toHaveAttribute("aria-disabled", "true");
    expect(create).toHaveAccessibleDescription(`Condition non remplie\u00a0: ${said}.`);
    // Not written under the button: told, pressed, in the region of the refusals (#3289).
    expect(screen.queryByRole("alert")).toBeNull();
    await userEvent.click(create);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("alert")).toHaveTextContent(`Condition non remplie : ${said}.`);
    await fromMenu(PACKAGE, `Supprimer le lot ${quoted(PACKAGE)}`);
    const item = screen.getByRole("menuitem", { name: `Supprimer le lot ${quoted(PACKAGE)}` });
    expect(item).toHaveAttribute("aria-disabled", "true");
    expect(item).toHaveAccessibleDescription(`Condition non remplie\u00a0: ${said}.`);
    expect(screen.queryByRole("dialog")).toBeNull();
  }

  // As `project_completed` lists it; not carried by another test of this file.
  it("presents its commands unavailable without project_not_terminal, in the bar and the menu, and opens nothing", async () => {
    serve();
    render(list({ is_available: false, missing_conditions: ["project_not_terminal"] }));
    await expectUnavailable("projet non clos");
  });

  it("presents its commands unavailable while a background task runs, as the project read then lists them [WF-IHM-0090-A]", async () => {
    // No Vérif carries this case: the body of WF-IHM-0090-A does (the gap is open in #1687).
    const project = example("project_background_task_running") as Project;
    const offer = findOffer(project.available_commands, "update_work_breakdown");
    expect(offer).toMatchObject({
      is_available: false,
      missing_conditions: ["no_background_task_running"],
    });
    serve();
    render(list(offer));
    await expectUnavailable("aucun traitement de fond en cours sur l’objet");
  });
});
