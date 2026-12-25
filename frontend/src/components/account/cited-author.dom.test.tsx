// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { AvatarName } from "@/components/account/avatar-name";
import { userGrid } from "@/components/admin/admin-grids";
import { auditReach, type AuditEvent, NEWEST_FIRST } from "@/components/audit/audit-columns";
import { AuditGrid } from "@/components/audit/audit-grid";
import { NO_IMPORT_FILTERS } from "@/components/costs/import-address";
import { type CostImport, ImportJournal } from "@/components/costs/import-journal";
import { PendingAddress } from "@/components/grid/pending-address";
import { TransitionList } from "@/components/projects/project-tables";
import { type Risk, type RiskReview, RiskDetail } from "@/components/risks/risk-detail";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, fakeClient } from "@/test/fixtures";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/audit-log",
  useSearchParams: () => new URLSearchParams(),
}));

type ActorRef = components["schemas"]["ActorRef"];
type StateTransition = components["schemas"]["StateTransition"];

// The account the examples of the contract cite, and the same once it has put its avatar three
// times: the examples cite it without an avatar.
const [TRANSITION] = example("state_transitions") as [StateTransition];
const WITHOUT: ActorRef = TRANSITION.actor;
const WITH: ActorRef = { ...WITHOUT, has_avatar: true, avatar_version: 3 };
const PLATFORM: ActorRef = { kind: "platform" };
const ADDRESS = `/users/${String(WITHOUT.user_id)}/avatar?v=3`;

/** Render in French, as the shell hands its texts down. */
function inFrench(node: ReactNode) {
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>{node}</PendingAddress>
    </NextIntlClientProvider>,
  );
}

/** The cell that says the text given, the only one of its node to say it. */
function cellOf(node: HTMLElement, text: string): HTMLElement {
  const cell = within(node).getByText(text).closest("td");
  if (cell === null) {
    throw new Error(`no cell says ${text}`);
  }
  return cell;
}

/** The avatar a cell shows. */
function avatarIn(cell: HTMLElement): Element | null {
  return cell.querySelector('[data-slot="avatar"]');
}

/**
 * The four screens that cite the author of a write, each rendered with one line of its example,
 * attributed to the author given.
 */
const SCREENS: readonly (readonly [string, (actor: ActorRef) => HTMLElement, string])[] = [
  [
    "the journal of audit",
    (actor) => {
      const journal = example("audit_events") as {
        items: [AuditEvent];
        meta: components["schemas"]["PaginationMeta"];
      };
      inFrench(
        <AuditGrid
          events={[{ ...journal.items[0], actor }]}
          page={journal.meta}
          query={{ sort: NEWEST_FIRST, search: undefined, size: undefined }}
          preferences={undefined}
          reach={auditReach([])}
        />,
      );
      return screen.getByRole("grid", { name: "Journal d’audit" });
    },
    "La plateforme",
  ],
  [
    "the history of the lifecycle of a project",
    (actor) => {
      inFrench(<TransitionList transitions={[{ ...TRANSITION, actor }]} />);
      return screen.getByRole("table", { name: "Historique des états" });
    },
    "Traitement automatique",
  ],
  [
    "the reviews of a risk",
    (actor) => {
      const [review] = example("risk_reviews") as [RiskReview];
      inFrench(
        <RiskDetail
          risk={example("risk") as Risk}
          reviews={[{ ...review, actor }]}
          projectId="01926f3a-7c00-7000-8000-000000000001"
          revisionId="01926f3a-7c00-7000-8000-000000000002"
          options={{ categories: [], subprojects: [], tasks: [] }}
        />,
      );
      return screen.getByRole("table", { name: "Historique des réexamens" });
    },
    "Traitement automatique",
  ],
  [
    "the journal of the imports of actual costs",
    (actor) => {
      const journal = example("cost_imports") as {
        items: [CostImport];
        meta: components["schemas"]["PaginationMeta"];
      };
      inFrench(
        <ImportJournal
          imports={[{ ...journal.items[0], actor }]}
          page={journal.meta}
          query={{ sort: undefined, search: undefined, size: 10 }}
          preferences={undefined}
          filters={NO_IMPORT_FILTERS}
          authors={[]}
          narrowed={false}
          panel={null}
          refused={false}
        />,
      );
      return screen.getByRole("grid", { name: "Journal des imports" });
    },
    "Traitement automatique",
  ],
];

beforeEach(() => {
  server.client = fakeClient({ "PATCH /me/preferences": "preferences" });
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  // happy-dom loads an image without decoding it: its width, which says a browser decoded it,
  // is given here.
  vi.spyOn(window.HTMLImageElement.prototype, "naturalWidth", "get").mockReturnValue(96);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe.each(SCREENS)("the author cited in %s", (_name, show, platform) => {
  it("shows the image of an account with an avatar beside its name, hidden from the readers of the screen, at the address its version names [US-5490]", async () => {
    const cell = cellOf(show(WITH), "Camille Martin");
    await waitFor(() => {
      expect(cell.querySelector("img")).toHaveAttribute("src", ADDRESS);
    });
    expect(avatarIn(cell)).toHaveAttribute("aria-hidden", "true");
  });

  it("shows the initials of an account without an avatar, and asks for no image [WF-ADM-0080-A]", () => {
    const cell = cellOf(show(WITHOUT), "Camille Martin");
    expect(avatarIn(cell)).toHaveTextContent(/^CM$/);
    expect(cell.querySelector("img")).toBeNull();
  });

  it("shows the neutral label of an anonymised account after a disc without initials, and asks for no image [WF-ADM-0060-A]", () => {
    const cell = cellOf(show({ ...WITHOUT, display_name: null }), "Compte anonymisé");
    expect(avatarIn(cell)).toHaveTextContent(/^$/);
    expect(cell.querySelector("img")).toBeNull();
  });

  it("shows no avatar for a write of the platform [US-5490]", () => {
    const cell = cellOf(show(PLATFORM), platform);
    expect(avatarIn(cell)).toBeNull();
  });
});

describe("the author cited in the audit columns of a table", () => {
  it("shows the initials of an account before its name, and no avatar for the platform [WF-ADM-0080-A]", () => {
    const [user] = (example("users") as { items: [components["schemas"]["User"]] }).items;
    const column = userGrid().columns.find(({ key }) => key === "created_by");
    const cellFor = (actor: ActorRef) => (
      <table>
        <tbody>
          <tr>
            <td>{column?.render?.({ ...user, audit: { ...user.audit, created_by: actor } })}</td>
          </tr>
        </tbody>
      </table>
    );
    const account = inFrench(cellFor(WITHOUT));
    expect(avatarIn(screen.getByRole("cell"))).toHaveTextContent(/^CM$/);
    account.unmount();
    inFrench(cellFor(PLATFORM));
    expect(avatarIn(screen.getByRole("cell"))).toBeNull();
    expect(screen.getByRole("cell")).toHaveTextContent("La plateforme");
  });
});

describe("the name of a cited account in a box too short for it", () => {
  const holder = { user_id: String(WITHOUT.user_id), has_avatar: false, avatar_version: 0 };

  it.each([
    ["a name", "Marie-Charlotte de La Rochefoucauld", "Marie-Charlotte de La Rochefoucauld"],
    ["the neutral label", null, "Compte anonymisé"],
  ])("bears %s cut short as its tooltip [US-3780]", (_case, name, said) => {
    vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockReturnValue(394);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(154);
    inFrench(<AvatarName holder={holder} name={name} />);
    const label = screen.getByText(said).closest(".truncate");
    if (label === null) {
      throw new Error(`no label cuts ${said}`);
    }
    fireEvent.mouseEnter(label);
    expect(label).toHaveAttribute("title", said);
    // The wrapper is bounded by its cell, without which the label is never short of room.
    expect(label.parentElement).toHaveClass("max-w-full", "min-w-0");
  });
});
