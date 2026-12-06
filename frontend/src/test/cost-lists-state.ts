// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { vi } from "vitest";

import type { ApiClient } from "@/api/client";

// The state the mocks of the tests of the lists of natures and categories read. Apart from the
// helpers of those tests because the `vi.mock` factory loads it by a dynamic `import()`, without
// loading the lists it mocks, which the helpers import.
export const server = { client: undefined } as { client: ApiClient | undefined };
export const refresh = vi.fn();
export const router = { push: vi.fn(), refresh: vi.fn() };
/** The query of the address the lists read, none save where a test reads them otherwise. */
export const address = { query: "" };
