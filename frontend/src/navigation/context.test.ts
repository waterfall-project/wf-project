// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, it } from "vitest";

import {
  BASE_PARAMETER,
  contextAddress,
  contextCookie,
  contextQuery,
  isUuid,
  LAST_CONTEXT_COOKIE,
  pageSearch,
  readContext,
  rememberedAddress,
} from "./context";
import { STRUCTURE_PARAMETER } from "@/components/context/structure";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const SUBPROJECT = "01926f3a-7c00-7000-8000-000000000801";
const REMAINING = `/projects/${PROJECT}/revisions/${REVISION}/remaining`;
const LIFECYCLE = `/projects/${PROJECT}/lifecycle`;

describe("the reading context", () => {
  it("reads the project and the revision in the path, the filters in the parameters", () => {
    const search = new URLSearchParams({ as_of: "2026-05-31", subproject_id: SUBPROJECT, q: "x" });
    const context = readContext(REMAINING, search);
    expect(context?.projectId).toBe(PROJECT);
    expect(context?.revisionId).toBe(REVISION);
    expect(context?.revisionInPath).toBe(true);
    // In the order of the contract's names, the parameters of other purposes left out.
    expect(context && contextQuery(context, false)).toBe(
      `?subproject_id=${SUBPROJECT}&as_of=2026-05-31`,
    );
  });

  it("reads the revision a function of the project itself carries as a parameter", () => {
    const search = new URLSearchParams({ revision_id: REVISION, as_of: "2026-05-31" });
    const context = readContext(LIFECYCLE, search);
    expect(context?.revisionId).toBe(REVISION);
    expect(context?.revisionInPath).toBe(false);
    expect(context && contextAddress(LIFECYCLE, context)).toBe(
      `${LIFECYCLE}?revision_id=${REVISION}&as_of=2026-05-31`,
    );
  });

  it("reads the context of a leaf with a screen of its own as that of its function", () => {
    const pathname = `/projects/${PROJECT}/revisions/${REVISION}/workload`;
    const context = readContext(pathname, new URLSearchParams({ as_of: "2026-05-31" }));
    expect(context?.revisionId).toBe(REVISION);
    expect(context?.revisionInPath).toBe(true);
    expect(context && contextAddress(pathname, context)).toBe(`${pathname}?as_of=2026-05-31`);
  });

  it("reads a project without a revision, and without filters", () => {
    const context = readContext(`/projects/${PROJECT}`, new URLSearchParams("subproject_id="));
    expect(context).toEqual({
      projectId: PROJECT,
      revisionId: undefined,
      revisionInPath: false,
      parameters: new URLSearchParams(),
    });
    expect(context && contextQuery(context, true)).toBe("");
  });

  it.each([
    "/",
    "/projects",
    "/portfolio/projects",
    "/system",
    "/projects/",
    `/projects/${PROJECT}/unknown`,
    `/projects/${PROJECT}/planning`,
    `/projects/${PROJECT}/workload`,
    `/projects/${PROJECT}/exchanges`,
    `/projects/${PROJECT}/revisions/${REVISION}/lifecycle`,
    `/projects/${PROJECT}/revisions/${REVISION}/risks/more`,
    "/projects/../admin",
    "/projects/%2e%2e/revisions",
  ])("reads no project in %s", (pathname) => {
    expect(readContext(pathname, new URLSearchParams())).toBeUndefined();
  });

  it("keeps the address of a context in a cookie of the whole front", () => {
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}`;
    expect(contextCookie(address)).toBe(
      `${LAST_CONTEXT_COOKIE}=${encodeURIComponent(address)}; path=/; max-age=31536000; samesite=lax`,
    );
  });

  it("leads back from the cookie to a screen of a project only, with its context alone", () => {
    const address = `${REMAINING}?subproject_id=${SUBPROJECT}&as_of=2026-05-31`;
    expect(rememberedAddress(address)).toBe(address);
    expect(rememberedAddress(`${REMAINING}?sort_by=label&as_of=2026-05-31`)).toBe(
      `${REMAINING}?as_of=2026-05-31`,
    );
    // The revision in the path wins over a parameter, which is then dropped.
    expect(rememberedAddress(`${REMAINING}?revision_id=other`)).toBe(REMAINING);
    expect(rememberedAddress(`${LIFECYCLE}?revision_id=${REVISION}`)).toBe(
      `${LIFECYCLE}?revision_id=${REVISION}`,
    );
    expect(rememberedAddress(`${LIFECYCLE}?revision_id=../x`)).toBe(LIFECYCLE);
    expect(rememberedAddress(`/projects/${PROJECT}`)).toBe(`/projects/${PROJECT}`);
  });

  it("keeps the structure a planning or an estimate reads, and no other screen's", () => {
    const structure = "01926f3a-7c00-7000-8000-000000000a01";
    const planning = `/projects/${PROJECT}/revisions/${REVISION}/planning`;
    expect(rememberedAddress(`${planning}?structure=${structure}`)).toBe(
      `${planning}?structure=${structure}`,
    );
    expect(rememberedAddress(`${REMAINING}?structure=${structure}`)).toBe(REMAINING);
    const context = readContext(planning, new URLSearchParams({ structure }));
    expect(context && contextAddress(planning, context)).toBe(`${planning}?structure=${structure}`);
  });

  it.each(["planning", "estimate", "remaining"])(
    "reads the base of a comparison on the %s, and the cookie of the last context does not keep it [WF-IHM-0010-A]",
    (screen) => {
      // La base n'est gardée ni dans les préférences du compte ni avec le dernier contexte du
      // projet (US-2330) : une grille ouverte sans elle ne compare rien.
      const base = "01926f3a-7c00-7000-8000-000000000101";
      const pathname = `/projects/${PROJECT}/revisions/${REVISION}/${screen}`;
      const search = new URLSearchParams({ [BASE_PARAMETER]: base, subproject_id: SUBPROJECT });
      expect(readContext(pathname, search)).toMatchObject({ base });
      const address = `${pathname}?${search.toString()}`;
      expect(rememberedAddress(address)).toBe(`${pathname}?subproject_id=${SUBPROJECT}`);
      const context = readContext(pathname, search);
      expect(context && contextAddress(pathname, context)).toBe(
        `${pathname}?subproject_id=${SUBPROJECT}`,
      );
    },
  );

  it("reads no base on a screen that compares nothing", () => {
    const base = "01926f3a-7c00-7000-8000-000000000101";
    const search = new URLSearchParams({ [BASE_PARAMETER]: base });
    const kanban = `/projects/${PROJECT}/revisions/${REVISION}/kanban`;
    expect(readContext(kanban, search)?.base).toBeUndefined();
    expect(readContext(LIFECYCLE, search)?.base).toBeUndefined();
    expect(readContext(REMAINING, new URLSearchParams(`${BASE_PARAMETER}=`))?.base).toBeUndefined();
  });

  it("names the structure parameter as the grids do", () => {
    expect(STRUCTURE_PARAMETER).toBe("structure");
    const planning = `/projects/${PROJECT}/revisions/${REVISION}/planning`;
    const structure = "01926f3a-7c00-7000-8000-000000000a01";
    expect(
      readContext(planning, new URLSearchParams({ [STRUCTURE_PARAMETER]: structure })),
    ).toMatchObject({
      structure,
    });
  });

  it.each([
    "https://elsewhere.example/projects/1",
    "//elsewhere.example/projects/1",
    "/projects/..//evil.example",
    `/projects/${PROJECT}/revisions/${REVISION}/../../../admin/users`,
    `/projects/${PROJECT}//evil.example`,
    "/admin/users",
    undefined,
  ])("leads nowhere from the cookie %j", (value) => {
    expect(rememberedAddress(value)).toBeUndefined();
  });

  it.each(["http:elsewhere.example/projects/1", "x/projects/1", "\\projects\\1"])(
    "gives no link back to the project from a cookie that is no path of the front: %j [WF-SEC-0020-A]",
    (value) => {
      expect(rememberedAddress(value)).toBeUndefined();
      expect(rememberedAddress(`${value}?as_of=2026-05-31`)).toBeUndefined();
    },
  );

  it("reads the search parameters of a page as those of the browser, a repeated one once", () => {
    const search = pageSearch({ as_of: "2026-05-31", subproject_id: [SUBPROJECT, "unassigned"] });
    expect(search.get("as_of")).toBe("2026-05-31");
    expect(search.get("subproject_id")).toBe(SUBPROJECT);
    expect(search.get("revision_id")).toBeNull();
    expect(search.get("toString")).toBeNull();
    expect(pageSearch({ as_of: [] }).get("as_of")).toBeNull();
  });
});

describe("the identifiers an address may hold", () => {
  it("takes an identifier as the contract writes it, whatever its case, and nothing else", () => {
    expect(isUuid(PROJECT)).toBe(true);
    expect(isUuid(PROJECT.toUpperCase())).toBe(true);
    for (const refused of ["", "../x", PROJECT.slice(0, -1), `${PROJECT}0`, ` ${PROJECT}`]) {
      expect(isUuid(refused)).toBe(false);
    }
  });

  it("ignores a revision the address carries that is no UUID as an absent one, and names no project by it [US-3820] (#4160)", () => {
    const search = new URLSearchParams({ revision_id: "not-a-uuid" });
    expect(readContext(LIFECYCLE, search)?.revisionId).toBeUndefined();
    expect(readContext(`/projects/not-a-uuid/lifecycle`, new URLSearchParams())).toBeUndefined();
  });
});
