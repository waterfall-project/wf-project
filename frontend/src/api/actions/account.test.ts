// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { removeAvatar, replaceAvatar, revokeClientGrant } from "./account";

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers): FakeClient {
  const client = fakeClient(answers);
  server.client = client;
  return client;
}

/** A form that carries a file in its field `avatar`, as the browser sends it. */
function formWith(file: File): FormData {
  const form = new FormData();
  form.set("avatar", file);
  return form;
}

// The eight bytes that open every PNG file, standing for an image.
const PNG = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

beforeEach(() => {
  refresh.mockReset();
});

describe("the server actions of the account", () => {
  it("send the image of the avatar itself, with its media type, and render the page again", async () => {
    const client = serve({ "PUT /me/avatar": { status: 204 } });
    const image = new File([PNG], "camille.png", { type: "image/png" });

    expect(await replaceAvatar(formWith(image))).toEqual({ kind: "done", data: null });

    const [call] = client.calls;
    expect(call?.route).toBe("PUT /me/avatar");
    expect(call?.body).toBeInstanceOf(Blob);
    const body = call?.body as Blob;
    expect(body.type).toBe("image/png");
    expect(new Uint8Array(await body.arrayBuffer())).toEqual(PNG);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it("tell an image the API finds too large, and render nothing again", async () => {
    const tooLarge = { code: "FILE_TOO_LARGE", status: 413 } as const;
    serve({ "PUT /me/avatar": { problem: tooLarge } });
    const image = new File([PNG], "camille.jpg", { type: "image/jpeg" });
    expect(await replaceAvatar(formWith(image))).toMatchObject({
      kind: "refused",
      problem: tooLarge,
    });
    expect(refresh).not.toHaveBeenCalled();
  });

  it("send no image but a PNG or a JPEG, nor a form without one", async () => {
    const client = serve({ "PUT /me/avatar": { status: 204 } });
    const gif = new File([PNG], "camille.gif", { type: "image/gif" });
    await expect(replaceAvatar(formWith(gif))).rejects.toThrow("an avatar is a PNG or JPEG image");
    await expect(replaceAvatar(new FormData())).rejects.toThrow(TypeError);
    expect(client.calls).toEqual([]);
  });

  it("withdraw the avatar, and render the page again", async () => {
    const client = serve({ "DELETE /me/avatar": { status: 204 } });
    expect(await removeAvatar()).toEqual({ kind: "done", data: null });
    expect(client.calls.map((call) => call.route)).toEqual(["DELETE /me/avatar"]);
    expect(refresh).toHaveBeenCalledOnce();
  });
});

describe("the withdrawal of the agreement given to a client [US-5280]", () => {
  const REVOKE = "DELETE /me/client-grants/{client_id}";

  it("names the client in the address, encoded, and renders the page again [US-5280]", async () => {
    const client = serve({ [REVOKE]: { status: 204 } });
    expect(await revokeClientGrant("outil de devis/2")).toEqual({ kind: "done", data: null });
    expect(client.calls.map((call) => [call.route, call.path])).toEqual([
      [REVOKE, "/me/client-grants/outil%20de%20devis%2F2"],
    ]);
    expect(refresh).toHaveBeenCalledOnce();
  });

  it.each([
    [
      "renders nothing again when the provider does not record it",
      { code: "COMPONENT_UNAVAILABLE", status: 503 },
      0,
    ],
    [
      "reads the list anew for an agreement already withdrawn",
      { code: "NOT_FOUND", status: 404 },
      1,
    ],
    ["renders nothing again for a 404 of another code", { code: "INTERNAL_ERROR", status: 404 }, 0],
  ] as const)("%s [US-5280]", async (_, problem, renders) => {
    serve({ [REVOKE]: { problem } });
    expect(await revokeClientGrant("tableur-devis")).toMatchObject({ problem });
    expect(refresh).toHaveBeenCalledTimes(renders);
  });

  it("is not sent for the public account [US-5280]", async () => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", "camille.martin@example.com");
    try {
      const client = serve({ "GET /me": "me", [REVOKE]: { status: 204 } });
      expect(await revokeClientGrant("tableur-devis")).toMatchObject({
        problem: { code: "PERMISSION_MISSING" },
      });
      expect(client.calls.map((call) => call.route)).not.toContain(REVOKE);
    } finally {
      vi.unstubAllEnvs();
    }
  });
});
