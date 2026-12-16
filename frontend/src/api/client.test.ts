// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { afterEach, describe, expect, it, vi } from "vitest";

import { UNREACHABLE_DIGEST } from "@/components/system/failure";

import {
  API_PREFIX,
  createApiClient,
  Dropped,
  READ_TIMEOUT_MS,
  type Send,
  Unreachable,
  WRITE_TIMEOUT_MS,
} from "./client";
import { decode, reach } from "./problem";

/** A fetch that records the requests it receives, and answers an empty object. */
function recorder(): {
  send: (request: Request) => Promise<Response>;
  urls: string[];
  requests: Request[];
} {
  const requests: Request[] = [];
  const urls: string[] = [];
  const record = (request: Request): Promise<Response> => {
    requests.push(request);
    urls.push(request.url);
    return Promise.resolve(Response.json({}));
  };
  return { send: record, urls, requests };
}

describe("createApiClient", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("calls an operation of the contract under the prefix of the contract", async () => {
    const { send, urls } = recorder();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await client.GET("/health");
    expect(urls).toEqual([`http://localhost:4010${API_PREFIX}/health`]);
  });

  it("writes a list of the query as one parameter, its values apart by commas, as the contract declares it", async () => {
    const { send, urls } = recorder();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await client.GET("/tasks", { params: { query: { status: ["queued", "running"] } } });
    expect(new URL(urls[0] ?? "").search).toBe("?status=queued,running");
  });

  it("writes an object of the query as a deep object, each key between brackets, as the contract declares the text filters of the kept columns [US-4620]", async () => {
    const { send, urls } = recorder();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await client.GET("/projects/{project_id}/actual-costs", {
      params: {
        path: { project_id: "p" },
        query: { passthrough: { Atelier: "zzz", "Texte de commande": "câbles" } },
      },
    });
    const search = new URL(urls[0] ?? "").searchParams;
    expect(search.get("passthrough[Atelier]")).toBe("zzz");
    expect(search.get("passthrough[Texte de commande]")).toBe("câbles");
  });

  it("sends the bearer token it is given, asked for at each request, none otherwise", async () => {
    const { send, requests } = recorder();
    const tokens = ["t0k", undefined, "t1k"];
    const bearer = () => Promise.resolve(tokens.shift());
    const client = createApiClient({ address: "http://localhost:4010", fetch: send, bearer });
    await client.GET("/health");
    await client.GET("/health");
    await client.GET("/health");
    const bare = createApiClient({ address: "http://localhost:4010", fetch: send });
    await bare.GET("/health");
    expect(requests.map((request) => request.headers.get("Authorization"))).toEqual([
      "Bearer t0k",
      null,
      "Bearer t1k",
      null,
    ]);
  });

  it("keeps the prefix when the address ends with a slash", async () => {
    const { send, urls } = recorder();
    const client = createApiClient({ address: "http://api.example/", fetch: send });
    await client.GET("/health");
    expect(urls).toEqual([`http://api.example${API_PREFIX}/health`]);
  });

  it("sends each method through the transport it is given, with its body and its answer", async () => {
    const { send, urls, requests } = recorder();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const { data, response } = await client.POST("/projects", { body: { label: "Poste" } });
    await client.DELETE("/me/sessions");

    expect(requests.map((request) => request.method)).toEqual(["POST", "DELETE"]);
    expect(urls).toEqual([
      `http://localhost:4010${API_PREFIX}/projects`,
      `http://localhost:4010${API_PREFIX}/me/sessions`,
    ]);
    expect(requests[0]?.headers.get("content-type")).toBe("application/json");
    expect(await requests[0]?.json()).toEqual({ label: "Poste" });
    // What the transport answered is what the caller reads.
    expect(response.status).toBe(200);
    expect(data).toEqual({});
  });

  it("marks the rejection of fetch as the API out of reach, and nothing else", async () => {
    const failure = new TypeError("fetch failed");
    const down = createApiClient({
      address: "http://api.invalid",
      fetch: () => Promise.reject(failure),
    });
    // Its digest is what the screen of failure receives of it in production.
    await expect(down.GET("/health")).rejects.toMatchObject({
      name: "Unreachable",
      cause: failure,
      digest: UNREACHABLE_DIGEST,
    });
    await expect(down.GET("/health")).rejects.toBeInstanceOf(Unreachable);

    const defect = new Error("a defect");
    const broken = createApiClient({
      address: "http://api.invalid",
      fetch: () => Promise.reject(defect),
    });
    await expect(broken.GET("/health")).rejects.toBe(defect);
  });

  it("uses the platform's fetch, looked up at each call, when none is given", async () => {
    const client = createApiClient({ address: "http://localhost:4010" });
    const urls: string[] = [];
    vi.stubGlobal("fetch", (request: Request) => {
      urls.push(request.url);
      return Promise.resolve(Response.json({ status: "ok" }));
    });
    const { data } = await client.GET("/health");
    expect(data).toEqual({ status: "ok" });
    expect(urls).toEqual([`http://localhost:4010${API_PREFIX}/health`]);

    // Replaced after the client was made, and failing as it does when the API is down.
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("fetch failed")));
    await expect(client.GET("/health")).rejects.toBeInstanceOf(Unreachable);
  });
});

/** A rejection of `fetch` as undici makes it, its cause carrying the code of the network. */
function rejection(code: string): TypeError {
  return new TypeError("fetch failed", { cause: Object.assign(new Error(code), { code }) });
}

/** A transport that fails as told, then answers an empty object; the requests it was sent. */
function failing(...failures: TypeError[]) {
  const sent: Request[] = [];
  const send = (request: Request): Promise<Response> => {
    sent.push(request);
    const failure = failures.shift();
    return failure === undefined ? Promise.resolve(Response.json({})) : Promise.reject(failure);
  };
  return { send, sent };
}

describe("a connection the API drops before answering (#1145)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it.each(["UND_ERR_SOCKET", "ECONNRESET", "EPIPE"])(
    "sends a read dropped by %s once more, and says so in the log of the server",
    async (code) => {
      const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
      const { send, sent } = failing(rejection(code));
      const client = createApiClient({ address: "http://localhost:4010", fetch: send });
      const { data } = await client.GET("/health");
      expect(data).toEqual({});
      expect(sent.map((request) => request.method)).toEqual(["GET", "GET"]);
      expect(warn).toHaveBeenCalledOnce();
      expect(warn.mock.calls[0]?.[0]).toBe(
        `The API dropped the connection of GET ${API_PREFIX}/health`,
      );
    },
  );

  it("sends a HEAD dropped once more, as any read", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const { send, sent } = failing(rejection("UND_ERR_SOCKET"));
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    // The contract declares no HEAD: the request of a GET, made a HEAD as it leaves.
    client.use({ onRequest: ({ request }) => new Request(request, { method: "HEAD" }) });
    const { response } = await client.GET("/health");
    expect(response.status).toBe(200);
    expect(sent.map((request) => request.method)).toEqual(["HEAD", "HEAD"]);
  });

  it("writes the method and the path of a dropped read to the log, never its query", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const { send } = failing(rejection("ECONNRESET"));
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await client.GET("/tasks", { params: { query: { status: ["queued"] } } });
    expect(warn).toHaveBeenCalledOnce();
    // The whole of what is written: no query in it.
    expect(warn.mock.calls[0]?.[0]).toBe(
      `The API dropped the connection of GET ${API_PREFIX}/tasks`,
    );
  });

  it("never sends a write again: the API may have done it before closing", async () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const dropped = rejection("UND_ERR_SOCKET");
    const { send, sent } = failing(dropped, dropped, dropped, dropped);
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await expect(client.POST("/projects", { body: { label: "Poste" } })).rejects.toMatchObject({
      name: "Dropped",
      cause: dropped,
    });
    await expect(client.DELETE("/me/sessions")).rejects.toBeInstanceOf(Dropped);
    expect(sent.map((request) => request.method)).toEqual(["POST", "DELETE"]);
    expect(warn).not.toHaveBeenCalled();
  });

  it("is the API out of reach when the read sent once more is dropped too: never silence", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const second = rejection("ECONNRESET");
    const { send, sent } = failing(rejection("UND_ERR_SOCKET"), second);
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await expect(client.GET("/health")).rejects.toMatchObject({
      name: "Unreachable",
      cause: second,
      digest: UNREACHABLE_DIGEST,
    });
    expect(sent).toHaveLength(2);
  });

  it("sends a read again for a dropped connection alone, not for an API that refuses it", async () => {
    const refused = rejection("ECONNREFUSED");
    const { send, sent } = failing(refused);
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await expect(client.GET("/health")).rejects.toMatchObject({ cause: refused });
    expect(sent).toHaveLength(1);
  });

  it("asks for a connection of its own for each request when its connections are closed, and none otherwise", async () => {
    const { send, sent } = failing();
    const closed = createApiClient({
      address: "http://localhost:4010",
      fetch: send,
      connections: "closed",
    });
    await closed.GET("/health");
    await closed.POST("/projects", { body: { label: "Poste" } });
    const kept = createApiClient({ address: "http://localhost:4010", fetch: send });
    await kept.GET("/health");
    expect(sent.map((request) => request.headers.get("Connection"))).toEqual([
      "close",
      "close",
      null,
    ]);
  });
});

describe("a write whose connection is lost once it has left (US-2240)", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it.each([
    "UND_ERR_SOCKET",
    "ECONNRESET",
    "EPIPE",
    "UND_ERR_HEADERS_TIMEOUT",
    "UND_ERR_BODY_TIMEOUT",
  ])(
    "marks a write lost by %s as dropped once sent, never sent again, told as the API out of reach to the screen of failure",
    async (code) => {
      const lost = rejection(code);
      const { send, sent } = failing(lost);
      const client = createApiClient({ address: "http://localhost:4010", fetch: send });
      const write = client.POST("/projects", { body: { label: "Poste" } });
      await expect(write).rejects.toBeInstanceOf(Dropped);
      // Still the API out of reach to whatever reads only that, the screen of failure included.
      await expect(write).rejects.toMatchObject({ cause: lost, digest: UNREACHABLE_DIGEST });
      expect(sent).toHaveLength(1);
    },
  );

  it("marks a PUT, a PATCH and a DELETE lost once sent as dropped, as well as a POST", async () => {
    const lost = () => rejection("UND_ERR_SOCKET");
    const { send, sent } = failing(lost(), lost(), lost());
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const path = { project_id: "p", risk_id: "r" };
    await expect(
      client.PUT("/reference/org-nodes/{org_node_id}/activation", {
        params: { path: { org_node_id: "n" } },
        body: { is_active: false, lock_version: 1 },
      }),
    ).rejects.toBeInstanceOf(Dropped);
    await expect(
      client.PATCH("/projects/{project_id}/risks/{risk_id}", {
        params: { path },
        body: { label: "Retard", lock_version: 1 },
      }),
    ).rejects.toBeInstanceOf(Dropped);
    await expect(client.DELETE("/me/sessions")).rejects.toBeInstanceOf(Dropped);
    expect(sent.map((request) => request.method)).toEqual(["PUT", "PATCH", "DELETE"]);
  });

  it.each([
    "ECONNREFUSED",
    "ENOTFOUND",
    "EAI_AGAIN",
    "ENETUNREACH",
    "EHOSTUNREACH",
    "ENETDOWN",
    "EHOSTDOWN",
    "UND_ERR_CONNECT_TIMEOUT",
  ])(
    "marks a write that did not leave, refused by %s, as the API out of reach, not as dropped [WF-REV-0010-A]",
    async (code) => {
      const { send } = failing(rejection(code));
      const client = createApiClient({ address: "http://localhost:4010", fetch: send });
      const write = client.POST("/projects", { body: { label: "Poste" } });
      await expect(write).rejects.toBeInstanceOf(Unreachable);
      await expect(write).rejects.not.toBeInstanceOf(Dropped);
    },
  );

  // Codes undici gives, or the network does, that do not say the write never left: told as a
  // write that may have been done, never as one to do again.
  it.each([
    "UND_ERR_ABORTED",
    "UND_ERR_CLOSED",
    "UND_ERR_DESTROYED",
    "UND_ERR_RES_CONTENT_LENGTH_MISMATCH",
    "ETIMEDOUT",
    "ECONNABORTED",
  ])("marks a write rejected by %s, which does not say it never left, as dropped", async (code) => {
    const { send, sent } = failing(rejection(code));
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    await expect(client.POST("/projects", { body: { label: "Poste" } })).rejects.toBeInstanceOf(
      Dropped,
    );
    expect(sent).toHaveLength(1);
  });

  it("marks a write rejected without a code as dropped: nothing says it never left", async () => {
    const down = createApiClient({
      address: "http://localhost:4010",
      fetch: () => Promise.reject(new TypeError("fetch failed")),
    });
    await expect(down.POST("/projects", { body: { label: "Poste" } })).rejects.toMatchObject({
      name: "Dropped",
      digest: UNREACHABLE_DIGEST,
    });
  });

  it("leaves a TypeError thrown before the request leaves, with no cause, as it is: a defect, not a write lost (WF-REV-0010-A)", async () => {
    const defect = new TypeError("Invalid URL");
    const down = createApiClient({
      address: "http://localhost:4010",
      fetch: () => Promise.reject(defect),
    });
    await expect(down.POST("/projects", { body: { label: "Poste" } })).rejects.toBe(defect);
  });

  it("marks a read rejected without a code as the API out of reach, not as dropped", async () => {
    const down = createApiClient({
      address: "http://localhost:4010",
      fetch: () => Promise.reject(new TypeError("fetch failed")),
    });
    await expect(down.GET("/health")).rejects.not.toBeInstanceOf(Dropped);
  });

  it('leaves a TypeError of a read, with no cause and not saying "fetch failed", as it is: a defect, not the API out of reach (WF-REV-0010-A)', async () => {
    const defect = new TypeError("Invalid URL");
    const down = createApiClient({
      address: "http://localhost:4010",
      fetch: () => Promise.reject(defect),
    });
    await expect(down.GET("/health")).rejects.toBe(defect);
  });

  it("never marks a read as dropped: dropped twice, it is the API out of reach", async () => {
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const { send } = failing(rejection("UND_ERR_SOCKET"), rejection("UND_ERR_SOCKET"));
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const read = client.GET("/health");
    await expect(read).rejects.toBeInstanceOf(Unreachable);
    await expect(read).rejects.not.toBeInstanceOf(Dropped);
  });
});

/** The delays of the client on the fake timers: no test waits thirty real seconds. */
function fakeDeadlines(): void {
  // `setImmediate` stays the platform's, for `watched` to let every pending callback run.
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
}

/**
 * An answer whose status and headers come at once, and its body in the parts given, each after the
 * delay given since the one before, as long as told; then it ends, or stays silent when told so,
 * until the signal of the exchange aborts it — failing then with the reason of the signal, as
 * undici does.
 */
function streamed(parts: readonly string[], spacing: number, end: "ends" | "silent"): Send {
  return (_, { signal }) => {
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        signal.addEventListener("abort", () => {
          controller.error(signal.reason);
        });
        const next = (index: number) => {
          if (signal.aborted) {
            return;
          }
          if (index === parts.length) {
            if (end === "ends") {
              controller.close();
            }
            return;
          }
          controller.enqueue(new TextEncoder().encode(parts[index]));
          setTimeout(() => {
            next(index + 1);
          }, spacing);
        };
        next(0);
      },
    });
    return Promise.resolve(new Response(body, { headers: { "content-type": "text/plain" } }));
  };
}

/**
 * An API that never answers, as `fetch` meets it: the request sent, nothing back, until the signal
 * of the exchange aborts it — rejected then with the reason of the signal, as undici does.
 */
function silent() {
  const sent: Request[] = [];
  const send: Send = (request, { signal }) => {
    sent.push(request);
    return new Promise((_, reject) => {
      signal.addEventListener("abort", () => {
        reject(signal.reason as Error);
      });
    });
  };
  return { send, sent };
}

/**
 * A call watched from the start, its rejection handled as soon as it comes: what it has come to,
 * asked once every callback pending has run — its rejection, `answered`, or `pending` while it
 * waits still.
 */
function watched(call: Promise<unknown>): () => Promise<unknown> {
  let outcome: unknown = "pending";
  call.then(
    () => {
      outcome = "answered";
    },
    (error: unknown) => {
      outcome = error;
    },
  );
  return async () => {
    await new Promise((resolve) => setImmediate(resolve));
    return outcome;
  };
}

describe("an API that does not answer (FSO-07)", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it("names its delays: thirty seconds for a read, sixty for a write [US-3840]", () => {
    expect(READ_TIMEOUT_MS).toBe(30_000);
    expect(WRITE_TIMEOUT_MS).toBe(60_000);
  });

  it("gives a read up after thirty seconds, as the API out of reach, sent once [US-3840]", async () => {
    fakeDeadlines();
    const { send, sent } = silent();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const read = watched(client.GET("/health"));
    await vi.advanceTimersByTimeAsync(READ_TIMEOUT_MS - 1);
    expect(await read()).toBe("pending");
    await vi.advanceTimersByTimeAsync(1);
    const error = await read();
    expect(error).toBeInstanceOf(Unreachable);
    expect(error).not.toBeInstanceOf(Dropped);
    expect(error).toMatchObject({ digest: UNREACHABLE_DIGEST });
    expect(sent).toHaveLength(1);
  });

  it("gives a write up after sixty seconds, as a write that may have been done, never sent again [US-3840]", async () => {
    fakeDeadlines();
    const { send, sent } = silent();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const write = watched(client.POST("/projects", { body: { label: "Poste" } }));
    await vi.advanceTimersByTimeAsync(WRITE_TIMEOUT_MS - 1);
    expect(await write()).toBe("pending");
    await vi.advanceTimersByTimeAsync(1);
    expect(await write()).toBeInstanceOf(Dropped);
    expect(sent).toHaveLength(1);
  });

  it("decodes a write given up as one the API may have done, and a read given up as the API out of reach (US-2240) [US-3840]", async () => {
    fakeDeadlines();
    const { send } = silent();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const write = decode(() => client.POST("/projects", { body: { label: "Poste" } }));
    const read = reach(() => client.GET("/health"));
    await vi.advanceTimersByTimeAsync(WRITE_TIMEOUT_MS);
    expect(await write).toEqual({ kind: "unreachable", sent: true });
    expect(await read).toBeUndefined();
  });

  it("reads a body that flows past the delay to its end: three parts twenty seconds apart [US-3840]", async () => {
    fakeDeadlines();
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: streamed(["a", "b", "c"], 20_000, "ends"),
    });
    const read = client.GET("/health", { parseAs: "text" });
    await vi.advanceTimersByTimeAsync(60_000);
    const { data } = await read;
    expect(data).toBe("abc");
  });

  it("cuts a body silent for the delay of a read, counted from its last part, as the API out of reach [US-3840]", async () => {
    fakeDeadlines();
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: streamed(["a", "b"], 20_000, "silent"),
    });
    const read = watched(client.GET("/health", { parseAs: "text" }));
    // Its last part at twenty seconds, then nothing.
    await vi.advanceTimersByTimeAsync(20_000 + READ_TIMEOUT_MS - 1);
    expect(await read()).toBe("pending");
    await vi.advanceTimersByTimeAsync(1);
    const error = await read();
    expect(error).toBeInstanceOf(Unreachable);
    expect(error).not.toBeInstanceOf(Dropped);
  });

  it("cuts the body of a write silent for the delay of a write as one that may have been done [US-3840]", async () => {
    fakeDeadlines();
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: streamed(["a"], 1, "silent"),
    });
    const write = watched(client.POST("/projects", { body: { label: "Poste" }, parseAs: "text" }));
    await vi.advanceTimersByTimeAsync(WRITE_TIMEOUT_MS - 1);
    expect(await write()).toBe("pending");
    await vi.advanceTimersByTimeAsync(1);
    expect(await write()).toBeInstanceOf(Dropped);
  });

  it("gives the read sent again what is left of the delay, not a delay anew [US-3840]", async () => {
    fakeDeadlines();
    vi.spyOn(console, "warn").mockImplementation(() => undefined);
    const sent: Request[] = [];
    const send: Send = (request, { signal }) => {
      sent.push(request);
      return new Promise((_, reject) => {
        if (sent.length === 1) {
          // The first sending dropped at twenty-nine seconds.
          setTimeout(() => {
            reject(rejection("UND_ERR_SOCKET"));
          }, READ_TIMEOUT_MS - 1_000);
        }
        signal.addEventListener("abort", () => {
          reject(signal.reason as Error);
        });
      });
    };
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const read = watched(client.GET("/health"));
    await vi.advanceTimersByTimeAsync(READ_TIMEOUT_MS - 1);
    expect(await read()).toBe("pending");
    expect(sent).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(1);
    expect(await read()).toBeInstanceOf(Unreachable);
  });

  it("gives the answer with its status, its headers and its url [US-3840]", async () => {
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: (request) => {
        const answer = Response.json(
          { status: "ok" },
          { status: 200, headers: { "x-request-id": "abc" } },
        );
        Object.defineProperty(answer, "url", { value: request.url });
        return Promise.resolve(answer);
      },
    });
    const { data, response } = await client.GET("/health");
    expect(data).toEqual({ status: "ok" });
    expect(response.status).toBe(200);
    expect(response.headers.get("x-request-id")).toBe("abc");
    expect(response.url).toBe(`http://localhost:4010${API_PREFIX}/health`);
  });

  it("gives the reason of a caller that aborts the call, a TypeError included [US-3840]", async () => {
    fakeDeadlines();
    const { send } = silent();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const caller = new AbortController();
    const read = watched(client.GET("/health", { signal: caller.signal }));
    await vi.advanceTimersByTimeAsync(0);
    const reason = new TypeError("fetch failed", { cause: new Error("the caller left") });
    caller.abort(reason);
    const error = await read();
    expect(error).toBe(reason);
    expect(error).not.toBeInstanceOf(Unreachable);
  });

  it("keeps the reason of a caller that aborts the call itself, before the delay [US-3840]", async () => {
    fakeDeadlines();
    const { send } = silent();
    const client = createApiClient({ address: "http://localhost:4010", fetch: send });
    const caller = new AbortController();
    const read = watched(client.GET("/health", { signal: caller.signal }));
    await vi.advanceTimersByTimeAsync(0);
    const reason = new DOMException("The caller left.", "AbortError");
    caller.abort(reason);
    expect(await read()).toBe(reason);
  });

  it("stops the delay of a part awaited when the stream is cancelled meanwhile [US-3840]", async () => {
    fakeDeadlines();
    // The body is silent, and a reader asks for a part: one is awaited, the delay is armed.
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: () =>
        Promise.resolve(
          new Response(new ReadableStream<Uint8Array>({}), {
            headers: { "content-type": "text/plain" },
          }),
        ),
    });
    const { response } = await client.GET("/health", { parseAs: "stream" });
    const reader = response.body?.getReader();
    const awaited = reader?.read().catch(() => undefined);
    await vi.advanceTimersByTimeAsync(0);
    expect(vi.getTimerCount()).toBe(1);
    // Cancelled while the part is awaited, the delay is stopped with it: it never runs out.
    const cancelled = reader?.cancel();
    // At once, before the part awaited gives up: the pull would stop the delay only afterwards.
    expect(vi.getTimerCount()).toBe(0);
    await cancelled;
    await awaited;
    expect(vi.getTimerCount()).toBe(0);
    await vi.advanceTimersByTimeAsync(READ_TIMEOUT_MS);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("arms no delay for a body left unread: nothing is awaited of the API [US-3840]", async () => {
    fakeDeadlines();
    // One part comes, then the body stays silent: the reader has not asked for more. The source
    // arms no timer itself, so the only one counted is the client's.
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: () =>
        Promise.resolve(
          new Response(
            new ReadableStream<Uint8Array>({
              start(controller) {
                controller.enqueue(new TextEncoder().encode("a"));
              },
            }),
            { headers: { "content-type": "text/plain" } },
          ),
        ),
    });
    const { response } = await client.GET("/health", { parseAs: "stream" });
    await vi.advanceTimersByTimeAsync(0);
    expect(vi.getTimerCount()).toBe(0);
    await response.body?.cancel();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("answers as before within the delay, a body read whole and an answer without one [US-3840]", async () => {
    const answers = [Response.json({ status: "ok" }), new Response(null, { status: 204 })];
    const client = createApiClient({
      address: "http://localhost:4010",
      fetch: () => Promise.resolve(answers.shift() ?? Response.json({})),
    });
    const { data } = await client.GET("/health");
    expect(data).toEqual({ status: "ok" });
    const { response } = await client.DELETE("/me/sessions");
    expect(response.status).toBe(204);
  });
});

describe("the module of the client", () => {
  afterEach(() => {
    vi.doMock("server-only", () => ({}));
    vi.resetModules();
  });

  it("refuses to load outside the server of Next", async () => {
    vi.doUnmock("server-only");
    vi.resetModules();
    await expect(import("./client")).rejects.toThrow("Client Component");
  });
});
