// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { Component, type ReactNode, useCallback, useRef } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { PendingAddress } from "@/components/grid/pending-address";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { SystemFailure } from "@/components/system/system-failure";
import { CATALOGUES } from "@/i18n/catalogues";
import { holdRoute, NO_AUDIT } from "@/test/accounts";
import { atFocus } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
} from "@/test/fixtures";
import { dismissLeftRefusals, refusedLeft } from "@/navigation/held-writes";
import { heldLink } from "@/test/held-link";

import { AccessRoleList, PermissionMatrix } from "./account-lists";
import { MatrixWrites } from "./permission-matrix";
import { ROLE_KEPT } from "./role-address";
import { RoleAnswers } from "./role-answers";

// The server of Next, as far as the table of the roles needs it: the fake back, the page read anew
// once a role is written, and the address it reads.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const page = vi.hoisted(() => ({ search: "" }));

// The commands of a list, which a test may have answer by a rejection instead of an outcome: the
// hold of the page catches the rejections of a server action, a command that is lost is not one.
const lost = vi.hoisted(() => ({ on: false }));
// The telling of a refusal by the list, which a test may have throw: what the end of the chain of a
// command raises, nobody else catches.
const broken = vi.hoisted(() => ({ report: false }));

vi.mock("@/components/reference/reactivation", async (original) => {
  const actual = await original<typeof import("@/components/reference/reactivation")>();
  return {
    ...actual,
    useListReport: () => {
      const real = actual.useListReport();
      if (real === undefined) {
        return real;
      }
      return {
        ...real,
        report: (...asked: Parameters<typeof real.report>) => {
          if (broken.report) {
            throw new Error("report broke");
          }
          real.report(...asked);
        },
      };
    },
  };
});

vi.mock("@/components/commands/held", async (original) => {
  const actual = await original<typeof import("@/components/commands/held")>();
  return {
    ...actual,
    useHeldCommand: (...args: Parameters<typeof actual.useHeldCommand>) => {
      const real = actual.useHeldCommand(...args);
      // Stable as the real hook's: a function renewed at each render is no command of the screen.
      const latest = useRef(real);
      latest.current = real;
      return useCallback(
        (...asked: Parameters<typeof real>) =>
          lost.on ? Promise.reject(new Error("lost")) : latest.current(...asked),
        [],
      ) as typeof real;
    },
  };
});
// The probe the screen of failure asks: the platform serves.
vi.mock("@/api/actions/backups", async (original) => ({
  ...(await original<typeof import("@/api/actions/backups")>()),
  readLiveness: () => Promise.resolve("ok"),
}));
vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/admin/access-roles",
  useSearchParams: () => new URLSearchParams(page.search),
}));

type Schemas = components["schemas"];

const CREATED = "POST /access-roles";
const WRITTEN = "PATCH /access-roles/{access_role_id}";
const roles = example("access_roles") as Schemas["AccessRole"][];
const permissions = example("permissions") as Schemas["Permission"][];

/** The table of the roles, for a session that may modify them, as the screen shares its address. */
function table(shown: readonly Schemas["AccessRole"][] = roles): ReactNode {
  return (
    <AccessRoleList
      roles={shown}
      query={{ sort: undefined, search: undefined, size: undefined }}
      preferences={undefined}
      filters={{
        predefined: undefined,
        holders: { min: undefined, max: undefined },
        audit: NO_AUDIT,
        authors: [],
      }}
      editable
    />
  );
}

/** The boundary of the page (`app/error.tsx`): the screen of failure in place of what threw. */
class FailureBoundary extends Component<{ readonly children: ReactNode }, { error?: Error }> {
  override state: { error?: Error } = {};
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  override render() {
    const { error } = this.state;
    return error === undefined ? (
      this.props.children
    ) : (
      <SystemFailure error={error} retry={() => undefined} />
    );
  }
}

/** A part of the screen of the roles, in French, sharing the address as the page does. */
function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress kept={ROLE_KEPT}>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

/** Serve the fake back, its answers held as the test says, and give it back to read its calls. */
function serve(answers: FakeAnswers, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(answers, timing);
  server.client = client;
  return client;
}

/** The region of the table of the roles that says what its last command did, by its name. */
function told(): HTMLElement {
  return screen.getByRole("status", { name: "Commandes des rôles d’habilitation" });
}

/** The cell of the label of a role, made active for an entry. */
function labelCell(label: string): HTMLElement {
  const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
  const cell = within(grid).getByText(label).closest<HTMLElement>("[tabindex]");
  if (cell === null) {
    throw new Error(`no cell holds ${label}`);
  }
  return cell;
}

beforeEach(() => {
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(560);
  vi.spyOn(HTMLElement.prototype, "offsetWidth", "get").mockReturnValue(1600);
  forgetMessages();
  page.search = "";
  dismissLeftRefusals();
});

afterEach(() => {
  vi.restoreAllMocks();
  refresh.mockReset();
  lost.on = false;
  broken.report = false;
});

/** Open the dialog of the creation by « Nouveau rôle », and give its field of the label. */
async function opened(): Promise<HTMLElement> {
  await userEvent.click(screen.getByRole("button", { name: "Nouveau rôle" }));
  const dialog = await screen.findByRole("dialog", { name: "Création d’un rôle" });
  return within(dialog).getByRole("textbox", { name: "Libellé" });
}

describe("the creation of a role in its dialog", () => {
  it("opens from « Nouveau rôle », at the right of the title of the card, the one filled command of the card, and gives the focus back once closed [WF-IHM-0100-A]", async () => {
    serve({});
    render(inFrench(table()));
    const card = screen.getByRole("region", { name: "Rôles d’habilitation" });
    const command = within(card).getByRole("button", { name: "Nouveau rôle" });
    expect(command.closest("[data-slot='section-card-principal']")).toHaveAttribute(
      "data-does",
      "create",
    );
    // No field in line: the label is asked in the dialog.
    expect(screen.queryByRole("textbox", { name: "Nouveau rôle" })).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
    const label = await opened();
    expect(label).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    expect(command).toHaveFocus();
  });

  it("creates a role from its label alone, closes its dialog, says so and reads the page anew", async () => {
    const client = serve({ [CREATED]: { example: "access_role_created", status: 201 } });
    render(inFrench(table()));
    const label = await opened();
    await userEvent.type(label, "CG{Enter}");
    await waitFor(() => {
      expect(told().textContent).toBe("«\u00A0Contrôle de gestion\u00A0» créé.");
    });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(client.calls.map(({ route, body }) => [route, body])).toEqual([
      [CREATED, { label: "CG", permissions: [] }],
    ]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("holds a link clicked while the creation answers, and does not follow it when the server refuses it: the refusal is told above the table (#688, #889)", async () => {
    const answer = held();
    serve({ [CREATED]: { problem: { code: "PERMISSION_MISSING", status: 403 } } }, answer.timing);
    render(inFrench(table()));
    const link = heldLink();
    try {
      await userEvent.type(await opened(), "CG{Enter}");
      link.click();
      // Closed meanwhile: the refusal is the list's to tell.
      await userEvent.keyboard("{Escape}");
      await act(async () => {
        answer.release();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });

      expect(await screen.findByRole("alert")).toHaveTextContent(
        CATALOGUES.fr.errors.PERMISSION_MISSING,
      );
      expect(link.followed).not.toHaveBeenCalled();
    } finally {
      link.remove();
    }
  });

  it("refuses at its field a label left blank, as the entry of the grid does, and asks nothing", async () => {
    const client = serve({});
    render(inFrench(table()));
    const label = await opened();
    await userEvent.type(label, "  {Enter}");
    expect(label).toHaveAttribute("aria-invalid", "true");
    expect(label).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_REQUIRED);
    expect(label).toHaveFocus();
    expect(client.calls).toEqual([]);
    expect(refresh).not.toHaveBeenCalled();
    expect(readMessages().messages).toEqual([]);
  });

  it("notes once, with the label sent, a label the server refuses at its field, which takes the focus described by its refusal, the dialog staying open", async () => {
    serve({
      [CREATED]: {
        problem: {
          code: "VALIDATION_FAILED",
          status: 422,
          fields: [{ pointer: "/label", code: "VALUE_TOO_LONG" }],
        },
      },
    });
    render(inFrench(table()));
    const label = await opened();
    await userEvent.type(label, "CG");
    // Described by its refusal as it takes the focus, never before the commit that says it (#1484).
    const focusing = atFocus(label);
    await userEvent.click(screen.getByRole("button", { name: "Créer" }));
    await waitFor(() => {
      expect(label).toHaveFocus();
    });
    expect(focusing.stop()).toEqual([CATALOGUES.fr.errors.VALUE_TOO_LONG]);
    expect(label).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_TOO_LONG);
    expect(screen.getByRole("dialog")).toBeVisible();
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        sentence: "Les données saisies ne sont pas valides.",
        detail: CATALOGUES.fr.errors.VALUE_TOO_LONG,
        object: "CG",
      }),
    ]);
  });

  it("tells a label refused at its field by the field alone, the list read anew meanwhile: the bar of the shell does not tell it too (#1476)", async () => {
    const answer = held();
    serve(
      {
        "PATCH /me/preferences": "preferences",
        [CREATED]: {
          problem: {
            code: "VALIDATION_FAILED",
            status: 422,
            fields: [{ pointer: "/label", code: "VALUE_TOO_LONG" }],
          },
        },
      },
      answer.timing,
    );
    const { rerender } = render(inFrench(table()));
    const label = await opened();
    await userEvent.type(label, "CG{Enter}");
    // The list searched meanwhile: it tells nothing of the reading now shown.
    page.search = "search=Manager";
    rerender(inFrench(table()));
    answer.release();
    await waitFor(() => {
      expect(label).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_TOO_LONG);
    });
    expect(refusedLeft()).toEqual([]);
    expect(readMessages().messages).toHaveLength(1);
  });

  it("tells a label refused at its field by the bar of the shell when the form is gone before the answer [#1896]", async () => {
    const answer = held();
    serve(
      {
        [CREATED]: {
          problem: {
            code: "VALIDATION_FAILED",
            status: 422,
            fields: [{ pointer: "/label", code: "VALUE_TOO_LONG" }],
          },
        },
      },
      answer.timing,
    );
    const { unmount } = render(inFrench(table()));
    await userEvent.type(await opened(), "CG{Enter}");
    // The form is unmounted while the write answers: no field is left to tell the refusal.
    unmount();
    await act(async () => {
      answer.release();
      await new Promise((resolve) => setTimeout(resolve, 0));
    });
    const left = refusedLeft();
    expect(left).toHaveLength(1);
    expect(left[0]?.refusal).toMatchObject({ problem: { fields: [{ pointer: "/label" }] } });
  });
});

/** The table and the matrix of the roles, sharing the roles answered, as the page renders them. */
function tableAndMatrix(shown: readonly Schemas["Permission"][]) {
  return (
    <RoleAnswers>
      {table()}
      <MatrixWrites order={permissions.map(({ code }) => code)} roles={roles}>
        <PermissionMatrix permissions={shown} roles={roles} editable />
      </MatrixWrites>
    </RoleAnswers>
  );
}

describe("the renaming of a role in its cell", () => {
  it("shows the label the server answered, before the page is read anew and over the role read older", async () => {
    const client = serve({ [WRITTEN]: "access_role_renamed" });
    const { rerender } = render(inFrench(table()));
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    await waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    const manager = roles.find((role) => role.label === "Manager");
    expect(client.calls.map(({ body }) => body)).toEqual([
      { label: "Resp", permissions: manager?.permissions, lock_version: manager?.lock_version },
    ]);
    // The answer shows, not what was typed; the page read anew with the role as it was read
    // before keeps it, by its counter.
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    await within(grid).findByText("Responsable d'équipe");
    rerender(inFrench(table([...roles])));
    expect(within(grid).getByText("Responsable d'équipe")).toBeInTheDocument();
    expect(within(grid).queryByText("Manager")).toBeNull();
  });

  it("writes the permissions of a role renamed, before the page is read anew, from the version the renaming answered", async () => {
    const client = serve({ [WRITTEN]: ["access_role_renamed", "access_role_updated"] });
    const order = permissions.map(({ code }) => code);
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    await waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    await userEvent.click(
      await screen.findByRole("checkbox", {
        name: "«\u00A0Modifier la planification\u00A0» pour «\u00A0Responsable d'équipe\u00A0»",
      }),
    );
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    const renamed = example("access_role_renamed") as Schemas["AccessRole"];
    expect(client.calls[1]?.body).toEqual({
      label: renamed.label,
      permissions: order.filter(
        (code) => code === "planning.write" || renamed.permissions.includes(code),
      ),
      lock_version: renamed.lock_version,
    });
  });

  it("renames a role whose permission was checked from the version and permissions the write answered, the source shared the other way too (#847)", async () => {
    const client = serve({ [WRITTEN]: ["access_role_updated", "access_role_renamed"] });
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    await userEvent.click(
      await screen.findByRole("checkbox", {
        name: "«\u00a0Modifier la planification\u00a0» pour «\u00a0Manager\u00a0»",
      }),
    );
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    // The renaming leaves from the role the checking answered, not from the role read.
    const checked = example("access_role_updated") as Schemas["AccessRole"];
    const manager = roles.find((role) => role.label === "Manager");
    expect(checked.lock_version).toBeGreaterThan(manager?.lock_version ?? 0);
    expect(client.calls[1]?.body).toEqual({
      label: "Resp",
      permissions: checked.permissions,
      lock_version: checked.lock_version,
    });
  });

  it("names the column of a role renamed and each of its cells in the matrix by the label the server answered, before the page is read anew (#976) [WF-ADM-0010-A]", async () => {
    serve({ [WRITTEN]: "access_role_renamed" });
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    const matrix = screen.getByRole("table", { name: "Permissions par fonction" });
    expect(
      await within(matrix).findByRole("columnheader", { name: "Responsable d'équipe" }),
    ).toBeInTheDocument();
    expect(within(matrix).queryByRole("columnheader", { name: "Manager" })).toBeNull();
    expect(
      within(matrix).getByRole("checkbox", {
        name: "«\u00A0Modifier la planification\u00A0» pour «\u00A0Responsable d'équipe\u00A0»",
      }),
    ).toBeInTheDocument();
    expect(within(matrix).queryByRole("checkbox", { name: /Manager/ })).toBeNull();
    // The page not yet read anew: the answer of the renaming alone names the role so.
    expect(refresh).toHaveBeenCalledOnce();
  });
});

describe("the writes of a same role, one at a time (#2261)", () => {
  const DELETED = "DELETE /access-roles/{access_role_id}";
  const planning = "«\u00A0Modifier la planification\u00A0» pour «\u00A0";

  /** The matrix cell of the planning for a role, by the label the screen shows it under. */
  function cell(label: string): HTMLElement {
    return screen.getByRole("checkbox", { name: `${planning}${label}\u00A0»` });
  }

  /** The label of a role in the table, in its cell. */
  function label(name: string): HTMLElement {
    return within(screen.getByRole("grid", { name: "Rôles d’habilitation" })).getByText(name);
  }

  it("marks the label, the cells and the deletion of a role busy while a cell of it is written, sends no renaming, and renames from the version the cell answered, without a 412 [WF-ADM-0010-A]", async () => {
    const hold = holdRoute(WRITTEN);
    const client = serve(
      { [WRITTEN]: ["access_role_updated", "access_role_renamed"] },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    await userEvent.click(await screen.findByRole("checkbox", { name: /Manager/ }));
    await waitFor(() => {
      expect(label("Manager")).toHaveAttribute("aria-busy", "true");
    });
    expect(label("Manager")).toHaveAttribute("aria-disabled", "true");
    expect(cell("Manager")).toHaveAttribute("aria-busy", "true");
    expect(cell("Manager")).toHaveAttribute("aria-disabled", "true");
    // Another role is free, and a renaming of the busy one starts no entry.
    expect(cell("Chiffreur")).toHaveAttribute("aria-busy", "false");
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    expect(client.calls).toHaveLength(1);
    hold.release();
    await waitFor(() => {
      expect(label("Manager")).toHaveAttribute("aria-busy", "false");
    });
    expect(cell("Manager")).not.toHaveAttribute("aria-disabled");
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    const checked = example("access_role_updated") as Schemas["AccessRole"];
    expect(client.calls[1]?.body).toEqual({
      label: "Resp",
      permissions: checked.permissions,
      lock_version: checked.lock_version,
    });
  });

  it("marks the cells of a role busy while its renaming is written, a press sending nothing, and writes a cell from the version the renaming answered [WF-ADM-0010-A]", async () => {
    const hold = holdRoute(WRITTEN);
    const client = serve(
      { [WRITTEN]: ["access_role_renamed", "access_role_updated"] },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp{Enter}");
    await waitFor(() => {
      expect(cell("Manager")).toHaveAttribute("aria-busy", "true");
    });
    // The cell shows what was typed until the server answers.
    expect(label("Resp")).toHaveAttribute("aria-busy", "true");
    await userEvent.click(cell("Manager"));
    expect(client.calls).toHaveLength(1);
    hold.release();
    await waitFor(() => {
      expect(cell("Responsable d'équipe")).toHaveAttribute("aria-busy", "false");
    });
    await userEvent.click(cell("Responsable d'équipe"));
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    const renamed = example("access_role_renamed") as Schemas["AccessRole"];
    expect(client.calls[1]?.body).toMatchObject({
      label: renamed.label,
      lock_version: renamed.lock_version,
    });
  });

  it("marks the label, the cells and the deletion of a role busy while its confirmed deletion is written, a press sending nothing, and frees them once it answers [WF-ADM-0010-A]", async () => {
    const hold = holdRoute(DELETED);
    const client = serve(
      { [DELETED]: { status: 204 }, [WRITTEN]: "access_role_updated" },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    await userEvent.click(
      within(grid).getByRole("button", { name: "Supprimer «\u00a0Administrateur\u00a0»" }),
    );
    const confirmation = await screen.findByRole("alertdialog");
    await userEvent.click(within(confirmation).getByRole("button", { name: "Supprimer" }));
    const remove = within(grid).getByRole("button", {
      name: "Supprimer «\u00a0Administrateur\u00a0»",
    });
    await waitFor(() => {
      expect(remove).toHaveAttribute("aria-busy", "true");
    });
    expect(remove).toHaveAttribute("aria-disabled", "true");
    expect(label("Administrateur")).toHaveAttribute("aria-busy", "true");
    expect(cell("Administrateur")).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(cell("Administrateur"));
    await userEvent.click(remove);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(client.calls.map(({ route }) => route)).toEqual([DELETED]);
    hold.release();
    await waitFor(() => {
      expect(remove).toHaveAttribute("aria-busy", "false");
    });
    expect(cell("Administrateur")).not.toHaveAttribute("aria-disabled");
    expect(label("Administrateur")).toHaveAttribute("aria-busy", "false");
  });

  it("holds a renaming validated while a cell of the role is written until the role is free, then sends it once from the version the cell answered, with no message [WF-ADM-0010-A]", async () => {
    const hold = holdRoute(WRITTEN);
    const client = serve(
      { [WRITTEN]: ["access_role_updated", "access_role_renamed"] },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    // The entry is opened first, then validated and, before the write it queues leaves, a cell of
    // the same role is checked by a click from the code: the one way a renaming reaches its write
    // while the role is being written (a click of a hand makes the entry validate first).
    labelCell("Manager").focus();
    await userEvent.keyboard("Resp");
    const entry = document.activeElement as HTMLInputElement;
    act(() => {
      fireEvent.keyDown(entry, { key: "Enter" });
      cell("Manager").click();
    });
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    expect(client.calls[0]?.body).toHaveProperty("permissions");
    expect(client.calls[0]?.body).not.toMatchObject({ label: "Resp" });
    hold.release();
    // The role is free: the renaming goes by itself, once, from the version the cell answered.
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    await waitFor(() => {
      expect(cell("Manager")).toHaveAttribute("aria-busy", "false");
    });
    const checked = example("access_role_updated") as Schemas["AccessRole"];
    expect(client.calls[1]?.body).toMatchObject({
      label: "Resp",
      lock_version: checked.lock_version,
    });
    expect(client.calls).toHaveLength(2);
    expect(screen.queryByText(/injoignable/i)).toBeNull();
    expect(told().textContent).toBe("");
  });

  it("frees a role whose confirmed deletion the server does not answer, its row, label, cells and « Supprimer » active again [WF-ADM-0010-A]", async () => {
    // Held, then refused by the server: the deletion ends in a failure, not in a role deleted.
    const hold = holdRoute(DELETED);
    serve(
      {
        [DELETED]: { problem: { code: "INTERNAL_ERROR", status: 500 } },
        [WRITTEN]: "access_role_updated",
      },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    const name = "Supprimer «\u00a0Administrateur\u00a0»";
    await userEvent.click(within(grid).getByRole("button", { name }));
    const confirmation = await screen.findByRole("alertdialog");
    await userEvent.click(within(confirmation).getByRole("button", { name: "Supprimer" }));
    const remove = within(grid).getByRole("button", { name });
    await waitFor(() => {
      expect(remove).toHaveAttribute("aria-busy", "true");
    });
    hold.release();
    await waitFor(() => {
      expect(remove).toHaveAttribute("aria-busy", "false");
    });
    expect(remove).not.toHaveAttribute("aria-disabled", "true");
    expect(label("Administrateur")).toHaveAttribute("aria-busy", "false");
    expect(label("Administrateur")).not.toHaveAttribute("aria-disabled");
    expect(cell("Administrateur")).toHaveAttribute("aria-busy", "false");
    expect(cell("Administrateur")).not.toHaveAttribute("aria-disabled");
  });

  it("tells a confirmed deletion that rejects as a failure of the screen, leaves no rejection unhandled, and frees the role, its row, label, cells and « Supprimer » active again [WF-ADM-0010-A]", async () => {
    // A rejection must not leave the role writing for good (#2898), nor go unhandled (#3111): the
    // screen tells it as a failure of its own.
    serve({ [DELETED]: { status: 204 }, [WRITTEN]: "access_role_updated" });
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    const name = "Supprimer «\u00a0Administrateur\u00a0»";
    await userEvent.click(within(grid).getByRole("button", { name }));
    const confirmation = await screen.findByRole("alertdialog");
    const unhandled: unknown[] = [];
    const listeners = process.listeners("unhandledRejection");
    process.removeAllListeners("unhandledRejection");
    process.on("unhandledRejection", (reason) => unhandled.push(reason));
    lost.on = true;
    let remove: HTMLElement;
    try {
      await userEvent.click(within(confirmation).getByRole("button", { name: "Supprimer" }));
      remove = within(grid).getByRole("button", { name });
      await waitFor(() => {
        expect(remove).toHaveAttribute("aria-busy", "false");
      });
      expect(await screen.findByText("Erreur inattendue du service.")).toBeInTheDocument();
      // Let a rejection nobody listens to reach the process before it is counted.
      await new Promise((resolve) => setTimeout(resolve, 0));
      expect(unhandled).toEqual([]);
    } finally {
      process.removeAllListeners("unhandledRejection");
      for (const listener of listeners) {
        process.on("unhandledRejection", listener);
      }
    }
    expect(remove).not.toHaveAttribute("aria-disabled", "true");
    expect(label("Administrateur")).toHaveAttribute("aria-busy", "false");
    expect(label("Administrateur")).not.toHaveAttribute("aria-disabled");
    expect(cell("Administrateur")).toHaveAttribute("aria-busy", "false");
    expect(cell("Administrateur")).not.toHaveAttribute("aria-disabled");
  });

  it("raises what the telling of a refused deletion throws to the screen of failure, leaves no rejection unhandled [WF-ADM-0010-A]", async () => {
    // The telling itself breaks, after the command answered: nothing catches it but the end of the
    // chain, which raises it as a failure of the screen (#3111).
    serve({ [DELETED]: { problem: { code: "INTERNAL_ERROR", status: 500 } } });
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(<FailureBoundary>{tableAndMatrix(shown)}</FailureBoundary>));
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    await userEvent.click(
      within(grid).getByRole("button", { name: "Supprimer «\u00a0Administrateur\u00a0»" }),
    );
    const confirmation = await screen.findByRole("alertdialog");
    const unhandled: unknown[] = [];
    const listeners = process.listeners("unhandledRejection");
    process.removeAllListeners("unhandledRejection");
    process.on("unhandledRejection", (reason) => unhandled.push(reason));
    broken.report = true;
    const errors = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      await userEvent.click(within(confirmation).getByRole("button", { name: "Supprimer" }));
      expect(await screen.findByText("Erreur inattendue")).toBeInTheDocument();
      await new Promise((resolve) => setTimeout(resolve, 0));
      expect(unhandled).toEqual([]);
    } finally {
      errors.mockRestore();
      process.removeAllListeners("unhandledRejection");
      for (const listener of listeners) {
        process.on("unhandledRejection", listener);
      }
    }
  });

  it("keeps a confirmation opened before a write of the role open and its command busy, deleting once the role is free [WF-ADM-0010-A]", async () => {
    const hold = holdRoute(WRITTEN);
    const client = serve(
      { [DELETED]: { status: 204 }, [WRITTEN]: "access_role_updated" },
      hold.timing,
    );
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    const box = cell("Administrateur");
    const grid = screen.getByRole("grid", { name: "Rôles d’habilitation" });
    await userEvent.click(
      within(grid).getByRole("button", { name: "Supprimer «\u00a0Administrateur\u00a0»" }),
    );
    const confirmation = await screen.findByRole("alertdialog");
    // A cell of the role is written while the confirmation is open (set from the code, not a
    // press).
    act(() => {
      box.click();
    });
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    const confirm = within(confirmation).getByRole("button", { name: "Supprimer" });
    expect(confirm).toBeDisabled();
    hold.release();
    await waitFor(() => {
      expect(confirm).toBeEnabled();
    });
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    await userEvent.click(confirm);
    await waitFor(() => {
      expect(client.calls.map(({ route }) => route)).toEqual([WRITTEN, DELETED]);
    });
  });

  it("frees a role whose write the server refuses, the next write going from the version read [WF-ADM-0010-A]", async () => {
    const client = serve({
      [WRITTEN]: [
        { problem: example("access_role_update_refused") as never },
        "access_role_updated",
      ],
    });
    const shown = permissions.filter(({ code }) => code === "planning.write");
    render(inFrench(tableAndMatrix(shown)));
    await userEvent.click(cell("Administrateur"));
    await waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await waitFor(() => {
      expect(cell("Manager")).toHaveAttribute("aria-busy", "false");
    });
    await userEvent.click(cell("Manager"));
    await waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
  });
});
