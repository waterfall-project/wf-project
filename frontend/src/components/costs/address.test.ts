// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import { readPeriod } from "@/components/grid/period";
import { readingOf } from "@/navigation/pages";

import { COSTS_LIST, costsQuery, keptColumns, readCostFilters } from "./address";
import { IMPORTS_LIST, IMPORTS_PERIOD, importsQuery, readImportFilters } from "./import-address";

describe("what the list of the costs reads of its address", () => {
  it("holds every parameter the list asks of the server, but its page: a filter under way reads another list [WF-IHM-0130-A]", () => {
    const filters = readCostFilters(
      new URLSearchParams(
        "in_tracked_scope=false&from=2026-04-01&to=2026-04-30&document_number=FA&document_item=1&excluded_reason=x&amount_min=1.00&amount_max=2.00&passthrough[Centre]=A",
      ),
    );
    const query = costsQuery({
      offset: 50,
      subproject: "unassigned",
      filters,
      sort: { column: "amount", order: "desc" },
    });
    const asked = Object.keys(query).filter(
      (name) => name !== COSTS_LIST.page && name !== "passthrough",
    );
    expect(asked).toHaveLength(11);
    expect(COSTS_LIST.reads).toEqual(expect.arrayContaining(asked));
    expect(query.passthrough).toEqual({ Centre: "A" });
  });

  it("reads the text of each column kept from the file as the list's own, whatever its name [US-4620]", () => {
    const one = new URLSearchParams("passthrough[Centre]=A");
    const other = new URLSearchParams("passthrough[Centre]=B");
    const none = new URLSearchParams("");
    const read = (query: URLSearchParams) =>
      readingOf(query, COSTS_LIST.reads, COSTS_LIST.prefixes);
    expect(read(one)).not.toBe(read(other));
    expect(read(one)).not.toBe(read(none));
    expect(read(one)).toBe(read(new URLSearchParams("offset=3&passthrough[Centre]=A")));
  });

  it("keeps the columns kept the address names, filter or sort, after those the answer names, each once [US-4620] (#6495)", () => {
    const filters = readCostFilters(new URLSearchParams("passthrough[Atelier]=zzz"));
    expect(keptColumns([], filters, ["passthrough.Fournisseur", "amount", undefined])).toEqual([
      "Atelier",
      "Fournisseur",
    ]);
    expect(keptColumns(["Fournisseur", "Atelier"], filters, ["passthrough.Fournisseur"])).toEqual([
      "Fournisseur",
      "Atelier",
    ]);
  });
});

describe("what the journal of the imports reads of its address", () => {
  it("asks the server under the names of the contract what the address says under its own prefix [US-4620]", () => {
    const filters = readImportFilters(
      new URLSearchParams(
        "imports_from=2026-05-01T00:00:00Z&imports_actor_id=01926f3a-7c00-7000-8000-000000000301&imports_created_count_min=3&imports_updated_count_max=9&from=2020-01-01",
      ),
    );
    const query = importsQuery({
      offset: 0,
      filters,
      sort: { column: "actor", order: "asc" },
    });
    expect(query).toEqual({
      from: "2026-05-01T00:00:00Z",
      actor_id: "01926f3a-7c00-7000-8000-000000000301",
      created_count_min: 3,
      updated_count_max: 9,
      sort_by: "actor",
      sort_order: "asc",
    });
    expect(IMPORTS_LIST.reads).toEqual(
      expect.arrayContaining([IMPORTS_PERIOD.from, "imports_created_count_min"]),
    );
    // The period of the costs is not the journal's.
    expect(readPeriod(new URLSearchParams("from=2020-01-01"), "instant", IMPORTS_PERIOD)).toEqual({
      from: undefined,
      to: undefined,
    });
  });

  it("does not ask what the contract would refuse [US-4620]", () => {
    const filters = readImportFilters(
      new URLSearchParams("imports_actor_id=nobody&imports_created_count_min=-1&imports_to=soon"),
    );
    expect(importsQuery({ offset: 0, filters, sort: undefined })).toEqual({});
  });

  it("caps a bound of a count at nine digits, so that it stays a safe integer [WF-IHM-0130-A] [US-4620]", () => {
    const filters = readImportFilters(
      new URLSearchParams(
        "imports_created_count_max=999999999&imports_updated_count_max=9007199254740993&imports_rejected_count_min=1000000000",
      ),
    );
    const query = importsQuery({ offset: 0, filters, sort: undefined });
    expect(query).toEqual({ created_count_max: 999_999_999 });
    expect(Number.isSafeInteger(query.created_count_max)).toBe(true);
  });
});
