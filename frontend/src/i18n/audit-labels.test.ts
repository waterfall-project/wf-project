// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";

import { CATALOGUES } from "./catalogues";

/**
 * Every action of the audit log the contract names: typed by the enumeration, so that a value
 * added to it fails the type check here until the catalogues are told.
 */
const ACTIONS: Record<components["schemas"]["AuditAction"], true> = {
  project_create: true,
  revision_mark: true,
  revision_abandon: true,
  reference_designate: true,
  structure_merge: true,
  structure_abandon: true,
  risk_occurrence: true,
  project_exit: true,
  project_manager_add: true,
  project_manager_remove: true,
  project_manager_change: true,
  cost_line_exclude: true,
  cost_line_reinstate: true,
  import_apply: true,
  user_create: true,
  user_update: true,
  user_deactivate: true,
  user_reactivate: true,
  user_anonymize: true,
  password_link_create: true,
  access_role_create: true,
  access_role_update: true,
  access_role_delete: true,
  user_access_roles_set: true,
  backup: true,
  restore: true,
};

/** Every kind of object of the audit log the contract names, typed the same way. */
const OBJECT_KINDS: Record<components["schemas"]["AuditObjectKind"], true> = {
  project: true,
  revision: true,
  cost_structure: true,
  risk: true,
  contributor: true,
  cost_line: true,
  import: true,
  user: true,
  access_role: true,
  backup: true,
  external_backup_upload: true,
};

type Labels = Readonly<Record<string, string>>;

/**
 * The audit log writes the label of an action and of a kind of object by a key built at run time
 * (`audit-chips.ts`), so that the type check does not see a label missing or misspelt: the grid
 * and the chip of the filter would show the raw key.
 */
describe("the labels of the audit log", () => {
  it.each([
    ["AuditAction", ACTIONS],
    ["AuditObjectKind", OBJECT_KINDS],
  ] as const)(
    "name every value of %s of the contract in both catalogues, no more [US-4770]",
    (name, values) => {
      const expected = Object.keys(values).sort();
      for (const locale of ["fr", "en"] as const) {
        const labels = (CATALOGUES[locale].enums as unknown as Record<string, Labels>)[name];
        expect(Object.keys(labels ?? {}).sort(), `${locale} ${name}`).toEqual(expected);
        for (const [value, label] of Object.entries(labels ?? {})) {
          expect(label.trim(), `${locale} ${name}.${value}`).not.toBe("");
        }
      }
    },
  );
});
