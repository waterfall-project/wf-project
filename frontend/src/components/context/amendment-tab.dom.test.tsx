// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The tab « Avenants » of the banner of the grids of the planning and of the estimate (US-4960,
 * #6412, parcours 4): « Nouvel avenant » for whoever may open one, the sentence of the empty state,
 * and no command on a marked revision or without the permission. The contractualisation from the
 * grid of an amendment is the command of its screen (`structure-commands.dom.test.tsx`); the screen
 * of the revisions keeps its own (`amendment.dom.test.tsx`).
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { readContext } from "@/navigation/context";
import { expectAccessible } from "@/test/axe";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { ContextBanner } from "./context-banner";
import type { Revision } from "./read-only";
import type { Project, ProjectReading } from "./reading";
import { listedStructure, type StructureChoices } from "./structure";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
const address = vi.hoisted(() => ({ search: "" }));

vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => router,
  usePathname: () => ESTIMATE,
  useSearchParams: () => new URLSearchParams(address.search),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const ESTIMATE = `/projects/${PROJECT}/revisions/${REVISION}/estimate`;
const MAIN = "01926f3a-7c00-7000-8000-000000000201";
const CREATED = "01926f3a-7c00-7000-8000-000000000213";
const CREATE = "POST /projects/{project_id}/revisions/{revision_id}/structures";

type CostStructure = components["schemas"]["CostStructure"];

/** The structures of the current revision, those of a kind kept. */
function choices(keep: (structure: CostStructure) => boolean): StructureChoices {
  const listed = (example("structures") as CostStructure[]).filter(keep).map(listedStructure);
  const read = listed.find((structure) => structure.structure_id === MAIN);
  if (read === undefined) {
    throw new Error("No main structure in the example");
  }
  return { read, listed };
}

/** The revision of the witness, without the commands the caller lacks. */
function revisionWithout(...lacking: string[]): Revision {
  const revision = example("revision") as Revision;
  return {
    ...revision,
    available_commands: revision.available_commands.filter(
      (offered) => !lacking.includes(offered.command),
    ),
  };
}

/** The banner of the estimate of the witness, in French, on the revision given. */
function banner(revision: Revision, structure: StructureChoices) {
  const context = readContext(ESTIMATE, new URLSearchParams());
  if (context === undefined) {
    throw new Error(`No context at ${ESTIMATE}`);
  }
  const reading: ProjectReading = {
    pathname: ESTIMATE,
    context,
    project: example("project") as Project,
    revision,
    edits: new Set(),
    readOnly: revision.status === "marked",
    filters: [],
  };
  return render(
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>
        <ContextBanner reading={reading} structure={structure} />
      </PendingAddress>
    </NextIntlClientProvider>,
  );
}

const region = () => screen.getByRole("region", { name: "Contexte de lecture" });
const command = () => within(region()).queryByRole("button", { name: "Nouvel avenant" });
const SENTENCE = /Un avenant prépare à part un changement du projet/;

let client: FakeClient;

beforeEach(() => {
  router.push.mockClear();
  address.search = "";
  client = fakeClient({ [CREATE]: { example: "amendment_created", status: 201 } });
  server.client = client;
});

describe("« Nouvel avenant » of the tab « Avenants »", () => {
  it("is offered beside the tabs to whoever may open an amendment, asks the label, creates the amendment and opens its grid [US-4960]", async () => {
    banner(
      example("revision") as Revision,
      choices(() => true),
    );
    await userEvent.click(within(region()).getByRole("button", { name: "Nouvel avenant" }));
    const form = screen.getByRole("form", { name: "Nouvel avenant" });
    await userEvent.type(
      within(form).getByRole("textbox", { name: "Libellé de l’avenant" }),
      "Avenant 3",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer l’avenant" }));
    expect(client.calls.filter((call) => call.route === CREATE).map((call) => call.body)).toEqual([
      { kind: "amendment", label: "Avenant 3" },
    ]);
    // The same grid, on the amendment created.
    expect(router.push).toHaveBeenCalledWith(`${ESTIMATE}?structure=${CREATED}`);
  });

  it("keeps the sub-project and the other parameters of the address when it opens the amendment, and drops the comparison [US-4960]", async () => {
    address.search = `subproject_id=${MAIN}&sort=label&base_revision_id=${REVISION}`;
    banner(
      example("revision") as Revision,
      choices(() => true),
    );
    await userEvent.click(within(region()).getByRole("button", { name: "Nouvel avenant" }));
    const form = screen.getByRole("form", { name: "Nouvel avenant" });
    await userEvent.type(
      within(form).getByRole("textbox", { name: "Libellé de l’avenant" }),
      "Avenant 3",
    );
    await userEvent.click(within(form).getByRole("button", { name: "Créer l’avenant" }));
    const [target] = router.push.mock.lastCall as [string];
    const [path, query] = target.split("?");
    expect(path).toBe(ESTIMATE);
    const kept = new URLSearchParams(query);
    expect(kept.get("structure")).toBe(CREATED);
    expect(kept.get("subproject_id")).toBe(MAIN);
    expect(kept.get("sort")).toBe("label");
    expect(kept.has("base_revision_id")).toBe(false);
  });

  it("asks a label before it creates anything [US-4960]", async () => {
    banner(
      example("revision") as Revision,
      choices(() => true),
    );
    await userEvent.click(within(region()).getByRole("button", { name: "Nouvel avenant" }));
    const form = screen.getByRole("form", { name: "Nouvel avenant" });
    await userEvent.click(within(form).getByRole("button", { name: "Créer l’avenant" }));
    expect(client.calls).toEqual([]);
    expect(router.push).not.toHaveBeenCalled();
  });

  it("stays offered with no amendment at all, the tab a toggle that says in one sentence what an amendment is [US-4960b]", async () => {
    const { container } = banner(
      example("revision") as Revision,
      choices((structure) => structure.kind === "main"),
    );
    const toggle = within(region()).getByRole("button", { name: "Avenants 0, 0 avenant" });
    expect(toggle).toHaveTextContent("Avenants");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    // The sentence is no text of the banner until the toggle is pressed.
    expect(screen.queryByText(SENTENCE)).toBeNull();
    expect(command()).toHaveAttribute("aria-label", "Nouvel avenant");
    expect(command()).toHaveTextContent("");
    expect(command()).toBeVisible();
    await expectAccessible(container);
  });

  it("opens the sentence at a tap, once in the DOM, under an identifier of its own, and closes it at the next tap [US-4960b]", async () => {
    banner(
      example("revision") as Revision,
      choices((structure) => structure.kind === "main"),
    );
    const user = userEvent.setup({ pointerEventsCheck: 0 });
    const toggle = within(region()).getByRole("button", { name: "Avenants 0, 0 avenant" });
    await user.pointer({ keys: "[TouchA]", target: toggle });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    const sentence = await screen.findByText(SENTENCE);
    expect(screen.getAllByText(SENTENCE)).toHaveLength(1);
    expect(sentence.id).not.toBe("");
    expect(sentence.id).not.toBe("context-no-amendment");
    expect(toggle).toHaveAccessibleDescription(SENTENCE);
    expect(toggle).toHaveAttribute("aria-controls", sentence.id);
    await expectAccessible(document.body);
    await user.pointer({ keys: "[TouchA]", target: toggle });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(SENTENCE)).toBeNull();
  });

  it("opens the sentence by Enter on the keyboard, and closes it by Escape, the focus staying on the toggle [US-4960b]", async () => {
    banner(
      example("revision") as Revision,
      choices((structure) => structure.kind === "main"),
    );
    const user = userEvent.setup();
    const toggle = within(region()).getByRole("button", { name: "Avenants 0, 0 avenant" });
    await user.tab();
    while (document.activeElement !== toggle) {
      await user.tab();
    }
    await user.keyboard("{Enter}");
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(await screen.findByText(SENTENCE)).toBeVisible();
    await user.keyboard("{Escape}");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(SENTENCE)).toBeNull();
    expect(toggle).toHaveFocus();
  });

  it("closes the sentence at a click outside [US-4960b]", async () => {
    banner(
      example("revision") as Revision,
      choices((structure) => structure.kind === "main"),
    );
    const user = userEvent.setup({ pointerEventsCheck: 0 });
    const toggle = within(region()).getByRole("button", { name: "Avenants 0, 0 avenant" });
    await user.click(toggle);
    expect(await screen.findByText(SENTENCE)).toBeVisible();
    await user.click(document.body);
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByText(SENTENCE)).toBeNull();
  });

  it("says no sentence once there are amendments, the command staying [US-4960]", () => {
    // (the sentence is no text of the banner at all: it stands in the toggletip of the empty tab)
    banner(
      example("revision") as Revision,
      choices(() => true),
    );
    expect(within(region()).getByRole("tab", { name: /^Avenants 1/ })).toBeVisible();
    expect(region().textContent).not.toMatch(SENTENCE);
    expect(command()).toBeVisible();
  });

  it("is not offered on a marked revision, nor is the sentence [US-4960]", () => {
    banner(
      example("revision_marked") as Revision,
      choices((structure) => structure.kind === "main"),
    );
    expect(command()).toBeNull();
    expect(region().textContent).not.toMatch(SENTENCE);
    expect(within(region()).queryByRole("tablist")).toBeNull();
  });

  it("is not offered to whoever the revision does not list the opening of an amendment for [US-4960]", () => {
    banner(
      revisionWithout("create_structure"),
      choices(() => true),
    );
    expect(command()).toBeNull();
    expect(within(region()).getByRole("tab", { name: /^Avenants 1/ })).toBeVisible();
  });
});
