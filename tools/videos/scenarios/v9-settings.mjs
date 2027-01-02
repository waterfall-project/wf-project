// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 9 — The settings of the application: the five pages of the « Paramètres applicatifs » group (costs,
// resources, risks, indicators, actual costs), read and modified by a manager, and what each setting becomes in a
// project: an hourly rate corrected then proposed to the revision in progress of the Station (« Appliquer la mise à
// jour des taux »), the headcount of a role and its capacity in the aggregated workload, the vigilance threshold of
// the cost index and the zone of the index of the Station, the bounds of the risk matrix; last, « Paramètres de projets ».
// Start: the state `demo-loaded`, restored before each take (the scenario writes in the reference data and in the Station).
// Off camera, before the title: mathieu.lacroix marks « Revue de janvier 2027 » and opens the next revision — the
// first of 2027, hence the one the update of the rates is proposed to (WF-REV-0060).
// To tune it: FAST=1 STOP=n FROM=n node engine.mjs scenarios/v9-settings.mjs
//   1 costs and rates · 2 the update of the rates in the Station · 3 resources and workload
//   4 risks, indicators, actual costs · 5 the Station read back by the manager, project settings, conclusion
const STOP = Number(process.env.STOP ?? 99);
const FROM = Number(process.env.FROM ?? 1);
const STATION = "Station de communication tactique";
const MANAGER = "isabelle.fontaine@acme.example";
const LEADER = "mathieu.lacroix@acme.example";
const REVIEW = "Revue de janvier 2027";
const ACTIVITY = "DA · Défense et Aéronautique";
const ROLE = "Ingénieur qualité projet";
// The figures the narration says, checked on screen during the take (`check`).
const RATE_BEFORE = "138,50 €", RATE_AFTER = "140,00 €", RATE_KEPT = "136,81 €";
const REMAINING_BEFORE = "446 724,62 €", REMAINING_AFTER = "449 423,40 €";

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const bar = p.getByRole("complementary");
  const side = (name) => bar.getByRole("link", { name, exact: true }).first();
  const group = (name) => bar.getByRole("button", { name, exact: true });
  const title = main.getByRole("heading", { level: 1 }).first();
  const region = (name) => main.getByRole("region", { name, exact: true });
  const grid = (name) => main.getByRole("grid", { name, exact: true });
  const term = (block, name) => block.locator("dt").filter({ hasText: name }).first();
  const value = (block, name) => term(block, name).locator("xpath=following-sibling::dd[1]");
  const line = (table, text) => table.getByRole("row").filter({ hasText: text }).first();
  const blur = () => p.evaluate(() => document.activeElement?.blur());
  const check = async (locator, wanted) => {
    const text = (await locator.innerText().catch(() => "?")).replace(/\s+/g, " ");
    if (!text.includes(wanted)) console.warn(`TO CHECK: « ${wanted} » expected, the screen says « ${text.slice(0, 200)} »`);
  };
  const bring = async (locator, top = 150, seconds = 1.6) => {
    for (let pass = 0; pass < 2; pass++) {
      const box = await locator.boundingBox();
      if (!box) throw new Error("nothing to bring: the locator has no box on the page");
      const distance = Math.round(box.y - top);
      if (Math.abs(distance) <= 8) break;
      await v.scroll(distance, pass ? 0.4 : Math.max(0.5, Math.min(seconds, Math.abs(distance) / 500))); await p.waitForTimeout(450);
    }
  };
  // The notices of the background tasks that ended are closed, without moving the pointer.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.evaluate((button) => button.click()).catch(() => {}); await p.waitForTimeout(300);
    }
  };
  // A link of the sidebar: the click is filmed, the loading cut out.
  const go = async (link, url, ready) => {
    await v.click(link, { after: 0.1 });
    await v.offCamera(async () => { await p.waitForURL(url, { timeout: 60_000 }); await ready.waitFor({ timeout: 90_000 }); await v.settle(); await blur(); await p.waitForTimeout(600); });
  };
  const unfold = async (name) => { if ((await group(name).getAttribute("aria-expanded")) !== "true") await v.click(group(name), { after: 0.5 }); };
  // Off camera: the Station opened from the list of projects, then one of its pages by the sidebar (the revision read follows).
  const enter = async (link, ready) => {
    await p.goto(v.FRONT + "/"); await main.getByText(STATION).first().click(); await p.waitForURL(/\/projects\/[^/]+\//, { timeout: 90_000 }); await v.settle();
    await side(link).click(); await ready.waitFor({ timeout: 120_000 }); await v.settle();
  };
  let account = null;
  const as = async (mail) => { if (account !== mail) { await v.signIn(mail); account = mail; } };

  const cmds = main.getByRole("region", { name: "Commandes" });
  const history = main.getByRole("table", { name: "Historique des révisions" });
  const update = main.getByRole("button", { name: "Appliquer la mise à jour des taux" });

  // Off camera: the Station is given its first revision of 2027, and the pages slow at their first reading are opened.
  await as(LEADER);
  let station;
  await v.offCamera(async () => {
    await enter("Gestion des révisions", history);
    station = p.url().match(/\/projects\/[^/]+/)[0];
    if (!(await history.getByRole("row").filter({ hasText: REVIEW }).count())) {
      await main.getByRole("button", { name: "Marquer la révision" }).click();
      const form = main.getByRole("form", { name: "Marquer la révision" });
      await form.getByRole("textbox", { name: "Nom de version" }).fill(REVIEW);
      await form.getByRole("textbox", { name: "Description (facultative)" }).fill("Dernière revue aux taux de 2026.");
      await form.getByRole("button", { name: "Marquer", exact: true }).click();
      await history.getByRole("row").filter({ hasText: REVIEW }).filter({ hasText: "Marquée" }).first().waitFor({ timeout: 180_000 });
      await v.settle(); await p.waitForTimeout(1500); await tidy();
      await main.getByRole("button", { name: "Ouvrir une révision en cours" }).click();
      await main.getByRole("button", { name: "Ouvrir la révision" }).click();
      await history.getByRole("row").filter({ hasText: "En cours d’élaboration" }).first().waitFor({ timeout: 180_000 });
      await v.settle(); await p.waitForTimeout(1500); await tidy();
    }
    await side("Estimation du reste à engager").click(); await region("Indicateurs du reste à engager").waitFor({ timeout: 120_000 }); await v.settle(); await tidy();
    // The first computation of the risks and the indicators of the new revision is slow: it is done here.
    for (const name of ["Gestion des risques", "Indicateurs projets"]) { await side(name).click(); await p.waitForTimeout(2500); await v.settle(); await p.waitForTimeout(2500); }
  });
  await as(MANAGER);
  await v.offCamera(async () => {
    // The workload keeps the horizon and the node from one visit to the next: set back to their defaults.
    await p.goto(v.FRONT + "/portfolio/workload"); await region("Périmètre du portefeuille").waitFor({ timeout: 120_000 }); await v.settle();
    for (const label of ["Nœud d’organisation et ses descendants", "Horizon"]) {
      const choice = region("Périmètre du portefeuille").getByLabel(label, { exact: true });
      if ((await choice.inputValue()) !== "") { await choice.selectOption({ index: 0 }); await p.waitForTimeout(1500); await v.settle(); }
    }
    await p.goto("about:blank");
  });
  await v.title("Le paramétrage de l’application", "Coûts et taux horaires, ressources et capacités, matrice des risques, seuils des indicateurs, coûts réels — et leurs effets dans les projets");

  // 1. The cost settings
  const natures = grid("Natures de coût"), categories = grid("Catégories de coût"), rates = grid("Grille des taux horaires");
  const rate = (code, year) => line(rates, code).locator(`td[data-column="year_${year}"]`);
  if (FROM <= 1) {
    await v.offCamera(async () => { await p.goto(v.FRONT + "/reference/costs"); await rates.waitFor({ timeout: 90_000 }); await v.settle(); await p.mouse.move(1000, 560); await p.waitForTimeout(800); });
    await v.aim(title);
    await v.say("Avant le premier devis, une organisation décrit dans Waterfall ce que tous ses projets partagent. C’est le groupe « Paramètres applicatifs » de la barre latérale : cinq pages, pour les coûts, les ressources, les risques, les indicateurs et les coûts réels.", async () => {
      await v.pause(4.6); await v.aim(group("Paramètres applicatifs"), { left: 80 }); await v.pause(2.6);
      for (const name of ["Paramètres de coûts", "Paramètres de ressources", "Paramètres de risques", "Paramètres d’indicateurs", "Paramètres de coûts réels"]) { await v.aim(side(name), { left: 70 }); await v.pause(0.9); }
    });
    await v.say("Isabelle Fontaine est manager : ce rôle lui donne les commandes de création et de modification. Un chef de projet ouvre les mêmes pages, en lecture seule.", async () => {
      await v.pause(2.2); await v.aim(main.getByRole("button", { name: "Nouvelle nature" })); await v.pause(1.6);
      await v.aim(natures.getByRole("row").nth(1).locator("td").nth(1), { left: 300 });
    });
    await v.say("Première page : les coûts. Une nature de coût porte un type, qui fixe la façon de chiffrer une ligne de devis : des heures et un taux horaire pour la main-d’œuvre, une quantité et un débours pour le reste.", async () => {
      await v.pause(1.6); await v.aim(natures.getByRole("row").nth(6).locator("td").nth(2)); await v.pause(3.2);
      await v.aim(natures.getByRole("row").nth(3).locator("td").nth(2)); await v.pause(3);
      await v.aim(natures.getByRole("row").nth(1).locator("td").nth(2));
    });
    await v.say("Chaque nature se détaille en catégories, avec leur code comptable. Ce sont elles que porte une ligne d’achat ou de sous-traitance ; celles de main-d’œuvre portent les taux horaires.", async () => {
      await bring(region("Catégories de coût"), 90, 1.2); await v.aim(line(categories, "ACH-CABL").locator("td").nth(3)); await v.pause(1.8);
      await v.aim(line(categories, "ACH-COTS").locator("td").nth(1), { left: 60 }); await v.pause(2.6);
      await v.aim(line(categories, "MO-CDP").locator("td").nth(1), { left: 60 });
    });
    await v.say("Rien ne se supprime dans ce référentiel. Un objet se désactive : il n’est plus proposé à la saisie, et reste lisible dans les projets qui l’emploient.", async () => {
      await v.pause(1.4); await v.aim(line(categories, "ACH-COTS").locator("td").nth(4), { left: 24 });
    });
    await v.say("Les taux horaires forment une grille : une ligne par catégorie de main-d’œuvre, une colonne par année, ajoutée à la main quand les taux de l’année sont connus.", async () => {
      await v.scroll(1200, 1.4); await p.waitForTimeout(300); await v.aim(region("Taux horaires").getByRole("heading").first()); await v.pause(1.2);
      await v.aim(line(rates, "MO-CDP").locator("td").nth(1), { left: 50 }); await v.pause(1.6);
      await v.aim(rates.getByRole("columnheader").filter({ hasText: "2027" })); await v.pause(1.6);
      await v.aim(main.getByRole("button", { name: "Ajouter la colonne" }));
    });
    await check(rate("MO-CDP", 2027), "118,00 €");
    const activity = main.getByLabel("Activité", { exact: true });
    await v.say("Une activité peut déroger au taux par défaut. Choisissons « Défense et Aéronautique », l’activité de la station de communication tactique : ses taux propres sont en gras.", async () => {
      await v.aim(line(grid("Activités"), "Défense et Aéronautique").locator("td").nth(1), { left: 80 }); await v.pause(2.6);
      await v.aim(activity, { left: 200 }); await v.pause(0.6);
      await activity.selectOption({ label: ACTIVITY }); await p.waitForURL(/activity_id=/); await line(rates, "MO-CDP").locator("[data-rate=own]").first().waitFor({ timeout: 30_000 }); await v.settle();
      await v.pause(2.4); await v.aim(rate("MO-CDP", 2026));
    });
    await check(rate("MO-CDP", 2027), RATE_BEFORE);
    await v.say("Corrigeons le taux 2027 du chef de projet pour cette activité : cent quarante euros, au lieu de cent trente-huit cinquante. Un clic sur la cellule, la valeur, Entrée : le taux est enregistré.", async () => {
      await v.aim(rate("MO-CDP", 2027)); await v.pause(5.2);
      await v.click(rate("MO-CDP", 2027), { after: 0.4 }); await p.keyboard.type("140", { delay: 140 }); await v.pause(0.7);
      await p.keyboard.press("Enter"); await rate("MO-CDP", 2027).filter({ hasText: "140,00" }).waitFor({ timeout: 20_000 }); await v.settle();
    });
    await check(rate("MO-CDP", 2027), RATE_AFTER);
  }
  if (STOP <= 1) return;

  // 2. In the Station: the update of the rates, proposed to the revision in progress
  const figures = region("Indicateurs du reste à engager");
  const natureShare = region("Par nature de coût");
  if (FROM <= 2) {
    await as(LEADER);
    await v.offCamera(async () => { await enter("Estimation du reste à engager", figures); await tidy(); await p.mouse.move(1000, 620); await p.waitForTimeout(800); });
    await v.say("Que devient ce taux dans un projet ? Voici la station, chez son chef de projet, Mathieu Lacroix. Il vient de marquer la revue de janvier et d’ouvrir la révision suivante : la première de 2027.", async () => {
      await v.aim(title); await v.pause(5.6); await v.aim(p.getByRole("region", { name: "Contexte de lecture" }).getByRole("button").first());
    });
    await check(figures, REMAINING_BEFORE);
    await v.say("Son reste à engager : quatre cent quarante-six mille sept cent vingt-cinq euros. Une révision conserve les taux qui l’ont chiffrée : notre correction n’y change rien d’elle-même.", async () => {
      await v.aim(value(figures, "Reste à engager")); await v.pause(5.4); await v.aim(natureShare.getByText(/^Main-d.œuvre/).first(), { left: 60 });
    });
    await v.say("Mais la page des révisions offre une commande : « Appliquer la mise à jour des taux ».", async () => {
      await go(side("Gestion des révisions"), /\/revisions(\?|$)/, history); await tidy(); await v.pause(0.6);
      await v.click(update, { after: 0.3 });
    });
    const proposal = p.getByRole("form", { name: "Appliquer la mise à jour des taux" });
    await proposal.getByRole("row").filter({ hasText: "Chef de projet" }).first().waitFor({ timeout: 30_000 });
    const leader = proposal.getByRole("row").filter({ hasText: "Chef de projet" }).first();
    await check(leader, RATE_KEPT); await check(leader, RATE_AFTER);
    await v.say("Waterfall y oppose, catégorie par catégorie, le taux précédent, projeté par l’inflation du projet, au taux 2027 du référentiel. Pour le chef de projet : cent quarante euros, la valeur saisie à l’instant.", async () => {
      await v.aim(proposal.getByRole("columnheader").nth(2)); await v.pause(3.4);
      await v.aim(proposal.getByRole("columnheader").nth(3)); await v.pause(3);
      await v.aim(leader.getByRole("cell").nth(3));
    });
    await v.say("C’est une proposition, jamais imposée : chaque catégorie se retient ou non. Nous les retenons toutes, et confirmons.", async () => {
      await v.aim(leader.getByRole("checkbox")); await v.pause(1.2); await v.aim(proposal.getByRole("row").filter({ hasText: "Technicien" }).getByRole("checkbox")); await v.pause(2.6);
      await v.click(proposal.getByRole("button", { name: "Confirmer la mise à jour" }), { after: 0.3 });
      await main.getByText(/Les taux de 5 catégories sont mis à jour/).first().waitFor({ timeout: 60_000 }); await v.offCamera(async () => { await blur(); await v.settle(); });
      await v.aim(main.getByText(/Les taux de 5 catégories sont mis à jour/).first());
    });
    await v.say("Les lignes de main-d’œuvre sont rechiffrées aux taux de 2027 : le reste à engager passe à quatre cent quarante-neuf mille quatre cent vingt-trois euros. Les révisions marquées, elles, gardent les taux de leur marquage.", async () => {
      await go(side("Estimation du reste à engager"), /\/remaining/, figures); await tidy();
      await v.aim(value(figures, "Reste à engager")); await v.pause(5.2); await v.aim(natureShare.getByText(/^Main-d.œuvre/).first(), { left: 60 });
    });
    await check(figures, REMAINING_AFTER);
  }
  if (STOP <= 2) return;

  // 3. The resource settings, and the capacity in the workload
  const roles = grid("Rôles de ressources");
  const roleHead = (name) => roles.getByRole("columnheader").filter({ hasText: name }).first();
  const roleCell = async (name, row = ROLE) => line(roles, row).locator("td").nth(await roleHead(name).evaluate((cell) => cell.cellIndex));
  if (FROM <= 3) {
    await as(MANAGER);
    await v.offCamera(async () => { await p.goto(v.FRONT + "/reference/resources"); await roles.waitFor({ timeout: 90_000 }); await v.settle(); await p.mouse.move(1000, 560); await p.waitForTimeout(800); });
    const tree = main.getByRole("treegrid", { name: "Arbre d’organisation" });
    await v.say("Deuxième page, de retour chez la manager : les ressources. L’arbre d’organisation reproduit l’organigramme. Il classe les rôles, et c’est par ses nœuds que se regroupe le plan de charge.", async () => {
      await v.aim(title); await v.pause(3.6); await v.aim(tree.getByText("Direction de l'ingénierie"), { left: 40 }); await v.pause(2.2);
      await v.aim(tree.getByText("Qualité projets"), { left: 40 });
    });
    await v.say("Un rôle de ressource décrit un poste, non une personne : c’est lui que porte une ligne de main-d’œuvre d’un devis. Il tient sa place de son nœud, son taux horaire de sa catégorie de coût, ses jours travaillés de son calendrier.", async () => {
      await bring(region("Rôles de ressources"), 90, 1.4); await v.aim(line(roles, "Développeur").locator("td").first(), { left: 50 }); await v.pause(3.2);
      await v.aim(await roleCell("Nœud d’organisation", "Développeur")); await v.pause(2); await v.aim(await roleCell("Catégorie de coût", "Développeur")); await v.pause(2.2); await v.aim(await roleCell("Calendrier", "Développeur"));
    });
    await v.say("Un calendrier, ce sont sept nombres d’heures, du lundi au dimanche, sans jours fériés. Les unités de durée, elles, convertissent en heures les jours, les semaines et les mois saisis au planning.", async () => {
      await v.scroll(900, 1.2); await p.waitForTimeout(300);
      await v.aim(line(grid("Calendriers"), "Standard 35 h").locator("td").nth(3)); await v.pause(3.4);
      await v.aim(main.getByText("Heures par jour").first()); await v.pause(1.6); await v.aim(main.getByText("Jours par mois").first());
    });
    const search = region("Rôles de ressources").getByRole("searchbox");
    await v.say("L’effectif d’un rôle donne sa capacité : l’effectif, fois les heures hebdomadaires du calendrier, fois cinquante-deux, divisé par douze. L’ingénieur qualité projet : quatre personnes à trente-cinq heures, soit six cent sept heures par mois.", async () => {
      await bring(region("Rôles de ressources"), 90, 1); await v.aim(await roleCell("Effectif", "Développeur")); await v.pause(1.4);
      await v.type(search, "qualité projet"); await p.keyboard.press("Enter"); await p.waitForURL(/role_search=/); await line(roles, ROLE).waitFor(); await v.settle();
      await bring(region("Rôles de ressources"), 90, 0.6);
      await v.pause(2.2); await v.aim(await roleCell("Effectif")); await v.pause(3); await v.aim(await roleCell("Heures par mois"));
    });
    await check(line(roles, ROLE), "606,67"); await check(await roleCell("Effectif"), "4");
    await v.say("Ramenons l’effectif à deux. La capacité est recalculée à l’enregistrement : trois cent trois heures.", async () => {
      await v.click(line(roles, ROLE).getByRole("button", { name: /Modifier/ }), { after: 0.5 });
      const dialog = p.getByRole("dialog");
      await v.type(dialog.getByLabel("Effectif"), "2"); await v.pause(0.3);
      await v.click(dialog.getByRole("button", { name: "Enregistrer" }), { after: 0.3 });
      await line(roles, ROLE).filter({ hasText: "303,33" }).waitFor({ timeout: 30_000 }); await v.offCamera(async () => { await blur(); await v.settle(); });
      await v.aim(await roleCell("Heures par mois"));
    });
    await check(line(roles, ROLE), "303,33");
    const loads = region("Charge par rôle et par mois");
    const load = line(loads, ROLE);
    await v.say("Cette capacité est celle que le plan de charge confronte à la charge des projets. Ouvrons le plan de charge agrégé du portefeuille.", async () => {
      await v.pause(3.4); await unfold("Portefeuille"); await go(side("Plan de charge agrégé"), /\/portfolio\/workload/, loads);
    });
    await v.say("Le rôle y affiche trois cent trois heures de capacité mensuelle. Ses cent deux heures de janvier font un taux de charge de trente-quatre pour cent : il était de dix-sept pour cent avec quatre personnes.", async () => {
      await bring(load, 470, 1.6); await v.aim(load.locator("td,th").nth(0), { left: 100 }); await v.pause(0.8);
      await v.aim(load.locator("td,th").nth(1)); await v.pause(3.6); await v.aim(load.locator("td,th").nth(2));
    });
    await check(load, "303,33 h"); await check(load, "102,40 h"); await check(load, "33,76 %");
  }
  if (STOP <= 3) return;

  // 4. The settings of the risks, the indicators and the actual costs
  if (FROM <= 4) {
    await as(MANAGER);
    if (FROM === 4) await v.offCamera(async () => { await p.goto(v.FRONT + "/portfolio/workload"); await v.settle(); });
    const bounds = main.getByRole("table").first(), zones = main.getByRole("table").nth(1);
    await v.say("Troisième page : les risques. Trois bornes de probabilité et trois bornes de gravité, celles-ci en pourcentage du budget de référence du projet, découpent la matrice en seize cases.", async () => {
      await unfold("Paramètres applicatifs"); await go(side("Paramètres de risques"), /\/reference\/risks/, main.getByRole("button", { name: "Modifier la matrice de risques" }));
      await v.aim(bounds.getByRole("row").nth(1).locator("td,th").nth(1)); await v.pause(2.4);
      await v.aim(bounds.getByRole("row").nth(2).locator("td,th").nth(1)); await v.pause(1);
      await v.aim(bounds.getByRole("row").nth(2).locator("td,th").first(), { left: 200 });
    });
    await check(bounds, "15 %"); await check(bounds, "5 %");
    await v.say("Chaque case reçoit sa zone : nominale, vigilance ou alerte. La matrice vaut pour tous les projets : c’est la politique de risques de l’entreprise.", async () => {
      await v.aim(zones.getByRole("row").nth(4).getByText("Nominal").first()); await v.pause(1.6);
      await v.aim(zones.getByRole("row").nth(2).getByText("Vigilance").first()); await v.pause(1); await v.aim(zones.getByRole("row").nth(1).getByText("Alerte").last()); await v.pause(1.8);
      await v.aim(main.getByRole("button", { name: "Modifier la matrice de risques" }));
    });
    const thresholds = main.getByRole("table").first();
    const edit = main.getByRole("button", { name: "Modifier les seuils et le délai" });
    await v.say("Quatrième page : les indicateurs. Un indice de coût ou de délai est nominal à partir du seuil de vigilance, zéro virgule neuf, et en alerte sous le seuil d’alerte, zéro virgule huit.", async () => {
      await go(side("Paramètres d’indicateurs"), /\/reference\/indicators/, edit);
      await v.aim(thresholds.getByRole("row").nth(1).locator("td,th").nth(1)); await v.pause(4.2); await v.aim(thresholds.getByRole("row").nth(1).locator("td,th").nth(2));
    });
    await check(thresholds.getByRole("row").nth(1), "0,9 0,8");
    await v.say("Le délai maximal entre deux revues, huit semaines, nourrit le signal de revue en retard de la santé du pilotage.", async () => {
      await v.aim(main.getByText(/^Délai maximal entre deux révisions marquées/).first(), { left: 300 });
    });
    await v.say("Durcissons le seuil de vigilance de l’indice de coût : zéro virgule quatre-vingt-seize.", async () => {
      await v.click(edit, { after: 0.5 });
      const dialog = p.getByRole("dialog");
      await v.type(dialog.getByLabel("Seuil de vigilance").first(), "0,96"); await v.pause(0.5);
      await v.click(dialog.getByRole("button", { name: "Enregistrer" }), { after: 0.3 });
      await thresholds.getByRole("row").nth(1).filter({ hasText: "0,96" }).waitFor({ timeout: 30_000 }); await v.offCamera(async () => { await blur(); await v.settle(); });
      await v.aim(thresholds.getByRole("row").nth(1).locator("td,th").nth(1));
    });
    await check(thresholds.getByRole("row").nth(1), "0,96 0,8");
    const save = main.getByRole("button", { name: "Enregistrer la correspondance" });
    await v.say("Cinquième page : les coûts réels. L’extraction du progiciel de gestion nomme ses colonnes à sa façon : la correspondance donne l’intitulé de chacune des cinq colonnes que lit l’import.", async () => {
      await go(side("Paramètres de coûts réels"), /actual-cost-mapping/, save);
      await v.aim(main.getByText("Colonnes lues").first()); await v.pause(3.6);
      for (const column of ["Élément d’OTP", "N° de pièce", "Poste de la pièce", "Date de pièce", "Montant"]) { await v.aim(main.getByRole("textbox", { name: new RegExp(`de « ${column} »`) }).first(), { left: 520 }); await v.pause(0.7); }
    });
    await v.say("Tant qu’une colonne exigée n’a pas d’intitulé, l’import des coûts réels est refusé. Les autres colonnes de l’extraction ne sont conservées, pour information, que si elles sont déclarées ici.", async () => {
      await v.aim(main.getByText(/^La correspondance est complète/).first(), { left: 420 }); await v.pause(3.4);
      await v.scroll(300, 0.8); await p.waitForTimeout(300); await v.aim(main.getByText("Colonnes conservées").first()); await v.pause(1.4);
      await v.aim(main.getByRole("button", { name: "Déclarer une colonne conservée" }));
    });
  }
  if (STOP <= 4) return;

  // 5. The Station read back by the manager: risk matrix, zone of the cost index, project settings
  await as(MANAGER);
  if (FROM === 5) await v.offCamera(async () => { await p.goto(v.FRONT + "/reference/costs/actual-cost-mapping"); await v.settle(); });
  const matrix = main.getByRole("figure").first();
  await v.say("Retrouvons ces réglages dans la station, que la manager ouvre en lecture seule.", async () => {
    await go(side("Liste des projets"), /127\.0\.0\.1:\d+\/(\?|$)/, main.getByRole("link", { name: STATION }).first());
    await v.click(main.getByRole("link", { name: STATION }).first(), { after: 0.1 });
    await v.offCamera(async () => { await p.waitForURL(/\/projects\/.+\/planning/, { timeout: 60_000 }); await p.getByRole("treegrid", { name: "Grille de planning" }).waitFor({ timeout: 90_000 }); await v.settle(); await blur(); await p.waitForTimeout(600); });
  });
  await v.say("Sa matrice des risques est quadrillée par les bornes du référentiel : quinze, vingt-cinq et trente-cinq pour cent en probabilité ; un, trois et cinq pour cent en gravité.", async () => {
    await go(side("Gestion des risques"), /\/risks/, matrix);
    const marks = await matrix.locator("svg text").evaluateAll((all) => all.map((t) => { const r = t.getBoundingClientRect(); return { s: t.textContent.trim().replace(/\s/g, ""), x: r.x + r.width / 2, y: r.y + r.height / 2 }; }));
    const at = (s, last) => (last ? marks.findLast((m) => m.s === s) : marks.find((m) => m.s === s));
    await v.aim(matrix.getByText("Matrice des risques").first()); await v.pause(2.6);
    // The ticks of the probability are under the matrix, those of the severity on its left.
    const below = (s) => marks.filter((m) => m.s === s).sort((a, b) => b.y - a.y)[0], left = (s) => marks.filter((m) => m.s === s).sort((a, b) => a.x - b.x)[0];
    void at;
    for (const s of ["15%", "25%", "35%"]) { const m = below(s); if (m) { await v.point(m.x, m.y - 6); await v.pause(0.7); } }
    await v.pause(0.8);
    for (const s of ["1%", "3%", "5%"]) { const m = left(s); if (m) { await v.point(m.x + 4, m.y); await v.pause(0.6); } }
  });
  await check(matrix, "35 %");
  const cpi = region("Indicateur de coûts (CPI)");
  await v.say("Et ses indicateurs : l’indice de coût n’a pas bougé, zéro virgule quatre-vingt-quinze, mais il quitte la zone nominale pour la vigilance.", async () => {
    await go(side("Indicateurs projets"), /\/indicators/, cpi); await bring(cpi, 250, 1.2);
    await v.aim(value(cpi, "Indice de coût")); await v.pause(2.4); await v.aim(cpi.getByText("Vigilance", { exact: true }).first());
  });
  await check(cpi, "0,9519"); await check(cpi, "Vigilance");
  await v.say("Seuils et bornes ne sont pas conservés par les révisions : même une révision marquée se relit avec leurs valeurs courantes. La valeur de son indice ne change pas, sa zone peut changer.", async () => {
    await v.pause(2.2); await v.aim(cpi.getByText("Seuil de vigilance").first()); await v.pause(5); await v.aim(cpi.getByText("Vigilance", { exact: true }).first());
  });
  const project = region("Projet");
  await v.say("Le reste se règle projet par projet, dans « Paramètres de projets » : l’activité, le taux d’inflation, la probabilité de gain, le lotissement, les sous-projets et les contributeurs.", async () => {
    await go(side("Paramètres de projets"), /\/settings/, project);
    await v.aim(value(project, "Activité")); await v.pause(1); await v.aim(value(project, "Taux d’inflation annuel")); await v.pause(1); await v.aim(value(project, "Probabilité de gain")); await v.pause(1.2);
    await v.aim(region("Lotissement").getByRole("heading").first()); await v.pause(0.8);
    await v.point(308, 620); await bring(region("Sous-projets"), 240, 1.2); await v.aim(region("Sous-projets").getByRole("heading").first()); await v.pause(0.8);
    await v.aim(region("Contributeurs").getByRole("heading").first());
  });
  await v.say("Coûts, ressources, risques, indicateurs, coûts réels : ce référentiel commun alimente tout ce que cette série a parcouru, du premier devis au portefeuille. Et ses corrections ne changent aucun montant d’une révision marquée.", async () => {
    await v.point(308, 620); await v.scroll(-3000, 1.2); await p.waitForTimeout(300); await v.pause(1.5); await unfold("Paramètres applicatifs"); await v.pause(1); await v.aim(side("Paramètres de coûts"), { left: 70 }); await v.pause(3); await v.aim(title);
  });
  await v.pause(1);
}
