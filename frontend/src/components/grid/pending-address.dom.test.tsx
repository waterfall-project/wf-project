// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { useOptimistic, useState, useTransition } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { gestureBegun, holdNavigation } from "@/navigation/held-writes";
import { pick } from "@/test/check-menu";
import { example, fakeClient } from "@/test/fixtures";
import { estimateReference } from "@/test/reference";

import { EstimateGrid } from "./estimate-grid";
import { ListPages } from "./list-pages";
import type { NodeList, NodeSortColumn } from "./nodes";
import { PendingAddress, usePendingAddress } from "./pending-address";
import type { GridQuery } from "./query";
import { ValuesFilter } from "./values-filter";

// The server of Next, as far as the grid needs it: the fake back behind serverClient, which the
// server action recording the settings calls; the router, whose address a sort or a search
// changes; and the address of the page.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }));
const page = vi.hoisted(() => ({ search: "" }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => "/projects/p/revisions/r",
  useSearchParams: () => new URLSearchParams(page.search),
}));

// The main structure of the current revision of the witness project, as the examples name it.
const STRUCTURE = {
  project_id: "01926f3a-7c00-7000-8000-000000000001",
  revision_id: "01926f3a-7c00-7000-8000-000000000102",
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
};

/** The grid of the estimate as the page renders it once the server answered an address. */
function estimate(search: string | undefined) {
  const query: GridQuery<NodeSortColumn> = { sort: undefined, search, size: undefined };
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <EstimateGrid
        filters={{}}
        reference={estimateReference()}
        editable
        tasksEditable
        nodes={example("nodes") as NodeList}
        structure={STRUCTURE}
        structureVersion={1}
        query={query}
        preferences={undefined}
      />
    </NextIntlClientProvider>
  );
}

/** Render the grid at an address, and how to show it at another, as the page does. */
function renderAt(search: string) {
  page.search = search;
  const rendered = render(estimate(new URLSearchParams(search).get("search") ?? undefined));
  return (next: string) => {
    page.search = next;
    rendered.rerender(estimate(new URLSearchParams(next).get("search") ?? undefined));
  };
}

/** The search of the grid. */
function field(): HTMLElement {
  return screen.getByRole("searchbox", { name: "Rechercher un libellé" });
}

/** The query of the last address the grid navigated to. */
function lastAsked(): Record<string, string> {
  const [href] = router.push.mock.calls.at(-1) as [string];
  return Object.fromEntries(new URL(href, "http://front.invalid").searchParams);
}

beforeEach(() => {
  router.push.mockReset();
  router.replace.mockReset();
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(600);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the navigation a request makes", () => {
  /** A button that asks the address `/k?x=1`, the way the history is written given. */
  function Asker({ how }: { readonly how?: "replace" }) {
    const { request } = usePendingAddress();
    return (
      <button
        type="button"
        onClick={() => {
          request(() => "/k?x=1", how);
        }}
      >
        ask
      </button>
    );
  }

  it("adds an entry to the history by default, and replaces the entry when asked to", async () => {
    const { rerender } = render(<Asker />);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    expect(router.push).toHaveBeenCalledWith("/k?x=1", { scroll: false });
    expect(router.replace).not.toHaveBeenCalled();
    router.push.mockReset();
    rerender(<Asker how="replace" />);
    await userEvent.click(screen.getByRole("button", { name: "ask" }));
    expect(router.replace).toHaveBeenCalledWith("/k?x=1", { scroll: false });
    expect(router.push).not.toHaveBeenCalled();
  });
});

describe("the navigations held while a write of the screen answers (FGR-04)", () => {
  // The write of each test, released once it is over: one a failed test left would hold the next.
  let release: () => void = () => undefined;
  afterEach(() => {
    release();
  });

  /** A write of the screen under way, held as the screen holds its writes, and its answer. */
  function written(): (applied: boolean) => Promise<void> {
    let answer: (applied: boolean) => void = () => undefined;
    gestureBegun();
    release = holdNavigation(
      new Promise<boolean>((resolve) => {
        answer = resolve;
      }),
    );
    return async (applied) => {
      await act(async () => {
        answer(applied);
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
    };
  }

  /** A filter of two values, each pressed shown chosen until the server answers for it. */
  function Choices() {
    const { request } = usePendingAddress();
    const [chosen, choose] = useOptimistic<readonly string[]>([]);
    const [, startTransition] = useTransition();
    const press = (name: string) => {
      startTransition(() => {
        choose((before) => [...before, name]);
        request((query) => {
          const next = new URLSearchParams(query);
          next.set(name, "1");
          return `/k?${next.toString()}`;
        });
      });
    };
    return (
      <>
        {["x", "y"].map((name) => (
          <button
            key={name}
            type="button"
            aria-pressed={chosen.includes(name)}
            onClick={() => {
              press(name);
            }}
          >
            {name}
          </button>
        ))}
      </>
    );
  }

  /** The filter, at an address; and how to show it at another. */
  function choicesAt(search: string) {
    page.search = search;
    const rendered = render(
      <PendingAddress>
        <Choices />
      </PendingAddress>,
    );
    return {
      showAt: (next: string) => {
        page.search = next;
        rendered.rerender(
          <PendingAddress>
            <Choices />
          </PendingAddress>,
        );
      },
      unmount: rendered.unmount,
    };
  }

  it("leaves in the order asked once the write is applied, each composed on the one before, the choices shown meanwhile [US-3900]", async () => {
    const answer = written();
    choicesAt("");
    await userEvent.click(screen.getByRole("button", { name: "x" }));
    await userEvent.click(screen.getByRole("button", { name: "y" }));
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "x" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "y" })).toHaveAttribute("aria-pressed", "true");
    await answer(true);
    expect(router.push.mock.calls).toEqual([
      ["/k?x=1", { scroll: false }],
      ["/k?x=1&y=1", { scroll: false }],
    ]);
  });

  it("does not leave once « Précédent » showed another address meanwhile [US-3900]", async () => {
    // The address is changed here at once, as « Précédent » ends; the router of Next 16.4 keeps the
    // screen left shown while the navigation it awaits in a transition (`startTransition(async …)`)
    // is held, and shows the entry traversed to only once it settles. This test proves the guard
    // on the address shown, not that order, which no path of the browser plays.
    const answer = written();
    const { showAt } = choicesAt("old=1");
    await userEvent.click(screen.getByRole("button", { name: "x" }));
    showAt("");
    await answer(true);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("does not leave once its screen is gone [US-3900]", async () => {
    const answer = written();
    const { unmount } = choicesAt("");
    await userEvent.click(screen.getByRole("button", { name: "x" }));
    unmount();
    await answer(true);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("leaves once the part that asked it is gone, the screen still there [US-3900]", async () => {
    const answer = written();
    page.search = "";
    /** The filter in a menu that closes as a value is chosen, the screen sharing the address. */
    function Menu() {
      const [open, setOpen] = useState(true);
      return open ? (
        <div
          onClickCapture={() => {
            queueMicrotask(() => {
              setOpen(false);
            });
          }}
        >
          <Choices />
        </div>
      ) : (
        <p>closed</p>
      );
    }
    render(
      <PendingAddress>
        <Menu />
      </PendingAddress>,
    );
    await userEvent.click(screen.getByRole("button", { name: "x" }));
    expect(screen.getByText("closed")).toBeVisible();
    await answer(true);
    expect(router.push).toHaveBeenCalledExactlyOnceWith("/k?x=1", { scroll: false });
  });

  it("keeps an entry typed while the search sent is held, once the search leaves and arrives [US-3900]", async () => {
    const answer = written();
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.type(field(), "ue");
    expect(router.push).not.toHaveBeenCalled();
    await answer(true);
    expect(lastAsked()).toEqual({ search: "rev" });
    showAt("search=rev");
    expect(field()).toHaveValue("revue");
  });

  it("keeps an entry typed while a sort is held behind the search sent, once both arrive [US-3900]", async () => {
    const answer = written();
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.click(
      within(screen.getByRole("columnheader", { name: /réf\./ })).getByRole("button"),
    );
    await userEvent.type(field(), "ue");
    await answer(true);
    expect(router.push).toHaveBeenCalledTimes(2);
    expect(lastAsked()).toEqual({ search: "rev", sort_by: "base_amount", sort_order: "asc" });
    showAt(new URLSearchParams(lastAsked()).toString());
    expect(field()).toHaveValue("revue");
  });

  it("keeps nothing asked of a search held and refused: an entry typed meanwhile is forgotten once the address changes otherwise [US-3900]", async () => {
    const answer = written();
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.type(field(), "ue");
    await answer(false);
    expect(router.push).not.toHaveBeenCalled();
    // « Suivant » to an address of that same search, which no navigation of the screen brought:
    // it shows its own search, not the entry.
    showAt("search=rev");
    expect(field()).toHaveValue("rev");
  });

  it.each([
    {
      gesture: "a filter",
      control: () => (
        <ValuesFilter
          name="states"
          label="État"
          every="Tous les états"
          values={["identified", "closed"].map((state) => ({ value: state, text: state }))}
          chosen={[]}
          exhaustive
        />
      ),
      make: () => pick("État", "closed"),
      asked: "/projects/p/revisions/r?states=closed",
    },
    {
      gesture: "a change of page",
      control: () => (
        <ListPages
          list={{ page: "offset", size: "limit", reads: ["offset", "limit"] }}
          title="Lignes"
          page={{ offset: 0, limit: 50, total: 120 }}
          shown={50}
        />
      ),
      make: () => userEvent.click(screen.getByRole("link", { name: "Suivant, Lignes" })),
      asked: "/projects/p/revisions/r?offset=50",
    },
  ])(
    "waits for the write under way before $gesture navigates [US-3900]",
    async ({ control, make, asked }) => {
      const answer = written();
      page.search = "";
      render(
        <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
          <PendingAddress>{control()}</PendingAddress>
        </NextIntlClientProvider>,
      );
      await make();
      expect(router.push).not.toHaveBeenCalled();
      await answer(true);
      expect(router.push).toHaveBeenCalledExactlyOnceWith(asked, { scroll: false });
    },
  );

  it("leaves the next navigation held when the one before threw as it left, and forgets the hold [US-3900b] [#5594]", async () => {
    // `router.push` can throw (an address Next refuses): the navigation held fails, the one asked
    // after it is judged alone, and the hold is cleared, so that the next click goes at once.
    const answer = written();
    const failures: unknown[] = [];
    const catcher = (event: PromiseRejectionEvent | ErrorEvent) => {
      failures.push(event);
      event.preventDefault();
    };
    window.addEventListener("error", catcher);
    window.addEventListener("unhandledrejection", catcher);
    try {
      router.push.mockImplementationOnce(() => {
        throw new Error("refused");
      });
      choicesAt("");
      await userEvent.click(screen.getByRole("button", { name: "x" }));
      await userEvent.click(screen.getByRole("button", { name: "y" }));
      await answer(true);
      expect(failures).toHaveLength(1);
      expect(router.push).toHaveBeenCalledTimes(2);
      expect(router.push).toHaveBeenLastCalledWith("/k?x=1&y=1", { scroll: false });
      router.push.mockClear();
      gestureBegun();
      await userEvent.click(screen.getByRole("button", { name: "x" }));
      expect(router.push).toHaveBeenCalledOnce();
    } finally {
      window.removeEventListener("error", catcher);
      window.removeEventListener("unhandledrejection", catcher);
    }
  });

  it("keeps an entry typed after a navigation under way, while the next is held behind a write [US-3900b] [#5594]", async () => {
    // A search that left (a navigation under way, none held), then a write begins and a sort is
    // held: the sort goes into the streak of the search, so the entry typed once the search was
    // sent survives the arrival of the address the sort brings.
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    expect(lastAsked()).toEqual({ search: "rev" });
    const answer = written();
    await userEvent.click(
      within(screen.getByRole("columnheader", { name: /réf\./ })).getByRole("button"),
    );
    await userEvent.type(field(), "ue");
    expect(router.push).toHaveBeenCalledTimes(1);
    await answer(true);
    expect(router.push).toHaveBeenCalledTimes(2);
    expect(lastAsked()).toEqual({ search: "rev", sort_by: "base_amount", sort_order: "asc" });
    showAt(new URLSearchParams(lastAsked()).toString());
    expect(field()).toHaveValue("revue");
  });

  it("goes at once when no write is under way [US-3900]", async () => {
    gestureBegun();
    choicesAt("");
    await userEvent.click(screen.getByRole("button", { name: "x" }));
    expect(router.push).toHaveBeenCalledExactlyOnceWith("/k?x=1", { scroll: false });
  });
});

describe("the address a screen asked, once the history goes back over it (#557)", () => {
  it("never applies again by a sort a search « Précédent » gave up", async () => {
    const showAt = renderAt("subproject_id=unassigned");
    await userEvent.type(field(), "revue{Enter}");
    expect(lastAsked()).toEqual({ subproject_id: "unassigned", search: "revue" });
    showAt("subproject_id=unassigned&search=revue");
    // « Précédent » to the address the search was sent from, then a sort: the search given up
    // stays.
    showAt("subproject_id=unassigned");
    await userEvent.click(
      within(screen.getByRole("columnheader", { name: /réf\./ })).getByRole("button"),
    );
    expect(lastAsked()).toEqual({
      subproject_id: "unassigned",
      sort_by: "base_amount",
      sort_order: "asc",
    });
  });

  it("never applies again by a sort a search given up by asking the address shown before it arrived", async () => {
    renderAt("subproject_id=unassigned");
    await userEvent.type(field(), "revue{Enter}");
    // Emptied and sent before the server answers: the address asked is the one shown, which
    // gives up the search under way, Next dropping it.
    await userEvent.clear(field());
    await userEvent.type(field(), "{Enter}");
    expect(lastAsked()).toEqual({ subproject_id: "unassigned" });
    await userEvent.click(
      within(screen.getByRole("columnheader", { name: /réf\./ })).getByRole("button"),
    );
    expect(lastAsked()).toEqual({
      subproject_id: "unassigned",
      sort_by: "base_amount",
      sort_order: "asc",
    });
  });

  it("keeps a search typed on while the one sent was on its way, once it arrives", async () => {
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    // Typed on before the server answers.
    await userEvent.type(field(), "ue");
    showAt("search=rev");
    expect(field()).toHaveValue("revue");
    expect(field()).toHaveFocus();
  });

  it("keeps a search typed on while the one sent was on its way, once a sort composed on it arrives", async () => {
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.type(field(), "ue");
    // A sort clicked before the server answers: it carries the search sent, and arrives in its
    // place, Next dropping the navigation of the search alone.
    await userEvent.click(
      within(screen.getByRole("columnheader", { name: /réf\./ })).getByRole("button"),
    );
    expect(lastAsked()).toEqual({ search: "rev", sort_by: "base_amount", sort_order: "asc" });
    showAt(new URLSearchParams(lastAsked()).toString());
    expect(field()).toHaveValue("revue");
  });

  it("shows a search sent on while the one before was on its way as the address writes it, once it arrives", async () => {
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.type(field(), "ue  {Enter}");
    expect(lastAsked()).toEqual({ search: "revue" });
    showAt("search=revue");
    expect(field()).toHaveValue("revue");
  });

  it("forgets a search typed on while the one sent was on its way when « Précédent » comes before it", async () => {
    const showAt = renderAt("search=old");
    await userEvent.clear(field());
    await userEvent.type(field(), "rev{Enter}");
    await userEvent.type(field(), "ue");
    // « Précédent » before the server answers, to an address of no search: the entry made over the
    // address left is given up.
    showAt("");
    expect(field()).toHaveValue("");
  });

  it("never brings back by « Suivant » a search typed over the address « Précédent » came back to", async () => {
    const showAt = renderAt("");
    await userEvent.type(field(), "rev{Enter}");
    showAt("search=rev");
    // « Précédent », a search typed and given up, then « Suivant » to the address the search sent
    // brought: it shows its own search.
    showAt("");
    await userEvent.type(field(), "zzz");
    showAt("search=rev");
    expect(field()).toHaveValue("rev");
  });
});
