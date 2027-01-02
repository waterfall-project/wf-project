// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { example } from "@/test/fixtures";

import { findOffer, platformOffer, remediesOf } from "./offer";

type Account = components["schemas"]["UserSelf"];
type Revision = components["schemas"]["Revision"];

/** The permissions of a session of the contract. */
function permissions(name: string) {
  return (example(name) as Account).permissions;
}

describe("the offer of a command", () => {
  it("is the one the object lists, and none when it does not list the command", () => {
    const draft = example("revision") as Revision;
    const reader = example("revision_reader") as Revision;
    expect(findOffer(draft.available_commands, "mark")).toEqual({
      command: "mark",
      is_available: true,
      missing_conditions: [],
    });
    expect(findOffer(reader.available_commands, "mark")).toBeUndefined();
  });

  it("says what to do to meet the lack of a revision in progress, and nothing of the other conditions [WF-IHM-0090-A] [US-5440]", () => {
    const lacking = ["current_revision_exists", "risk_not_cited"] as const;
    expect(remediesOf({ is_available: false, missing_conditions: lacking })).toEqual([
      "current_revision_exists",
    ]);
    expect(remediesOf({ is_available: false, missing_conditions: ["at_least_one_task"] })).toEqual(
      [],
    );
  });

  it("follows, outside any project, the permission of modification of the function", () => {
    const granted = { is_available: true, missing_conditions: [] };
    expect(platformOffer(permissions("me"), "users")).toEqual(granted);
    expect(platformOffer(permissions("me_without_administration"), "users")).toBeUndefined();
    expect(platformOffer(permissions("me_without_administration"), "cost_settings")).toEqual(
      granted,
    );
    expect(platformOffer(undefined, "cost_settings")).toBeUndefined();
  });

  it("follows the permission of its own for the restoration of a backup", () => {
    expect(platformOffer(permissions("me"), "platform_restore")).toEqual({
      is_available: true,
      missing_conditions: [],
    });
    // Reading and writing the backups does not grant their restoration.
    const withoutRestore = permissions("me").filter((code) => code !== "platform_restore");
    expect(withoutRestore).toContain("backups.write");
    expect(platformOffer(withoutRestore, "platform_restore")).toBeUndefined();
  });

  it("offers the creation of a project to a session that holds its permission, and to no other [WF-ADM-0100-A]", () => {
    expect(platformOffer(permissions("me"), "project_create")).toEqual({
      is_available: true,
      missing_conditions: [],
    });
    // A contributor who may write the estimate does not create a project.
    expect(permissions("me_estimator")).not.toContain("project_create");
    expect(platformOffer(permissions("me_estimator"), "project_create")).toBeUndefined();
  });
});
