// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 0 — The teaser: the trailer of the series, in 75 seconds, for the one who decides. A shot of six to eight
// seconds per stage of the life of a project (cost, plan, track, amend, keep the risks in hand, decide), on the
// demonstration set; each shot carries a large caption (`v.caption`) that reads with the sound off.
// Start: the state `demo-loaded`. The scenario writes nothing in the projects: it only reads (display preferences
// of the account alone move: the width of the Gantt, « Écarts seulement »). The changes of page are cut out of
// the film (`v.offCamera`): each shot opens on a screen already loaded.
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v0-teaser.mjs
//   1 opening · 2 cost · 3 plan · 4 track · 5 amend · 6 risks · 7 decide · 8 ending
import { asset } from "../lib.mjs";

const STOP = Number(process.env.STOP ?? 99);
const STATION = "Station de communication tactique";
const AS_OF = "2026-06-30"; // the portfolio read back at a date when it counts two projects in progress (see video 8)
const FONT = "font-family:'Ubuntu Sans','Ubuntu','Noto Sans',sans-serif";

// The opening: four scattered « files », then the sentence that gathers them. Nothing appears before `go` is set.
const FILES = [["Devis", 0, -4], ["Planning", 1, 3], ["Risques", 2, -2], ["Avenants", 3, 4]];
const OPENING = `<html><body style="margin:0;height:100vh;overflow:hidden;background:#14233c;${FONT};position:relative">
  <style>
    .in { opacity:0; transform:translateY(26px); transition:opacity .35s ease, transform .35s ease }
    body.go .in { opacity:1; transform:none }
  </style>
  <div style="position:absolute;left:150px;top:120px;font-size:96px;font-weight:700;color:#fff">Une affaire, c’est…</div>
  <div style="position:absolute;left:150px;top:330px;display:flex;gap:44px">` +
  FILES.map(([name, i, turn]) => `<div class="in" style="transition-delay:${(1.15 + i * 0.72).toFixed(2)}s">
      <div style="width:360px;height:300px;background:#f2f4f8;border-radius:14px;border-top:16px solid #1d8fe1;box-sizing:border-box;padding:34px 34px 0;transform:rotate(${turn}deg);box-shadow:0 14px 40px rgba(0,0,0,.4)">
        <div style="font-size:62px;font-weight:700;color:#14233c">${name}</div>
        ${[92, 70, 84, 55].map((w) => `<div style="height:14px;width:${w}%;background:#cfd8e6;border-radius:7px;margin-top:22px"></div>`).join("")}
      </div></div>`).join("") + `</div>
  <div class="in" style="position:absolute;left:150px;top:730px;font-size:84px;font-weight:700;color:#6cb8f0;transition-delay:4.55s">… et souvent, autant de fichiers.</div>
</body></html>`;

// The ending card: dressed as the title card, and all of it above the subtitles.
const ENDING = `<html><body style="margin:0;height:100vh;overflow:hidden;background:#f2f4f8;${FONT};position:relative">
  <img src="${asset("hero-industry.jpg", "image/jpeg")}" style="position:absolute;right:0;top:0;height:100%;width:1082px;object-fit:cover;-webkit-mask-image:linear-gradient(to right,transparent 0,#000 38%)">
  <div style="position:absolute;left:150px;top:90px;width:1150px">
    <img src="${asset("waterfall_logo.svg", "image/svg+xml")}" style="width:400px;margin-bottom:56px;display:block">
    <div style="font-size:78px;font-weight:700;line-height:1.12;color:#14233c">Toute l’affaire,<br>au même endroit.</div>
    <div style="width:120px;height:6px;background:#1d8fe1;margin:36px 0 34px"></div>
    <div style="font-size:66px;font-weight:700;color:#1d8fe1;margin-bottom:34px">www.waterfall-project.pro</div>
    ${["Découvrez la série en neuf vidéos", "Demandez un compte d’essai en écriture"].map((line) => `<div style="display:flex;align-items:center;font-size:46px;font-weight:600;line-height:1.3;color:#14233c;margin-top:16px">
      <span style="display:inline-block;width:18px;height:18px;background:#1d8fe1;border-radius:4px;margin-right:24px"></span>${line}</div>`).join("")}
  </div></body></html>`;

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const region = (name) => main.getByRole("region", { name, exact: true });
  const term = (block, name) => block.locator("dt").filter({ hasText: name }).first();
  const value = (block, name) => term(block, name).locator("xpath=following-sibling::dd[1]");
  const blur = () => p.evaluate(() => document.activeElement?.blur());
  const title = main.getByRole("heading", { level: 1 }).first();
  // A change of shot: the next page loads off camera, and the film resumes on the screen once ready.
  const cut = (action) => v.offCamera(async () => { await action(); await v.settle(); await blur(); await p.waitForTimeout(500); });
  const open = async (address, ready) => { await p.goto(address); await ready.waitFor({ timeout: 90_000 }); };
  // The pointer by the title of the page, off camera: each shot starts with the pointer out of the way.
  // The page scrolled up off camera: what the shot shows sits above the large caption.
  const lift = async (pixels) => { await p.mouse.wheel(0, pixels); await p.waitForTimeout(600); };
  const park = async () => { const box = await title.boundingBox(); if (box) await p.mouse.move(box.x + box.width + 60, box.y + box.height / 2); };

  const planning = p.getByRole("treegrid", { name: "Grille de planning" });
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const remaining = p.getByRole("treegrid", { name: "Grille de reste à engager" });
  const only = p.getByRole("button", { name: "Écarts seulement" });

  // ---- Preparation off camera: the addresses of the revisions of the Station, the width of the Gantt, the first computations.
  await v.signIn("mathieu.lacroix@acme.example");
  let project, CUR, DEC, REF, PREV;
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(STATION).first().click(); await p.waitForURL(/\/revisions\/[^/]+\/planning/); await v.settle();
    [, project, CUR] = p.url().match(/(.*\/projects\/[^/]+)\/revisions\/([^/]+)\//);
    await p.goto(`${project}/revisions?revision_id=${CUR}`); await main.getByText("Historique des révisions").waitFor({ timeout: 60_000 }); await v.settle();
    const id = async (name) => {
      const links = await main.getByRole("row").filter({ hasText: name }).first().locator("a").evaluateAll((all) => all.map((a) => a.getAttribute("href")));
      const found = links.map((href) => href.match(/revision_id=([0-9a-f-]+)/)?.[1]).find(Boolean);
      if (!found) throw new Error(`no revision « ${name} » in the history`);
      return found;
    };
    DEC = await id("Revue de décembre 2026"); REF = await id("Avenant n°1"); PREV = await id("Revue de novembre 2025");
    // The Gantt of the reference, widened (a preference of the account) and fitted to the project.
    await open(`${project}/revisions/${REF}/planning`, planning); await v.settle();
    const sep = p.getByRole("separator", { name: "Largeur du Gantt" });
    const box = await sep.boundingBox();
    if (box.x > 1010) {
      await p.mouse.move(box.x + 5, box.y + 200); await p.mouse.down();
      for (let x = box.x + 5; x > 990; x -= 16) { await p.mouse.move(x, box.y + 200); await p.waitForTimeout(16); }
      await p.mouse.up(); await p.waitForTimeout(800);
    }
    // The indicators of the current day are computed at their first reading.
    await open(`${project}/revisions/${CUR}/indicators`, region("Indicateur de coûts (CPI)")); await v.settle();
    await p.goto("about:blank");
    await p.setContent(OPENING); await p.waitForTimeout(600);
  });

  // ---- 1. Opening
  await v.begin(); // the first image of the film is the opening card
  await v.pause(0.4);
  await v.say("Une affaire, c’est un devis, un planning, des risques, des avenants. Et souvent, autant de fichiers.", async () => {
    await p.evaluate(() => document.body.classList.add("go"));
  });
  await v.pause(0.5);
  await v.say("Waterfall réunit tout cela dans un seul outil.", () =>
    v.title("Une affaire,<br>un seul outil", "Chiffrer · Planifier · Suivre · Faire évoluer<br>Maîtriser les risques · Décider", 3.2));
  if (STOP <= 1) return;

  // ---- 2. Cost: the MS Project import, the estimate grid, the round trip with Excel
  const imports = main.getByRole("region", { name: "Importer un fichier" });
  await cut(async () => {
    await open(`${project}/revisions/${CUR}/exchanges`, imports); await park();
    await v.caption("Chiffrer", "Planning MS Project · Devis par tâche · Excel");
  });
  await v.pause(0.7);
  await v.say("Chiffrez : le planning arrive de MS Project, le devis se construit tâche par tâche, et fait l’aller-retour avec Excel.", async () => {
    await v.aim(imports.getByRole("button", { name: "Importer un planning MS Project" })); await v.pause(1.5);
    await cut(async () => { await open(`${project}/revisions/${REF}/estimate`, estimate); await park(); });
    await v.pause(0.5);
    await v.aim(value(region("Indicateurs du devis"), "Total du devis")); await v.pause(1.1);
    await v.aim(main.getByRole("button", { name: /^Exporter/ }).first()); await v.pause(0.5);
    await v.aim(main.getByRole("link", { name: "Importer / Exporter", exact: true }));
  });
  await v.pause(0.5);
  if (STOP <= 2) return;

  // ---- 3. Plan: the Gantt, the workload, the spending projection (on the budget of the reference)
  await cut(async () => {
    await open(`${project}/revisions/${REF}/planning`, planning);
    await main.getByRole("button", { name: "Ajuster au projet" }).click({ timeout: 3000 }).catch(() => {}); await p.waitForTimeout(600); // disabled when the Gantt is already fitted
    // The pointer over the « Prédécesseurs » column: over a label, a tooltip would hold the wheel.
    const box = await planning.getByRole("columnheader", { name: "Prédécesseurs" }).first().boundingBox();
    await p.mouse.move(box.x + box.width / 2, box.y + 260);
    await v.caption("Planifier", "Gantt · Plan de charge · Dépenses prévues");
  });
  await v.pause(0.7);
  const chart = main.getByRole("figure").first();
  await v.say("Planifiez : le Gantt, puis le plan de charge par rôle et les dépenses prévues, mois par mois, tirés du devis.", async () => {
    await v.scroll(1100, 2.1);
    await cut(async () => { await open(`${project}/revisions/${CUR}/workload?basis=reference_budget`, chart); await park(); await lift(250); });
    await v.pause(0.4);
    { const box = await chart.boundingBox(); await v.point(box.x + box.width * 0.3, box.y + box.height * 0.62); }
    await v.pause(1.1);
    await cut(async () => { await open(`${project}/revisions/${CUR}/spending?basis=reference_budget`, chart); await park(); await lift(330); });
    await v.pause(0.4);
    { const box = await chart.boundingBox(); await v.point(box.x + box.width * 0.42, box.y + box.height * 0.6); }
  });
  await v.pause(0.5);
  if (STOP <= 3) return;

  // ---- 4. Track: the Kanban, the remaining to commit, the comparison with the previous review
  await cut(async () => {
    await open(`${project}/revisions/${CUR}/kanban`, main.getByRole("region", { name: "Terminées" })); await park();
    await v.caption("Suivre", "Avancement · Reste à engager · Écarts entre revues");
  });
  await v.pause(0.7);
  await v.say("Suivez : l’avancement tâche par tâche, le reste à engager, et à chaque revue, les écarts avec la précédente.", async () => {
    await v.aim(main.getByRole("region", { name: "Démarrées", exact: true }).getByRole("listitem").first()); await v.pause(1.2);
    await cut(async () => { await open(`${project}/revisions/${CUR}/remaining`, remaining); await park(); });
    await v.pause(0.3);
    await v.aim(value(region("Indicateurs du reste à engager"), "Reste à engager")); await v.pause(1.0);
    await cut(async () => { await open(`${project}/revisions/${CUR}/remaining?base_revision_id=${DEC}`, remaining); await main.getByText("Modifié", { exact: true }).last().waitFor({ timeout: 30_000 }).catch(() => {}); await park(); });
    await v.pause(0.3);
    await v.aim(p.getByRole("button", { name: /changer de base/ }));
  });
  await v.pause(0.5);
  if (STOP <= 4) return;

  // ---- 5. Amend: amendment no. 1, now the reference, and what it changed in the estimate
  const history = main.getByRole("row").filter({ hasText: "Avenant n°1" }).first();
  await cut(async () => {
    await open(`${project}/revisions?revision_id=${CUR}`, history);
    await history.evaluate((row) => row.scrollIntoView({ block: "center" })); await p.waitForTimeout(500);
    const box = await history.boundingBox(); await p.mouse.move(box.x + 30, box.y - 60);
    await v.caption("Faire évoluer", "L’avenant fusionne dans la référence");
  });
  await v.pause(0.7);
  await v.say("Le contrat évolue ? L’avenant se chiffre à part, puis fusionne dans la référence.", async () => {
    await v.aim(history.getByText("Référence", { exact: true }).first()); await v.pause(1.5);
    await cut(async () => {
      await open(`${project}/revisions/${REF}/estimate?base_revision_id=${PREV}`, estimate);
      if ((await only.getAttribute("aria-pressed")) !== "true") { await only.click({ timeout: 5000 }); await p.waitForTimeout(1500); }
      await park();
    });
    await v.pause(0.4);
    await v.aim(value(region("Indicateurs du devis"), "Écart avec la révision marquée précédente"));
  });
  await v.pause(0.5);
  if (STOP <= 5) return;

  // ---- 6. Keep the risks in hand: the matrix, the provisions, the coverage
  const matrix = main.getByRole("figure").filter({ hasText: "Matrice des risques" }).first();
  const cover = region("Couverture des risques");
  await cut(async () => {
    await open(`${project}/revisions/${CUR}/risks`, matrix); await park();
    await v.caption("Maîtriser les risques", "Matrice · Provisions · Couverture");
  });
  await v.pause(0.7);
  await v.say("Les risques sont chiffrés, placés sur leur matrice et provisionnés. La couverture se lit d’un regard.", async () => {
    await v.pause(0.5);
    { const box = await matrix.boundingBox(); await v.point(box.x + box.width * 0.5, box.y + box.height * 0.5); }
    await v.pause(1.3);
    await v.aim(value(region("Provisions des risques retenus"), "Risques identifiés")); await v.pause(1.2);
    await v.aim(value(cover, "Écart de couverture"));
  });
  await v.pause(0.5);
  if (STOP <= 6) return;

  // ---- 7. Decide: the indicators of the Station, then the portfolio
  const costIndex = region("Indicateur de coûts (CPI)");
  await cut(async () => {
    await open(`${project}/revisions/${CUR}/indicators`, costIndex); await park(); await lift(330);
    await v.caption("Décider", "Indices de coût et de délai · Valeur acquise");
  });
  await v.pause(0.7);
  await v.say("Décidez : indices de coût et de délai, valeur acquise, projection à terminaison.", async () => {
    await v.aim(value(costIndex, "Indice de coût")); await v.pause(1.0);
    await v.scroll(720, 1.3); await v.pause(0.5);
    await v.aim(region("Courbes de valeur acquise").getByRole("figure").first());
  });
  await v.pause(0.4);
  const grid = main.getByRole("grid", { name: "Projets du portefeuille" });
  await v.signIn("isabelle.fontaine@acme.example");
  await cut(async () => {
    await open(`${v.FRONT}/portfolio/projects?as_of=${AS_OF}`, grid); await park();
    await v.caption("Décider", "Le portefeuille : toutes vos affaires", { bottom: 100 }); // lower: the list of projects stays visible, and the subtitle, a short one, passes on its right
  });
  await v.pause(0.5);
  await v.say("Et pour toutes vos affaires, le portefeuille.", async () => {
    await v.aim(grid.getByRole("row").filter({ hasText: STATION }).first().getByText(STATION)); await v.pause(1.0);
    await cut(async () => { await open(`${v.FRONT}/portfolio/cost-curve?as_of=${AS_OF}`, main.getByRole("figure").first()); await park(); });
    await v.pause(0.4);
    { const box = await main.getByRole("figure").first().boundingBox(); await v.point(box.x + box.width * 0.6, box.y + box.height * 0.5); }
  });
  await v.pause(1.0);
  if (STOP <= 7) return;

  // ---- 8. Ending and final card
  await v.offCamera(async () => { await v.caption(null); await p.goto("about:blank"); await p.setContent(ENDING); await p.waitForTimeout(600); });
  await v.pause(0.5);
  await v.say("Toute l’affaire, au même endroit. À jour, sans ressaisie.");
  await v.pause(0.3);
  await v.say("Découvrez la série en neuf vidéos, et demandez votre compte d’essai sur le site de Waterfall.");
  await v.pause(2.2);
}
