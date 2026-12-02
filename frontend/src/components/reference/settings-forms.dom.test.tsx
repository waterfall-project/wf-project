// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import type { components } from "@/api/generated/schema";
import { forgetMessages, readMessages } from "@/components/notices/message-history";
import { CATALOGUES } from "@/i18n/catalogues";
import { expectAccessible } from "@/test/axe";
import { atCommit, atFocus } from "@/test/committed";
import {
  example,
  type FakeAnswers,
  type FakeClient,
  fakeClient,
  type FakeTiming,
  held,
  type Problem,
} from "@/test/fixtures";

import { updateReferenceSettings } from "@/api/actions/reference";
import { browserOffline } from "@/test/offline";
import { InstallationFacts } from "./installation-facts";
import { IndicatorSettings, InstallationSettings, RiskSettings } from "./settings-forms";

type ReferenceSettings = components["schemas"]["ReferenceSettings"];

// The server of Next, as far as the forms need it: the fake back, and the page rendered again once
// the settings are written.
const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());
const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
// A write whose server action rejects once `until` settles — the API out of reach, as `fetch`
// rejects in the browser —; none, and the action asks the fake back.
const failing = vi.hoisted((): { until: Promise<void> | undefined } => ({ until: undefined }));
vi.mock("@/api/actions/reference", async (original) => {
  const actual = await original<typeof import("@/api/actions/reference")>();
  return {
    ...actual,
    updateReferenceSettings: async (
      ...asked: Parameters<typeof actual.updateReferenceSettings>
    ) => {
      if (failing.until === undefined) {
        return actual.updateReferenceSettings(...asked);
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
  usePathname: () => "/reference/risks",
  useSearchParams: () => new URLSearchParams(),
}));

const UPDATE = "PATCH /reference/settings";
const witness = example("reference_settings") as ReferenceSettings;
const witnessZones = witness.risk_matrix?.zones ?? [];
if (witnessZones.length === 0) throw new Error("the example has a risk matrix");
const withoutRole = example("reference_settings_without_role") as ReferenceSettings;
const installation = example("installation") as components["schemas"]["Installation"];

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers, timing: FakeTiming = {}): FakeClient {
  const client = fakeClient(answers, timing);
  server.client = client;
  return client;
}

/** A part of the screen, in French. */
function inFrench(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      {children}
    </NextIntlClientProvider>
  );
}

/** Open the form of the risk matrix, and give it back. */
async function openRisks(): Promise<HTMLElement> {
  render(inFrench(<RiskSettings settings={witness} />));
  await userEvent.click(screen.getByRole("button", { name: "Modifier la matrice de risques" }));
  return screen.getByRole("dialog", { name: "Modifier la matrice de risques" });
}

/** Open the form of the thresholds and the delay, and give it back. */
async function openIndicators(): Promise<HTMLElement> {
  render(inFrench(<IndicatorSettings settings={witness} />));
  await userEvent.click(screen.getByRole("button", { name: "Modifier les seuils et le délai" }));
  return screen.getByRole("dialog", { name: "Modifier les seuils et le délai" });
}

/**
 * A field of a form, by its name: the legend of its group, then its label — the label alone repeats
 * from one group to the next.
 */
function field(
  form: HTMLElement,
  group: string,
  label: string,
  role: "textbox" | "combobox" = "textbox",
): HTMLElement {
  return within(form).getByRole(role, { name: `${group} ${label}` });
}

/** Put a text in place of what a field holds. */
async function retype(control: HTMLElement, text: string) {
  await userEvent.clear(control);
  await userEvent.type(control, text);
}

/** What the region of the settings says, among the regions of the screen that say nothing. */
function said(): HTMLElement | undefined {
  return screen.getAllByRole("status").find((region) => region.textContent !== "");
}

/** Send a form. */
async function save(form: HTMLElement) {
  await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
}

const PROBABILITY = "Bornes de probabilité (%)";
const SEVERITY = "Bornes de gravité (% de l’assiette du projet)";
const COST = "Indice de coût";
const SCHEDULE = "Indice de délai";

afterEach(() => {
  failing.until = undefined;
  refresh.mockClear();
  router.refresh.mockClear();
});

beforeEach(browserOffline);

describe("the form of the risk matrix", () => {
  it("modifies the six bounds and the zones, sends the matrix alone with the version read, and shows the answer in place of the reading [WF-REF-0160-A]", async () => {
    // Les six bornes sont saisissables et ordonnées.
    const client = serve({ [UPDATE]: "reference_settings_matrix_updated" });
    const form = await openRisks();
    // Entered as percentages, as the table shows them.
    expect(field(form, PROBABILITY, "Deuxième borne")).toHaveValue("30");
    await retype(field(form, PROBABILITY, "Deuxième borne"), "25");
    await retype(field(form, PROBABILITY, "Troisième borne"), "50");
    await retype(field(form, SEVERITY, "Première borne"), "2");
    // The cell of the lowest probability and the highest severity, the fourth zone of the contract.
    const corner = field(form, "Probabilité, niveau 1", "Gravité, niveau 4", "combobox");
    expect(corner).toHaveValue("watch");
    await userEvent.selectOptions(corner, "Alerte");
    await save(form);
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    // The matrix alone, never the thresholds, the delay, the currency nor the language.
    expect(client.calls.map(({ route, body }) => ({ route, body }))).toEqual([
      {
        route: UPDATE,
        body: {
          risk_matrix: {
            probability_bounds: ["0.1", "0.25", "0.5"],
            severity_bounds: ["0.02", "0.05", "0.1"],
            zones: witnessZones.with(3, "alert"),
          },
          lock_version: 2,
        },
      },
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(said()).toHaveTextContent("Matrice de risques enregistrée.");
    const bounds = screen.getByRole("table", { name: "Bornes de la matrice de risques" });
    const row = (axis: string) =>
      within(bounds).getByRole("rowheader", { name: axis }).closest("tr");
    expect(row("Probabilité")).toHaveTextContent("Probabilité10 %25 %50 %");
    expect(row("Gravité, en pourcentage de l’assiette du projet")).toHaveTextContent(
      "Gravité, en pourcentage de l’assiette du projet2 %5 %10 %",
    );
    expect(screen.getByRole("button", { name: "Modifier la matrice de risques" })).toHaveFocus();
  });

  it("refuses before asking anything each bound that is not strictly above the one before it, the first taking the focus [WF-REF-0160-A]", async () => {
    const client = serve({ [UPDATE]: "reference_settings_matrix_updated" });
    const form = await openRisks();
    await retype(field(form, PROBABILITY, "Deuxième borne"), "5");
    await retype(field(form, SEVERITY, "Troisième borne"), "5");
    await save(form);
    const below = field(form, PROBABILITY, "Deuxième borne");
    const equal = field(form, SEVERITY, "Troisième borne");
    for (const bound of [below, equal]) {
      expect(bound).toHaveAttribute("aria-invalid", "true");
      expect(bound).toHaveAccessibleDescription("Les bornes doivent être strictement croissantes.");
    }
    expect(below).toHaveFocus();
    // The bound before it breaks no order: it is not refused.
    expect(field(form, PROBABILITY, "Première borne")).not.toHaveAttribute("aria-invalid");
    expect(client.calls).toEqual([]);
  });

  it("leaves unjudged by the order a bound that is no number, and the bound after it, saying the first alone", async () => {
    // A bound refused has no value: the order neither refuses it nor the bound after it (#738).
    const client = serve({ [UPDATE]: "reference_settings_matrix_updated" });
    const form = await openRisks();
    await retype(field(form, PROBABILITY, "Deuxième borne"), "abc");
    await save(form);
    const second = field(form, PROBABILITY, "Deuxième borne");
    expect(second).toHaveAccessibleDescription("Ce n’est pas un nombre valide.");
    expect(second).toHaveFocus();
    expect(field(form, PROBABILITY, "Troisième borne")).not.toHaveAttribute("aria-invalid");
    expect(client.calls).toEqual([]);
  });

  it("says at its field the bound the server refuses, the form open to correct it, the field described by its refusal as it takes the focus [WF-REF-0160-A]", async () => {
    serve({
      [UPDATE]: {
        problem: example("reference_settings_bounds_refused") as Problem & { status: 422 },
      },
    });
    const form = await openRisks();
    // Described by its refusal as it takes the focus, never before the commit that says it (#1484).
    const second = field(form, SEVERITY, "Deuxième borne");
    const focusing = atFocus(second);
    await save(form);
    await vi.waitFor(() => {
      expect(second).toHaveFocus();
    });
    expect(focusing.stop()).toEqual(["Les bornes doivent être strictement croissantes."]);
    expect(second).toHaveAccessibleDescription("Les bornes doivent être strictement croissantes.");
    expect(within(form).queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
  });

  it("notes what a write did in the history of the messages, as the screen says it, once (#1043)", async () => {
    forgetMessages();
    serve({ [UPDATE]: "reference_settings_matrix_updated" });
    const form = await openRisks();
    await save(form);
    await vi.waitFor(() => {
      expect(said()).toHaveTextContent("Matrice de risques enregistrée.");
    });
    expect(readMessages().messages).toEqual([
      expect.objectContaining({ tone: "success", sentence: "Matrice de risques enregistrée." }),
    ]);
  });

  it("notes whole, once, a refusal it says at its fields (#1043)", async () => {
    forgetMessages();
    serve({
      [UPDATE]: {
        problem: example("reference_settings_bounds_refused") as Problem & { status: 422 },
      },
    });
    const form = await openRisks();
    await save(form);
    await vi.waitFor(() => {
      expect(field(form, SEVERITY, "Deuxième borne")).toHaveFocus();
    });
    expect(readMessages().messages).toEqual([
      expect.objectContaining({
        tone: "refusal",
        detail: "Les bornes doivent être strictement croissantes.",
      }),
    ]);
  });

  it("tells under the form the permission the session lacks, which the server names, in the commit that ends the request", async () => {
    serve({
      [UPDATE]: {
        problem: example("reference_settings_permission_missing") as Problem & { status: 403 },
      },
    });
    const form = await openRisks();
    // Whether the dialog still held its sending in the commit that told the refusal: the request
    // over, never while it holds a press (#1484).
    const sending = form.querySelector("button[type=submit]");
    const busyWhenTold = atCommit(
      form,
      () => within(form).queryByRole("alert") !== null,
      () => sending?.getAttribute("aria-busy") ?? null,
    );
    await save(form);
    expect(await within(form).findByRole("alert")).toHaveTextContent(
      "Vous n’avez pas la permission nécessaire. Permission requise : Modifier les paramètres de risques.",
    );
    expect(busyWhenTold.stop()).toEqual(["false"]);
  });

  it("names each of its fields, its zones gathered by level of probability", async () => {
    serve({});
    const form = await openRisks();
    expect(within(form).getAllByRole("group")).toHaveLength(6);
    expect(within(form).getAllByRole("combobox")).toHaveLength(16);
    // Each named after its group first, its label alone repeated from one group to the next.
    expect(within(form).getAllByRole("combobox", { name: /Gravité, niveau 4$/ })).toHaveLength(4);
    await expectAccessible(form);
  });

  it("keeps its command inactive while a write of the dialog closed is under way, shows its answer, then opens on the version it brings (#661)", async () => {
    const answer = held();
    const client = serve({ [UPDATE]: "reference_settings_matrix_updated" }, answer.timing);
    const form = await openRisks();
    await save(form);
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    // Opened anew now, the form would write from the version its own answer is about to replace.
    const command = screen.getByRole("button", { name: "Modifier la matrice de risques" });
    // The focus back on the command, which says why it waits.
    expect(command).toHaveFocus();
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAttribute("aria-busy", "true");
    expect(command).toHaveAccessibleDescription("Enregistrement en cours…");
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    answer.release();
    await vi.waitFor(() => {
      expect(said()).toHaveTextContent("Matrice de risques enregistrée.");
    });
    const bounds = screen.getByRole("table", { name: "Bornes de la matrice de risques" });
    expect(
      within(bounds).getByRole("rowheader", { name: "Probabilité" }).closest("tr"),
    ).toHaveTextContent("Probabilité10 %25 %50 %");
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    await save(screen.getByRole("dialog", { name: "Modifier la matrice de risques" }));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({
      risk_matrix: { probability_bounds: ["0.1", "0.25", "0.5"] },
      lock_version: 3,
    });
  });
});

describe("the forms of settings a role does not read [WF-REF-0140] [US-3630]", () => {
  it("shows no matrix, and opens no field of it, for settings that carry none", async () => {
    const { container } = render(inFrench(<RiskSettings settings={withoutRole} />));
    expect(container.querySelector("table")).toBeNull();
    expect(container.textContent).not.toContain("Probabilité");
    expect(container.textContent).not.toMatch(/undefined|NaN/);
    await userEvent.click(screen.getByRole("button", { name: "Modifier la matrice de risques" }));
    // The command is there and was pressed; its form has no field to draw, so no dialog opens, and
    // no field of the matrix — nor a write — comes of it.
    expect(screen.getByRole("button", { name: "Modifier la matrice de risques" })).toBeVisible();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryAllByRole("combobox")).toEqual([]);
    expect(document.body.textContent).not.toMatch(/undefined|NaN/);
  });

  it("shows no threshold nor delay, and opens no field of them, for settings that carry none", async () => {
    const { container } = render(inFrench(<IndicatorSettings settings={withoutRole} />));
    expect(container.querySelector("table")).toBeNull();
    expect(container.textContent).not.toContain("Seuils d’alerte des indices");
    expect(container.textContent).not.toMatch(/undefined|NaN|semaines/);
    await userEvent.click(screen.getByRole("button", { name: "Modifier les seuils et le délai" }));
    // The command is there and was pressed; its form has no field to draw, so no dialog opens.
    expect(screen.getByRole("button", { name: "Modifier les seuils et le délai" })).toBeVisible();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryAllByRole("textbox")).toEqual([]);
    expect(document.body.textContent).not.toMatch(/undefined|NaN/);
  });
});

describe("the form of the name of the company", () => {
  /** Open the form of the name, and give it back. */
  async function openCompany(): Promise<HTMLElement> {
    render(inFrench(<InstallationSettings settings={witness} installation={installation} />));
    await userEvent.click(screen.getByRole("button", { name: "Modifier le nom de l’entreprise" }));
    return screen.getByRole("dialog", { name: "Modifier le nom de l’entreprise" });
  }

  it("reads the name, modifies it, sends it alone with the version read, and shows the answer in place of the reading [WF-EXP-0020-A]", async () => {
    const client = serve({ [UPDATE]: "reference_settings_company_updated" });
    const form = await openCompany();
    const name = within(form).getByRole("textbox", { name: /Nom de l’entreprise/ });
    expect(name).toHaveValue("Delmas Automatismes");
    await retype(name, "Delmas Automatismes Industriels");
    await save(form);
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map(({ body }) => body)).toEqual([
      { company_name: "Delmas Automatismes Industriels", lock_version: 2 },
    ]);
    expect(said()).toHaveTextContent("Nom de l’entreprise enregistré.");
    expect(screen.getByText("Delmas Automatismes Industriels")).toBeInTheDocument();
  });

  it("refuses locally, before asking anything, a name left blank, and says it at its field", async () => {
    const client = serve({ [UPDATE]: "reference_settings_company_updated" });
    const form = await openCompany();
    const name = within(form).getByRole("textbox", { name: /Nom de l’entreprise/ });
    await retype(name, " ");
    await save(form);
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(name).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_REQUIRED);
    expect(client.calls).toEqual([]);
    expect(refresh).not.toHaveBeenCalled();
  });

  it("asks the empty name the form itself never sends, and receives the refusal of the server, designating the name and writing nothing", async () => {
    // The form refuses a blank name before asking: the action is asked directly.
    const client = serve({
      [UPDATE]: {
        problem: example("reference_settings_company_refused") as Problem & { status: 422 },
      },
    });
    const outcome = await updateReferenceSettings({ company_name: "", lock_version: 2 });
    expect(client.calls.map(({ route, body }) => ({ route, body }))).toEqual([
      { route: UPDATE, body: { company_name: "", lock_version: 2 } },
    ]);
    expect(outcome).toMatchObject({
      problem: {
        code: "VALIDATION_FAILED",
        status: 422,
        fields: [{ pointer: "/company_name", code: "VALUE_REQUIRED" }],
      },
    });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("says at its field the refusal of the server that designates the name, and writes nothing", async () => {
    // The answer is the example of the empty name; the form is asked with a name it lets through.
    const client = serve({
      [UPDATE]: {
        problem: example("reference_settings_company_refused") as Problem & { status: 422 },
      },
    });
    const form = await openCompany();
    const name = within(form).getByRole("textbox", { name: /Nom de l’entreprise/ });
    await retype(name, "Autre nom");
    await save(form);
    // The focus comes after the commit that says the refusal at the field (#1484).
    await vi.waitFor(() => {
      expect(name).toHaveFocus();
    });
    expect(name).toHaveAttribute("aria-invalid", "true");
    expect(client.calls).toHaveLength(1);
    expect(name).toHaveAccessibleDescription(CATALOGUES.fr.errors.VALUE_REQUIRED);
    expect(within(form).queryByRole("alert")).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.getByText("Delmas Automatismes")).toBeInTheDocument();
  });

  it("tells under the form the permission the session lacks, which the server names", async () => {
    serve({
      [UPDATE]: {
        problem: example("reference_settings_permission_missing") as Problem & { status: 403 },
      },
    });
    const form = await openCompany();
    await save(form);
    expect(await within(form).findByRole("alert")).toHaveTextContent("Permission requise");
  });

  it("keeps its command inactive while a write of the dialog closed is under way, then frees it with the name written", async () => {
    const answer = held();
    const client = serve({ [UPDATE]: "reference_settings_company_updated" }, answer.timing);
    const form = await openCompany();
    await retype(within(form).getByRole("textbox", { name: /Nom de l’entreprise/ }), "Delmas SA");
    await save(form);
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(1);
    });
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    await vi.waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull();
    });
    const command = screen.getByRole("button", { name: "Modifier le nom de l’entreprise" });
    expect(command).toHaveFocus();
    expect(command).toHaveAttribute("aria-disabled", "true");
    expect(command).toHaveAttribute("aria-busy", "true");
    expect(command).toHaveAccessibleDescription("Enregistrement en cours…");
    await userEvent.click(command);
    expect(screen.queryByRole("dialog")).toBeNull();
    answer.release();
    await vi.waitFor(() => {
      expect(said()).toHaveTextContent("Nom de l’entreprise enregistré.");
    });
    expect(command).not.toHaveAttribute("aria-disabled");
  });

  it("reads the name, the currency, the default language and the time zone as terms and their descriptions", () => {
    render(
      inFrench(
        <InstallationFacts name="Delmas Automatismes" currency="EUR" installation={installation} />,
      ),
    );
    const terms = screen.getAllByRole("term").map((term) => term.textContent);
    expect(terms).toEqual(["Nom de l’entreprise", "Devise", "Langue par défaut", "Fuseau horaire"]);
    expect(screen.getAllByRole("definition").map((each) => each.textContent)).toEqual([
      "Delmas Automatismes",
      "EUR",
      "Français",
      "Europe/Paris",
    ]);
  });
});

describe("the form of the thresholds and the delay", () => {
  it("modifies the four thresholds and the delay, sends them alone with the version read, and shows the answer [WF-REF-0170-A] [WF-REF-0180-A]", async () => {
    // Les quatre seuils sont saisissables ; le délai est saisissable en semaines.
    const client = serve({ [UPDATE]: "reference_settings_thresholds_updated" });
    const form = await openIndicators();
    expect(field(form, COST, "Seuil de vigilance")).toHaveValue("0,9");
    for (const group of [COST, SCHEDULE]) {
      await retype(field(form, group, "Seuil de vigilance"), "0,95");
      await retype(field(form, group, "Seuil d’alerte"), "0,85");
    }
    const weeks = within(form).getByLabelText(
      "Délai maximal entre deux révisions marquées (semaines)",
    );
    expect(weeks).toHaveValue("8");
    await retype(weeks, "6");
    await save(form);
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(client.calls.map(({ body }) => body)).toEqual([
      {
        index_thresholds: {
          cost_watch: "0.95",
          cost_alert: "0.85",
          schedule_watch: "0.95",
          schedule_alert: "0.85",
        },
        max_weeks_between_reviews: 6,
        lock_version: 2,
      },
    ]);
    expect(said()).toHaveTextContent("Seuils et délai enregistrés.");
    expect(screen.getByRole("table", { name: "Seuils d’alerte des indices" })).toHaveTextContent(
      "Indice de coût0,950,85",
    );
    expect(screen.getByText(/6 semaines/)).toBeInTheDocument();
  });

  it("refuses before asking anything an alert threshold that is not below its watch threshold, the first taking the focus [WF-REF-0170-A]", async () => {
    const client = serve({ [UPDATE]: "reference_settings_thresholds_updated" });
    const form = await openIndicators();
    await retype(field(form, COST, "Seuil d’alerte"), "0,9");
    await retype(field(form, SCHEDULE, "Seuil d’alerte"), "0,95");
    await save(form);
    for (const group of [COST, SCHEDULE]) {
      expect(field(form, group, "Seuil d’alerte")).toHaveAccessibleDescription(
        "Le seuil d’alerte doit être inférieur au seuil de vigilance.",
      );
    }
    expect(field(form, COST, "Seuil d’alerte")).toHaveFocus();
    expect(client.calls).toEqual([]);
  });

  it("judges no order between thresholds out of ]0, 1[: the request goes, and the refusal of range is said at the field the server designates [WF-REF-0170-A]", async () => {
    const client = serve({
      [UPDATE]: {
        problem: example("reference_settings_out_of_range") as Problem & { status: 422 },
      },
    });
    const form = await openIndicators();
    await retype(field(form, COST, "Seuil de vigilance"), "1,2");
    await retype(field(form, COST, "Seuil d’alerte"), "1,5");
    await save(form);
    await vi.waitFor(() => {
      expect(field(form, COST, "Seuil de vigilance")).toHaveFocus();
    });
    expect(client.calls).toHaveLength(1);
    expect(field(form, COST, "Seuil de vigilance")).toHaveAttribute("aria-invalid", "true");
    // The alert threshold carries no refusal of order the server would not give.
    expect(field(form, COST, "Seuil d’alerte")).not.toHaveAttribute("aria-invalid");
    expect(field(form, COST, "Seuil d’alerte")).not.toHaveAccessibleDescription(
      "Le seuil d’alerte doit être inférieur au seuil de vigilance.",
    );
  });

  it.each([
    ["watch 0,5, alert 0,7, both in ]0, 1[", "0,5", "0,7", true],
    ["watch 0,2, alert 0,9, both in ]0, 1[", "0,2", "0,9", true],
    ["watch 0, alert 0,5: the watch at 0 exactly", "0", "0,5", false],
    ["watch 0,5, alert 1: the alert at 1 exactly", "0,5", "1", false],
    ["watch 1, alert 1,5: the watch at 1 exactly", "1", "1,5", false],
    ["watch -0,2, alert 0,5: the watch negative", "-0,2", "0,5", false],
    ["watch 0,5, alert 1,5: only the alert out of range", "0,5", "1,5", false],
    ["watch 1,5, alert 0,5: only the watch out of range", "1,5", "0,5", false],
  ] as const)(
    "judges the order of the thresholds only between two thresholds within ]0, 1[: %s [WF-REF-0170-A]",
    async (_, watch, alert, refused) => {
      const client = serve({ [UPDATE]: "reference_settings_thresholds_updated" });
      const form = await openIndicators();
      await retype(field(form, COST, "Seuil de vigilance"), watch);
      await retype(field(form, COST, "Seuil d’alerte"), alert);
      await save(form);
      const order = "Le seuil d’alerte doit être inférieur au seuil de vigilance.";
      if (refused) {
        expect(field(form, COST, "Seuil d’alerte")).toHaveAccessibleDescription(order);
        expect(client.calls).toEqual([]);
      } else {
        await vi.waitFor(() => {
          expect(client.calls).toHaveLength(1);
        });
      }
    },
  );

  it("refuses at its field, before asking anything, a delay that is no whole number of weeks [WF-REF-0180-A]", async () => {
    // Le délai est saisissable en semaines : entières, comme le contrat les compte.
    const client = serve({ [UPDATE]: "reference_settings_thresholds_updated" });
    const form = await openIndicators();
    const weeks = within(form).getByRole("textbox", {
      name: "Délai maximal entre deux révisions marquées (semaines)",
    });
    await retype(weeks, "8,5");
    await save(form);
    expect(weeks).toHaveAttribute("aria-invalid", "true");
    expect(weeks).toHaveAccessibleDescription("Le délai est un nombre entier de semaines.");
    expect(weeks).toHaveFocus();
    expect(client.calls).toEqual([]);
  });

  it("says at its field each alert threshold the server refuses", async () => {
    serve({
      [UPDATE]: {
        problem: example("reference_settings_thresholds_refused") as Problem & { status: 422 },
      },
    });
    const form = await openIndicators();
    await save(form);
    await vi.waitFor(() => {
      expect(field(form, COST, "Seuil d’alerte")).toHaveFocus();
    });
    expect(field(form, SCHEDULE, "Seuil d’alerte")).toHaveAttribute("aria-invalid", "true");
    expect(within(form).queryByRole("alert")).toBeNull();
  });

  it("says the version stale under the form, which another screen wrote, and offers to read the page anew", async () => {
    serve({
      [UPDATE]: { problem: example("reference_settings_stale") as Problem & { status: 412 } },
    });
    const form = await openIndicators();
    await save(form);
    await userEvent.click(await within(form).findByRole("button", { name: "Recharger" }));
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("tells above the settings a refusal answered once the dialog is gone, and frees its command", async () => {
    const answer = held();
    serve(
      {
        [UPDATE]: {
          problem: example("reference_settings_thresholds_refused") as Problem & { status: 422 },
        },
      },
      answer.timing,
    );
    const form = await openIndicators();
    await save(form);
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    const command = screen.getByRole("button", { name: "Modifier les seuils et le délai" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    answer.release();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Les données saisies ne sont pas valides.",
    );
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    expect(screen.getByRole("dialog", { name: "Modifier les seuils et le délai" })).toBeVisible();
  });

  it("frees its command once a write of the dialog closed is rejected, the API out of reach, and says so", async () => {
    const answer = held();
    failing.until = answer.until;
    serve({ [UPDATE]: "reference_settings_thresholds_updated" });
    const form = await openIndicators();
    await userEvent.click(within(form).getByRole("button", { name: "Enregistrer" }));
    await userEvent.click(within(form).getByRole("button", { name: "Annuler" }));
    const command = screen.getByRole("button", { name: "Modifier les seuils et le délai" });
    expect(command).toHaveAttribute("aria-disabled", "true");
    answer.release();
    expect(await screen.findByRole("alert")).toHaveTextContent("Le service est injoignable");
    expect(command).not.toHaveAttribute("aria-disabled");
    await userEvent.click(command);
    expect(screen.getByRole("dialog", { name: "Modifier les seuils et le délai" })).toBeVisible();
  });

  it("keeps the answer through a reading anew of the version it answered, and gives way to a newer reading, which the form writes from (défaut n° 22)", async () => {
    const client = serve({ [UPDATE]: "reference_settings_thresholds_updated" });
    const { rerender } = render(inFrench(<IndicatorSettings settings={witness} />));
    const open = () =>
      userEvent.click(screen.getByRole("button", { name: "Modifier les seuils et le délai" }));
    await open();
    await save(screen.getByRole("dialog"));
    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    // The page read anew serves the version 2 again — the fake back keeps nothing: the answer
    // stays.
    rerender(inFrench(<IndicatorSettings settings={witness} />));
    expect(screen.getByText(/6 semaines/)).toBeInTheDocument();
    // A reading newer than the answer prevails — the matrix written meanwhile by the other screen,
    // then the delay —, and the form writes from it.
    const newer = { ...witness, max_weeks_between_reviews: 4, lock_version: 4 };
    rerender(inFrench(<IndicatorSettings settings={newer} />));
    expect(screen.getByText(/4 semaines/)).toBeInTheDocument();
    await open();
    await save(screen.getByRole("dialog"));
    await vi.waitFor(() => {
      expect(client.calls).toHaveLength(2);
    });
    expect(client.calls[1]?.body).toMatchObject({ max_weeks_between_reviews: 4, lock_version: 4 });
  });
});
