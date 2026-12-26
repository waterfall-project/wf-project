// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ApiClient } from "@/api/client";
import { type FakeAnswers, type FakeClient, fakeClient } from "@/test/fixtures";

import { removeAvatar, replaceAvatar } from "./account";
import {
  updateDisplay,
  updateGridPreferences,
  updateLanguage,
  updateTaskTreePreferences,
  updateTheme,
  updateTimelinePreferences,
} from "./preferences";

// The public account of a demonstration (`WATERFALL_PUBLIC_ACCOUNT`), shared by its visitors: no
// action writes on it. The account of the contract is that of `camille.martin@example.com`.

const server = vi.hoisted((): { client: ApiClient | undefined } => ({ client: undefined }));
const refresh = vi.hoisted(() => vi.fn());

vi.mock("@/api/server", () => ({ serverClient: () => server.client }));
vi.mock("next/cache", () => ({ refresh }));

/** Serve the fake back, and give it back to read its calls. */
function serve(answers: FakeAnswers = {}): FakeClient {
  const client = fakeClient({
    "GET /me": "me",
    "PUT /me/avatar": { status: 204 },
    "DELETE /me/avatar": { status: 204 },
    "PATCH /me/preferences": "preferences",
    ...answers,
  });
  server.client = client;
  return client;
}

function image(): FormData {
  const form = new FormData();
  form.set("avatar", new File([new Uint8Array([0x89])], "a.png", { type: "image/png" }));
  return form;
}

/** Every write of the account a visitor could ask, each with its action. */
const CHOSEN = [
  ["the avatar put", () => replaceAvatar(image())],
  ["the avatar withdrawn", () => removeAvatar()],
  ["the language", () => updateLanguage("en")],
  ["the mode", () => updateTheme("dark")],
  [
    "the preferences of the screen",
    () => updateDisplay({ theme: "dark", chart_series_patterns: true }),
  ],
] as const;

/** The settings a screen records by itself, which it already shows. */
const KEPT = [
  ["a grid", () => updateGridPreferences("projects", {})],
  ["a timeline", () => updateTimelinePreferences("timeline", null)],
  ["a task tree", () => updateTaskTreePreferences("project", null)],
] as const;

beforeEach(() => {
  refresh.mockReset();
});

describe("the actions of the public account", () => {
  beforeEach(() => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", " Camille.Martin@Example.com ");
  });

  it.each(CHOSEN)("do not send %s, and say it refused", async (_, write) => {
    const client = serve();
    expect(await write()).toMatchObject({ kind: "refused", problem: { status: 403 } });
    expect(client.calls.map((call) => call.route)).toEqual(["GET /me"]);
    expect(refresh).not.toHaveBeenCalled();
  });

  it.each(KEPT)("do not send the setting of %s, said done", async (_, write) => {
    const client = serve();
    expect(await write()).toMatchObject({ kind: "done" });
    expect(client.calls.map((call) => call.route)).toEqual(["GET /me"]);
  });

  it.each([...CHOSEN, ...KEPT])(
    "send nothing for %s when the account cannot be read",
    async (_, write) => {
      const client = serve({ "GET /me": { problem: { code: "SESSION_EXPIRED", status: 401 } } });
      expect(await write()).toMatchObject({ kind: "signed_out" });
      expect(client.calls.map((call) => call.route)).toEqual(["GET /me"]);
    },
  );
});

describe.each([
  ["no public account is set", undefined],
  ["the public account is named empty", ""],
  ["the public account is another", "demo@example.com"],
])("the actions of an ordinary account, when %s", (_, value) => {
  it.each([...CHOSEN, ...KEPT])("send %s", async (__, write) => {
    vi.stubEnv("WATERFALL_PUBLIC_ACCOUNT", value);
    const client = serve();
    expect(await write()).toMatchObject({ kind: "done" });
    const routes = client.calls.map((call) => call.route);
    expect(routes.filter((route) => route !== "GET /me")).toHaveLength(1);
    // Without a public account, the account is not even read.
    expect(routes).toHaveLength(value === "demo@example.com" ? 2 : 1);
  });
});
