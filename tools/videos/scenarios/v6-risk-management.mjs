// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 6 — Risk management: the register, the provisions and the coverage, then the life of a risk —
// identifying it (« Déclarer un risque »), re-estimating its own estimate, updating it when the project has changed,
// and declaring it occurred: an update, then a merge into the project.
// Start: the state `demo-loaded` — ./state.sh restore demo-loaded before each take (the whole scenario writes).
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v6-risk-management.mjs
//   1 register, provisions, coverage · 2 identifying a risk · 3 re-estimating its estimate
//   4 the project changes, update of the estimate · 5 another risk occurs · 6 remaining to commit, conclusion
const PROJECT = "Station de communication tactique";
const STOP = Number(process.env.STOP ?? 99);
const RISK = "Défaut de sertissage sur les faisceaux du lot 4"; // the risk we identify
const CARRIER = "Câblage des cartes du lot 4"; // the task that carries its provision, and under which it is estimated
const SAMPLE = "Rebuts de cartes en série"; // the risk whose provision we read
const OCCURRED = "Cadence de la série non tenue"; // the one that occurs
const MERGED = "Renfort de montage sur la série"; // the task its occurrence merges into the project
const REESTIMATED = /600\s*Monteur câbleur/; // the line the project re-estimates (integration of the cabinets of lot 3)

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const banner = p.getByRole("region", { name: "Contexte de lecture" });
  const title = main.getByRole("heading", { level: 1 }).first();
  const away = () => v.aim(title);
  const col = async (grid, name) => {
    const at = await grid.getByRole("columnheader").evaluateAll((all, wanted) => all.find((c) => c.innerText.trim() === wanted)?.cellIndex ?? -1, name);
    if (at < 0) throw new Error(`no column « ${name} »`);
    return at;
  };
  const line = (grid, row) => grid.getByRole("row").filter({ hasText: row }).first();
  const cell = async (grid, row, column) => line(grid, row).getByRole("gridcell").nth(await col(grid, column));
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  // After an insertion, the grid is drawn again in two steps: the target must stop moving (lesson of video 5).
  const steady = async (target) => {
    let last = "", same = 0;
    for (let i = 0; i < 50 && same < 2; i++) {
      const b = await target.boundingBox().catch(() => null);
      const now = b ? `${Math.round(b.x)},${Math.round(b.y)}` : "";
      same = now && now === last ? same + 1 : 0; last = now;
      await p.waitForTimeout(160);
    }
  };
  const enter = async (grid, target, text) => {
    await settled(grid); await steady(target);
    await v.click(target, { after: 0.4 });
    await p.keyboard.type(text, { delay: 130 }); await v.pause(0.5); await p.keyboard.press("Enter"); await settled(grid);
    const wanted = text.replace(/\D/g, "");
    for (let i = 0; i < 25; i++) { if ((await target.innerText().catch(() => "")).replace(/\D/g, "").includes(wanted)) return; await p.waitForTimeout(200); }
    throw new Error(`the entry « ${text} » is not in the cell aimed at`);
  };
  // Columns checked (or unchecked) in the « Colonnes » menu, off camera.
  const columns = async (names, shown) => {
    const button = main.getByRole("button", { name: "Colonnes" });
    for (const name of names) {
      if (!(await p.getByRole("menu").count())) { await button.click(); await p.waitForTimeout(300); }
      const item = p.getByRole("menuitemcheckbox", { name, exact: true });
      if (((await item.getAttribute("aria-checked")) === "true") === shown) continue;
      await item.click(); await p.waitForTimeout(300);
    }
    if (await p.getByRole("menu").count()) await p.keyboard.press("Escape");
    await p.waitForTimeout(400);
  };
  // A key figure of a block: its label (dt) and its value (dd).
  const term = (region, name) => region.locator("dt").filter({ hasText: name }).first();
  const value = (region, name) => term(region, name).locator("xpath=following-sibling::dd[1]");
  // The focus a command gives back opens its tooltip again: it is taken away, without moving the pointer.
  const blur = () => p.evaluate(() => document.activeElement?.blur());

  const register = main.getByRole("grid", { name: "Registre des risques" });
  const provisions = main.getByRole("region", { name: "Provisions des risques retenus" });
  const coverage = main.getByRole("region", { name: "Couverture des risques" });
  const filters = main.getByRole("button", { name: /^Filtres/ }).first();
  const search = main.getByRole("searchbox", { name: "Rechercher un libellé" });
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const remaining = p.getByRole("treegrid", { name: "Grille de reste à engager" });
  const dependents = main.getByRole("table", { name: "Avenants et chiffrages des risques" });
  const only = main.getByRole("button", { name: "Écarts seulement" });
  const toRegister = async () => { await v.click(side("Gestion des risques")); await p.waitForURL(/\/risks(\?|$)/); await register.waitFor({ timeout: 60_000 }); await v.settle(); };
  const find = async (text) => {
    await v.type(search, text, { delay: 70 }); await p.keyboard.press("Enter");
    await p.waitForURL(/search=/); await v.settle();
  };

  // The search cleared, so that the blocks count every risk again (the native cross of the field does not read again).
  const clear = async () => {
    await v.click(search, { after: 0.2 });
    await p.keyboard.press("ControlOrMeta+a"); await p.keyboard.press("Backspace"); await p.waitForTimeout(250); await p.keyboard.press("Enter");
    await p.waitForURL((u) => !u.search.includes("search="), { timeout: 15_000 }); await v.settle();
    await blur();
  };
  // The notices of the background tasks that ended are closed, without moving the pointer.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.evaluate((button) => button.click()).catch(() => {}); await p.waitForTimeout(300);
    }
  };

  await v.signIn("mathieu.lacroix@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("La gestion des risques", "Provisions et couverture ; identifier un risque, le réestimer, le mettre à jour, le déclarer survenu");
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(PROJECT).first().click(); await p.waitForURL(/\/planning/); await v.settle();
    // Display preferences of the account: the remaining-to-commit grid fits the window without the outlays (as in video 4).
    await side("Estimation du reste à engager").click(); await p.waitForURL(/\/remaining/); await remaining.waitFor({ timeout: 60_000 }); await v.settle();
    await columns(["Lignes propres ouvertes", "Objet désactivé", "Débours unit. à la revue précédente", "Débours unit."], false);
    await side("Gestion des risques").click(); await p.waitForURL(/\/risks(\?|$)/); await register.waitFor({ timeout: 60_000 }); await v.settle();
    if ((await filters.getAttribute("aria-expanded")) === "true") { await filters.click(); await p.waitForTimeout(400); }
    await p.waitForTimeout(1200);
  });

  // 1. The register, the provisions, the coverage
  await away();
  await v.say("La station de communication tactique est en cours de réalisation. Sa page « Gestion des risques » en tient le registre : dix-neuf risques, identifiés, survenus ou écartés.", async () => {
    await v.pause(4.5); await v.aim(main.getByText("19 risques retenus")); await v.pause(2);
    await v.aim(register.getByRole("columnheader").nth(await col(register, "État")));
  });
  await v.say("Filtrons sur les risques identifiés : il en reste quatre.", async () => {
    await v.click(filters, { after: 0.5 });
    await v.click(main.getByRole("button", { name: /^Filtrer par état/ }), { after: 0.5 });
    await v.click(p.getByRole("group", { name: "Filtrer par état" }).locator("label").filter({ hasText: "Identifié" }), { after: 0.5 });
    await p.waitForURL(/states=identified/); await p.keyboard.press("Escape"); await p.waitForTimeout(300);
    await v.click(filters, { after: 0.4 }); await register.waitFor(); await v.settle();
    await v.offCamera(blur);
  });
  await v.say("Chacun porte une probabilité, une gravité et une provision. La gravité est ce que le risque coûterait au projet s’il survenait. La provision est cette gravité, pondérée par la probabilité. Ni l’une ni l’autre ne se saisissent : elles se calculent.", async () => {
    await v.aim(await cell(register, SAMPLE, "Libellé"), { left: 120 }); await v.pause(1.2);
    await v.aim(await cell(register, SAMPLE, "Probabilité")); await v.pause(1);
    await v.aim(await cell(register, SAMPLE, "Gravité")); await v.pause(5.5);
    await v.aim(await cell(register, SAMPLE, "Provision"));
  });
  await v.say("Pour les rebuts de cartes en série : cinquante-six mille cent quatre-vingt-neuf euros, à vingt-cinq pour cent, soit quatorze mille quarante-sept euros de provision.", async () => {
    await v.aim(await cell(register, SAMPLE, "Gravité")); await v.pause(3);
    await v.aim(await cell(register, SAMPLE, "Probabilité")); await v.pause(2);
    await v.aim(await cell(register, SAMPLE, "Provision"));
  });
  await v.say("Les provisions des risques identifiés totalisent un peu moins de soixante et onze mille euros. Elles pèsent sur le reste à engager du projet, sans jamais entrer dans son budget de référence.", async () => {
    await v.aim(term(provisions, "Risques identifiés")); await v.pause(1); await v.aim(value(provisions, "Risques identifiés"));
  });
  await v.say("La référence, elle, garde une réserve pour risques : quatre cent quatre-vingt-douze mille euros. La couverture lui oppose les provisions restantes, et le coût des risques déjà survenus : environ cent quatre-vingt-deux mille six cents euros.", async () => {
    await v.pause(1.5); await v.aim(value(coverage, "Réserve pour risques")); await v.pause(5);
    await v.aim(value(coverage, "Provisions restantes")); await v.pause(2.2);
    await v.aim(term(coverage, "Coût des risques survenus"));
  });
  await v.say("La différence est l’écart de couverture : environ deux cent trente-huit mille quatre cents euros de réserve que les risques n’ont pas entamés.", async () => {
    await v.pause(0.8); await v.aim(value(coverage, "Écart de couverture"));
  });
  if (STOP <= 1) return;

  // 2. Identifying a risk
  const form = p.getByRole("dialog", { name: "Identifier un risque" });
  await v.say("Un nouveau risque apparaît en production : un défaut de sertissage sur les faisceaux du lot 4.", async () => { await v.pause(2.2); await v.aim(main.getByRole("button", { name: "Identifier un risque" })); });
  await v.say("« Identifier un risque » demande son libellé, sa description, ses actions de mitigation…", async () => {
    await v.click(main.getByRole("button", { name: "Identifier un risque" })); await form.waitFor();
    await v.type(form.getByRole("textbox", { name: "Libellé" }), RISK, { delay: 32 });
    await v.type(form.getByRole("textbox", { name: "Description" }), "Des faisceaux du lot 4 sont à reprendre avant l’intégration.", { delay: 16 });
    await v.type(form.getByRole("textbox", { name: "Actions de mitigation" }), "Contrôle renforcé à l’entrée des faisceaux.", { delay: 16 });
  });
  await v.say("… et sa probabilité : trente pour cent. Sa provision se rangera sur une tâche du projet, le câblage des cartes du lot 4.", async () => {
    await v.type(form.getByRole("textbox", { name: "Probabilité (%)" }), "30", { delay: 120 });
    const sub = form.getByLabel("Sous-projet"); await v.aim(sub); await sub.selectOption({ label: "Production" }); await v.pause(0.8);
    const task = form.getByLabel("Tâche de la provision"); await v.aim(task); await v.pause(0.4); await task.selectOption({ label: CARRIER });
  });
  await v.say("Une première ligne de coût le chiffre aussitôt : douze mille euros de câbles et de connectique.", async () => {
    const category = form.getByLabel("Catégorie de la ligne de coût"); await v.aim(category); await v.pause(0.4); await category.selectOption({ label: "Câbles et connectique" }); await v.pause(0.6);
    await v.type(form.getByRole("textbox", { name: "Débours de la ligne" }), "12000", { delay: 110 });
  });
  await v.click(form.getByRole("button", { name: "Créer" }), { after: 0.2 });
  await v.offCamera(async () => {
    await p.waitForURL(/\/estimate\?structure=/, { timeout: 60_000 }); await estimate.waitFor({ timeout: 60_000 }); await v.settle(); await settled(estimate);
    // In the estimate of a risk, the key figures stay those of the project: folded, they leave their room to the grid.
    if (await main.getByText("Indicateurs du devis").first().isVisible().catch(() => false)) { await main.getByText("Chiffres clés", { exact: true }).first().click(); await p.waitForTimeout(500); }
    await blur();
  });
  await away();
  await v.say("Le risque est identifié, et son chiffrage s’ouvre. Il se prépare à part du projet, comme un avenant : le bandeau dit que l’écran lit un chiffrage de risque.", async () => {
    await v.pause(3.2); await v.aim(banner.getByRole("tab", { name: /Risques/ })); await v.pause(2.2);
    await v.aim(banner.getByRole("button", { name: /^Changer de chiffrage du risque/ }));
  });
  await v.say("« Écarts seulement » n’y garde que ce que le risque change au projet : notre ligne de douze mille euros, sous le câblage du lot 4.", async () => {
    await v.click(only); await settled(estimate); await v.settle();
    await v.aim(await cell(estimate, /Câbles et connectique/, "Montant réestimé"));
  });
  if (STOP <= 2) return;

  // 3. Re-estimating the risk: one more line in its estimate
  const adding = p.getByRole("dialog", { name: "Insérer une ligne" });
  const task = estimate.getByRole("row").filter({ hasText: CARRIER }).filter({ hasNotText: "Câbles et connectique" }).first();
  await v.say("Réestimons ce risque : la reprise des faisceaux demandera aussi de la main-d’œuvre. Sous la même tâche, nous insérons une ligne de monteur câbleur…", async () => {
    await v.pause(1.2);
    const label = task.getByRole("gridcell").nth(await col(estimate, "Libellé"));
    await steady(label); await v.click(label, { after: 0.3, left: 220 });
    await p.keyboard.press("Insert"); await adding.waitFor();
    await v.click(adding.getByRole("button", { name: "Main-d'œuvre", exact: true }), { after: 0.4 });
    const node = adding.getByLabel("Nœud", { exact: true }); await v.aim(node); await node.selectOption({ index: 0 }); await p.waitForTimeout(300);
    await v.click(adding.getByRole("combobox", { name: "Rôle" }), { after: 0.2 });
    await p.keyboard.type("monteur", { delay: 80 });
    await v.click(p.getByRole("option", { name: /Monteur câbleur/ }).first(), { after: 0.3 });
    await v.type(adding.getByRole("textbox", { name: "Quantité" }), "1", { delay: 70 });
    await v.click(adding.getByRole("button", { name: "Insérer", exact: true }), { after: 0.4 });
    await adding.waitFor({ state: "hidden" }); await settled(estimate);
  });
  await v.say("… pour cent vingt heures.", async () => {
    await enter(estimate, await cell(estimate, /—\s*Monteur câbleur/, "Charge (h)"), "120");
    await v.aim(await cell(estimate, /—\s*Monteur câbleur/, "Montant réestimé"));
  });
  await v.say("Retour au registre. La gravité du risque est passée à un peu plus de dix-huit mille neuf cent quinze euros, et sa provision, à trente pour cent, à près de cinq mille six cent soixante-quinze euros.", async () => {
    await toRegister(); await find("sertissage");
    await v.aim(await cell(register, RISK, "Gravité")); await v.pause(4);
    await v.aim(await cell(register, RISK, "Probabilité")); await v.pause(1.2);
    await v.aim(await cell(register, RISK, "Provision"));
  });
  await v.say("Ce risque est né après la référence : il n’a aucune part dans la réserve. Sa provision s’ajoute aux provisions restantes, et l’écart de couverture diminue d’autant.", async () => {
    await v.pause(1.5); await v.aim(value(coverage, "Réserve pour risques")); await v.pause(3);
    await v.aim(value(coverage, "Provisions restantes")); await v.pause(2.5);
    await v.aim(value(coverage, "Écart de couverture"));
  });
  if (STOP <= 3) return;

  // 4. The project changes: the estimate of the risk is out of date, then updated
  await v.click(side("Estimation du reste à engager")); await p.waitForURL(/\/remaining/); await remaining.waitFor({ timeout: 60_000 }); await v.settle(); await settled(remaining);
  await v.say("Pendant ce temps, le projet avance. Dans le reste à engager, l’intégration des coffrets du lot 3 est réestimée : soixante-dix heures au lieu de cinquante.", async () => {
    await v.aim(await cell(remaining, /Intégration des coffrets du lot 3/, "Libellé"), { left: 200 }); await v.pause(3.5);
    await enter(remaining, await cell(remaining, REESTIMATED, "Charge (h)"), "70");
  });
  const row = dependents.getByRole("row").filter({ hasText: RISK });
  const update = row.getByRole("form", { name: "Mettre à jour le chiffrage du risque" });
  await v.say("La page « Gestion des révisions » liste les chiffrages des risques avec les avenants. Le nôtre est à actualiser : la structure principale du projet a changé depuis sa dernière mise à jour.", async () => {
    await v.click(side("Gestion des révisions")); await p.waitForURL(/\/revisions(\?|$)/); await dependents.waitFor(); await v.settle();
    await v.aim(row.getByRole("link", { name: RISK })); await v.pause(2.5);
    await v.aim(row.getByText(/À actualiser depuis/));
  });
  await v.say("« Mettre à jour le chiffrage du risque » reprend la structure principale, et présente un compte rendu : la réestimation du projet entre dans le chiffrage, et rien de ce que nous y avons saisi n’est changé.", async () => {
    await v.pause(0.6);
    await v.click(row.getByRole("button", { name: "Mettre à jour le chiffrage du risque" }), { after: 0.3 });
    await update.getByRole("list", { name: "Gravité et provision recalculées" }).waitFor({ timeout: 60_000 }); await p.waitForTimeout(400);
    await v.aim(update.getByText("Compte rendu de la mise à jour"), { left: 40 }); await v.pause(3);
    await v.aim(update.getByText(/reportée comme modification/), { left: 40 }); await v.pause(2.5);
    await v.aim(update.getByRole("table").getByText("Monteur câbleur"));
  });
  await v.say("La gravité et la provision sont recalculées sur le projet du jour. Ici, elles ne changent pas. Confirmons : le chiffrage est à jour.", async () => {
    await v.aim(update.getByText(/Gravité recalculée/), { left: 60 }); await v.pause(1.8);
    await v.aim(update.getByText(/Provision recalculée/), { left: 60 }); await v.pause(2.6);
    await v.click(update.getByRole("button", { name: "Confirmer la mise à jour" }), { after: 0.2 });
    await row.getByText("À jour", { exact: true }).waitFor({ timeout: 60_000 });
    await v.offCamera(blur);
    await v.aim(row.getByText("À jour", { exact: true }));
  });
  await v.say("Comme pour un avenant, une valeur changée des deux côtés garderait celle du chiffrage, et serait signalée. Et le marquage d’une révision attend la mise à jour du chiffrage de chaque risque identifié.");
  if (STOP <= 4) return;

  // 5. A risk occurs: an update, then a merge into the project
  const pane = p.getByRole("dialog", { name: OCCURRED });
  const occurring = pane.getByRole("form", { name: "Déclarer survenu" });
  await v.say("Un autre risque vient de se produire : la cadence de la série n’est pas tenue. Son détail rappelle sa description, ses actions de mitigation et l’historique de ses réexamens.", async () => {
    await toRegister(); await find("cadence");
    await v.click(register.getByRole("link", { name: OCCURRED })); await pane.waitFor(); await v.settle();
    await v.aim(pane.getByRole("region", { name: "Description" }).getByRole("paragraph")); await v.pause(1.6);
    await v.aim(pane.getByRole("region", { name: "Actions de mitigation" }).getByRole("paragraph")); await v.pause(1.2);
    await v.aim(pane.getByRole("table", { name: "Historique des réexamens" }).getByRole("row").nth(1).getByRole("cell").nth(1));
  });
  await v.say("« Déclarer survenu » commence par reprendre la structure principale : le chiffrage du risque est mis à jour sur le projet du jour, sans rien demander quand rien n’est à signaler.", async () => {
    await v.pause(1);
    await v.click(pane.getByRole("button", { name: "Déclarer survenu" }), { after: 0.2 });
    await occurring.getByText(/de provision en moins/).waitFor({ timeout: 60_000 });
    await v.offCamera(blur);
  });
  await v.say("Vient ensuite le compte rendu de la survenance. Une tâche, une liaison et une ligne de devis rejoindront le projet ; la ligne de provision en sera retirée : près de dix-neuf mille six cent soixante-quinze euros de provision en moins.", async () => {
    await v.aim(occurring.getByText("Compte rendu de la survenance"), { left: 40 }); await v.pause(2);
    const rows = occurring.getByRole("table").getByRole("row");
    await v.aim(rows.nth(1).getByRole("cell").nth(2), { left: 60 }); await v.pause(2.2);
    await v.aim(rows.nth(4).getByRole("cell").nth(2), { left: 60 }); await v.pause(2.6);
    await v.aim(occurring.getByText(/de provision en moins/), { left: 200 });
  });
  const done = pane.getByRole("status").filter({ hasText: "est terminée" });
  await v.say("La déclaration est définitive. Confirmons.", async () => {
    await v.pause(1.4); await v.aim(occurring.getByRole("button", { name: "Déclarer le risque survenu" }));
  });
  await v.click(occurring.getByRole("button", { name: "Déclarer le risque survenu" }), { before: 0.1, after: 0.05 });
  await v.offCamera(async () => {
    await done.waitFor({ timeout: 240_000 }); await v.settle();
    await pane.getByText("Survenu", { exact: true }).first().waitFor({ timeout: 30_000 }).catch(() => {});
    await p.getByText(/^Tâche terminée\s*:\s*Survenance/).first().waitFor({ timeout: 8000 }).catch(() => {});
    await tidy(); await blur(); await p.waitForTimeout(800);
  });
  await v.say("La survenance est terminée : le chiffrage du risque est fusionné dans le projet. Le risque est survenu, et son coût à la survenance est figé : quatre-vingt-dix-huit mille trois cent soixante-quatorze euros.", async () => {
    await v.aim(done, { left: 200 }); await v.pause(3.8);
    await v.aim(value(pane, "État")); await v.pause(1.6);
    await v.aim(value(pane, "Coût à la survenance"));
  });
  await v.say("La couverture en rend compte. La provision de ce risque quitte les provisions restantes, son coût rejoint celui des risques survenus, et l’écart de couverture tombe à cent cinquante-quatre mille euros. La réserve, elle, n’a pas bougé.", async () => {
    await v.click(pane.getByRole("button", { name: "Fermer le détail du risque" }), { after: 0.4 }); await pane.waitFor({ state: "hidden" }); await v.settle();
    await clear();
    await v.aim(value(coverage, "Provisions restantes")); await v.pause(2.6);
    await v.aim(term(coverage, "Coût des risques survenus")); await v.pause(2.6);
    await v.aim(value(coverage, "Écart de couverture")); await v.pause(3);
    await v.aim(value(coverage, "Réserve pour risques"));
  });
  if (STOP <= 5) return;

  // 6. In the project: the task that came from the risk, with no budget
  const indicators = main.getByRole("region", { name: "Indicateurs du reste à engager" });
  await v.say("Dans le reste à engager, la tâche issue du risque, « Renfort de montage sur la série », est désormais une tâche du projet.", async () => {
    await v.click(side("Estimation du reste à engager")); await p.waitForURL(/\/remaining/); await remaining.waitFor({ timeout: 60_000 }); await v.settle(); await settled(remaining);
    const all = main.getByRole("button", { name: /^Tâches non dém/ });
    if ((await all.getAttribute("aria-pressed")) !== "true") { await v.click(all, { after: 0.3 }); await settled(remaining); }
    await find("Renfort"); await settled(remaining);
    await v.aim(await cell(remaining, new RegExp(MERGED), "Libellé"), { left: 200 });
  });
  await v.say("Son montant budgété est nul : le budget de référence ne la connaît pas, et son coût se lit comme une dérive. La survenance ne marque aucune révision, et ne déplace pas la référence.", async () => {
    await v.aim(await cell(remaining, new RegExp(MERGED), "Montant budgété")); await v.pause(4.5);
    await v.aim(await cell(remaining, new RegExp(MERGED), "Montant réestimé")); await v.pause(2.5);
    await v.aim(term(indicators, "Marge sur le budget de référence"));
  });
  await away();
  await v.say("Identifier, chiffrer, réestimer, mettre à jour, puis déclarer survenu : dans Waterfall, chaque risque pèse sur le projet à hauteur de sa provision, et la couverture dit si la réserve y suffit.");
  await v.pause(1);
}
