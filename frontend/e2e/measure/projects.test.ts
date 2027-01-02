// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/** The project each user of `make measure` plays on (`projects.ts`), and what is read of it. */
import { describe, expect, it, vi } from "vitest";

import { example } from "../../src/test/fixtures";
import { measureSetting, placeOf, projectCodes, type Read } from "./projects";

describe("measureSetting", () => {
  it("names neither a set nor a project when the environment does not [US-5720]", () => {
    expect(measureSetting({})).toEqual({});
    expect(measureSetting({ E2E_MEASURE_SET: "", E2E_MEASURE_PROJECT: "" })).toEqual({});
  });

  it("takes the standard set and the project named [US-5720]", () => {
    expect(measureSetting({ E2E_MEASURE_SET: "standard", E2E_MEASURE_PROJECT: "DA.2511" })).toEqual(
      { set: "standard", project: "DA.2511" },
    );
  });

  it("refuses an unknown set, naming it [US-5720]", () => {
    expect(() => measureSetting({ E2E_MEASURE_SET: "reference" })).toThrow(
      "E2E_MEASURE_SET must be standard, or empty for the witness: reference",
    );
  });
});

describe("projectCodes", () => {
  it("leaves every user on PRJ-001 without a set nor a project [US-5720]", () => {
    expect(projectCodes({}, 8)).toBeUndefined();
  });

  it("puts every user on the project named on the witness [US-5720]", () => {
    expect(projectCodes({ project: "PRJ-002" }, 3)).toEqual(["PRJ-002", "PRJ-002", "PRJ-002"]);
  });

  it("gives each user of the standard set a clone of its own [US-5720]", () => {
    const codes = projectCodes({ set: "standard" }, 25) ?? [];
    expect(new Set(codes).size).toBe(25);
    expect([codes[0], codes[8], codes[24]]).toEqual(["DA.2511-c01", "DA.2511-c09", "DA.2511-c25"]);
  });

  it("refuses more users than the standard set has clones, saying so [US-5720]", () => {
    expect(() => projectCodes({ set: "standard" }, 26)).toThrow(
      "E2E_MEASURE_USERS asks 26 users: the standard profile gives each a project of its own, " +
        "25 at most",
    );
  });

  it("plays one user alone on the project named on the standard set [US-5720]", () => {
    expect(projectCodes({ set: "standard", project: "DA.2511" }, 1)).toEqual(["DA.2511"]);
    expect(() => projectCodes({ set: "standard", project: "DA.2511" }, 25)).toThrow(
      "1 at most (PROJECT names one project)",
    );
  });
});

interface Breakdown {
  readonly work_packages: readonly { readonly work_package_id: string; readonly label: string }[];
}

/**
 * The work breakdown of the example, its one lot followed by a second made of it: no example of the
 * contract reads two.
 */
function twoLots(): Breakdown {
  const read = example("work_breakdown") as Breakdown;
  const [first] = read.work_packages;
  if (first === undefined) {
    throw new Error("the example reads no lot");
  }
  const second = { ...first, work_package_id: "01926f3a-7c00-7000-8000-0000000009ff", label: "B" };
  return { ...read, work_packages: [first, second] };
}

/** The API answering the examples of the contract, the nodes of each lot as `nodes` says. */
function reading(nodes: readonly string[]) {
  const asked: string[] = [];
  let lot = 0;
  const read = vi.fn((path: string) => {
    asked.push(path);
    const [name = ""] = path.split("?");
    const answer = name.endsWith("/nodes")
      ? example(nodes[lot++] ?? "nodes_empty")
      : name.endsWith("/structures")
        ? example("structures")
        : name.endsWith("/work-breakdown")
          ? twoLots()
          : name === "/projects"
            ? example("projects")
            : example("project");
    return Promise.resolve(answer);
  });
  return { read: read as unknown as Read, asked };
}

describe("placeOf", () => {
  const lots = twoLots().work_packages;

  it("reads the current revision and the first lot whose nodes hold the text [US-5720]", async () => {
    const { read, asked } = reading(["nodes_empty", "nodes_nested"]);

    const place = await placeOf(read, "PRJ-001", "revue");

    expect(place).toEqual({
      code: "PRJ-001",
      project: "01926f3a-7c00-7000-8000-000000000001",
      revision: "01926f3a-7c00-7000-8000-000000000102",
      lot: lots[1]?.label,
    });
    expect(asked.at(-1)).toContain(
      `search=revue&work_package_id=${lots[1]?.work_package_id ?? ""}`,
    );
    expect(new URL(asked[0] ?? "", "http://api").searchParams.getAll("states")).toEqual([
      "created,pricing,in_progress,completed,lost,abandoned",
    ]);
    expect(asked[0]).toContain("search=PRJ-001");
  });

  it("refuses a code no project bears [US-5720]", async () => {
    const { read } = reading([]);

    await expect(placeOf(read, "PRJ-9", "revue")).rejects.toThrow(
      "no project of the platform bears the code PRJ-9",
    );
  });

  it("refuses a project whose lots hold no node with the text [US-5720]", async () => {
    const { read } = reading([]);

    await expect(placeOf(read, "PRJ-001", "revue")).rejects.toThrow(
      "PRJ-001 has no lot whose nodes hold « revue »",
    );
  });
});
