// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The block « Activités » of the page of the cost settings (WF-REF-0200, EP-43, US-4150): the
 * activities of the installation in a flat list, a dense grid under its title, its card beside
 * those of the natures, the categories and the hourly rates. An installation that declares none —
 * the witness — reads, for a session that may modify the cost settings, an empty grid under the
 * default filter of the state (the active ones) and « Nouvelle activité »; the list says it holds
 * nothing only when nothing narrows it: the filter lifted, or a session that may not write, which
 * has no filter. The block is the only trace of the activities there.
 *
 * A session that may modify the cost settings creates an activity, modifies its code and its
 * label, deactivates it — never refused — and reads the deactivated ones, which the filter of the
 * state offers and which are reactivated from their row (WF-REF-0150, WF-IHM-0090); another reads
 * the active ones alone and is offered none of these commands. No command deletes (WF-REF-0010). A
 * list says it is empty only when it holds nothing and nothing narrows it.
 */
"use client";

import { Briefcase } from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import { createReferenceObject, updateReferenceObject } from "@/api/actions/reference";
import type { ObjectNames } from "@/components/commands/outcome-notice";
import { FilterFields } from "@/components/grid/filter-fields";
import { ListPages } from "@/components/grid/list-pages";
import type { GridQuery } from "@/components/grid/query";
import type { GridPreferences } from "@/components/grid/settings";
import type { ListPage } from "@/navigation/pages";

import {
  ACTIVITY_ADDRESS,
  ACTIVITY_STATE,
  type Activity,
  type ActivitySort,
  activityGrid,
} from "./activity-grids";
import { listReads } from "./address";
import { CommandedList, CreateCommand, useListForm } from "./commands";
import { useActivityChips } from "./reference-chips";
import { StateFilter } from "./reference-filters";
import { CODE_LENGTH, LABEL_LENGTH, ReferenceForm, required } from "./reference-form";
import { ReferenceGrid } from "./resource-grid";
import { ListBody, ReferenceCard } from "./section";

/** The parameters of the address the activities read, their filter among them. */
const ACTIVITY_READS = listReads(ACTIVITY_ADDRESS, ACTIVITY_STATE);

/**
 * The dialog of the list of the activities, while its form is open: a code and a label, both
 * required; a code already held by another activity, deactivated ones counted (409
 * `ALREADY_EXISTS`, WF-REF-0200), names it as the page shows it, generically otherwise.
 */
function ActivityDialog({ names }: { readonly names: ObjectNames }) {
  const t = useTranslations("reference");
  const columns = useTranslations("grid.columns");
  const form = useListForm();
  if (form === undefined) {
    return null;
  }
  const { row, ...rest } = form;
  const activity = row as Activity | undefined;
  return (
    <ReferenceForm
      {...rest}
      title={
        activity === undefined
          ? t("activityForm.create")
          : t("modifyNamed", { name: activity.label })
      }
      hint={t("activityForm.hint")}
      creating={activity === undefined}
      names={names}
      fields={[
        required("code", columns("code"), CODE_LENGTH),
        required("label", columns("label"), LABEL_LENGTH),
      ]}
      initial={activity === undefined ? {} : { code: activity.code, label: activity.label }}
      ask={({ code = "", label = "" }) =>
        activity === undefined
          ? createReferenceObject({ kind: "activity", body: { code, label } })
          : updateReferenceObject(activity.activity_id, {
              kind: "activity",
              body: { code, label, lock_version: activity.lock_version },
            })
      }
    />
  );
}

/** The grid of the activities, its state told as a chip. */
function ActivityGrid(props: {
  readonly rows: readonly Activity[];
  readonly page: ListPage;
  readonly query: GridQuery<ActivitySort>;
  readonly preferences: GridPreferences | undefined;
  readonly editable: boolean;
  readonly state: boolean | undefined;
  readonly panel: ReactNode;
}) {
  const t = useTranslations("reference");
  const { state, ...grid } = props;
  const chips = useActivityChips(state);
  return (
    <ReferenceGrid
      {...grid}
      chips={chips}
      make={activityGrid}
      count={(count) => t("activities.count", { count })}
    />
  );
}

/** The activities of a page of the list, each by its code, its label and its state. */
export function ActivityList({
  rows,
  page,
  query,
  preferences,
  editable,
  state,
}: {
  readonly rows: readonly Activity[];
  readonly page: ListPage;
  readonly query: GridQuery<ActivitySort>;
  readonly preferences: GridPreferences | undefined;
  /**
   * Whether the session may modify the cost settings (`platformOffer`): it creates and modifies,
   * and reads the deactivated activities, which the filter of the state then offers.
   */
  readonly editable: boolean;
  /** The state the address filters the list on; none, every state. */
  readonly state: boolean | undefined;
}) {
  const t = useTranslations("reference");
  const title = t("activities.title");
  const narrowed = query.search !== undefined || state !== undefined;
  const panel = editable ? (
    <FilterFields hint={false}>
      <StateFilter
        name={ACTIVITY_STATE}
        label={t("stateFilter.of", { list: title })}
        chosen={state}
        page={ACTIVITY_ADDRESS.offset}
      />
    </FilterFields>
  ) : undefined;
  return (
    <CommandedList kind="activity">
      <ReferenceCard
        title={title}
        icon={Briefcase}
        creation={
          editable
            ? (variant) => <CreateCommand label={t("activities.create")} variant={variant} />
            : undefined
        }
      >
        <ListBody
          empty={page.total === 0 && !narrowed ? t("activities.none") : undefined}
          reads={ACTIVITY_READS}
          dialog={
            <ActivityDialog
              names={Object.fromEntries(
                rows.map((row) => [
                  row.activity_id,
                  t("codedChoice", { code: row.code, label: row.label }),
                ]),
              )}
            />
          }
          folded
          filters={panel}
          grid={
            <ActivityGrid
              rows={rows}
              page={page}
              query={query}
              preferences={preferences}
              editable={editable}
              state={state}
              panel={panel}
            />
          }
          pages={
            <ListPages
              list={{
                page: ACTIVITY_ADDRESS.offset,
                size: ACTIVITY_ADDRESS.limit,
                reads: ACTIVITY_READS,
              }}
              title={title}
              page={page}
              shown={rows.length}
            />
          }
        />
      </ReferenceCard>
    </CommandedList>
  );
}
