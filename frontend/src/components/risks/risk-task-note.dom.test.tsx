// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The task of the provision, in the forms of the declaration and of the modification of a risk,
 * says it only names where the provision weighs (US-3140/L3, WF-RIS-0010-A): the own estimate of
 * the risk is prepared on the project, the occurrence places nothing on that task.
 */
import { render, screen, within } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { example } from "@/test/fixtures";

import type { ProvisionOptions } from "./provision-choices";
import { IdentifyRisk, RiskCommands } from "./risk-commands";
import type { Risk } from "./risk-detail";

vi.mock("@/api/server", () => ({ serverClient: () => undefined }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/p/revisions/r/risks",
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const OPTIONS: ProvisionOptions = {
  categories: [{ id: "01926f3a-7c00-7000-8000-000000000405", label: "Aléas contractuels" }],
  subprojects: [],
  tasks: [{ id: "01926f3a-7c00-7000-8000-000000000501", label: "Pose des armoires" }],
};
const AVAILABLE = { is_available: true, missing_conditions: [] };

afterEach(() => {
  vi.clearAllMocks();
});

function inFrench(children: React.ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

const task = () =>
  within(screen.getByRole("dialog")).getByRole("combobox", { name: "Tâche de la provision" });

describe("the task of the provision", () => {
  it("is described, in the form of the declaration, as only naming where the provision weighs [US-3140] [WF-RIS-0010-A]", async () => {
    render(
      inFrench(
        <IdentifyRisk
          projectId={PROJECT}
          offer={AVAILABLE}
          options={OPTIONS}
          estimate={undefined}
        />,
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Identifier un risque" }));
    expect(task()).toHaveAccessibleDescription(
      "Elle ne désigne plus que l’endroit où la provision pèse : son lot et ses dates ; la survenance n’y place rien.",
    );
  });

  it("is described the same in the form of the modification of a risk [US-3140] [WF-RIS-0010-A]", async () => {
    render(
      inFrench(
        <RiskCommands
          projectId={PROJECT}
          revisionId={REVISION}
          risk={example("risk_created") as Risk}
          options={OPTIONS}
        />,
      ),
    );
    await userEvent.click(screen.getByRole("button", { name: "Modifier" }));
    expect(task()).toHaveAccessibleDescription(
      /ne désigne plus que l’endroit où la provision pèse/,
    );
  });
});
