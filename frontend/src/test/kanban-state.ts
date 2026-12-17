// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import type { ApiClient } from "@/api/client";
import { vi } from "vitest";

/**
 * The state the Kanban tests share with the mocks of their files (`vi.mock` is hoisted above the
 * imports, and reads it by a dynamic import): the fake back of the server client, the router, a
 * gesture whose server action rejects — the API out of reach as `fetch` rejects in the browser —,
 * and the readings anew of a write lost once sent, counted by mounts: one per write lost, made by
 * the board, not mounted by each of its cards (#3442). A reading can be held, as Next holds it
 * until the server answers: while it is, the readings mounted say they last, and let go, they say
 * what they read.
 */
export const server: { client: ApiClient | undefined } = { client: undefined };
export const router = { refresh: vi.fn() };
export const failing = { on: false };
export const readAnew = {
  mounts: 0,
  held: false,
  watchers: new Set<() => void>(),
};
