// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 7 — Reading the indicators: the actual costs that feed them, the financial progress and the consumption
// of the budget, the projections at completion, the physical progress, the cost and schedule indices and their
// history, the earned value curves, the S-curve and the cash-outs, the milestone trend chart, then the reading by
// subproject and on a marked revision.
// Start: the state `demo-loaded`. The scenario writes nothing in the project (display preferences of the account
// alone may move): the tuning passes replay without restoring the state; the final take starts from a restored one.
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v7-indicators.mjs
//   1 actual costs · 2 progress, projections · 3 indices · 4 earned value · 5 S-curve · 6 milestone trend
//   7 subproject, marked revision, conclusion
import fs from "node:fs";
import path from "node:path";
import { home } from "../lib.mjs";

const PROJECT = "Station de communication tactique";
const STOP = Number(process.env.STOP ?? 99);
const SUBPROJECT = "DA.2511/SYS — Systèmes et architectures"; // the subproject we filter on
const REVIEW = "Revue de juillet 2026"; // the marked revision we read back
const MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
const D = (year, month, day) => Date.UTC(year, month - 1, day);

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const banner = p.getByRole("region", { name: "Contexte de lecture" });
  const title = main.getByRole("heading", { level: 1 }).first();
  const region = (name) => main.getByRole("region", { name, exact: true });
  const figure = (name) => main.getByRole("figure").filter({ hasText: name }).first();
  // A figure of a block: its label (dt) and its value (dd).
  const term = (block, name) => block.locator("dt").filter({ hasText: name }).first();
  const value = (block, name) => term(block, name).locator("xpath=following-sibling::dd[1]");
  const blur = () => p.evaluate(() => document.activeElement?.blur());
  // What the narration says of a figure is checked on screen: a gap is reported in the log of the take.
  const check = async (locator, wanted) => {
    const text = (await locator.innerText().catch(() => "?")).replace(/\s+/g, " ");
    if (!text.includes(wanted)) console.warn(`TO CHECK: « ${wanted} » expected, the screen says « ${text.slice(0, 120)} »`);
  };
  // The page scrolled until the top of the target is at the ordinate asked for (the pointer stays where it is).
  const bring = async (locator, top = 150, seconds = 1.6) => {
    const box = await locator.boundingBox();
    if (!box) throw new Error("nothing to bring: the locator has no box on the page");
    const distance = Math.round(box.y - top);
    if (Math.abs(distance) > 8) { await v.scroll(distance, Math.max(0.5, Math.min(seconds, Math.abs(distance) / 500))); await p.waitForTimeout(350); }
  };
  // The axes of a chart, read from its ticks: the abscissa of a date, the ordinate of a value (or of a date).
  const axes = async (fig) => {
    const ticks = await fig.locator("svg text").evaluateAll((all) => all.map((t) => { const r = t.getBoundingClientRect(); return { s: t.textContent.trim(), cx: r.x + r.width / 2, cy: r.y + r.height / 2, right: r.right }; }));
    const date = (s) => { const m = s.match(/^(\S+)\s(\d{4})$/); const i = m ? MONTHS.indexOf(m[1]) : -1; return i < 0 ? null : Date.UTC(Number(m[2]), i, 1); };
    const number = (s) => (/^\d[\d\s,]*$/.test(s) ? Number(s.replace(/\s/g, "").replace(",", ".")) : null);
    const read = (s) => number(s) ?? date(s);
    const bottom = Math.max(...ticks.filter((t) => date(t.s) !== null).map((t) => t.cy));
    const xs = ticks.filter((t) => date(t.s) !== null && Math.abs(t.cy - bottom) < 3).map((t) => [date(t.s), t.cx]).sort((a, b) => a[0] - b[0]);
    const scale = ticks.filter((t) => read(t.s) !== null && Math.abs(t.cy - bottom) >= 3);
    const left = Math.min(...scale.map((t) => t.right));
    const ys = scale.filter((t) => Math.abs(t.right - left) < 3).map((t) => [read(t.s), t.cy]).sort((a, b) => a[0] - b[0]);
    if (xs.length < 2 || ys.length < 2) throw new Error("the axes of the chart cannot be read from its ticks");
    const line = (points) => { const [a, b] = [points[0], points.at(-1)]; return (at) => a[1] + ((at - a[0]) * (b[1] - a[1])) / (b[0] - a[0]); };
    return { x: line(xs), y: line(ys) };
  };

  const costIndex = region("Indicateur de coûts (CPI)");
  const scheduleIndex = region("Indicateur de délais (SPI)");
  const earned = region("Courbes de valeur acquise");
  const cumulative = region("Coûts cumulés");
  const milestones = region("Suivi des jalons");
  // The loading of a page (an empty screen of one to two seconds) is cut out of the film.
  const toIndicators = async () => { await v.click(side("Indicateurs projets"), { after: 0.1 }); await v.offCamera(async () => { await p.waitForURL(/\/indicators/); await costIndex.waitFor({ timeout: 60_000 }); await v.settle(); }); };

  await v.signIn("mathieu.lacroix@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("L’analyse des indicateurs", "Coûts réels, avancement, projections, indices de coût et de délai, valeur acquise, courbe en S, diagramme temps/temps");
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(PROJECT).first().click(); await p.waitForURL(/\/planning/); await v.settle();
    // The indicators of the current day are computed at their first reading: done off camera.
    await side("Indicateurs projets").click(); await p.waitForURL(/\/indicators/); await costIndex.waitFor({ timeout: 90_000 }); await v.settle();
    await side("Coûts réels").click(); await p.waitForURL(/\/actual-costs/); await main.getByRole("grid").first().waitFor({ timeout: 60_000 }); await v.settle();
    const filters = main.getByRole("button", { name: "Filtres" }).nth(1);
    if ((await filters.getAttribute("aria-expanded")) === "true") { await filters.click(); await p.waitForTimeout(400); }
    await blur(); await p.waitForTimeout(1200);
  });

  // 1. The actual costs
  const totals = region("Totaux des lignes retenues");
  const journal = region("Journal des imports");
  const lines = main.getByRole("grid").nth(1);
  await v.aim(title);
  await v.say("La station de communication tactique est en cours de réalisation. Ses indicateurs comparent ce qui était prévu, ce qui est fait, et ce que cela a coûté. Ce dernier terme vient de la page « Coûts réels ».", async () => {
    await v.pause(7.5); await v.aim(value(totals, "Périmètre suivi"));
  });
  await v.say("Les coûts réels ne se saisissent pas dans Waterfall : ils sont importés, depuis le progiciel de gestion de l’entreprise. Le journal en garde la trace : vingt imports, le dernier le sept décembre.", async () => {
    await v.pause(1.5); await v.aim(journal.getByRole("heading")); await v.pause(4.5);
    await v.aim(journal.getByText("20 imports")); await v.pause(1.6);
    await v.aim(value(totals, "Dernier import"));
  });
  const sample = lines.getByRole("row").nth(2);
  const pane = main.getByText(/^Ligne 1100000622/).first();
  await v.say("Chaque ligne porte un numéro de pièce, une date de pièce, un montant, et le sous-projet auquel elle est imputée.", async () => {
    await v.aim(sample.getByRole("gridcell").nth(0), { left: 30 }); await v.pause(1.2);
    await v.aim(sample.getByRole("gridcell").nth(2)); await v.pause(0.9);
    await v.aim(sample.getByRole("gridcell").nth(3)); await v.pause(0.9);
    await v.aim(sample.getByRole("gridcell").nth(4));
  });
  await v.say("Une ligne peut être exclue du périmètre suivi, avec son motif : elle reste consultable, mais n’entre plus dans aucun indicateur.", async () => {
    await v.click(sample.getByRole("link").first()); await pane.waitFor(); await v.settle();
    await v.aim(main.getByRole("button", { name: "Exclure du périmètre suivi" }));
  });
  await v.say("Le total du périmètre suivi, quatre millions quatre cent trente-trois mille euros, est le coût réel que lisent les indicateurs.", async () => {
    await v.click(main.getByRole("button", { name: "Fermer la ligne" }).or(main.getByRole("link", { name: "Fermer la ligne" })).first(), { after: 0.4 });
    await v.aim(value(totals, "Périmètre suivi"));
  });
  await check(totals, "4 433 215,87 €");
  if (STOP <= 1) return;

  // 2. Financial progress, consumption of the budget, projections, physical progress
  const financial = region("Avancement financier");
  const projections = region("Projection à terminaison");
  const physical = region("Avancement physique");
  const projection = (name) => projections.getByRole("row").filter({ has: p.getByRole("rowheader", { name, exact: true }) }).first();
  await v.say("Ouvrons « Indicateurs projets ». Ils se calculent au jour courant, sur la révision en cours.", async () => {
    await toIndicators(); await v.aim(financial.getByText(/^Calculé le/));
  });
  await v.say("L’avancement financier rapporte le coût réel à ce que le projet aura coûté à la fin, c’est-à-dire le coût réel plus le reste à engager : près de quatre-vingt-onze pour cent.", async () => {
    await v.aim(value(financial, "Avancement financier")); await v.pause(1.6);
    await v.aim(value(financial, "Coût réel")); await v.pause(3.2);
    await v.aim(value(financial, "Reste à engager")); await v.pause(1.6);
    await v.aim(value(financial, "Avancement financier"));
  });
  await v.say("La consommation du budget rapporte le même coût réel au budget de référence : quatre-vingt-dix-sept virgule six pour cent. Un budget qui se consomme plus vite que la dépense n’avance annonce un dépassement.", async () => {
    await v.aim(value(financial, "Consommation du budget")); await v.pause(2.6);
    await v.aim(value(financial, "Budget de référence")); await v.pause(2.6);
    await v.aim(value(financial, "Consommation du budget"));
  });
  await v.say("La projection à terminaison le chiffre, selon trois hypothèses. Au budget : le reste coûtera ce qui était prévu. Du chef de projet : le coût réel plus le reste à engager, soit quatre millions huit cent soixante-dix-neuf mille euros, trois cent trente-six mille au-dessus du budget. Au rythme constaté : le budget divisé par l’indice de coût.", async () => {
    await v.aim(projections.getByRole("heading")); await v.pause(3.4);
    await v.aim(projection("Au budget").getByRole("cell").first()); await v.pause(3.6);
    await v.aim(projection("Du chef de projet").getByRole("cell").first()); await v.pause(5.4);
    await v.aim(projection("Du chef de projet").getByRole("cell").nth(1)); await v.pause(2.6);
    await v.aim(value(projections, "Projection au rythme constaté"));
  });
  await v.say("L’avancement physique dit quelle part du travail promis est faite. Il repose sur la valeur acquise : la somme des montants budgétés des tâches terminées. Ici, quatre millions deux cent vingt mille euros, soit près de quatre-vingt-treize pour cent du budget.", async () => {
    await v.aim(value(physical, "Avancement physique")); await v.pause(4.2);
    await v.aim(value(physical, "Valeur acquise")); await v.pause(7);
    await v.aim(value(physical, "Avancement physique"));
  });
  await check(financial, "90,86 %"); await check(financial, "97,58 %"); await check(projections, "4 879 065,39 € 336 019,48 €"); await check(physical, "92,89 %"); await check(physical, "4 220 145,99 €");
  if (STOP <= 2) return;

  // 3. The cost and schedule indices, and their history
  const costFigure = figure("Évolution de l’indice de coût");
  const scheduleFigure = figure("Évolution de l’indice de délai");
  await v.say("L’indice de coût divise la valeur acquise par le coût réel : zéro virgule quatre-vingt-quinze. En dessous de un, le travail fait a coûté plus que promis : l’écart de coût est de moins deux cent treize mille euros.", async () => {
    await bring(costIndex, 130);
    await v.aim(value(costIndex, "Indice de coût")); await v.pause(1);
    await v.aim(value(costIndex, "Valeur acquise")); await v.pause(1.2);
    await v.aim(value(costIndex, "Coût réel")); await v.pause(1.2);
    await v.aim(value(costIndex, "Indice de coût")); await v.pause(4.6);
    await v.aim(value(costIndex, "Écart de coût"));
  });
  await v.say("L’indice de délai divise la même valeur acquise par la valeur planifiée : ce qui aurait dû être fait à cette date. Il vaut zéro virgule quatre-vingt-dix-neuf.", async () => {
    await v.aim(value(scheduleIndex, "Valeur acquise")); await v.pause(2.2);
    await v.aim(value(scheduleIndex, "Valeur planifiée")); await v.pause(3.4);
    await v.aim(value(scheduleIndex, "Indice de délai"));
  });
  await check(costIndex, "Indice de coût 0,9519"); await check(costIndex, "-213 069,88 €"); await check(scheduleIndex, "Indice de délai 0,99");
  let a = await axes(costFigure);
  await v.say("Chaque indice est rangé dans une zone : nominal, vigilance sous zéro virgule neuf, alerte sous zéro virgule huit. Les deux seuils sont tracés sur les courbes d’évolution, qui portent un point par fin de mois.", async () => {
    await v.aim(costIndex.getByText("Nominal", { exact: true }).first()); await v.pause(3.2);
    await v.point(a.x(D(2025, 5, 10)), a.y(0.9)); await v.pause(1.6);
    await v.point(a.x(D(2025, 5, 10)), a.y(0.8)); await v.pause(2.4);
    await v.point(a.x(D(2025, 8, 31)), a.y(0.9515) - 12);
  });
  await v.say("Les traits verticaux numérotés sont les vingt révisions marquées depuis juin 2025.", async () => {
    await v.point(a.x(D(2025, 6, 2)), a.y(0.05)); await v.pause(0.8);
    await v.point(a.x(D(2026, 12, 7)), a.y(0.05));
  });
  await v.say("L’indice de coût passe en alerte en mars 2026, tombe à zéro virgule cinquante-huit en juin, puis revient en zone nominale en octobre.", async () => {
    await v.point(a.x(D(2026, 3, 31)), a.y(0.6785) + 10); await v.pause(2.6);
    await v.point(a.x(D(2026, 6, 30)), a.y(0.5821) + 10); await v.pause(2.6);
    await v.point(a.x(D(2026, 10, 31)), a.y(0.952) + 10);
  });
  a = await axes(scheduleFigure);
  await v.say("L’indice de délai, lui, décroche en juin 2026, à zéro virgule soixante-seize, et repasse au-dessus de un dès juillet.", async () => {
    await v.point(a.x(D(2026, 6, 30)), a.y(0.7596) + 10); await v.pause(4.4);
    await v.point(a.x(D(2026, 7, 31)), a.y(1.0014) + 10);
  });
  const marks = costIndex.getByRole("table").nth(1);
  const mark = marks.getByRole("row").filter({ hasText: REVIEW });
  await v.say("« Valeurs du graphique » donne les mêmes points en table, puis l’indice que chaque révision a conservé à son marquage : zéro virgule soixante et un pour la revue de juillet 2026.", async () => {
    await v.click(costIndex.locator("summary"), { after: 0.5 });
    await bring(costIndex.locator("details"), 110, 1); await v.pause(1.2);
    await bring(mark, 560, 2.2);
    await v.aim(mark.getByRole("cell").nth(1)); await v.pause(1.2);
    await v.aim(mark.getByRole("cell").nth(3));
  });
  await check(mark, "0,6053");
  if (STOP <= 3) return;

  // 4. The earned value curves
  const earnedFigure = figure("Valeur planifiée, valeur acquise et coût réel");
  const hover = async (axis, date, label) => {
    await v.point(axis.x(date), axis.y(2_400_000));
    await p.locator("div").filter({ hasText: new RegExp(`^${label}`) }).last().waitFor({ timeout: 4000 }).catch(() => console.warn(`TO CHECK: no tooltip « ${label} »`));
  };
  await v.say("Les courbes de valeur acquise expliquent ces mouvements. Elles cumulent, mois par mois, la valeur planifiée, la valeur acquise et le coût réel.", async () => {
    await bring(earned, 120, 2.4);
    await v.aim(earnedFigure.getByText("Valeur planifiée").first()); await v.pause(1.3);
    await v.aim(earnedFigure.getByText("Valeur acquise").first()); await v.pause(1.1);
    await v.aim(earnedFigure.getByText("Coût réel").first());
  });
  a = await axes(earnedFigure);
  await v.say("Survolons juin 2026. La valeur acquise, deux millions trois cent trente-huit mille euros, est sous la valeur planifiée, trois millions soixante-dix-huit mille : c’est un retard. Elle est aussi sous le coût réel, quatre millions dix-sept mille : c’est un dépassement.", async () => {
    await hover(a, D(2026, 6, 30), "juin 2026");
  });
  await check(earnedFigure.locator("xpath=.."), "juin 2026");
  await v.say("En juillet, la valeur acquise monte d’un coup à trois millions deux cent soixante-huit mille euros, et rejoint la valeur planifiée. Elle s’acquiert par marches, tâche par tâche, à la date de terminaison : une tâche presque finie ne compte pas encore.", async () => {
    await v.pause(0.8); await hover(a, D(2026, 7, 31), "juillet 2026");
  });
  await v.say("L’écart vertical avec le coût réel est l’écart de coût ; avec la valeur planifiée, l’écart de délai. La valeur planifiée, elle, se prolonge jusqu’à la fin de la référence, en janvier 2029, où elle atteint le budget.", async () => {
    await v.pause(6.5); await v.point(a.x(D(2029, 1, 31)), a.y(4_543_046) - 6);
  });
  if (STOP <= 4) return;

  // 5. The S-curve and the cash-outs
  const curve = cumulative.getByRole("figure").first();
  await v.say("La courbe en S ne parle que d’argent dans le temps : le budget de référence cumulé, le coût réel, puis, à partir de la date de calcul, la projection du chef de projet.", async () => {
    await bring(cumulative, 120, 2);
    a = await axes(curve);
    await v.point(a.x(D(2026, 3, 31)), a.y(2_065_819) + 8); await v.pause(2.4);
    await v.point(a.x(D(2026, 6, 30)), a.y(4_017_021) - 8); await v.pause(1.6);
    await v.point(a.x(D(2027, 3, 31)), a.y(4_790_313) - 8); await v.pause(1);
    await v.point(a.x(D(2029, 1, 31)), a.y(4_879_065) - 8);
  });
  await v.say("« Décaler des délais de paiement » déplace chaque montant à sa date de paiement : la courbe devient celle des décaissements.", async () => {
    await v.click(cumulative.getByRole("link", { name: "Décaler des délais de paiement" }), { after: 0.3 });
    await p.waitForURL(/payment_delays=true/); await cumulative.getByText("Décaissements", { exact: true }).first().waitFor({ timeout: 30_000 }); await v.settle();
    await bring(cumulative, 120, 0.6);
    await v.aim(cumulative.getByText("Décaissements", { exact: true }).first());
  });
  const steps = cumulative.getByRole("table").filter({ hasText: "Montant de la marche" }).first();
  const cashOut = cumulative.getByRole("table").filter({ hasText: "À décaisser" }).first();
  await v.say("La table des valeurs se termine par les marches du budget de référence — ici, l’avenant de novembre 2025 — et par les décaissements de chaque mois : décaissé, puis à décaisser.", async () => {
    await v.click(cumulative.locator("summary"), { after: 0.4 });
    for (let i = 0; i < 12; i++) { const box = await steps.boundingBox(); if (box && box.y < 400) break; await v.scroll(Math.min(1400, Math.max(200, (box?.y ?? 1800) - 300)), 0.45); }
    await p.waitForTimeout(300);
    await v.aim(steps.getByRole("row").nth(1).getByRole("cell").nth(1)); await v.pause(2.2);
    await v.aim(cashOut.getByRole("columnheader").nth(1)); await v.pause(1);
    await v.aim(cashOut.getByRole("columnheader").nth(2));
  });
  await check(steps, "30 nov. 2025");
  if (STOP <= 5) return;

  // 6. The milestone trend chart
  const diagram = milestones.getByRole("figure").first();
  const file = path.join(home("work"), "v7-milestone-trend.png");
  await v.say("Dernier graphique : le suivi des jalons, ou diagramme temps/temps. Chaque graphique s’exporte en image : exportons celui-ci, pour le lire à l’aise.", async () => {
    for (let i = 0; i < 12; i++) { const box = await milestones.boundingBox(); if (box && box.y < 500) break; await v.scroll(Math.min(1400, Math.max(200, (box?.y ?? 1800) - 300)), 0.45); }
    await bring(milestones, 330, 0.8);
    await v.aim(milestones.getByText("Diagramme temps/temps").first()); await v.pause(2.6);
    const download = p.waitForEvent("download", { timeout: 30_000 });
    await v.click(diagram.getByRole("button", { name: "Exporter en PNG" }), { after: 0.3 });
    await (await download).saveAs(file);
    await v.offCamera(blur);
    await v.pause(1.2);
    await v.illustration(`<div style="font-size:19px;color:#4a5a72;margin:-12px 0 10px">Image exportée par Waterfall : suivi-des-jalons-DA.2511.png</div><img id="__export" src="data:image/png;base64,${fs.readFileSync(file).toString("base64")}" style="display:block;width:100%;border-radius:6px">`, { width: 1500 });
  });
  // In the exported image (2560 × 1440): the ticks « mai 2025 » and « janv. 2027 » on the abscissa, « mai 2025 » and « mai 2027 » on the ordinate.
  const image = await p.locator("#__export").boundingBox();
  const k = image.width / 2560;
  const X = (date) => image.x + k * (190 + ((date - D(2025, 5, 1)) / (D(2027, 1, 1) - D(2025, 5, 1))) * 2082);
  const Y = (date) => image.y + k * (1375 - ((date - D(2025, 5, 1)) / (D(2027, 5, 1) - D(2025, 5, 1))) * 1185);
  const at = (review, forecast, dy = 9) => v.point(X(review), Y(forecast) + dy);
  const spot = (x, y) => v.point(image.x + k * x, image.y + k * y);
  await v.say("L’image porte le nom du projet, la révision et la date du calcul. En abscisse, la date de chaque révision marquée ; en ordonnée, la date qu’elle prévoyait pour chaque jalon.", async () => {
    await spot(900, 70); await v.pause(1.2); await spot(420, 122); await v.pause(2.4);
    await spot(300, 1385); await v.pause(0.3); await spot(2190, 1385); await v.pause(1.4);
    await spot(205, 1300); await v.pause(0.3); await spot(205, 250);
  });
  await v.say("Un jalon dont la date ne bouge pas trace une horizontale. Un jalon qui glisse monte. Quand il est franchi, sa courbe touche la diagonale des dates égales, et s’arrête.", async () => {
    await at(D(2025, 6, 2), D(2026, 9, 11)); await v.pause(0.4); await at(D(2025, 8, 4), D(2026, 9, 11)); await v.pause(2.2);
    await at(D(2025, 12, 1), D(2026, 9, 30)); await v.pause(0.3); await at(D(2026, 1, 5), D(2026, 10, 21)); await v.pause(2.2);
    await at(D(2026, 9, 15), D(2026, 9, 15));
  });
  await v.say("La revue de conception détaillée, en vert, était prévue en janvier 2026 lors des premières revues. Elle a glissé de revue en revue jusqu’au vingt-cinq mars, où elle a été tenue.", async () => {
    await at(D(2025, 6, 2), D(2026, 1, 23)); await v.pause(0.5); await at(D(2025, 8, 4), D(2026, 1, 23)); await v.pause(3.6);
    await at(D(2025, 10, 6), D(2026, 2, 11)); await v.pause(0.5); await at(D(2025, 12, 1), D(2026, 2, 25)); await v.pause(0.5); await at(D(2026, 1, 5), D(2026, 3, 25)); await v.pause(1.2);
    await at(D(2026, 3, 25), D(2026, 3, 25));
  });
  await v.say("La recette, tout en haut, saute de décembre 2026 à mars 2027 à la révision de l’avenant, en novembre 2025. Depuis avril 2026, sa courbe redescend : la date prévue se rapproche, jusqu’au onze février 2027.", async () => {
    await at(D(2025, 11, 3), D(2026, 12, 9)); await v.pause(2.6);
    await at(D(2025, 11, 20), D(2027, 3, 10)); await v.pause(4.4);
    await at(D(2026, 3, 2), D(2027, 3, 31)); await v.pause(0.4); await at(D(2026, 4, 6), D(2027, 3, 4)); await v.pause(0.5);
    await at(D(2026, 7, 6), D(2027, 2, 23)); await v.pause(0.5); await at(D(2026, 12, 7), D(2027, 2, 11));
  });
  await v.endIllustration();
  if (STOP <= 6) return;

  // 7. By subproject, then on a marked revision
  const filters = main.getByRole("button", { name: "Filtres" }).nth(1);
  await v.say("Tous ces indicateurs, hormis les jalons, se calculent aussi par sous-projet. Le filtre se pose, par exemple, dans les coûts réels : choisissons « Systèmes et architectures ».", async () => {
    await v.click(side("Coûts réels"), { after: 0.1 });
    await v.offCamera(async () => { await p.waitForURL(/\/actual-costs/); await main.getByRole("grid").first().waitFor({ timeout: 60_000 }); await v.settle(); });
    if ((await filters.getAttribute("aria-expanded")) !== "true") await v.click(filters, { after: 0.5 });
    const choice = main.getByRole("combobox", { name: "Sous-projet" }); await v.aim(choice); await v.pause(0.5);
    await choice.selectOption({ label: SUBPROJECT }); await p.waitForURL(/subproject_id=/); await v.settle();
    await v.aim(value(totals, "Périmètre suivi"));
  });
  await check(totals, "604 526,84 €");
  const chip = banner.getByRole("list", { name: "Filtres actifs" });
  await v.say("Le bandeau garde le filtre, et les indicateurs le suivent. Ce sous-projet a acquis toute sa valeur, avec un indice de coût de zéro virgule quatre-vingt-deux, en vigilance : cent onze mille euros d’écart, plus de la moitié de l’écart du projet.", async () => {
    await toIndicators();
    await v.aim(chip.getByRole("listitem").first(), { left: 120 }); await v.pause(1.6);
    await v.aim(value(physical, "Avancement physique")); await v.pause(1.8);
    await bring(costIndex, 130);
    await v.aim(value(costIndex, "Indice de coût")); await v.pause(2); await v.aim(costIndex.getByText("Vigilance", { exact: true }).first()); await v.pause(1.4);
    await v.aim(value(costIndex, "Écart de coût"));
  });
  await check(costIndex, "Indice de coût 0,8158"); await check(costIndex, "-111 362,52 €"); await check(physical, "100 %");
  const choose = banner.getByRole("button", { name: /^Changer de révision/ });
  await v.say("Levons le filtre. Le bandeau permet enfin de relire une révision marquée : la revue de juillet 2026.", async () => {
    await v.click(chip.getByRole("link", { name: /^Lever le filtre/ }), { after: 0.3 });
    await p.waitForURL((u) => !u.search.includes("subproject_id")); await v.settle(); await v.offCamera(blur);
    await v.click(choose, { after: 0.5 });
    await v.click(p.getByRole("menu").getByText(REVIEW, { exact: true }), { after: 0.3 });
    await p.waitForURL((u) => !u.pathname.includes("5d4ef4f3") && u.pathname.includes("/indicators"), { timeout: 30_000 }).catch(() => {});
    await banner.getByText("lecture seule").waitFor({ timeout: 30_000 }); await costIndex.waitFor({ timeout: 60_000 }); await v.settle(); await v.offCamera(blur);
  });
  await v.say("Ses indicateurs sont ceux que le marquage a conservés : calculés le six juillet 2026, avec un indice de coût de zéro virgule soixante et un, en alerte.", async () => {
    await v.aim(financial.getByText(/^Calculé le/)); await v.pause(2);
    await bring(costIndex, 200);
    await v.aim(value(costIndex, "Indice de coût")); await v.pause(1.6);
    await v.aim(costIndex.getByText("Alerte", { exact: true }).first());
  });
  await check(costIndex, "Indice de coût 0,6053"); await check(financial, "6 juil. 2026");
  await v.say("Coûts réels, avancement, projections, indices, courbes et jalons : dans Waterfall, les indicateurs se lisent au jour courant, par sous-projet, et sur chaque révision marquée.", async () => {
    await v.pause(1); await v.aim(title);
  });
  await v.pause(1);
}
