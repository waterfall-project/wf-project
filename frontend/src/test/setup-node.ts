// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * Set up the logic tests, which run without a document (project `node` of `vitest.config.ts`).
 *
 * A test that writes on the error output fails, as one of the project `dom` does: a warning of
 * React on a page rendered on the server — a missing key, an invalid nesting —, or an error
 * thrown aside, is a defect of the test or of the code, never noise to read past
 * (`src/test/stderr.ts`). Each line names the test running as it was written. The output is
 * checked once more as the file ends, for a line written after its last test.
 *
 * A test that proves an error is told on the console silences it by a spy on the console, and
 * checks what it was told.
 */
import { afterAll, afterEach } from "vitest";

import { refuseStderr, watchStderr } from "./stderr";

watchStderr();

afterEach(refuseStderr);
afterAll(refuseStderr);
