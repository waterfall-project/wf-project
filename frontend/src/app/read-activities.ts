// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The active activities of the installation (`listActivities`, WF-REF-0200), which the creation of
 * a project chooses among and the settings of a project read to know whether the installation
 * declares any. The service lists them to a session that reads the cost settings, creates a
 * project or modifies the settings of one, and refuses the others (404, `OPTIONAL_READ_REFUSALS`):
 * a refusal leaves the list empty, and with it every activity field. Every page is read, a choice
 * holding every activity the server has (#303).
 */
import "server-only";

import type { ApiClient } from "@/api/client";
import { readEveryPageUnlessRefused } from "@/api/every-page";
import type { components } from "@/api/generated/schema";
import { OPTIONAL_READ_REFUSALS } from "@/api/problem";

/** The active activities, none when the list is empty or the session may not read it. */
export async function readActiveActivities(
  client: ApiClient,
): Promise<readonly components["schemas"]["Activity"][]> {
  const read = await readEveryPageUnlessRefused("listActivities", OPTIONAL_READ_REFUSALS, (page) =>
    client.GET("/reference/activities", { params: { query: page } }),
  );
  return read ?? [];
}
