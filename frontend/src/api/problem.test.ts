// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { describe, expect, expectTypeOf, it } from "vitest";

import type { components } from "@/api/generated/schema";
import { CATALOGUES } from "@/i18n/catalogues";
import { SessionLost } from "@/session/tokens";
import {
  behindTheContract,
  example,
  FAKE_CORRELATION,
  type FakeAnswer,
  fakeClient,
  refusedConnection,
} from "@/test/fixtures";
import { say } from "@/test/refusals";

import {
  ACCOUNT_DEACTIVATED_DIGEST,
  ACCOUNT_NOT_ADMITTED_DIGEST,
  componentDigest,
  correlationDigest,
  failureOf,
  SESSION_REQUIRED_DIGEST,
  SESSION_REVOKED_DIGEST,
  UNREACHABLE_DIGEST,
} from "@/components/system/failure";

import { ComponentUnreachable, createApiClient, Unreachable } from "./client";
import { ACCOUNT_REFUSALS, accountRefusalOf, isAccountRefusal, kindOf } from "./problem-kind";
import {
  AccountRefused,
  type BackgroundTask,
  ComponentUnavailable,
  decode,
  decodeOrLost,
  decodeTask,
  type ExpectedRefusal,
  OPTIONAL_READ_REFUSALS,
  reach,
  readOrFail,
  readOrRefused,
  readUnlessRefused,
  refusalOf,
  type Problem,
  type ServedProblem,
  SignedOut,
  UnexpectedAnswer,
} from "./problem";

const PROJECT = "01926f3a-7c00-7000-8000-000000000001";
const REVISION = "01926f3a-7c00-7000-8000-000000000102";
const TASK = {
  project_id: PROJECT,
  revision_id: REVISION,
  structure_id: "01926f3a-7c00-7000-8000-000000000201",
  node_id: "01926f3a-7c00-7000-8000-000000000401",
};
const TASK_ROUTE =
  "PATCH /projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task";

/** Write the label of a task, answered by the fake back as the test says. */
function writeTask(answer: FakeAnswer<typeof TASK_ROUTE>) {
  const client = fakeClient({ [TASK_ROUTE]: answer });
  return decode(() =>
    client.PATCH(
      "/projects/{project_id}/revisions/{revision_id}/structures/{structure_id}/nodes/{node_id}/task",
      { params: { path: TASK }, body: { label: "Études", lock_version: 3 } },
    ),
  );
}

/** A client whose every call is answered by the function given, in place of the network. */
function answering(fetch: () => Promise<Response>) {
  return createApiClient({ address: "http://api.invalid", fetch });
}

describe("the decoder of an answer of the API", () => {
  it("gives back the answer of a success", async () => {
    const client = fakeClient({ "PATCH /me/preferences": "preferences" });
    const outcome = await decode(() =>
      client.PATCH("/me/preferences", { body: { language: "en" } }),
    );
    expect(outcome).toEqual({ kind: "done", data: example("preferences") });
  });

  it("keeps a refusal as the API sent it, to be rendered by its code and parameters", async () => {
    const refusal = {
      code: "NOT_CONTRIBUTOR",
      status: 403,
      params: { missing_condition: "is_contributor" },
    } as const;
    expect(await writeTask({ problem: refusal })).toEqual({
      kind: "refused",
      problem: { ...refusal, correlation_id: FAKE_CORRELATION },
      conflictingObjectId: null,
    });
  });

  it("offers to reload an object changed since it was read (412), which names no other object", async () => {
    const stale = {
      code: "STALE_LOCK_VERSION",
      status: 412,
      params: { expected_lock_version: 4 },
    } as const;
    expect(await writeTask({ problem: stale })).toEqual({
      kind: "stale",
      problem: { ...stale, correlation_id: FAKE_CORRELATION },
      conflictingObjectId: null,
    });
  });

  it("explains a conflict with the state of an object, which it names (409)", async () => {
    const conflict = example("cost_category_reactivation_refused") as Problem & { status: 409 };
    expect(await writeTask({ problem: conflict })).toMatchObject({
      kind: "conflict",
      conflictingObjectId: (conflict.params as { conflicting_object_id: string })
        .conflicting_object_id,
    });
  });

  it("names the object that holds a value already taken, which a 409 says at its first field", async () => {
    const taken = example("cost_category_codes_taken") as Problem & { status: 409 };
    const client = fakeClient({ "POST /reference/cost-categories": { problem: taken } });
    const outcome = await decode(() =>
      client.POST("/reference/cost-categories", {
        body: {
          code: "ACH-002",
          label: "Câbles armés",
          cost_type_id: "01926f3a-7c00-7000-8000-000000000462",
          accounting_code: "604001",
        },
      }),
    );
    // The code is held by the electrical equipment, which the outcome names; each field says its
    // own.
    expect(outcome).toEqual({
      kind: "conflict",
      problem: taken,
      conflictingObjectId: "01926f3a-7c00-7000-8000-000000000403",
    });
  });

  it("leads to the sign-in page when there is no session (401)", async () => {
    const client = fakeClient({
      "PATCH /me/preferences": { problem: { code: "SESSION_REQUIRED", status: 401 } },
    });
    const outcome = await decode(() =>
      client.PATCH("/me/preferences", { body: { theme: "dark" } }),
    );
    expect(outcome).toMatchObject({ kind: "signed_out", problem: { code: "SESSION_REQUIRED" } });
  });

  it.each(["ACCOUNT_DEACTIVATED", "ACCOUNT_NOT_ADMITTED"] as const)(
    "says an account refused (401 %s) as a refusal, not as a session to open again, which would loop",
    async (code) => {
      const client = fakeClient({ "PATCH /me/preferences": { problem: { code, status: 401 } } });
      const outcome = await decode(() =>
        client.PATCH("/me/preferences", { body: { theme: "dark" } }),
      );
      expect(outcome).toMatchObject({ kind: "refused", problem: { code } });
    },
  );

  it("says a write whose session the front lost as signed out, the request never sent, rather than fail (#695)", async () => {
    const client = fakeClient({ "PATCH /me/preferences": "preferences" }, {}, () => {
      throw new SessionLost();
    });
    const outcome = await decode(() =>
      client.PATCH("/me/preferences", { body: { theme: "dark" } }),
    );
    expect(outcome).toEqual({
      kind: "signed_out",
      problem: { code: "SESSION_REQUIRED", status: 401 },
      conflictingObjectId: null,
    });
    expect(client.calls).toEqual([]);
  });

  it("tells an API out of reach apart from any refusal", async () => {
    const client = answering(() => Promise.reject(refusedConnection()));
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({ kind: "unreachable" });
  });

  it.each([
    ["ECONNREFUSED", { kind: "unreachable" }],
    ["ENOTFOUND", { kind: "unreachable" }],
    ["UND_ERR_SOCKET", { kind: "unreachable", sent: true }],
    ["ECONNRESET", { kind: "unreachable", sent: true }],
  ] as const)(
    "tells a write that did not leave apart from one whose connection was lost once sent, here %s (US-2240)",
    async (code, expected) => {
      const lost = new TypeError("fetch failed", {
        cause: Object.assign(new Error(code), { code }),
      });
      const client = answering(() => Promise.reject(lost));
      const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
      expect(outcome).toEqual(expected);
    },
  );

  it("tells a write rejected without a code as one that may have left: nothing says it did not (US-2240)", async () => {
    const client = answering(() => Promise.reject(new TypeError("fetch failed")));
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({ kind: "unreachable", sent: true });
  });

  it("takes an answer without the envelope for the unexpected error of the service", async () => {
    const client = answering(() =>
      Promise.resolve(
        new Response("<html>Internal error</html>", {
          status: 500,
          headers: { "content-type": "text/html" },
        }),
      ),
    );
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({
      kind: "refused",
      problem: { code: "INTERNAL_ERROR", status: 500 },
      conflictingObjectId: null,
    });
  });

  it.each([502, 503, 504])(
    "takes a gateway's %i without the envelope for the API out of reach",
    async (status) => {
      const client = answering(() =>
        Promise.resolve(
          new Response("<html>Bad gateway</html>", {
            status,
            headers: { "content-type": "text/html" },
          }),
        ),
      );
      const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
      expect(outcome).toEqual({ kind: "unreachable" });
    },
  );

  it("keeps the refusal of an unavailable component, which the API sends in its envelope", async () => {
    const unavailable = {
      code: "COMPONENT_UNAVAILABLE",
      status: 503,
      params: { component: "database" },
    };
    const client = answering(() =>
      Promise.resolve(
        Response.json(unavailable, {
          status: 503,
          headers: { "content-type": "application/problem+json" },
        }),
      ),
    );
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({ kind: "refused", problem: unavailable, conflictingObjectId: null });
  });

  it("keeps a write the database interrupted as the refusal it names, to try again: a 503 in its envelope, neither out of reach nor a component down [US-4120]", async () => {
    const interrupted = example("write_interrupted") as Problem;
    const client = answering(() =>
      Promise.resolve(
        Response.json(interrupted, {
          status: 503,
          headers: { "content-type": "application/problem+json" },
        }),
      ),
    );
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({ kind: "refused", problem: interrupted, conflictingObjectId: null });
  });

  it("takes a code the catalogue does not know for the unexpected error of the service", async () => {
    const client = answering(() =>
      Promise.resolve(
        Response.json(
          { code: "A_CODE_OF_A_NEWER_SERVICE", status: 403 },
          { status: 403, headers: { "content-type": "application/problem+json" } },
        ),
      ),
    );
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toEqual({
      kind: "refused",
      problem: { code: "INTERNAL_ERROR", status: 403 },
      conflictingObjectId: null,
    });
  });

  it("lets a TypeError thrown elsewhere than by fetch through", async () => {
    const client = answering(() => Promise.resolve(Response.json({})));
    client.use({
      onRequest() {
        throw new TypeError("a defect");
      },
    });
    await expect(decode(() => client.PATCH("/me/preferences", { body: {} }))).rejects.toThrow(
      "a defect",
    );
    await expect(reach(() => Promise.reject(new TypeError("a defect")))).rejects.toThrow(
      "a defect",
    );
  });

  it("lets a defect through rather than take it for an API out of reach", async () => {
    const client = answering(() => Promise.reject(new Error("a defect")));
    await expect(decode(() => client.PATCH("/me/preferences", { body: {} }))).rejects.toThrow(
      "a defect",
    );
  });
});

/** A failure of the service, in the envelope of the contract, with its correlation identifier. */
function failure(correlationId: string): Response {
  return Response.json(
    { code: "INTERNAL_ERROR", status: 500, correlation_id: correlationId },
    { status: 500, headers: { "content-type": "application/problem+json" } },
  );
}

/** The schemas of the contract the envelope of a refusal is made of. */
type Schemas = components["schemas"];

describe("the envelope of a refusal, the same parameters everywhere [US-4500]", () => {
  it("types the parameters several refusals share, which the client reads without a conversion (CTA-04)", () => {
    type Params = Schemas["ProblemParams"];
    expectTypeOf<Params["missing_condition"]>().toEqualTypeOf<
      Schemas["CommandCondition"] | undefined
    >();
    expectTypeOf<Params["missing_permission"]>().toEqualTypeOf<
      Schemas["PermissionCode"] | undefined
    >();
    expectTypeOf<Params["expected_lock_version"]>().toEqualTypeOf<
      Schemas["LockVersion"] | undefined
    >();
    expectTypeOf<Params["component"]>().toEqualTypeOf<Schemas["PlatformComponent"] | undefined>();
  });

  it("requires the correlation identifier of every refusal served (CTA-05)", () => {
    expectTypeOf<ServedProblem["correlation_id"]>().toEqualTypeOf<string>();
  });

  it("gives each parameter as the contract types it, read off the answer (CTA-04)", async () => {
    const refused = await writeTask({
      problem: {
        code: "PERMISSION_MISSING",
        status: 403,
        params: { missing_permission: "planning.write" },
      },
    });
    expect.assert(refused.kind === "refused");
    const permission: Schemas["PermissionCode"] | undefined =
      refused.problem.params?.missing_permission;
    expect(permission).toBe("planning.write");
    const stale = await writeTask({
      problem: { code: "STALE_LOCK_VERSION", status: 412, params: { expected_lock_version: 4 } },
    });
    expect.assert(stale.kind === "stale");
    const version: Schemas["LockVersion"] | undefined = stale.problem.params?.expected_lock_version;
    expect(version).toBe(4);
    expect(stale.problem.correlation_id).toBe(FAKE_CORRELATION);
  });
});

describe("a read a screen cannot do without", () => {
  const readiness = (client: ReturnType<typeof answering>) =>
    readOrFail("getReferenceReadiness", () => client.GET("/reference/readiness"));

  it("gives the data of a success", async () => {
    const client = fakeClient({ "GET /reference/readiness": "reference_readiness" });
    expect(await readiness(client)).toEqual(example("reference_readiness"));
  });

  it("is not found on a 404: the object does not exist, or may not be read", async () => {
    const client = fakeClient({
      "GET /projects/{project_id}/revisions": { problem: { code: "NOT_FOUND", status: 404 } },
    });
    const read = readOrFail("listRevisions", () =>
      client.GET("/projects/{project_id}/revisions", {
        params: { path: { project_id: PROJECT } },
      }),
    );
    await expect(read).rejects.toMatchObject({ digest: "NEXT_HTTP_ERROR_FALLBACK;404" });
  });

  it("throws the API out of reach, marked so for the screen of failure, when fetch rejects", async () => {
    const read = readiness(answering(() => Promise.reject(new TypeError("fetch failed"))));
    await expect(read).rejects.toBeInstanceOf(Unreachable);
    await expect(read).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
  });

  it("throws the API out of reach when a gateway says the service is down", async () => {
    const page = new Response("<html>Bad gateway</html>", { status: 502 });
    const read = readiness(answering(() => Promise.resolve(page)));
    await expect(read).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
  });

  it("throws a refusal for want of a session as such, for the screen of failure to lead to the sign-in page", async () => {
    const client = fakeClient({
      "GET /reference/readiness": {
        problem: { code: "SESSION_REQUIRED", status: 401, correlation_id: "req-7f3a" },
      },
    });
    const read = readiness(client);
    await expect(read).rejects.toBeInstanceOf(SignedOut);
    await expect(read).rejects.toMatchObject({
      operation: "getReferenceReadiness",
      digest: SESSION_REQUIRED_DIGEST,
    });
  });

  it.each([
    ["session_revoked", SESSION_REVOKED_DIGEST],
    ["session_expired", SESSION_REQUIRED_DIGEST],
  ] as const)(
    "throws a token refused as %s for want of a session, which asks for the identifiers again for a session closed only (#855)",
    async (name, digest) => {
      const problem = example(name) as Problem & { status: 401 };
      const read = readiness(fakeClient({ "GET /reference/readiness": { problem } }));
      await expect(read).rejects.toBeInstanceOf(SignedOut);
      await expect(read).rejects.toMatchObject({ operation: "getReferenceReadiness", digest });
    },
  );

  it.each([
    ["ACCOUNT_DEACTIVATED", ACCOUNT_DEACTIVATED_DIGEST],
    ["ACCOUNT_NOT_ADMITTED", ACCOUNT_NOT_ADMITTED_DIGEST],
  ] as const)(
    "throws a refusal of the account (%s) as such, for the screen of failure to say which",
    async (code, digest) => {
      const client = fakeClient({ "GET /reference/readiness": { problem: { code, status: 401 } } });
      const read = readiness(client);
      await expect(read).rejects.toBeInstanceOf(AccountRefused);
      await expect(read).rejects.toMatchObject({ operation: "getReferenceReadiness", digest });
    },
  );

  it("throws any other answer as unexpected, with the correlation identifier of the envelope [WF-OBS-0020-A]", async () => {
    const read = readiness(answering(() => Promise.resolve(failure("req-7f3a"))));
    await expect(read).rejects.toBeInstanceOf(UnexpectedAnswer);
    await expect(read).rejects.toMatchObject({
      operation: "getReferenceReadiness",
      status: 500,
      digest: "WATERFALL_CORRELATION;req-7f3a",
    });
    const bare = readiness(answering(() => Promise.resolve(new Response("oops", { status: 500 }))));
    await expect(bare).rejects.toMatchObject({ status: 500, digest: undefined });
  });

  it("never lets a correlation identifier stand as a digest Next gives a meaning to [WF-OBS-0020-A]", async () => {
    const hostile = "NEXT_REDIRECT;replace;https://evil.example;307;";
    const error = await readiness(answering(() => Promise.resolve(failure(hostile)))).then(
      () => {
        throw new Error("the read should have been refused");
      },
      (thrown: unknown) => thrown as UnexpectedAnswer,
    );
    expect(error.digest).toBeUndefined();
  });

  it.each([
    ["with a space", "req 7f3a"],
    ["with a semicolon", "req;7f3a"],
    ["empty", ""],
    ["too long", "a".repeat(65)],
  ])(
    "keeps no correlation identifier %s in its digest, as the contract forms it [WF-OBS-0020-A]",
    async (_, correlation) => {
      const error = await readiness(answering(() => Promise.resolve(failure(correlation)))).then(
        () => {
          throw new Error("the read should have been refused");
        },
        (thrown: unknown) => thrown as UnexpectedAnswer,
      );
      expect(error.digest).toBeUndefined();
      expect(failureOf(error)).toEqual({ kind: "unexpected", reference: undefined });
    },
  );
});

describe("the decoder of a background task", () => {
  const TASK_ID = "01926f3a-7c00-7000-8000-000000000931";

  /** Read a task whose answer is the one given, as the API would send it. */
  function readTask(body: unknown) {
    const client = answering(() => Promise.resolve(Response.json(body)));
    return decodeTask(() =>
      client.GET("/tasks/{task_id}", { params: { path: { task_id: TASK_ID } } }),
    );
  }

  it("gives back a task that runs, or that failed with a motive the catalogue renders", async () => {
    for (const name of ["task_running", "task_succeeded", "task_failed"]) {
      expect(await readTask(example(name))).toEqual({ kind: "done", data: example(name) });
    }
  });

  it("takes the motive of a failure the catalogue does not know for the unexpected error", async () => {
    const failed = example("task_failed") as BackgroundTask;
    const unknown = { ...failed, problem: { code: "NEWER_THAN_THE_FRONT", status: 422 } };
    expect(await readTask(unknown)).toEqual({
      kind: "done",
      data: { ...failed, problem: { code: "INTERNAL_ERROR", status: 422 } },
    });
  });

  it("gives a failure without a motive the unexpected error, never a failure without one", async () => {
    const failed = example("task_failed") as BackgroundTask;
    expect(await readTask({ ...failed, problem: null })).toEqual({
      kind: "done",
      data: { ...failed, problem: { code: "INTERNAL_ERROR", status: 500 } },
    });
  });

  it("keeps a refusal to say where the task stands", async () => {
    const client = fakeClient({
      "GET /tasks/{task_id}": { problem: { code: "NOT_FOUND", status: 404 } },
    });
    const outcome = await decodeTask(() =>
      client.GET("/tasks/{task_id}", { params: { path: { task_id: TASK_ID } } }),
    );
    expect(outcome).toEqual({
      kind: "refused",
      problem: { code: "NOT_FOUND", status: 404, correlation_id: FAKE_CORRELATION },
      conflictingObjectId: null,
    });
  });
});

describe("a read a screen can do without", () => {
  const ROUTE = "GET /projects/{project_id}/indicators";
  const indicators = (
    answer: FakeAnswer<typeof ROUTE>,
    expected: readonly ExpectedRefusal[] = [{ status: 409, code: "STATE_FORBIDS_OPERATION" }],
  ) => {
    const client = fakeClient({ [ROUTE]: answer });
    return readUnlessRefused("getProjectIndicators", expected, () =>
      client.GET("/projects/{project_id}/indicators", {
        params: { path: { project_id: PROJECT } },
      }),
    );
  };

  it("gives the data of a success", async () => {
    expect(await indicators("project_indicators")).toEqual(example("project_indicators"));
  });

  it("gives nothing on a refusal it expects, its status and its code", async () => {
    const refused = { problem: { code: "STATE_FORBIDS_OPERATION", status: 409 } } as const;
    expect(await indicators(refused)).toBeUndefined();
  });

  it("throws a refusal of the same status for another code as unexpected", async () => {
    const refused = { problem: { code: "ALREADY_EXISTS", status: 409 } } as const;
    await expect(indicators(refused)).rejects.toBeInstanceOf(UnexpectedAnswer);
  });

  it("gives nothing on a status it expects whatever the code, when it names none", async () => {
    const missing = { problem: { code: "NOT_FOUND", status: 404 } } as const;
    expect(await indicators(missing, [{ status: 404 }])).toBeUndefined();
  });

  it("follows the rule of the reads for the rest: not found, no session", async () => {
    await expect(indicators({ problem: { code: "NOT_FOUND", status: 404 } })).rejects.toMatchObject(
      { digest: "NEXT_HTTP_ERROR_FALLBACK;404" },
    );
    await expect(
      indicators({ problem: { code: "SESSION_REQUIRED", status: 401 } }),
    ).rejects.toBeInstanceOf(SignedOut);
  });
});

describe("a read a screen can do without, and says why when it is refused", () => {
  const ROUTE = "GET /projects/{project_id}/workload";
  const REFUSALS = [
    { status: 409, code: "STATE_FORBIDS_OPERATION", reason: "no_reference" },
    { status: 422, code: "VALIDATION_FAILED", reason: "marked_revision" },
  ] as const;
  const workload = (answer: FakeAnswer<typeof ROUTE>) => {
    const client = fakeClient({ [ROUTE]: answer });
    return readOrRefused("getProjectWorkload", REFUSALS, () =>
      client.GET("/projects/{project_id}/workload", {
        params: { path: { project_id: PROJECT }, query: { basis: "current_remaining" } },
      }),
    );
  };

  it("gives the data of a success", async () => {
    expect(await workload("workload")).toEqual({ kind: "read", data: example("workload") });
  });

  it("names the refusal it met among those it expects", async () => {
    const invalid = { problem: { code: "VALIDATION_FAILED", status: 422 } } as const;
    expect(await workload(invalid)).toEqual({
      kind: "refused",
      refusal: REFUSALS[1],
      problem: { ...invalid.problem, correlation_id: FAKE_CORRELATION },
    });
    const forbidden = { problem: { code: "STATE_FORBIDS_OPERATION", status: 409 } } as const;
    expect(await workload(forbidden)).toMatchObject({ kind: "refused", refusal: REFUSALS[0] });
  });

  it("follows the rule of the reads for the rest", async () => {
    await expect(
      workload({ problem: { code: "ALREADY_EXISTS", status: 409 } }),
    ).rejects.toBeInstanceOf(UnexpectedAnswer);
  });
});

describe("the refusals of the account itself (#1005) [WF-ADM-0060-A]", () => {
  it.each(Object.keys(ACCOUNT_REFUSALS))(
    "tells %s a 401 that refuses the account, led nowhere, and no other status",
    (code) => {
      expect(accountRefusalOf(401, code)).toBe(code);
      expect(isAccountRefusal(401, code)).toBe(true);
      expect(kindOf(401, code)).toBe("refused");
      expect(accountRefusalOf(403, code)).toBeUndefined();
      expect(refusalOf("getMe", 401, { code, status: 401 })).toBeInstanceOf(AccountRefused);
    },
  );

  it("tells any other 401 a session lost, and a code of no refusal of the account none", () => {
    expect(accountRefusalOf(401, "SESSION_EXPIRED")).toBeUndefined();
    expect(accountRefusalOf(401, undefined)).toBeUndefined();
    expect(accountRefusalOf(401, "toString")).toBeUndefined();
    expect(kindOf(401, "SESSION_EXPIRED")).toBe("signed_out");
  });
});

describe("a read refused for a component of the platform unavailable", () => {
  /**
   * The refusal of the contract while the identity provider does not answer
   * (`invitation_provider_unavailable`), as the decoder reads it: if the generated example
   * changes, the assertion fails here.
   */
  const PROVIDER_DOWN = {
    code: "COMPONENT_UNAVAILABLE",
    status: 503,
    params: { component: "identity_provider" },
    correlation_id: "01926f3a-7c00-7000-8000-000000001906",
  } as const;

  /** The refusal of the contract before the installation is bootstrapped, the database named. */
  const DATABASE_DOWN = {
    code: "COMPONENT_UNAVAILABLE",
    status: 503,
    params: { component: "database" },
  } as const;

  /** Read the account of the session, answered as the test says. */
  const me = (answer: FakeAnswer<"GET /me">) =>
    readOrFail("getMe", () => fakeClient({ "GET /me": answer }).GET("/me"));

  it("throws the component unavailable on getMe while the identity provider does not answer, named for the screen of failure [WF-EXP-0040-A]", async () => {
    expect(example("invitation_provider_unavailable")).toMatchObject(PROVIDER_DOWN);
    const read = me({ problem: PROVIDER_DOWN });
    await expect(read).rejects.toBeInstanceOf(ComponentUnavailable);
    await expect(read).rejects.toMatchObject({
      operation: "getMe",
      component: "identity_provider",
      digest: "WATERFALL_COMPONENT_UNAVAILABLE;identity_provider",
    });
    const error = await read.catch((thrown: unknown) => thrown);
    if (!(error instanceof ComponentUnavailable)) {
      throw new Error("the read should have been refused for the component");
    }
    expect(failureOf(error)).toEqual({
      kind: "component_unavailable",
      component: "identity_provider",
    });
  });

  it("throws the component unavailable on a read the screen can do without, never an unexpected error [WF-EXP-0040-A]", async () => {
    expect(example("installation_not_bootstrapped")).toMatchObject(DATABASE_DOWN);
    const client = fakeClient({ "GET /reference/readiness": { problem: DATABASE_DOWN } });
    const read = readUnlessRefused("getReferenceReadiness", OPTIONAL_READ_REFUSALS, () =>
      client.GET("/reference/readiness"),
    );
    await expect(read).rejects.toBeInstanceOf(ComponentUnavailable);
    await expect(read).rejects.toMatchObject({ digest: componentDigest("database") });
  });

  it.each<readonly [string, Parameters<typeof behindTheContract>[2]]>([
    ["no component", { code: "COMPONENT_UNAVAILABLE", status: 503 }],
    [
      "a component the contract does not know",
      // A component outside the enumeration of the contract, which the types refuse: the point of
      // the case, and the one value converted (#6419).
      { code: "COMPONENT_UNAVAILABLE", status: 503, params: { component: "toString" as never } },
    ],
    ["another code", { code: "INTERNAL_ERROR", status: 503, params: { component: "database" } }],
  ])(
    "throws an envelope 503 that names %s as unexpected, with its reference [WF-EXP-0040-A]",
    async (_, problem) => {
      // `GET /me` declares no 503: the fake client serves it behind the contract.
      const wire = { ...problem, correlation_id: "req-503" };
      const client = behindTheContract(fakeClient({ "GET /me": "me" }), "GET /me", wire);
      const read = readOrFail("getMe", () => client.GET("/me"));
      await expect(read).rejects.toBeInstanceOf(UnexpectedAnswer);
      await expect(read).rejects.toMatchObject({
        status: 503,
        digest: correlationDigest("req-503"),
      });
    },
  );

  it.each([502, 503, 504])(
    "throws a gateway's %i without the envelope as the API out of reach [WF-EXP-0040-A]",
    async (status) => {
      const page = new Response("<html>Service unavailable</html>", { status });
      const read = readOrFail("getMe", () => answering(() => Promise.resolve(page)).GET("/me"));
      await expect(read).rejects.toMatchObject({ digest: UNREACHABLE_DIGEST });
    },
  );

  it("never takes a digest for a component the contract does not name [WF-EXP-0040-A]", () => {
    const forged = Object.assign(new Error("forged"), {
      digest: "WATERFALL_COMPONENT_UNAVAILABLE;toString",
    });
    expect(failureOf(forged)).toEqual({
      kind: "unexpected",
      reference: "WATERFALL_COMPONENT_UNAVAILABLE;toString",
    });
  });
});

describe("a call a component of the platform out of reach stops, whose outcome names it (decodeOrLost) [US-2860]", () => {
  it("refuses an action whose component is down, naming it, and sent nothing [WF-EXP-0040-A]", async () => {
    const outcome = await decodeOrLost(() =>
      Promise.reject(new ComponentUnreachable("cache", new Error("down"), "Redis is down")),
    );
    expect(outcome).toEqual({
      kind: "refused",
      problem: { code: "COMPONENT_UNAVAILABLE", status: 503, params: { component: "cache" } },
      conflictingObjectId: null,
    });
  });

  it("tells an ordinary Unreachable as the API out of reach, not as a component refused [WF-EXP-0040-A]", async () => {
    const outcome = await decodeOrLost(() => Promise.reject(new Unreachable()));
    expect(outcome).toEqual({ kind: "unreachable" });
  });
});

describe("a refusal whose code the catalogue does not know (#2264)", () => {
  /** Write the preferences, answered by a service newer than the front with the body given. */
  function newer(body: object) {
    const client = answering(() =>
      Promise.resolve(
        Response.json(body, {
          status: 403,
          headers: { "content-type": "application/problem+json" },
        }),
      ),
    );
    return decode(() => client.PATCH("/me/preferences", { body: {} }));
  }

  it("stays the unexpected error, and keeps the correlation identifier the envelope carries [WF-OBS-0020-A]", async () => {
    const outcome = await newer({
      code: "A_CODE_OF_A_NEWER_SERVICE",
      status: 403,
      correlation_id: "01926f3a-7c00-7000-8000-000000001906",
    });
    expect(outcome).toEqual({
      kind: "refused",
      problem: {
        code: "INTERNAL_ERROR",
        status: 403,
        correlation_id: "01926f3a-7c00-7000-8000-000000001906",
      },
      conflictingObjectId: null,
    });
  });

  it.each([
    ["empty", ""],
    ["not of the form of the contract", "req 7f3a;redirect"],
    ["not a string", 42],
  ])("keeps no correlation identifier %s [WF-OBS-0020-A]", async (_, correlation) => {
    const outcome = await newer({
      code: "A_CODE_OF_A_NEWER_SERVICE",
      status: 403,
      correlation_id: correlation,
    });
    expect(outcome).toEqual({
      kind: "refused",
      problem: { code: "INTERNAL_ERROR", status: 403 },
      conflictingObjectId: null,
    });
  });
});

describe("a refusal by field whose code the catalogue does not know (FSO-06)", () => {
  /** The code of a refusal by field that a service newer than the front would send. */
  const NEWER = "A_CODE_OF_A_NEWER_SERVICE";

  /**
   * Write the preferences, refused at validation by a service newer than the front: the envelope
   * of the contract, its code known, one of its refusals by field with a code the front does not
   * know, at the pointer of a known one.
   */
  function refusedByField() {
    const client = answering(() =>
      Promise.resolve(
        Response.json(
          {
            code: "COMPUTED_VALUE",
            status: 422,
            fields: [
              { pointer: "/label", code: "COMPUTED_VALUE" },
              { pointer: "/label", code: NEWER, params: { limit: 3 } },
              { pointer: "/code", code: "ALREADY_EXISTS" },
            ],
          },
          { status: 422, headers: { "content-type": "application/problem+json" } },
        ),
      ),
    );
    return decode(() => client.PATCH("/me/preferences", { body: {} }));
  }

  it("brings the unknown code of a field back to the generic refusal of validation, its pointer kept, the known ones untouched [US-3840]", async () => {
    expect(await refusedByField()).toEqual({
      kind: "refused",
      problem: {
        code: "COMPUTED_VALUE",
        status: 422,
        fields: [
          { pointer: "/label", code: "COMPUTED_VALUE" },
          { pointer: "/label", code: "VALIDATION_FAILED" },
          { pointer: "/code", code: "ALREADY_EXISTS" },
        ],
      },
      conflictingObjectId: null,
    });
  });

  it("keeps the parameters of a refusal by field whose code is known [US-3840]", async () => {
    const field = { pointer: "/code", code: "ALREADY_EXISTS", params: { value: "P-1" } };
    const client = answering(() =>
      Promise.resolve(
        Response.json(
          { code: "VALIDATION_FAILED", status: 422, fields: [field] },
          { status: 422, headers: { "content-type": "application/problem+json" } },
        ),
      ),
    );
    const outcome = await decode(() => client.PATCH("/me/preferences", { body: {} }));
    expect(outcome).toMatchObject({ kind: "refused", problem: { fields: [field] } });
  });

  it.each(["fr", "en"] as const)(
    "says the generic refusal of validation for it, never the key of its code, in %s [US-3840]",
    async (locale) => {
      const outcome = await refusedByField();
      if (outcome.kind !== "refused") {
        throw new Error(`a refusal was expected, not ${outcome.kind}`);
      }
      const { errors } = CATALOGUES[locale];
      expect(say(outcome.problem, locale)).toBe(
        `${errors.COMPUTED_VALUE} ${errors.VALIDATION_FAILED}`,
      );
    },
  );
});
