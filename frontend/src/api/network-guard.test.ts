// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/*
 * The network guard of eslint.config.mjs, tried on trapped snippets: each known way of
 * reaching the network by hand is linted as if written in a page, or in src/api/server.ts,
 * and must be refused; the same snippet written in src/api/client.ts, the one module that
 * wraps the generated client, must pass the guard. And a client component must not import
 * what calls the API. The same restrictions of imports refuse next/link outside the link of the
 * project (US-5730), which is tried here too.
 *
 * A snippet is linted as the text of an existing file of the project, so that the typed
 * rules find it in the TypeScript project; nothing is written to the disk. The snippets are
 * data: this file itself calls nothing.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { ESLint, type Linter } from "eslint";
import tseslint from "typescript-eslint";
import { beforeAll, describe, expect, it } from "vitest";

const ROOT = join(import.meta.dirname, "../..");

// Outside the client: a page, and the module beside it. Inside: the client itself.
const PAGE = "src/app/layout.tsx";
const SERVER = "src/api/server.ts";
const CLIENT = "src/api/client.ts";

const NETWORK = "Call the API through the generated client, src/api/client.ts.";
const APP_LINK = "Link with AppLink, src/components/ui/app-link.tsx";
const API_IN_CLIENT = "A client component reaches the API through a server action only.";

// The rules the guard is made of; any other rule's opinion of a snippet is beside the point.
const GUARD = new Set([
  "no-restricted-globals",
  "no-restricted-properties",
  "no-restricted-imports",
  "no-restricted-syntax",
]);

const GLOBALS: readonly [string, string][] = [
  ["fetch", 'export const answer = fetch("/api/v1/projects");'],
  ["XMLHttpRequest", "export const request = new XMLHttpRequest();"],
  ["WebSocket", 'export const socket = new WebSocket("ws://localhost:4010/api/v1");'],
  ["EventSource", 'export const events = new EventSource("/api/v1/tasks");'],
];

const MEMBERS: readonly string[] = [
  'export const answer = window.fetch("/api/v1/projects");',
  'export const answer = globalThis.fetch("/api/v1/projects");',
  'export const answer = globalThis["fetch"]("/api/v1/projects");',
  "export const request = new window.XMLHttpRequest();",
  "export const request = new globalThis.XMLHttpRequest();",
  'export const socket = new window.WebSocket("ws://localhost:4010/api/v1");',
  'export const socket = new globalThis.WebSocket("ws://localhost:4010/api/v1");',
  'export const events = new window.EventSource("/api/v1/tasks");',
  'export const events = new globalThis.EventSource("/api/v1/tasks");',
  'export const sent = navigator.sendBeacon("/api/v1/projects", "{}");',
  "const { fetch: send } = globalThis;\nexport const answer = send;",
];

const CLIENTS: readonly string[] = [
  "axios",
  "redaxios",
  "ky",
  "ky-universal",
  "got",
  "node-fetch",
  "undici",
  "superagent",
  "cross-fetch",
  "isomorphic-fetch",
  "ofetch",
  "wretch",
  "ws",
  "isomorphic-ws",
  "eventsource",
  "@microsoft/fetch-event-source",
  "happy-dom",
  "openapi-fetch",
  "http",
  "https",
  "http2",
  "node:http",
  "node:https",
  "node:http2",
];

// What reaches the identity provider or Redis, for the session of the front: each through the one
// module that wraps it.
const SESSION_NETWORK =
  "Reach the identity provider through src/session/provider.ts, Redis through src/session/store.ts.";
const IDENTITY_CLIENTS = ["openid-client", "oauth4webapi", "jose"];
const REDIS_CLIENTS = ["@redis/client", "redis", "ioredis"];
const SESSION_CLIENTS = [...IDENTITY_CLIENTS, ...REDIS_CLIENTS];
// Each module that wraps one, with what it may import, and what it may not.
const SESSION_WRAPPERS: readonly [string, readonly string[], readonly string[]][] = [
  ["src/session/provider.ts", IDENTITY_CLIENTS, REDIS_CLIENTS],
  ["src/session/store.ts", REDIS_CLIENTS, IDENTITY_CLIENTS],
];

// The other ways of naming a module: a subpath, a type, a re-export.
const IMPORTS: readonly string[] = [
  'import axios from "axios/unsafe/core/Axios.js";\nexport const client = axios;',
  'import type { Client } from "openapi-fetch";\nexport type Api = Client<object>;',
  'export { default } from "ky";',
  'export * from "node:https";',
];

// A dynamic import, by a string or by a template without expressions.
const DYNAMIC: readonly string[] = [
  'export const got = await import("got");',
  'export const http = await import("node:http");',
  "export const ky = await import(`ky`);",
  "export const source = await import(`@microsoft/fetch-event-source`);",
];

// A client component that imports what calls the API, however it names it.
const USE_CLIENT = '"use client";\n';
const IN_CLIENT: readonly string[] = [
  'import { serverClient } from "@/api/server";\nexport const call = serverClient;',
  'import { createApiClient } from "@/api/client";\nexport const make = createApiClient;',
  'import { serverClient } from "../api/server";\nexport const call = serverClient;',
  'export { serverClient } from "@/api/server";',
  'export * from "@/api/client";',
  'export const server = await import("@/api/server");',
  "export const server = await import(`@/api/server`);",
].map((code) => USE_CLIENT + code);

// What a client component may import of src/api/: a server action, and types.
const ALLOWED_IN_CLIENT: readonly string[] = [
  'import { updateProject } from "@/api/actions/projects";\nexport const act = updateProject;',
  'import type { ApiClient } from "@/api/client";\nexport type Api = ApiClient;',
].map((code) => USE_CLIENT + code);

// The dependencies of package.json, each examined for the lists of the guard. A new one
// fails this test until someone has asked whether it reaches the network. next-intl
// (US-0190) does not: it reads the catalogues it is handed, and its message extractor, which
// watches files, is not used. Nor do those of the charter (US-0090): class-variance-authority,
// clsx and tailwind-merge compose class names; lucide-react draws its icons inline, in SVG;
// geist ships its font files, which next/font serves from the front; Tailwind CSS and its
// PostCSS plugin read the sources at build time; axe-core reads the document of a test. Nor do
// the primitives of Radix under the components of shadcn/ui (US-0090/L4), radix-ui: menus,
// tooltips, dialogs and their focus, in the document — its avatar would load an image as an
// <img> does, from an address it is given, and the shell gives it none. Nor do those of the
// dense grid (US-0110): @tanstack/react-table computes the model of a table from the rows it
// is handed — its experimental worker plugin, which would start a worker, is not imported —,
// and @tanstack/virtual-core the rows in view from the sizes and the scroll it observes. Nor
// does Apache ECharts (US-0240), imported piece by piece: it draws the series it is handed, in
// SVG — an image would be loaded from an address given as a symbol (`image://`), and no chart
// gives one; a map, from the GeoJSON registered with it, which no chart registers. Nor do
// react-markdown and remark-gfm (US-0580/L3), which turn the text of a page of the help into
// elements: an image would load from its address, and the panel of the help renders none
// (`allowedElements` of `help-panel.tsx`), its links being its own, followed in it; nor in the view
// of a text a user wrote (`markdown-view.tsx`, US-3740), whose links the user follows. Nor do those
// of the editor of Markdown (US-3740): @tiptap/react, @tiptap/pm, @tiptap/starter-kit,
// @tiptap/extension-link and @tiptap/markdown, on ProseMirror, marked and linkifyjs, edit a
// document in the page — none of them calls the network, and the editor has no node of an image,
// which alone would load an address. The session of the front (US-0350) does reach the network, and
// is examined for its own lists, IDENTITY_MODULES and REDIS_MODULES: openid-client and jose speak
// to the identity provider, @redis/client to Redis. @prometheus-io/client counts and writes
// metrics, and reaches nothing (its gateway, which pushes over HTTP, is not used).
// @stylistic/eslint-plugin (US-3880) measures the lines of the comments of the sources at lint
// time, and reaches nothing.
const DEPENDENCIES = [
  "@prometheus-io/client",
  "@redis/client",
  "@tanstack/react-table",
  "@tanstack/virtual-core",
  "@tiptap/extension-link",
  "@tiptap/extension-list",
  "@tiptap/markdown",
  "@tiptap/pm",
  "@tiptap/react",
  "@tiptap/starter-kit",
  "class-variance-authority",
  "clsx",
  "echarts",
  "geist",
  "jose",
  "lucide-react",
  "next",
  "next-intl",
  "openapi-fetch",
  "openid-client",
  "radix-ui",
  "react",
  "react-dom",
  "react-markdown",
  "remark-gfm",
  "server-only",
  "tailwind-merge",
];
const DEV_DEPENDENCIES = [
  "@eslint/js",
  "@playwright/test",
  "@redocly/cli",
  "@stoplight/prism-cli",
  "@stylistic/eslint-plugin",
  "@tailwindcss/postcss",
  "@testing-library/dom",
  "@testing-library/jest-dom",
  "@testing-library/react",
  "@testing-library/user-event",
  // The types of k6 alone, for the scenario of the load (bench/load.ts): nothing that runs in Node.
  "@types/k6",
  "@types/node",
  "@types/react",
  "@types/react-dom",
  "@vitest/coverage-v8",
  "axe-core",
  "eslint",
  "eslint-config-next",
  "eslint-plugin-jsdoc",
  "happy-dom",
  "openapi-typescript",
  "prettier",
  "tailwindcss",
  "typescript",
  "typescript-eslint",
  "vitest",
];

// A server action of src/api/actions/, which does not exist yet: no file of the TypeScript
// project stands in for it, so it is linted without the typed rules — the guard needs none.
const ACTION = "src/api/actions/load.ts";
const USE_SERVER = '"use server";\n';
const LOAD = [
  'import { serverClient } from "@/api/server";',
  "/** Load the projects. */",
  'export async function load() {\n  return serverClient().GET("/projects");\n}',
].join("\n");
const NO_DIRECTIVE =
  'A module of src/api/actions/ holds server actions: it opens with "use server".';

let eslint: ESLint;
let actions: ESLint;

// The typed rules build the program of the whole project when the first file is linted: ten
// seconds on a runner of the chain, several times that when the three guards build theirs at
// once (#2015). Built here, on a budget of its own, so that no test carries it.
beforeAll(async () => {
  eslint = new ESLint({ cwd: ROOT });
  actions = new ESLint({ cwd: ROOT, overrideConfig: tseslint.configs.disableTypeChecked });
  await eslint.lintText("export const nothing = 1;\n", { filePath: PAGE });
}, 120_000);

/** The messages of the guard on a snippet written in a file, and the fatal ones. */
async function lint(code: string, file: string): Promise<Linter.LintMessage[]> {
  const [result] = await eslint.lintText(code, { filePath: file });
  const messages = result?.messages ?? [];
  return messages.filter((m) => m.fatal === true || GUARD.has(m.ruleId ?? ""));
}

/** Check that a snippet is refused in a file by a rule of the guard, as an error. */
async function refused(code: string, rule: string, file = PAGE, message = NETWORK) {
  const messages = await lint(code, file);
  // Severity 2 is an error: it fails `make lint-front`, and so the chain (WF-QUA-0030).
  expect(messages.map((m) => [m.ruleId, m.severity, m.message])).toContainEqual([
    rule,
    2,
    expect.stringContaining(message),
  ]);
}

describe("the network guard", { timeout: 60_000 }, () => {
  it.each(GLOBALS)("refuses the global %s outside the client [WF-ARC-0020-A]", async (_, code) => {
    await refused(code, "no-restricted-globals");
  });

  it.each(MEMBERS)("refuses the member in %j outside the client [WF-ARC-0020-A]", async (code) => {
    await refused(code, "no-restricted-properties");
  });

  it.each(CLIENTS)("refuses an import of %s outside the client [WF-ARC-0020-A]", async (name) => {
    await refused(
      `import * as client from "${name}";\nexport default client;`,
      "no-restricted-imports",
    );
  });

  it.each(IMPORTS)("refuses %j outside the client [WF-ARC-0020-A]", async (code) => {
    await refused(code, "no-restricted-imports");
  });

  it.each(DYNAMIC)("refuses the dynamic %j outside the client [WF-ARC-0020-A]", async (code) => {
    await refused(code, "no-restricted-syntax");
  });

  it("refuses them in src/api/ beside the client too [WF-ARC-0020-A]", async () => {
    await refused(GLOBALS[0]?.[1] ?? "", "no-restricted-globals", SERVER);
    await refused(MEMBERS[1] ?? "", "no-restricted-properties", SERVER);
    await refused(IMPORTS[0] ?? "", "no-restricted-imports", SERVER);
    await refused(DYNAMIC[0] ?? "", "no-restricted-syntax", SERVER);
  });

  it("refuses require() anywhere, the client included [WF-ARC-0020-A]", async () => {
    const code = 'export const axios: unknown = require("axios");';
    for (const file of [PAGE, CLIENT]) {
      const [result] = await eslint.lintText(code, { filePath: file });
      expect(result?.messages.map((m) => m.ruleId)).toContain(
        "@typescript-eslint/no-require-imports",
      );
    }
  });

  it("lets every trapped snippet through in the client [WF-ARC-0020-A]", async () => {
    const imports = CLIENTS.map(
      (name) => `import * as client from "${name}";\nexport default client;`,
    );
    const snippets = [
      ...GLOBALS.map(([, code]) => code),
      ...MEMBERS,
      ...imports,
      ...IMPORTS,
      ...DYNAMIC,
    ];
    for (const code of snippets) {
      expect(await lint(code, CLIENT), code).toEqual([]);
    }
  });

  it("lets the proxy of the bench reach node:http and node:https, and nothing else of the network", async () => {
    const BENCH = "bench/contract-proxy.ts";
    expect(await lint('import * as http from "node:http";\nexport default http;', BENCH)).toEqual(
      [],
    );
    // The API in TLS on the Compose of production (US-2990).
    expect(
      await lint('import * as https from "node:https";\nexport default https;', BENCH),
    ).toEqual([]);
    await refused(
      'export const answer = fetch("/api/v1/projects");',
      "no-restricted-globals",
      BENCH,
    );
    await refused(
      'import * as client from "axios";\nexport default client;',
      "no-restricted-imports",
      BENCH,
    );
    await refused(
      'import * as client from "node:http2";\nexport default client;',
      "no-restricted-imports",
      BENCH,
    );
    for (const name of ["jose", "ioredis"]) {
      await refused(
        `import * as client from "${name}";\nexport default client;`,
        "no-restricted-imports",
        BENCH,
        SESSION_NETWORK,
      );
    }
    const http = 'import * as http from "node:http";\nexport default http;';
    expect(await lint(http, "bench/contract-proxy.test.ts")).toEqual([]);
    // Another file of bench/ does not exist: the typed rules cannot parse it, so the untyped
    // instance reads it, and the rules of the guard are the same.
    const [other] = await actions.lintText(http, { filePath: "bench/other.ts" });
    expect(other?.messages.map((m) => [m.ruleId, m.severity, m.message])).toContainEqual([
      "no-restricted-imports",
      2,
      expect.stringContaining(NETWORK),
    ]);
  });

  it("lets the point of metrics reach node:http, and nothing else of the network", async () => {
    const METRICS = "src/metrics/serve.ts";
    expect(await lint('import * as http from "node:http";\nexport default http;', METRICS)).toEqual(
      [],
    );
    await refused(
      'import * as client from "node:https";\nexport default client;',
      "no-restricted-imports",
      METRICS,
    );
    await refused(
      'import * as client from "axios";\nexport default client;',
      "no-restricted-imports",
      METRICS,
    );
    await refused(
      'export const answer = fetch("/api/v1/projects");',
      "no-restricted-globals",
      METRICS,
    );
    await refused(
      'import * as http from "node:http";\nexport default http;',
      "no-restricted-imports",
      "src/metrics/front-metrics.ts",
    );
  });

  it.each(SESSION_CLIENTS)(
    "refuses %s outside the modules of the session that wrap it, statically or not",
    async (name) => {
      const imported = `import * as client from "${name}";\nexport default client;`;
      await refused(imported, "no-restricted-imports", PAGE, SESSION_NETWORK);
      await refused(imported, "no-restricted-imports", SERVER, SESSION_NETWORK);
      const dynamic = `export const client = await import("${name}");`;
      await refused(dynamic, "no-restricted-syntax", PAGE, SESSION_NETWORK);
    },
  );

  it.each(SESSION_WRAPPERS)(
    "lets the session reach its own libraries in %s, and nothing else of the network",
    async (file, own, others) => {
      const imported = (name: string) =>
        `import * as client from "${name}";\nexport default client;`;
      for (const name of own) {
        expect(await lint(imported(name), file), name).toEqual([]);
      }
      for (const name of others) {
        await refused(imported(name), "no-restricted-imports", file, SESSION_NETWORK);
      }
      await refused(GLOBALS[0]?.[1] ?? "", "no-restricted-globals", file);
      await refused(IMPORTS[0] ?? "", "no-restricted-imports", file);
    },
  );

  it("lets a page call the API through the server client", async () => {
    const code = [
      'import { serverClient } from "@/api/server";',
      'export const projects = await serverClient().GET("/projects");',
    ].join("\n");
    expect(await lint(code, PAGE)).toEqual([]);
  });

  it.each(IN_CLIENT)("refuses %j in a client component [WF-ARC-0020-A]", async (code) => {
    await refused(code, "no-restricted-syntax", PAGE, API_IN_CLIENT);
  });

  it.each(ALLOWED_IN_CLIENT)("lets %j through in a client component", async (code) => {
    expect(await lint(code, PAGE)).toEqual([]);
  });

  it("refuses a module of actions without the use server directive [WF-ARC-0020-A]", async () => {
    const [result] = await actions.lintText(LOAD, { filePath: ACTION });
    expect(result?.messages.map((m) => [m.ruleId, m.severity, m.message])).toEqual([
      ["no-restricted-syntax", 2, NO_DIRECTIVE],
    ]);
  });

  it("lets a module of server actions through", async () => {
    const [result] = await actions.lintText(USE_SERVER + LOAD, { filePath: ACTION });
    expect(result?.messages).toEqual([]);
  });

  it("keeps the rest of the guard in the actions [WF-ARC-0020-A]", async () => {
    const code = USE_SERVER + (DYNAMIC[0] ?? "");
    const [result] = await actions.lintText(code, { filePath: ACTION });
    expect(result?.messages.map((m) => [m.ruleId, m.message])).toContainEqual([
      "no-restricted-syntax",
      NETWORK,
    ]);
  });

  // The options of a rule are replaced whole from one block of the configuration to the next: the
  // restriction of next/link is tried under each block that sets the restrictions of imports.
  it.each([
    PAGE,
    "src/components/grid/structure-gestures.tsx",
    CLIENT,
    "src/session/provider.ts",
    "src/session/store.ts",
    "src/metrics/serve.ts",
    "src/app/login/route.test.ts",
    "src/metrics/serve.test.ts",
  ])("refuses next/link in %s [US-5730]", async (file) => {
    for (const name of ["next/link", "next/link.js", "next/dist/client/app-dir/link"]) {
      const imported = `import Link from "${name}";\nexport default Link;`;
      await refused(imported, "no-restricted-imports", file, APP_LINK);
    }
    await refused('export { default } from "next/link";', "no-restricted-imports", file, APP_LINK);
  });

  it("lets the link of the project import next/link, under the guard still [US-5730]", async () => {
    const APP = "src/components/ui/app-link.tsx";
    expect(await lint('import Link from "next/link";\nexport default Link;', APP)).toEqual([]);
    await refused(IMPORTS[0] ?? "", "no-restricted-imports", APP);
    await refused(GLOBALS[0]?.[1] ?? "", "no-restricted-globals", APP);
  });

  it("knows every dependency of package.json", () => {
    const text = readFileSync(join(ROOT, "package.json"), "utf-8");
    const manifest = JSON.parse(text) as {
      dependencies: Record<string, string>;
      devDependencies: Record<string, string>;
    };
    const examine =
      "a dependency was added or removed: ask whether it reaches the network, add it to " +
      "NETWORK_MODULES of eslint.config.mjs if it does, then to the lists of this test";
    expect(
      Object.keys(manifest.dependencies).sort((a, b) => a.localeCompare(b)),
      examine,
    ).toEqual(DEPENDENCIES);
    expect(
      Object.keys(manifest.devDependencies).sort((a, b) => a.localeCompare(b)),
      examine,
    ).toEqual(DEV_DEPENDENCIES);
  });
});
