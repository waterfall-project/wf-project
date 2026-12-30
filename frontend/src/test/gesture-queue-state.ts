// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { vi } from "vitest";

import type { ApiClient } from "@/api/client";

/**
 * The state the tests of the queue of the gestures share with the mocks of their files (`vi.mock`
 * is hoisted above the imports, and reads it by a dynamic import): the fake back of the server
 * client, the router, and the query of the address the grid is read at.
 */
export const server: { client: ApiClient | undefined } = { client: undefined };
export const router = { push: vi.fn(), refresh: vi.fn() };
export const address = { query: "" };
