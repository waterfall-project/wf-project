// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The configuration of the dense grid of the activities (WF-REF-0200, EP-43, US-4150): a flat
 * table, each activity by its code and its label, both modifiable, and its state, sorted, searched,
 * filtered by state and paged by the server (WF-IHM-0060, WF-IHM-0130). Its key in the settings of
 * the account (WF-ADM-0040) and its names in the address, after the prefix `activity_`, are its
 * own, the page asking the API by the names of the contract.
 *
 * For a session that may modify the cost settings, each row offers its modification in a column of
 * its own, and its state the command that changes it as the activity lists it; for another, the
 * state alone. A deactivated activity is shown only where the address asks for it, and is
 * reactivated from its row (WF-REF-0150).
 *
 * Neither server nor client: the page reads the keys, the names and the columns sorted.
 */
import type { components, operations } from "@/api/generated/schema";
import { type GridConfig, sortColumns } from "@/components/grid/columns";
import { prefixedAddress } from "@/components/grid/query";

import { keptState } from "./address";
import { commandColumns } from "./command-columns";

/** An activity, as the contract gives it. */
export type Activity = components["schemas"]["Activity"];

/** The column of the contract the server sorts the activities by. */
export type ActivitySort = NonNullable<
  NonNullable<operations["listActivities"]["parameters"]["query"]>["sort_by"]
>;

/** The key of the settings of the grid in the account: stable. */
export const ACTIVITY_GRID_KEY = "activities";

/** The names of the grid in the address: those of the contract, after its prefix. */
export const ACTIVITY_ADDRESS = prefixedAddress("activity_");

/** The filter of the grid in the address: the state, as the contract names it after the prefix. */
export const ACTIVITY_STATE = "activity_is_active";

/** What the grid keeps of its filters for a session offered them: its state (WF-REF-0150). */
const KEPT_ACTIVITY_STATE = keptState(ACTIVITY_STATE);

/**
 * The activities: each by its code, its label and its state, and its modification for a session
 * that may modify the cost settings.
 */
export function activityGrid(editable = false): GridConfig<Activity, ActivitySort, null> {
  return {
    key: ACTIVITY_GRID_KEY,
    name: "activities",
    address: ACTIVITY_ADDRESS,
    searched: true,
    paged: true,
    ...(editable ? KEPT_ACTIVITY_STATE : {}),
    rowKey: (activity) => activity.activity_id,
    columns: [
      {
        key: "code",
        label: "code",
        help: "activities.code",
        format: "text",
        width: 90,
        pinned: true,
        contract: "code",
        value: (activity) => activity.code,
      },
      {
        key: "label",
        label: "label",
        help: "activities.label",
        format: "text",
        width: 240,
        contract: "label",
        value: (activity) => activity.label,
      },
      ...commandColumns<Activity, ActivitySort>(
        editable,
        (activity) => ({
          active: activity.is_active,
          target: {
            kind: "activity",
            id: activity.activity_id,
            lockVersion: activity.lock_version,
          },
          name: activity.label,
          commands: activity.available_commands,
        }),
        "is_active",
      ),
    ],
  };
}

/** The columns of the contract the server sorts the activities by. */
export const ACTIVITY_SORTS = sortColumns(activityGrid());
