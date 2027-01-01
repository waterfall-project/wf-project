// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Smoke test of the engine without a platform: a title card, no account, no voice. It proves the browser, the
// capture and ffmpeg: node engine.mjs scenarios/smoke-title.mjs
export default async function (v) { await v.title("Le cycle de vie d’un projet", "De la création à la clôture, et la gestion des révisions", 1.5); }
