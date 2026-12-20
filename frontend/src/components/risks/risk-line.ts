// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The cost line a risk is declared with (US-4990, WF-RIS-0010-A, #6416): optional, the first line
 * added to the own estimate of the risk, written with the declaration so that the severity and the
 * provision are recorded with the risk. Its fields are those of a line created in the grid — the
 * category, then a disbursement, or the hours and the role (`EstimateLineWrite`, WF-DEV-0020) — and
 * the task that bears it, each named by the pointer of the contract it writes (`/first_line/…`), for
 * a refusal of the server to be said at its field. Pure: what the form shows and sends; the rules
 * of the line, and its amount, are the server's (WF-ARC-0020).
 */
import type { components } from "@/api/generated/schema";
import type { Draft, FormField } from "@/components/reference/reference-form";

import type { LineOptions, ProvisionChoice } from "./provision-choices";

/** The line a risk is declared with, as the contract writes it. */
export type RiskFirstLine = components["schemas"]["RiskFirstLine"];

/** The pointers of the fields of the line, without their first slash. */
export const LINE_FIELDS = {
  category: "first_line/estimate_line/cost_category_id",
  disbursement: "first_line/estimate_line/unit_disbursement",
  role: "first_line/estimate_line/resource_role_id",
  hours: "first_line/estimate_line/hours",
  task: "first_line/task_node_id",
} as const;

/** The quantity of a line the declaration writes: a line of one. */
const QUANTITY = "1";

/** The texts the fields of the line are labelled with. */
export interface LineTexts {
  readonly category: string;
  readonly categoryNote: string;
  readonly noLine: string;
  readonly disbursement: string;
  readonly role: string;
  readonly noRole: string;
  readonly hours: string;
  readonly task: string;
  readonly taskNote: string;
  readonly provisionTask: string;
}

/** Whether a field of the draft holds something. */
function typed(draft: Draft, name: string): boolean {
  return (draft[name] ?? "").trim() !== "";
}

/** Whether the line is begun: any of its fields but the task holds something. */
export function lineBegun(draft: Draft): boolean {
  return [LINE_FIELDS.category, LINE_FIELDS.disbursement, LINE_FIELDS.role, LINE_FIELDS.hours].some(
    (name) => typed(draft, name),
  );
}

/** A list of choices as the control takes them. */
function choicesOf(each: readonly ProvisionChoice[]): readonly (readonly [string, string])[] {
  return each.map(({ id, label }): readonly [string, string] => [id, label]);
}

/**
 * The fields of the line a declaration may carry: none without the categories to write it on. A
 * line begun asks the rest as a line of the grid does — the category and the disbursement without a
 * role, the hours with one, and the role with hours —; the refusals of the contract are the
 * server's. The task is asked as the provision's is: when the main structure has any.
 */
export function lineFields(
  options: LineOptions | undefined,
  tasks: readonly ProvisionChoice[],
  texts: LineTexts,
): FormField[] {
  if (options === undefined) {
    return [];
  }
  const withoutRole = (draft: Draft) => lineBegun(draft) && !typed(draft, LINE_FIELDS.role);
  return [
    {
      name: LINE_FIELDS.category,
      label: texts.category,
      control: "choice",
      required: withoutRole,
      note: texts.categoryNote,
      none: texts.noLine,
      choices: choicesOf(options.categories),
    },
    {
      name: LINE_FIELDS.disbursement,
      label: texts.disbursement,
      control: "number",
      required: withoutRole,
    },
    {
      name: LINE_FIELDS.role,
      label: texts.role,
      control: "choice",
      required: (draft) => typed(draft, LINE_FIELDS.hours),
      none: texts.noRole,
      choices: choicesOf(options.roles),
    },
    {
      name: LINE_FIELDS.hours,
      label: texts.hours,
      control: "number",
      required: (draft) => typed(draft, LINE_FIELDS.role),
    },
    ...(tasks.length === 0
      ? []
      : [
          {
            name: LINE_FIELDS.task,
            label: texts.task,
            control: "choice",
            note: texts.taskNote,
            none: texts.provisionTask,
            choices: choicesOf(tasks),
          } satisfies FormField,
        ]),
  ];
}

/** A value of the draft, none when left empty. */
function valueOf(values: Draft, name: string): string | undefined {
  const value = values[name];
  return value === undefined || value === "" ? undefined : value;
}

/**
 * The line the form writes, from the values checked: none when no field of it was filled — the
 * declaration is then the one without a line, `first_line` absent. A field left empty is left out:
 * a role makes the line one of labour whose category the server computes, a disbursement the line of
 * its category (WF-DEV-0020).
 */
export function lineBody(values: Draft): RiskFirstLine | undefined {
  if (!lineBegun(values)) {
    return undefined;
  }
  const category = valueOf(values, LINE_FIELDS.category);
  const disbursement = valueOf(values, LINE_FIELDS.disbursement);
  const role = valueOf(values, LINE_FIELDS.role);
  const hours = valueOf(values, LINE_FIELDS.hours);
  const task = valueOf(values, LINE_FIELDS.task);
  return {
    ...(task === undefined ? {} : { task_node_id: task }),
    estimate_line: {
      quantity: QUANTITY,
      ...(category === undefined ? {} : { cost_category_id: category }),
      ...(disbursement === undefined ? {} : { unit_disbursement: disbursement }),
      ...(role === undefined ? {} : { resource_role_id: role }),
      ...(hours === undefined ? {} : { hours }),
    },
  };
}
