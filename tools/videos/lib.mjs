// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// What the tools of the videos share: where they read and write, and the browser they drive. Every setting is a
// variable of the environment with a default, so that nothing here names a workstation (README.md, « Paramétrage »).
import fs from "node:fs";
import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const env = (name, fallback) => (process.env[name] ? process.env[name] : fallback);

/** The address the browser reaches the front at: the one the platform was started with. */
export const FRONT = env("WATERFALL_FRONT_ADDRESS", "http://localhost:3000").replace(/\/+$/, "");

/** The directory of the renders, the voices, the work files, the secrets and the states: never in the repository. */
export const HOME = path.resolve(env("WATERFALL_VIDEOS_HOME", path.join(os.homedir(), "waterfall-videos")));

/** The title card, the logos and the files the scenarios import. */
export const ASSETS = path.join(HERE, "assets");

export const PIPER = env("WATERFALL_VIDEOS_PIPER", path.join(os.homedir(), ".local", "bin", "piper"));
export const VOICE = env(
  "WATERFALL_VIDEOS_VOICE",
  path.join(os.homedir(), ".local", "share", "piper", "voices", "fr_FR-siwis-medium.onnx"),
);

// Playwright is a dependency of the front, not of the tools: it is taken from an installed front, this repository's
// unless another is named (a worktree whose `node_modules` is not installed borrows the one of its neighbour).
const frontend = path.resolve(env("WATERFALL_VIDEOS_FRONTEND", path.join(HERE, "..", "..", "frontend")));
let playwright;
try {
  playwright = createRequire(path.join(frontend, "package.json"))("@playwright/test");
} catch (error) {
  throw new Error(
    `Playwright is not installed under ${frontend}: run pnpm install there, or set WATERFALL_VIDEOS_FRONTEND to an installed front`,
    { cause: error },
  );
}
export const { chromium } = playwright;

/** A directory of the home of the videos, created if it is missing. */
export function home(...parts) {
  const directory = path.join(HOME, ...parts);
  fs.mkdirSync(directory, { recursive: true });
  return directory;
}

/** An asset inlined as a data URL: a page set by `setContent` has no address to load a file from. */
export function asset(file, type) {
  return `data:${type};base64,${fs.readFileSync(path.join(ASSETS, file)).toString("base64")}`;
}

/** The logo of the product, inlined as `asset` does: the front's own file, so that the videos never carry a stale copy. */
export function logo() {
  const file = path.join(HERE, "..", "..", "frontend", "public", "waterfall_logo.svg");
  return `data:image/svg+xml;base64,${fs.readFileSync(file).toString("base64")}`;
}

/** The password the demonstration accounts share, read when an account signs in: only what signs in needs it. */
export function password() {
  const file = path.join(HOME, "secret", "password");
  if (!fs.existsSync(file)) throw new Error(`no password of the demonstration accounts: write it in ${file}`);
  return fs.readFileSync(file, "utf8").trim();
}
