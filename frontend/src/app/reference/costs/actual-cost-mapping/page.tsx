// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The settings of the actual costs (FBS-3.5, US-4650), outside any project: the correspondence of
 * the extraction of the actual costs (FBS-3.1.3, US-0620), its one section. For each of the five
 * columns the import reads, the labels under which the ERP names it, and the columns it keeps,
 * declared one by one (WF-REF-0190). A bar
 * says the columns required that have no label, as the server computes them. A session that may
 * modify the cost settings edits the lists and saves them whole; another reads them, with no
 * command. The service keeps what is written, whole, under the counter of the correspondence: the
 * screen shows no mock-up notice. A read the API refuses, or cannot answer, is thrown for the
 * pages of the shell to say.
 */
import type { Metadata } from "next";
import { useTranslations } from "next-intl";

import { readOrFail } from "@/api/problem";
import { serverClient } from "@/api/server";
import { platformOffer } from "@/components/commands/offer";
import { ActualCostMapping } from "@/components/reference/actual-cost-mapping";
import { FUNCTION_DENSITY, FUNCTION_ICONS_BY_CODE } from "@/components/shell/function-display";
import { PageHeader, Screen } from "@/components/shell/page-header";
import { requestSession } from "@/session/request";

import { screenMetadata } from "../../../title";
import { consultOrNotFound } from "../../guard";

/** Title the tab with the function. */
export async function generateMetadata(): Promise<Metadata> {
  return screenMetadata("functions.actualCostSettings");
}

/** The title of the screen. */
function MappingHeader() {
  const t = useTranslations("functions");
  return <PageHeader title={t("actualCostSettings")} icon={FUNCTION_ICONS_BY_CODE["FBS-3.5"]} />;
}

/** Render the correspondence of the extraction of the actual costs. */
export default async function ActualCostMappingPage() {
  const session = await requestSession();
  consultOrNotFound(session, "/reference/costs/actual-cost-mapping");
  const mapping = await readOrFail("getActualCostMapping", () =>
    serverClient().GET("/reference/actual-cost-mapping"),
  );
  const writes = platformOffer(session?.permissions, "cost_settings") !== undefined;
  return (
    <Screen density={FUNCTION_DENSITY.cost_settings}>
      <MappingHeader />
      <ActualCostMapping mapping={mapping} writes={writes} />
    </Screen>
  );
}
