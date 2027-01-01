// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// The thumbnails of the series, as YouTube takes them (1280 × 720): node assets/thumbnails.mjs
// writes renders/thumbnails/vN.jpg under the home of the videos, one per video of the series, the teaser left out.
import path from "node:path";
import { asset, chromium, home } from "../lib.mjs";

const OUT = home("renders", "thumbnails");

const TITLES = [
  "Cycle de vie<br>et révisions",
  "Import<br>MS Project<br>et grilles",
  "Devis :<br>aller-retour<br>Excel",
  "Suivi et reste<br>à engager",
  "Les avenants",
  "La gestion<br>des risques",
  "Les indicateurs<br>du projet",
  "Le portefeuille<br>de projets",
  "Le paramétrage",
];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
for (const [i, title] of TITLES.entries()) {
  await page.setContent(`<html><body style="margin:0;height:100vh;overflow:hidden;background:#f2f4f8;font-family:'Ubuntu Sans','Ubuntu','Noto Sans',sans-serif;position:relative">
    <img src="${asset("hero-industry.jpg", "image/jpeg")}" style="position:absolute;right:0;top:0;height:100%;width:640px;object-fit:cover;-webkit-mask-image:linear-gradient(to right,transparent 0,#000 45%)">
    <img src="${asset("waterfall_logo.svg", "image/svg+xml")}" style="position:absolute;left:70px;top:56px;width:300px">
    <div style="position:absolute;left:70px;top:150px;bottom:40px;width:900px;display:flex;flex-direction:column;justify-content:center">
      <div style="font-size:104px;font-weight:700;line-height:1.08;color:#14233c;letter-spacing:-1px;white-space:nowrap">${title}</div>
      <div style="width:120px;height:8px;background:#1d8fe1;margin-top:40px"></div>
    </div>
    <div style="position:absolute;right:56px;bottom:48px;width:170px;height:170px;border-radius:50%;background:#14233c;color:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 8px 30px rgba(0,0,0,.35)">
      <span style="font-size:104px;font-weight:700;line-height:1">${i + 1}</span><span style="font-size:40px;font-weight:500;opacity:.75;margin:38px 0 0 4px">/9</span>
    </div></body></html>`);
  await page.waitForTimeout(200);
  await page.screenshot({ path: path.join(OUT, `v${i + 1}.jpg`), type: "jpeg", quality: 92 });
}
await browser.close();
console.log(OUT);
