// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { userGrid } from "@/components/admin/admin-grids";
import { PendingAddress } from "@/components/grid/pending-address";
import type { CommandOffer } from "@/components/commands/offer";
import { ContributorList } from "@/components/projects/settings-lists";
import { CONTRIBUTOR_GRID } from "@/components/projects/settings-grids";
import { AccountMenu } from "@/components/shell/account-menu";
import { TaskTracker } from "@/components/tasks/task-tracker";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

import { AccountAvatar, avatarAddress } from "./account-avatar";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ refresh: vi.fn() }),
  usePathname: () => "/projects/p/settings",
  useSearchParams: () => new URLSearchParams(),
}));

type Me = components["schemas"]["UserSelf"];
type User = components["schemas"]["User"];
type Contributor = components["schemas"]["Contributor"];

/** The signed-in account of the contract, with an avatar at its version 1, and one without. */
const WITH_AVATAR = example("me_with_avatar") as Me;
const WITHOUT_AVATAR = example("me") as Me;

/** An account of the table of the accounts, as the contract lists it: without an avatar. */
const [USER] = (example("users") as { items: [User, ...User[]] }).items;

/** A contributor of a project, as the contract lists it: without an avatar. */
const [CONTRIBUTOR] = (example("contributors") as { items: [Contributor, ...Contributor[]] }).items;

/** Render in French, as the shell hands its texts down. */
function inFrench(node: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr}>
      {node}
    </NextIntlClientProvider>
  );
}

/** The image an avatar shows, once loaded, wherever it sits in the node. */
function imageIn(node: Element): HTMLImageElement | null {
  return node.querySelector("img");
}

beforeEach(() => {
  server.client = fakeClient({ "GET /tasks": "tasks_none" });
  // happy-dom loads an image without decoding it: its width, which says a browser decoded it,
  // is given here — the route of the front answered with the image.
  vi.spyOn(window.HTMLImageElement.prototype, "naturalWidth", "get").mockReturnValue(96);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("the avatar of an account", () => {
  it("names the image by the route of the front and the version of the avatar; none for an account without one [US-4600]", () => {
    expect(avatarAddress(WITH_AVATAR)).toBe(`/users/${WITH_AVATAR.user_id}/avatar?v=1`);
    expect(avatarAddress(WITHOUT_AVATAR)).toBeUndefined();
  });

  it("shows the replaced avatar at a new address, never the image the browser kept of the one before [US-4600] [WF-ADM-0080-A]", async () => {
    const { container, rerender } = render(
      <AccountAvatar holder={WITH_AVATAR} initials="CM" alt="Camille Martin" />,
    );
    const first = await screen.findByRole("img", { name: "Camille Martin" });
    expect(first).toHaveAttribute("src", `/users/${WITH_AVATAR.user_id}/avatar?v=1`);
    // `putMyAvatar` answered: the account read anew carries the next version.
    rerender(
      <AccountAvatar
        holder={{ ...WITH_AVATAR, avatar_version: 2 }}
        initials="CM"
        alt="Camille Martin"
      />,
    );
    await waitFor(() => {
      expect(imageIn(container)).toHaveAttribute("src", `/users/${WITH_AVATAR.user_id}/avatar?v=2`);
    });
    // `deleteMyAvatar` answered: no image asked, the initials.
    rerender(
      <AccountAvatar
        holder={{ ...WITH_AVATAR, has_avatar: false, avatar_version: 3 }}
        initials="CM"
        alt="Camille Martin"
      />,
    );
    await waitFor(() => {
      expect(imageIn(container)).toBeNull();
    });
    expect(screen.getByText("CM")).toBeInTheDocument();
  });

  // Non-regression (no requirement of its own): the avatar beside a name is decoration, so a
  // reader of the screen hears the name once, not an image too.
  it("is hidden from the readers of the screen beside the name it stands next to", async () => {
    const { container } = render(<AccountAvatar holder={WITH_AVATAR} initials="CM" />);
    await waitFor(() => {
      expect(imageIn(container)).not.toBeNull();
    });
    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("the avatar in the menu of the account", () => {
  /** Render the menu of the account, within the tracker of the tasks the shell gives it. */
  function menu(account: Me) {
    return render(
      inFrench(
        <TaskTracker>
          <AccountMenu account={account} language="default" theme="default" />
        </TaskTracker>,
      ),
    );
  }

  it("shows the image of an account with an avatar on its button and in the menu, by its version [US-4600] [WF-ADM-0080-A]", async () => {
    menu(WITH_AVATAR);
    const button = screen.getByRole("button", { name: "Compte de Camille Martin, CM" });
    const address = `/users/${WITH_AVATAR.user_id}/avatar?v=1`;
    await waitFor(() => {
      expect(imageIn(button)).toHaveAttribute("src", address);
    });
    await userEvent.click(button);
    const opened = screen.getByRole("menu");
    await waitFor(() => {
      expect(imageIn(opened)).toHaveAttribute("src", address);
    });
  });

  it("shows the initials of an account without an avatar, and asks for no image [WF-ADM-0080-A]", async () => {
    menu(WITHOUT_AVATAR);
    const button = screen.getByRole("button", { name: "Compte de Camille Martin, CM" });
    expect(button).toHaveTextContent("CM");
    expect(imageIn(button)).toBeNull();
    await userEvent.click(button);
    const opened = screen.getByRole("menu");
    expect(within(opened).getByText("CM")).toBeInTheDocument();
    expect(imageIn(opened)).toBeNull();
  });
});

describe("the avatar in the table of the accounts", () => {
  /** Render the cell of the name of an account, as the table shows it. */
  function cell(user: User) {
    const column = userGrid().columns[0];
    return render(inFrench(<div role="cell">{column?.render?.(user)}</div>));
  }

  it("shows the image of an account with an avatar before its last name, by its version [US-4600] [WF-ADM-0080-A]", async () => {
    // The account of the contract, once it has put its avatar three times.
    const user = { ...USER, has_avatar: true, avatar_version: 3 };
    cell(user);
    const shown = screen.getByRole("cell");
    await waitFor(() => {
      expect(imageIn(shown)).toHaveAttribute("src", `/users/${USER.user_id}/avatar?v=3`);
    });
    expect(shown).toHaveTextContent("Bernard");
  });

  it("shows the initials of an account without an avatar before its last name [WF-ADM-0080-A]", () => {
    cell(USER);
    const shown = screen.getByRole("cell");
    expect(shown).toHaveTextContent("DBBernard");
    expect(imageIn(shown)).toBeNull();
  });
});

describe("the avatar in the list of the contributors", () => {
  /** Render the cell of the name of a contributor, as the list shows it. */
  function cell(contributor: Contributor) {
    const column = CONTRIBUTOR_GRID.columns[0];
    return render(inFrench(<div role="cell">{column?.render?.(contributor)}</div>));
  }

  it("shows the image of a contributor with an avatar before its name, by its version [US-4600] [WF-ADM-0080-A]", async () => {
    cell({ ...CONTRIBUTOR, has_avatar: true, avatar_version: 4 });
    const shown = screen.getByRole("cell");
    await waitFor(() => {
      expect(imageIn(shown)).toHaveAttribute("src", `/users/${CONTRIBUTOR.user_id}/avatar?v=4`);
    });
    expect(shown).toHaveTextContent("Camille Martin");
  });

  it("shows the initials of the name of a contributor without an avatar [WF-ADM-0080-A]", () => {
    cell(CONTRIBUTOR);
    const shown = screen.getByRole("cell");
    expect(shown).toHaveTextContent("CMCamille Martin");
    expect(imageIn(shown)).toBeNull();
  });

  // Non-regression (no requirement of its own, WF-ADM-0060 giving the label): an anonymised
  // contributor has no name to draw initials from.
  it("shows no initials for an anonymised contributor, who has no name, but the neutral label", () => {
    cell({ ...CONTRIBUTOR, display_name: null });
    expect(screen.getByRole("cell")).toHaveTextContent(/^Compte anonymisé$/);
  });
});

describe("the avatar in the draft of the contributors being edited", () => {
  /** Open the dialog that edits the contributors, over a list whose first row is given. */
  async function draft(first: Contributor) {
    const whole = example("contributors") as { items: Contributor[]; lock_version: number };
    const offer: CommandOffer = { is_available: true, missing_conditions: [] };
    render(
      inFrench(
        <PendingAddress>
          <ContributorList
            contributors={[first]}
            editing={{
              project: "01926f3a-7c00-7000-8000-000000000001",
              label: "Tour Horizon",
              offer,
              counter: whole.lock_version,
              whole: { ...whole, items: [first] },
              suggestions: [],
              terminal: false,
            }}
          />
        </PendingAddress>,
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier les contributeurs" }));
    return screen.getByRole("table", { name: "Contributeurs à enregistrer" });
  }

  it("shows the image of a contributor with an avatar before its name, by its version [US-4600] [WF-ADM-0080-A]", async () => {
    const table = await draft({ ...CONTRIBUTOR, has_avatar: true, avatar_version: 4 });
    await waitFor(() => {
      expect(imageIn(table)).toHaveAttribute("src", `/users/${CONTRIBUTOR.user_id}/avatar?v=4`);
    });
  });

  it("shows the initials of a contributor without an avatar before its name [WF-ADM-0080-A]", async () => {
    const table = await draft(CONTRIBUTOR);
    expect(within(table).getByText("CM")).toBeInTheDocument();
    expect(imageIn(table)).toBeNull();
  });
});
