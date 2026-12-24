// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { CATALOGUES } from "@/i18n/catalogues";
import { fakeClient, held } from "@/test/fixtures";

import { OwnEstimateEntry } from "./own-estimate-entry";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh: vi.fn() }));

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const PRUNED = "01926f3a-7c00-7000-8000-000000000209";
const RECOMPOSE =
  "POST /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/recompose";

beforeEach(() => {
  server.client = undefined;
});

describe("the wait of the recomposition of an own estimate", () => {
  it.each([
    ["fr", /^Préparation du risque « Indisponibilité »…$/],
    ["en", /^Preparing the risk “Indisponibilité”…$/],
  ] as const)(
    "is told while the answer is held, in %s [US-3140] [US-4890] [WF-RIS-0030-A]",
    async (locale, said) => {
      const answer = held();
      server.client = fakeClient({ [RECOMPOSE]: "structure_recomposed_late" }, answer.timing);
      render(
        <NextIntlClientProvider locale={locale} messages={CATALOGUES[locale]}>
          <OwnEstimateEntry
            estimate={{
              projectId: PROJECT,
              revisionId: REVISION,
              structureId: PRUNED,
              label: "Indisponibilité",
              nature: "risk",
            }}
            late={false}
            recompose
            head={null}
          >
            <p>grille</p>
          </OwnEstimateEntry>
        </NextIntlClientProvider>,
      );
      expect(await screen.findByText(said)).toBeVisible();
    },
  );
});
