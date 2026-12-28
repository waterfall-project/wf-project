// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The commands of a risk on a project without a revision in progress (US-5440, WF-RIS-0010), one
 * by one: the declaration as the project lists it, the others as the risk does.
 */
import { render, screen } from "@testing-library/react";
import { userEvent } from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { findOffer } from "@/components/commands/offer";
import type { Project } from "@/components/context/reading";
import { PendingAddress } from "@/components/grid/pending-address";
import { CATALOGUES } from "@/i18n/catalogues";
import { example, type FakeClient, fakeClient } from "@/test/fixtures";

import { IdentifyRisk } from "./risk-commands";
import { type Risk, RiskDetail } from "./risk-detail";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));
vi.mock("next/navigation", async (original) => ({
  ...(await original<typeof import("next/navigation")>()),
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  usePathname: () => "/projects/01926f3a-7c00-7000-8000-000000000001/revisions/r/risks",
  useSearchParams: () => new URLSearchParams(),
}));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000101";
// What the service lists then: the project, the declaration; the risk, each of its commands.
const DECLARE = findOffer(
  (example("project_without_current_revision") as Project).available_commands,
  "declare_risk",
);
const WITHOUT = example("risk_without_current_revision") as Risk;
const SAID =
  /Conditions? non remplies?\s:\sune révision en cours d’élaboration.*\. Ouvrir la révision d’abord, depuis la gestion des révisions\./;

let client: FakeClient;

beforeEach(() => {
  client = fakeClient({});
  server.client = client;
});

function shown(children: ReactNode) {
  return (
    <NextIntlClientProvider locale="fr" messages={CATALOGUES.fr} timeZone="UTC">
      <PendingAddress>{children}</PendingAddress>
    </NextIntlClientProvider>
  );
}

const identify = () => (
  <IdentifyRisk projectId={PROJECT} offer={DECLARE} options={undefined} estimate={undefined} />
);
const detail = () => (
  <RiskDetail
    risk={WITHOUT}
    reviews={[]}
    projectId={PROJECT}
    revisionId={REVISION}
    options={undefined}
  />
);

describe("a project without a revision in progress", () => {
  it.each([
    ["Identifier un risque", identify],
    ["Modifier", detail],
    ["Réexaminer", detail],
    ["Déclarer survenu", detail],
    ["Supprimer le risque", detail],
  ] as const)(
    "presents « %s » unavailable, with the condition it lacks and what to do, and runs nothing [WF-RIS-0010-A] [WF-IHM-0090-A] [US-5440]",
    async (name, element) => {
      render(shown(element()));
      const command = screen.getByRole("button", { name });
      expect(command).toHaveAttribute("aria-disabled", "true");
      expect(command).toHaveAccessibleDescription(SAID);
      await userEvent.click(command);
      expect(screen.getByRole("alert")).toHaveTextContent(SAID);
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(screen.queryByRole("form")).toBeNull();
      expect(client.calls).toEqual([]);
    },
  );
});
