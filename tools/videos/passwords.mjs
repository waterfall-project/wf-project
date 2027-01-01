// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Sets the password of the demonstration accounts from the links `make service-demo` prints, so that the scenarios
// sign in with one password: node passwords.mjs [mail]
//
// Reads, under `secret/` of the home of the videos, `password` (the password to set) and `links.txt` (one account
// per line: its mail, a space, its link). A link serves once: the state of the platform is saved afterwards.
import fs from "node:fs";
import path from "node:path";
import { chromium, home, password } from "./lib.mjs";

const secret = home("secret");
const links = path.join(secret, "links.txt");
if (!fs.existsSync(links)) {
  console.error(`no link to set a password from: write those of make service-demo in ${links}, one "<mail> <link>" per line`);
  process.exit(1);
}
const lines = fs.readFileSync(links, "utf8").trim().split("\n").map((line) => line.trim().split(/\s+/));
const only = process.argv[2];
const browser = await chromium.launch();
for (const [mail, link] of lines) {
  if (only && mail !== only) continue;
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 }, locale: "fr-FR", ignoreHTTPSErrors: true });
  const page = await context.newPage();
  await page.goto(link);
  await page.waitForLoadState("networkidle");
  // A link opened in a browser that holds no session first asks to go on.
  const go = page.getByRole("link", { name: /continuer/i });
  if (await go.count()) { await go.click(); await page.waitForLoadState("networkidle"); }
  const fields = await page.locator("input[type=password]").count();
  if (fields >= 2) {
    await page.locator("input[type=password]").nth(0).fill(password());
    await page.locator("input[type=password]").nth(1).fill(password());
    await page.locator("button[type=submit], input[type=submit]").first().click();
    await page.waitForLoadState("networkidle");
  }
  // The page the link ended on, kept beside the secrets: a link already used shows there, not on the console.
  await page.screenshot({ path: path.join(secret, `${mail.split("@")[0]}.png`) });
  console.log(mail, "password fields:", fields, "→", page.url().split("?")[0], "|", await page.title());
  await context.close();
}
await browser.close();
