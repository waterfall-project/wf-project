// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 8 — The portfolio of projects: the seven pages of the « Portefeuille » group of the sidebar, read by a
// manager — the list and the value of the portfolio, the scope (states, period, date of computation), the
// aggregated workload, the performance, the cost structure, the risks, the S-curve, the health of the steering,
// then a project opened from the portfolio.
// Start: the state `demo-loaded`. The scenario writes nothing in the projects (the views of the portfolio allow
// no entry); display preferences of the account alone move (the widths of the columns of the list): the tuning
// passes replay without restoring the state; the final take starts from a restored one.
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v8-portfolio.mjs
//   1 list and value · 2 date of computation · 3 workload · 4 performance · 5 cost structure · 6 risks
//   7 S-curve · 8 health of the steering, opening a project, conclusion
const STOP = Number(process.env.STOP ?? 99);
const STATION = "Station de communication tactique";
const DRONE = "Calculateur de charge utile pour drone tactique";
const AS_OF = "2026-06-30"; // the past date we read the portfolio back at
const ROLE = "Ingénieur intégration et validation"; // the role overloaded in June 2026

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const title = main.getByRole("heading", { level: 1 }).first();
  const region = (name) => main.getByRole("region", { name, exact: true });
  const perimeter = region("Périmètre du portefeuille");
  const scope = main.getByText(/calculé au \d/).first(); // under the title: the scope the server retained
  const term = (block, name) => block.locator("dt").filter({ hasText: name }).first();
  const value = (block, name) => term(block, name).locator("xpath=following-sibling::dd[1]");
  const blur = () => p.evaluate(() => document.activeElement?.blur());
  // What the narration says of a figure is checked on screen: a gap is reported in the log of the take.
  const check = async (locator, wanted) => {
    const text = (await locator.innerText().catch(() => "?")).replace(/\s+/g, " ");
    if (!text.includes(wanted)) console.warn(`TO CHECK: « ${wanted} » expected, the screen says « ${text.slice(0, 160)} »`);
  };
  const bring = async (locator, top = 150, seconds = 1.6) => {
    // Two passes: the first measure may fall while a scroll is ending, and miss the target by 150 to 300 px.
    for (let pass = 0; pass < 2; pass++) {
      const box = await locator.boundingBox();
      if (!box) throw new Error("nothing to bring: the locator has no box on the page");
      const distance = Math.round(box.y - top);
      if (Math.abs(distance) <= 8) break;
      await v.scroll(distance, pass ? 0.4 : Math.max(0.5, Math.min(seconds, Math.abs(distance) / 500))); await p.waitForTimeout(450);
    }
  };
  // A native date field: click on the day, on the left, then type the digits.
  const date = async (label, digits) => {
    const box = await perimeter.getByLabel(label, { exact: true }).boundingBox();
    await v.point(box.x + 22, box.y + box.height / 2); await p.waitForTimeout(200);
    await p.mouse.down(); await p.waitForTimeout(70); await p.mouse.up(); await p.waitForTimeout(250);
    await p.keyboard.type(digits, { delay: 70 }); await p.waitForTimeout(250);
  };
  const apply = perimeter.getByRole("button", { name: "Appliquer" });
  // The scope is chosen page by page: off camera, the same date of computation is carried to the page that opens.
  const open = async (name, path, ready) => {
    await v.click(side(name), { after: 0.1 });
    await v.offCamera(async () => {
      await p.waitForURL(new RegExp(`/portfolio/${path}`)); await perimeter.waitFor({ timeout: 60_000 });
      await perimeter.getByLabel("Calculé au", { exact: true }).fill(AS_OF); await apply.click();
      await p.waitForURL(/as_of=2026-06-30/, { timeout: 60_000 }); await ready.waitFor({ timeout: 60_000 }); await v.settle(); await blur(); await p.waitForTimeout(600);
    });
  };
  // The cell of a table, by the text of its row.
  const line = (table, text) => table.getByRole("row").filter({ hasText: text }).first();

  const worth = region("Valeur du portefeuille");
  const grid = main.getByRole("grid", { name: "Projets du portefeuille" });
  const header = (name) => grid.getByRole("columnheader").filter({ hasText: name }).first();
  const column = (name) => header(name).evaluate((cell) => cell.cellIndex);
  const cell = async (project, name) => line(grid, project).locator("td,th").nth(await column(name));

  await v.signIn("isabelle.fontaine@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("Le portefeuille de projets", "Valeur du portefeuille, plan de charge agrégé, performance, structure des coûts, risques, courbe en S, santé du pilotage");
  await v.offCamera(async () => {
    // The workload keeps the horizon, the threshold and the node from one visit to the next: set back to their defaults.
    await p.goto(v.FRONT + "/portfolio/workload"); await perimeter.waitFor({ timeout: 90_000 }); await v.settle();
    for (const label of ["Nœud d’organisation et ses descendants", "Horizon"]) {
      const choice = perimeter.getByLabel(label, { exact: true });
      if ((await choice.inputValue()) !== "") { await choice.selectOption({ index: 0 }); await p.waitForTimeout(1500); await v.settle(); }
    }
    // The first reading of the current day computes the indicators of the projects: done off camera.
    await p.goto(v.FRONT + "/portfolio/projects"); await grid.waitFor({ timeout: 90_000 }); await v.settle();
    // The list overflows by 110 px at 1920: the columns of amounts are narrowed (a preference of the account).
    if ((await header("Dernière révision marquée").boundingBox()).x > 1640) {
      for (const [name, dx] of [["Devis courant", -52], ["Budget de référence", -22], ["Projection du chef de projet", -22], ["Probabilité de gain", -14]]) {
        const box = await grid.getByRole("separator", { name: `Largeur de la colonne ${name}` }).boundingBox();
        await p.mouse.move(box.x + box.width / 2, box.y + 12); await p.mouse.down(); await p.mouse.move(box.x + box.width / 2 + dx, box.y + 12, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(500);
      }
    }
    await p.mouse.move(960, 900); await blur(); await v.settle(); await p.waitForTimeout(1200);
  });

  // 1. The list of projects and the value of the portfolio, on the current day
  await v.aim(title);
  await v.say("Isabelle Fontaine est manager. Son rôle lui ouvre, dans la barre latérale, le groupe « Portefeuille » : sept pages, qui regardent tous les projets à la fois.", async () => {
    await v.pause(3.2); await v.aim(side("Portefeuille de projets"), { left: 60 }); await v.pause(1.4);
    await v.aim(side("Santé du pilotage"), { left: 60 });
  });
  await v.say("Ces vues consolident : rien ne s’y saisit. Elles agrègent les projets du périmètre, que le manager y contribue ou non.", async () => {
    await v.pause(1.6); await v.aim(perimeter.getByRole("heading"));
  });
  await v.say("Le périmètre retenu est rappelé sous le titre. Par défaut : les projets en cours, calculés au jour courant. Ici, un seul projet, la station de communication tactique.", async () => {
    await v.aim(scope); await v.pause(5.5); await v.aim(await cell(STATION, "Libellé"), { left: 120 });
  });
  await v.say("La valeur du portefeuille distingue ce qui est signé de ce qui ne l’est pas. Le carnet est la somme des budgets de référence des projets en cours : quatre millions cinq cent quarante-trois mille euros.", async () => {
    await v.aim(worth.getByRole("heading")); await v.pause(4); await v.aim(value(worth, "Carnet"));
  });
  await v.say("Le pipeline est la somme des devis des projets en chiffrage, brute, puis pondérée par leur probabilité de gain. Le jeu de démonstration n’a aucun projet en chiffrage : il reste à zéro.", async () => {
    await v.aim(value(worth, "Pipeline brut")); await v.pause(3.2); await v.aim(value(worth, "Pipeline pondéré"));
  });
  await check(worth, "Carnet 4 543 045,91 €"); await check(worth, "Pipeline brut 0,00 €");
  const states = perimeter.getByRole("button").first();
  await v.say("Le réalisé compte les projets terminés sur une période. Retenons aussi l’état « Terminé », du premier janvier 2025 au trente et un décembre 2026.", async () => {
    await v.aim(value(worth, "Réalisé")); await v.pause(2.2);
    await v.click(states, { after: 0.5 });
    await v.click(p.getByRole("group", { name: "États retenus" }).locator("label").filter({ hasText: "Terminé" }), { after: 0.3 });
    await p.waitForURL(/states=/); await v.settle(); await p.keyboard.press("Escape"); await p.waitForTimeout(300);
    await date("Du", "01012025"); await date("Au", "31122026");
    await v.click(apply, { after: 0.2 }); await p.waitForURL(/to=2026-12-31/); await line(grid, DRONE).waitFor({ timeout: 30_000 }); await v.settle(); await v.offCamera(blur);
  });
  await v.say("Le calculateur de charge utile pour drone, terminé en octobre 2026, entre dans la liste. Son coût réel fait le réalisé : deux millions cinq cent quatre-vingt-quinze mille euros.", async () => {
    await v.aim(await cell(DRONE, "État")); await v.pause(4.4); await v.aim(value(worth, "Réalisé"));
  });
  await v.say("Le taux de transformation est la part des offres sorties du chiffrage sur la période qui sont passées en cours : ici, cent pour cent.", async () => {
    await v.aim(value(worth, "Taux de transformation"));
  });
  await check(worth, "Réalisé 2 594 605,41 €"); await check(worth, "Taux de transformation 100 %"); await check(scope, "2 projets");
  await v.say("La liste donne, pour chaque projet, son budget de référence, la projection du chef de projet et son écart à la référence, les indices de coût et de délai avec leur zone, et la date de la dernière révision marquée.", async () => {
    await v.aim(header("Budget de référence")); await v.pause(1.6);
    await v.aim(header("Projection du chef de projet")); await v.pause(1.6);
    await v.aim(header("Écart à la référence")); await v.pause(1.4);
    await v.aim(header("Indice de coût")); await v.pause(1); await v.aim(header("Indice de délai")); await v.pause(1.8);
    await v.aim(header("Dernière révision marquée"));
  });
  if (STOP <= 1) return;

  // 2. The date of computation
  await v.say("Dernier réglage du périmètre : la date de calcul. Remontons au trente juin 2026.", async () => {
    await v.pause(2.4); await date("Calculé au", "30062026");
    await v.click(apply, { after: 0.2 }); await p.waitForURL(/as_of=2026-06-30/); await scope.filter({ hasText: "30 juin 2026" }).waitFor({ timeout: 30_000 }); await v.settle(); await v.offCamera(blur);
  });
  await v.say("À une date passée, chaque projet contribue par sa dernière révision marquée, ici la revue de juin, et selon l’état qu’il avait alors : le drone était encore en cours.", async () => {
    await v.aim(scope); await v.pause(3);
    await v.aim(await cell(STATION, "Dernière révision marquée"), { left: 30 }); await v.pause(3);
    await v.aim(await cell(DRONE, "État"));
  });
  await v.say("Le carnet réunit alors les deux budgets : sept millions cent quatre-vingt-trois mille euros.", async () => {
    await v.aim(value(worth, "Carnet"));
  });
  await check(worth, "Carnet 7 182 911,16 €"); await check(line(grid, STATION), "1 juin 2026"); await check(line(grid, DRONE), "En cours");
  await v.say("La liste se cherche, se filtre, par exemple par zone des indices, et se trie d’un clic sur un en-tête. Triée par indice de coût, elle place en tête le projet en alerte : la station, à zéro virgule soixante et onze, devant le drone, à un virgule zéro un.", async () => {
    await v.aim(main.getByRole("searchbox").first()); await v.pause(0.8);
    await v.aim(main.getByRole("button", { name: /^Filtres/ })); await v.pause(2.6);
    // The tooltip of the header opens under the pointer and takes the click: approached from the row below, in one move.
    const sort = await header("Indice de coût").getByRole("button").first().boundingBox();
    await v.point(sort.x + sort.width / 2, sort.y + 34); await p.waitForTimeout(150);
    await p.mouse.move(sort.x + sort.width / 2, sort.y + sort.height / 2, { steps: 4 }); await p.mouse.down(); await p.waitForTimeout(70); await p.mouse.up(); await p.waitForTimeout(700);
    // If the tooltip took the click all the same, the button is pressed in the page (the pointer is there, the ring showed).
    if (!/sort_by=cost_index/.test(p.url())) await header("Indice de coût").getByRole("button").first().evaluate((button) => button.click());
    // The sort is kept by the account: if it is not ascending after the click (tuning passes), it is asked by the address, off camera.
    await p.waitForURL(/sort_by=cost_index/, { timeout: 4000 }).catch(() => {});
    if (!/sort_by=cost_index&sort_order=asc/.test(p.url())) await v.offCamera(async () => { const to = new URL(p.url()); to.searchParams.set("sort_by", "cost_index"); to.searchParams.set("sort_order", "asc"); await p.goto(to.href); await grid.waitFor(); });
    await v.settle(); await v.offCamera(blur);
    await v.pause(2.6); await v.aim(await cell(STATION, "Indice de coût")); await v.pause(3.4);
    await v.aim(await cell(DRONE, "Indice de coût"));
  });
  await check(line(grid, STATION), "0,7068"); await check(line(grid, DRONE), "1,0149");
  if (STOP <= 2) return;

  // 3. The aggregated workload
  const loadFigure = main.getByRole("figure").first();
  const loads = region("Charge par rôle et par mois");
  await v.say("Deuxième page : le plan de charge agrégé. Le périmètre se règle page par page : nous y reportons la même date.", async () => {
    await open("Plan de charge agrégé", "workload", loads); await v.aim(scope);
  });
  const ticks = await loadFigure.locator("svg text").evaluateAll((all) => all.map((t) => { const r = t.getBoundingClientRect(); return { s: t.textContent.trim(), x: r.x + r.width / 2, y: r.y + r.height / 2 }; }));
  const tick = (s) => ticks.find((t) => t.s.replace(/\s/g, "") === s.replace(/\s/g, ""));
  await v.say("Les barres somment, mois par mois et rôle par rôle, la charge du reste à engager des projets en cours. En juin 2026 : deux mille huit cent quatre-vingt-huit heures, pour une capacité de quarante-deux mille heures par mois, tous rôles confondus.", async () => {
    await v.aim(loadFigure.getByText("Charge empilée par rôle et par mois").first()); await v.pause(5.2);
    await v.point(tick("2 888,10").x + 34, tick("2 888,10").y); await v.pause(4.2);
    await v.aim(loadFigure.getByText(/^Capacité du périmètre/), { left: 200 });
  });
  await check(loadFigure, "2 888,10"); await check(loadFigure, "42 185,00 h par mois");
  const role = line(loads, ROLE);
  await v.say("Le tableau donne, pour chaque rôle, sa capacité mensuelle et, pour chaque mois, sa charge et son taux de charge. L’ingénieur intégration et validation est à trois cent six pour cent en juin : mille trois cent quatre-vingt-quatorze heures, pour quatre cent cinquante-cinq de capacité. C’est une surcharge.", async () => {
    await bring(loads, 110, 1.4); await v.aim(loads.getByRole("columnheader").nth(1)); await v.pause(2.6);
    await bring(role, 520, 2); await v.aim(role.locator("td,th").nth(0), { left: 120 }); await v.pause(1.6);
    await v.aim(role.locator("td,th").nth(2)); await v.pause(5.5);
    await v.aim(role.locator("td,th").nth(1));
  });
  await check(role, "455,00 h"); await check(role, "1 394,40 h"); await check(role, "306,46 %");
  await v.say("À l’inverse, un mois sous le seuil de sous-charge est signalé lui aussi. Ce seuil, l’horizon, de six à vingt-quatre mois, et le nœud d’organisation se règlent dans le périmètre, et la page les conserve. « Exporter » produit le détail en fichier Excel.", async () => {
    await v.aim(role.locator("td,th").nth(4)); await v.pause(2.4);
    await v.scroll(-3000, 1.2); await p.waitForTimeout(300);
    await v.aim(perimeter.getByLabel("Seuil de sous-charge", { exact: true })); await v.pause(1.2);
    await v.aim(perimeter.getByLabel("Horizon", { exact: true })); await v.pause(2);
    await v.aim(perimeter.getByLabel("Nœud d’organisation et ses descendants", { exact: true })); await v.pause(3.6);
    await v.aim(main.getByRole("button", { name: /^Exporter\s*:/ }).first());
  });
  if (STOP <= 3) return;

  // 4. The performance of the portfolio
  const indices = region("Indices agrégés");
  const projections = region("Projections à terminaison");
  const zones = region("Répartition des projets par zone");
  const quarters = main.getByRole("figure").first();
  await v.say("Troisième page : la performance du portefeuille. Ce sont les indices d’un projet, agrégés. L’indice de coût vaut zéro virgule quatre-vingt-quatre, en vigilance : c’est la somme des valeurs acquises divisée par la somme des coûts réels, et non la moyenne des indices des deux projets.", async () => {
    await open("Performance du portefeuille", "performance", indices); await v.aim(title); await v.pause(3.4);
    await v.aim(value(indices, "Indice de coût")); await v.pause(1.8); await v.aim(indices.getByText("Vigilance", { exact: true }).first());
  });
  await check(indices, "Indice de coût 0,8422"); await check(indices, "-870 608,96 €"); await check(projections, "8 528 590,80 €");
  await v.say("Les écarts s’additionnent : l’écart de coût cumulé est de moins huit cent soixante et onze mille euros. Les trois projections à terminaison se lisent comme celles d’un projet, face au budget de référence agrégé.", async () => {
    await v.aim(value(indices, "Écart de coût")); await v.pause(4.6);
    await v.aim(projections.getByRole("heading")); await v.pause(2.4);
    await v.aim(line(projections, "Du chef de projet").getByRole("cell").first()); await v.pause(1.4);
    await v.aim(value(indices, "Budget de référence"));
  });
  await v.say("La répartition par zone compte les projets : pour l’indice de coût, un en zone nominale, un en alerte.", async () => {
    await bring(zones, 330, 1); await v.aim(zones.getByRole("row").nth(1).getByRole("cell").last()); await v.pause(2.4);
    await v.aim(zones.getByRole("row").nth(3).getByRole("cell").last());
  });
  await check(zones.getByRole("row").nth(1), "Nominal 1"); await check(zones.getByRole("row").nth(3), "Alerte 1");
  await v.say("L’évolution trimestrielle porte un point par trimestre, calculé aux dates passées. L’indice de coût agrégé tombe à zéro virgule soixante-quatorze fin 2025, puis remonte à zéro virgule quatre-vingt-quatre.", async () => {
    // The chart is the last block of the page: its table of values, unfolded, brings it up above the subtitles.
    await v.scroll(900, 1.2); await p.waitForTimeout(350);
    await v.click(quarters.locator("summary"), { after: 0.4 }); await v.scroll(600, 0.6); await p.waitForTimeout(450);
    const marks = await quarters.locator("svg text").evaluateAll((all) => all.map((t) => { const r = t.getBoundingClientRect(); return { s: t.textContent.trim(), x: r.x + r.width / 2, y: r.y + r.height / 2 }; }));
    const at = (s) => marks.find((m) => m.s.replace(/\s/g, "") === s.replace(/\s/g, ""));
    const y = (index) => at("0").y + (index * (at("1").y - at("0").y));
    await v.point(at("T3 2025").x, y(0.9256) + 12); await v.pause(3.6);
    await v.point(at("T4 2025").x, y(0.7433) + 12); await v.pause(3);
    await v.point(at("T1 2026").x, y(0.8419) + 12); await v.pause(0.6); await v.point(at("T2 2026").x, y(0.8422) + 12);
  });
  if (STOP <= 4) return;

  // 5. The cost structure
  const budget = region("Budget de référence par nature");
  const remaining = region("Reste à engager par nature");
  const labor = region("Main-d’œuvre par nœud d’organisation");
  await v.say("Quatrième page : la structure des coûts. Le budget de référence agrégé se ventile par nature : cinquante-deux pour cent de main-d’œuvre, trente-quatre pour cent d’achats d’équipements, douze pour cent de sous-traitance.", async () => {
    await open("Structure des coûts du portefeuille", "cost-structure", budget); await v.aim(budget.getByRole("heading")); await v.pause(4.6);
    await v.aim(line(budget, "Main-d").getByRole("cell").last()); await v.pause(2.2);
    await v.aim(line(budget, "Achats").getByRole("cell").last()); await v.pause(2.4);
    await v.aim(line(budget, "Sous-traitance").getByRole("cell").last());
  });
  await check(budget, "51,79 %"); await check(budget, "33,91 %"); await check(budget, "11,74 %"); await check(remaining, "232 971,92 €");
  await v.say("Même lecture sur le reste à engager, où figurent les provisions pour risques ; puis la main-d’œuvre, par nœud d’organisation. Le coût réel, lui, ne se ventile pas par nature : le progiciel de gestion ne fournit pas ce détail.", async () => {
    await v.aim(remaining.getByRole("heading")); await v.pause(1.6);
    await v.aim(line(remaining, "Provision pour risques").getByRole("cell").nth(1)); await v.pause(2);
    await v.scroll(200, 0.5); await v.aim(labor.getByRole("heading")); await v.pause(3.2);
    await v.aim(main.getByText(/^Le coût réel ne se ventile pas/), { left: 160 });
  });
  if (STOP <= 5) return;

  // 6. The risks of the portfolio
  const provisions = region("Provisions des risques");
  const coverage = region("Couverture des risques");
  const heaviest = region("Risques les plus lourds");
  const matrix = main.getByRole("figure").first();
  await v.say("Cinquième page : les risques. Les provisions des risques identifiés des deux projets totalisent deux cent trente-trois mille euros.", async () => {
    await open("Risques du portefeuille", "risks", provisions); await v.aim(title); await v.pause(1.8);
    await v.aim(value(provisions, "Provisions des risques identifiés"));
  });
  await v.say("La couverture agrégée part de la réserve de référence, et en retire ces provisions restantes et le coût des risques survenus : l’écart de couverture est de quatre cent quarante-deux mille euros.", async () => {
    await v.aim(value(coverage, "Réserve de référence")); await v.pause(3);
    await v.aim(value(coverage, "Provisions restantes")); await v.pause(1.8);
    await v.aim(value(coverage, "Coût des risques survenus")); await v.pause(2.2);
    await v.aim(value(coverage, "Écart de couverture"));
  });
  await check(provisions, "232 971,92 €"); await check(coverage, "878 728,96 €"); await check(coverage, "204 023,97 €"); await check(coverage, "441 733,07 €");
  await v.say("Les risques les plus lourds sont classés par provision, tous projets confondus, chacun avec son projet. La matrice, enfin, place les neuf risques identifiés selon leur probabilité et leur gravité.", async () => {
    await v.aim(heaviest.getByRole("row").nth(1).getByRole("cell").last()); await v.pause(2.6);
    await v.aim(line(heaviest, DRONE).getByRole("cell").nth(1), { left: 140 }); await v.pause(2);
    await bring(matrix, 230, 1.4); await v.aim(matrix.getByText("Matrice des risques").first());
  });
  if ((await heaviest.getByRole("row").count()) !== 10) console.warn("TO CHECK: the table of the heaviest risks does not have nine rows");
  if (STOP <= 6) return;

  // 7. The S-curve of the portfolio
  const curve = region("Courbe en S");
  await v.say("Sixième page : la courbe en S du portefeuille, somme des courbes des projets. Le budget de référence cumulé ; le coût réel, jusqu’à la date de calcul ; puis la projection des chefs de projet.", async () => {
    await open("Courbe en S du portefeuille", "cost-curve", curve); await v.aim(title); await v.pause(3.6);
    const fig = curve.getByRole("figure").first();
    const marks = await fig.locator("svg text").evaluateAll((all) => all.map((t) => { const r = t.getBoundingClientRect(); return { s: t.textContent.trim().replace(/\s/g, ""), x: r.x + r.width / 2, y: r.y + r.height / 2, left: r.x }; }));
    const at = (s) => marks.find((m) => m.s === s);
    const y = (amount) => at("0").y + (amount / 8_000_000) * (at("8000000").y - at("0").y);
    const x = (months) => at("mai2025").x + (months / 14) * (at("juil.2026").x - at("mai2025").x); // months since May 2025
    await v.point(x(10.97), y(4_301_299) + 12); await v.pause(2.2);
    await v.point(x(12.97), y(5_517_708) - 12); await v.pause(2.6);
    await v.point(x(17), y(6_960_752) - 12);
  });
  await v.say("« Lire en décaissements » décale chaque montant à sa date de paiement, et ajoute les décaissements de chaque mois : décaissé, puis à décaisser.", async () => {
    await v.click(curve.getByRole("link", { name: "Lire en décaissements" }), { after: 0.3 });
    await p.waitForURL(/payment_delays=true/); await main.getByText("Décaissements par mois").first().waitFor({ timeout: 30_000 }); await v.settle(); await v.offCamera(blur);
    await v.aim(main.getByText("Décaissements cumulés du portefeuille").first()); await v.pause(1.6);
    // The second chart is at the bottom of the page, under the subtitles: its table of values, unfolded, lets it come up.
    const monthly = main.getByRole("figure").filter({ hasText: "Décaissements par mois" }).first();
    await v.scroll(700, 0.9); await p.waitForTimeout(350);
    await v.click(monthly.locator("summary"), { after: 0.3 });
    await bring(main.getByText("Décaissements par mois").first(), 190, 1);
    await v.aim(monthly.getByRole("columnheader").nth(1)); await v.pause(0.8); await v.aim(monthly.getByRole("columnheader").nth(2));
  });
  if (STOP <= 7) return;

  // 8. The health of the steering, then opening a project
  const signals = region("Signaux de santé du pilotage");
  await v.say("Dernière page : la santé du pilotage. Les chiffres précédents valent ce que valent les revues qui les nourrissent : cette vue dit si le pilotage lui-même est tenu.", async () => {
    await open("Santé du pilotage", "pilot-health", signals); await v.aim(title); await v.pause(2); await v.aim(signals.getByRole("heading"));
  });
  await v.say("Au trente juin 2026, cinq signaux. Sur chaque projet, des risques qui n’ont pas été réexaminés d’une revue à la suivante, en vigilance. Et trois jalons contractuels dont la date de référence est dépassée, en alerte.", async () => {
    await v.aim(signals.getByRole("row").nth(1).getByRole("cell").nth(1), { left: 60 }); await v.pause(3.4);
    await v.aim(signals.getByRole("row").nth(4).getByRole("cell").nth(1), { left: 60 }); await v.pause(3.4);
    await v.aim(signals.getByRole("row").nth(2).getByRole("cell").nth(1), { left: 60 }); await v.pause(0.8);
    await v.aim(signals.getByRole("row").nth(3).getByRole("cell").nth(1), { left: 60 }); await v.pause(0.8);
    await v.aim(signals.getByRole("row").nth(5).getByRole("cell").nth(1), { left: 60 });
  });
  if ((await signals.getByRole("row").count()) !== 6) console.warn("TO CHECK: the health of the steering does not have five signals");
  await check(signals, "Risques non réexaminés"); await check(signals, "date de référence du 17 juin 2026");
  await v.say("Deux autres signaux sont prévus : une dernière revue trop ancienne, et l’absence d’import de coûts réels. Aucun des deux projets ne les déclenche.", async () => {
    await v.pause(2); await v.aim(signals.getByRole("columnheader").nth(1));
  });
  const link = signals.getByRole("row").nth(5).getByRole("link", { name: STATION });
  await v.say("Chaque signal, comme chaque ligne de la liste des projets, ouvre le projet concerné. Nous voici dans la station, avec son planning, ses risques et ses indicateurs.", async () => {
    await v.pause(1.6); await v.click(link, { after: 0.1 });
    await v.offCamera(async () => { await p.waitForURL(/\/projects\/.+\/planning/, { timeout: 60_000 }); await p.getByRole("treegrid", { name: "Grille de planning" }).waitFor({ timeout: 60_000 }); await v.settle(); await blur(); await p.waitForTimeout(800); });
    await v.pause(1); await v.aim(side("Gestion des risques"), { left: 60 }); await v.pause(1); await v.aim(side("Indicateurs projets"), { left: 60 });
  });
  await v.say("Valeur, charge, performance, structure des coûts, risques, courbe en S et santé du pilotage : le portefeuille de Waterfall consolide les projets sur un périmètre et à une date choisis, et ramène à chacun d’eux.", async () => {
    await v.pause(1); await v.aim(title);
  });
  await v.pause(1);
}
