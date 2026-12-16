// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it, vi } from "vitest";

import { type ApiClient, createApiClient } from "@/api/client";
import { SessionLost } from "@/session/tokens";
import { type FakeAnswers, type FakeClient, fakeClient, unreachable } from "@/test/fixtures";

import { GET } from "./route";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));

const USER = "01926f3a-7c00-7000-8000-000000000301";
const AVATAR = "GET /users/{user_id}/avatar";
// The eight bytes that open every PNG file, standing for an image.
const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/**
 * An API that answers the avatar as `fetch` hands it on, and records the requests it receives;
 * without a session, the request does not leave.
 */
function answering(answer: () => Response, options: { readonly signedOut?: true } = {}): Request[] {
  const received: Request[] = [];
  server.client = createApiClient({
    address: "http://fake.invalid",
    fetch: (input: Request) => {
      received.push(input);
      return Promise.resolve(answer());
    },
    bearer: () => {
      if (options.signedOut === true) {
        throw new SessionLost();
      }
      return "token";
    },
  });
  return received;
}

/** Ask the front for the avatar of an account, with the validator the browser holds, if any. */
function ask(userId = USER, held?: string, query = "?v=3"): Promise<Response> {
  const headers = held === undefined ? {} : { "if-none-match": held };
  return GET(new Request(`http://front.invalid/users/${userId}/avatar${query}`, { headers }), {
    params: Promise.resolve({ userId }),
  });
}

/** The route said there is no image to show, and nothing keeps that answer. */
async function expectAbsent(response: Response): Promise<void> {
  expect(response.status).toBe(404);
  expect(response.headers.get("cache-control")).toBe("private, no-store");
  expect(response.headers.get("content-type")).toBeNull();
  expect(await response.text()).toBe("");
}

beforeEach(() => {
  server.client = undefined;
});

describe("the avatar of an account, relayed", () => {
  it("is the image the API gives, of its type, never sniffed, kept by the browser alone, its version as its validator [US-4600]", async () => {
    const client = serve({
      [AVATAR]: {
        body: new Blob([PNG]),
        type: "image/png",
        status: 200,
        headers: { "Cache-Control": "private", ETag: '"3"' },
      },
    });
    const response = await ask();
    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toBe("image/png");
    expect(response.headers.get("x-content-type-options")).toBe("nosniff");
    expect(response.headers.get("cache-control")).toBe("private, max-age=31536000, immutable");
    expect(response.headers.get("etag")).toBe('"3"');
    expect(response.headers.get("content-disposition")).toBeNull();
    expect(new Uint8Array(await response.arrayBuffer())).toEqual(PNG);
    expect(client.calls.map((call) => call.path)).toEqual([`/users/${USER}/avatar`]);
  });

  it("keeps the image a year without revalidation when its address names its version, and relays the API's revalidation when it does not [US-4600b]", async () => {
    answering(
      () =>
        new Response(new Blob([PNG]), {
          headers: { "content-type": "image/png", "cache-control": "private", etag: '"3"' },
        }),
    );
    expect((await ask(USER, undefined, "?v=3")).headers.get("cache-control")).toBe(
      "private, max-age=31536000, immutable",
    );
    for (const query of ["", "?v=", "?v=x", "?w=3"]) {
      const response = await ask(USER, undefined, query);
      expect(response.status).toBe(200);
      expect(response.headers.get("cache-control")).toBe("private");
    }
  });

  it("does not keep a stale address a year: the version it names must be the one the API gives [US-4600b]", async () => {
    answering(
      () =>
        new Response(new Blob([PNG]), {
          headers: { "content-type": "image/png", "cache-control": "private", etag: '"4"' },
        }),
    );
    const stale = await ask(USER, undefined, "?v=3");
    expect(stale.status).toBe(200);
    expect(stale.headers.get("cache-control")).toBe("private");
    answering(() => new Response(new Blob([PNG]), { headers: { "content-type": "image/png" } }));
    const untagged = await ask(USER, undefined, "?v=3");
    expect(untagged.headers.get("cache-control")).toBe("private");
  });

  it("does not keep a stale address a year on a 304 either [US-4600b]", async () => {
    answering(() => new Response(null, { status: 304, headers: { etag: '"4"' } }));
    const response = await ask(USER, '"4"', "?v=3");
    expect(response.status).toBe(304);
    expect(response.headers.get("cache-control")).toBe("private");
    expect(response.headers.get("etag")).toBe('"4"');
  });

  it("serves a JPEG as a JPEG, the parameters of its type left out [US-4600]", async () => {
    answering(
      () => new Response(new Blob([PNG]), { headers: { "content-type": "Image/JPEG; q=1" } }),
    );
    const response = await ask();
    expect(response.status).toBe(200);
    expect(response.headers.get("content-type")).toBe("image/jpeg");
    // No validator from the API: none handed on.
    expect(response.headers.get("etag")).toBeNull();
  });

  it("hands on the version the browser holds, and the API's 304 when the avatar has not changed, without the image [US-4600]", async () => {
    const received = answering(
      () =>
        new Response(null, { status: 304, headers: { etag: '"3"', "cache-control": "private" } }),
    );
    const response = await ask(USER, '"3"');
    expect(received[0]?.headers.get("if-none-match")).toBe('"3"');
    expect(response.status).toBe(304);
    expect(response.headers.get("etag")).toBe('"3"');
    expect(response.headers.get("cache-control")).toBe("private, max-age=31536000, immutable");
    expect(response.body).toBeNull();
  });

  it("asks the image without a validator when the browser holds none [US-4600]", async () => {
    const received = answering(
      () => new Response(new Blob([PNG]), { headers: { "content-type": "image/png" } }),
    );
    await ask();
    expect(received[0]?.headers.has("if-none-match")).toBe(false);
  });

  it("hands on no validator but the version of the avatar [US-4600]", async () => {
    answering(
      () =>
        new Response(new Blob([PNG]), {
          headers: { "content-type": "image/png", etag: 'W/"<script>"' },
        }),
    );
    expect((await ask()).headers.get("etag")).toBeNull();
  });

  it.each([
    ["an image of another type", "image/svg+xml"],
    ["a page", "text/html"],
    ["no type at all", undefined],
  ])(
    "serves no avatar the API gives as %s, and lets its body go [US-4600] [WF-ADM-0080-A]",
    async (_, type) => {
      const cancel = vi.fn();
      const upstream = new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new TextEncoder().encode("<svg onload=alert(1)>"));
        },
        cancel,
      });
      answering(
        () =>
          new Response(upstream, { headers: type === undefined ? {} : { "content-type": type } }),
      );
      await expectAbsent(await ask());
      expect(cancel).toHaveBeenCalledOnce();
    },
  );

  it("serves no avatar without a session: the request does not leave [US-4600] [WF-ADM-0080-A]", async () => {
    const received = answering(
      () => new Response(new Blob([PNG]), { headers: { "content-type": "image/png" } }),
      { signedOut: true },
    );
    await expectAbsent(await ask());
    expect(received).toEqual([]);
  });

  it.each([
    ["the session the API refuses", { code: "SESSION_REQUIRED", status: 401 }],
    ["an account without an avatar, or unknown", { code: "NOT_FOUND", status: 404 }],
  ] as const)(
    "serves no avatar for %s: the screen shows the initials [US-4600] [WF-ADM-0080-A]",
    async (_, problem) => {
      serve({ [AVATAR]: { problem } });
      await expectAbsent(await ask());
    },
  );

  it("serves no avatar when the API is out of reach [US-4600]", async () => {
    server.client = unreachable();
    await expectAbsent(await ask());
  });

  it("asks the API nothing for an address that names no account [US-4600]", async () => {
    const client = serve({});
    await expectAbsent(await ask(".."));
    expect(client.calls).toEqual([]);
  });
});
