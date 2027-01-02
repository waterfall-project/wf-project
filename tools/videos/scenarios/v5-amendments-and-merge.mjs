// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 5 — The amendments: preparing an amendment apart from the project, letting the project go on, updating the
// amendment, then making it contractual: its merge marks the revision, which becomes the reference.
// Start: the state `demo-loaded` — ./state.sh restore demo-loaded before each take (the whole scenario writes).
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v5-amendments-and-merge.mjs
//   1 preparing the amendment · 2 its schedule · 3 its estimate · 4 the project goes on · 5 out of date, update
//   6 making it contractual · 7 history
const PROJECT = "Station de communication tactique";
const STOP = Number(process.env.STOP ?? 99);
const AMENDMENT = "Avenant n°2 — kits véhicule léger";
const VERSION = "Avenant n°2";
const STUDY = "Étude du kit d’installation sur véhicule léger";
const MAKING = "Fabrication des 40 kits d’installation";
const STUDY_ROW = /Étude du kit d.installation/, MAKING_ROW = /Fabrication des 40 kits/;
const AFTER = /Qualification d'une seconde source/; // the task the two new ones are inserted under
const LOT3 = /Recette usine du lot 3/, PREPARATION = /Préparation de la recette/, ACCEPTED = /Recette prononcée/;
const STARTED = "Câblage des cartes du lot 4"; // the task the project starts while the amendment is negotiated
const REPLANNED = /Intégration des coffrets du lot 4/; // the one it schedules again
const DELIVERY = /Livraison des équipements 21 à 40/;

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const banner = p.getByRole("region", { name: "Contexte de lecture" });
  const away = () => v.aim(main.getByRole("heading", { level: 1 }).first());
  const col = async (grid, name) => {
    const at = await grid.getByRole("columnheader").evaluateAll((all, wanted) => all.find((c) => c.innerText.trim() === wanted)?.cellIndex ?? -1, name);
    if (at < 0) throw new Error(`no column « ${name} »`);
    return at;
  };
  const line = (grid, row) => grid.getByRole("row").filter({ hasText: row }).first();
  const cell = async (grid, row, column) => line(grid, row).getByRole("gridcell").nth(await col(grid, column));
  const number = async (grid, row) => (await (await cell(grid, row, "N°")).innerText()).trim();
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  // The notices of the background tasks that ended are closed, without moving the pointer.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.evaluate((button) => button.click()).catch(() => {}); await p.waitForTimeout(300);
    }
  };
  // Down a long grid, fast, until the row is about `share` of its height.
  const reach = async (grid, row, share = 0.4) => {
    const g = await grid.evaluate((table) => {
      let e = table;
      while (e && !(/auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 4)) e = e.parentElement;
      const b = (e ?? table).getBoundingClientRect();
      return { x: b.x, y: b.y, width: b.width, height: Math.min(b.height, innerHeight - b.y) };
    });
    // Over the column of the predecessors: over a label, the tooltip of a description opens and holds the wheel.
    const h = await grid.getByRole("columnheader").nth(await col(grid, grid === planning ? "Prédécesseurs" : "Qté")).boundingBox();
    await v.point(h.x + h.width / 2, g.y + g.height * 0.55);
    for (let i = 0; i < 40 && !(await line(grid, row).count()); i++) { await v.scroll(1300, 0.3); await p.waitForTimeout(120); }
    const r = await line(grid, row).boundingBox();
    if (!r) return;
    const delta = r.y - (g.y + g.height * share);
    if (Math.abs(delta) > 30) await v.scroll(delta, 0.9);
    await p.waitForTimeout(300);
  };
  // A value typed in a cell: click, keys, Enter.
  // After an insertion, the grid is drawn again in two steps: the target must stop moving before it is aimed at,
  // and the value is checked to be there (a take whose keys landed elsewhere must fail, not pass).
  const steady = async (target) => {
    let last = "", same = 0;
    for (let i = 0; i < 50 && same < 2; i++) {
      const b = await target.boundingBox().catch(() => null);
      const now = b ? `${Math.round(b.x)},${Math.round(b.y)}` : "";
      same = now && now === last ? same + 1 : 0; last = now;
      await p.waitForTimeout(160);
    }
  };
  const enter = async (grid, target, text, { delay = 130, check = text } = {}) => {
    await settled(grid); await steady(target);
    await v.click(target, { after: 0.4 });
    await p.keyboard.type(text, { delay }); await v.pause(0.5); await p.keyboard.press("Enter"); await settled(grid);
    const wanted = check.replace(/\D/g, "");
    for (let i = 0; i < 25; i++) { if ((await target.innerText().catch(() => "")).replace(/\D/g, "").includes(wanted)) return; await p.waitForTimeout(200); }
    throw new Error(`the entry « ${text} » is not in the cell aimed at`);
  };
  const only = main.getByRole("button", { name: "Écarts seulement" });
  const differences = async (grid) => {
    if ((await only.getAttribute("aria-pressed")) !== "true") await v.click(only);
    await settled(grid); await v.settle();
  };
  // A date typed in a native field: day, month, year.
  const date = async (field, digits) => {
    await v.click(field, { left: 24, after: 0.3 });
    await p.keyboard.type(digits, { delay: 110 });
    await p.waitForTimeout(500);
  };
  // A column widened by dragging its separator (a display preference of the account), off camera.
  const widen = async (name, by) => {
    const s = main.getByRole("separator", { name: `Largeur de la colonne ${name}` });
    if (!(await s.count())) return;
    const b = await s.boundingBox();
    await p.mouse.move(b.x + b.width / 2, b.y + 12); await p.mouse.down(); await p.mouse.move(b.x + b.width / 2 + by, b.y + 12, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(400);
  };

  const planning = p.getByRole("treegrid", { name: "Grille de planning" });
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const cmds = main.getByRole("region", { name: "Commandes" });
  const dependents = main.getByRole("table", { name: "Avenants et chiffrages des risques" });
  const history = main.getByRole("table", { name: "Historique des révisions" });
  const amount = main.getByText("Montant de l’avenant :").first();

  await v.signIn("mathieu.lacroix@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("Les avenants", "Préparer un avenant, laisser le projet avancer, le mettre à jour, puis le contractualiser");
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(PROJECT).first().click(); await p.waitForURL(/\/planning/); await planning.waitFor(); await v.settle();
    // Display preferences of the account: a modified date carries one more mark, which asks for some width.
    await widen("Libellé", -70); await widen("Début", 32); await widen("Fin", 32);
    await side("Gestion des révisions").click(); await p.waitForURL(/\/revisions(\?|$)/); await history.waitFor(); await v.settle(); await p.waitForTimeout(1200);
  });

  // 1. Preparing the amendment
  await away();
  await v.say("La station de communication tactique est en cours de réalisation. Son client demande un complément : quarante kits, pour installer la station sur un véhicule léger. Ce changement de périmètre fera l’objet d’un avenant.", async () => {
    await v.pause(4); await v.aim(banner.getByRole("button").first());
  });
  await v.say("Sur la page « Gestion des révisions », la commande « Préparer un avenant » demande un libellé.", async () => {
    await v.pause(1.6);
    await v.click(cmds.getByRole("button", { name: "Préparer un avenant" }));
    await v.type(cmds.getByRole("form", { name: "Préparer un avenant" }).getByRole("textbox", { name: "Libellé de l’avenant" }), AMENDMENT, { delay: 60 });
  });
  await v.say("L’avenant est créé à part du projet : rien n’est fusionné pour l’instant.", async () => {
    await v.pause(1.2);
    await v.click(cmds.getByRole("form", { name: "Préparer un avenant" }).getByRole("button", { name: "Créer l’avenant" }));
    await p.waitForURL(/\/planning\?structure=/, { timeout: 60_000 }); await planning.waitFor({ timeout: 60_000 }); await v.settle(); await settled(planning);
    await away();
  });
  await v.say("Il s’ouvre dans la grille de planning. Le bandeau dit ce que l’écran lit : non plus le projet, mais l’avenant. Celui-ci naît copie du projet, avec ses trois cent cinquante-deux tâches, et son montant est nul.", async () => {
    await v.pause(2.4); await v.aim(banner.getByRole("tab", { name: /Avenants/ })); await v.pause(1.2);
    await v.aim(banner.getByRole("button", { name: /^Changer d’avenant/ })); await v.pause(3.4);
    await v.aim(main.getByText(/352 tâches/).first(), { left: 60 }); await v.pause(2.2);
    await v.aim(amount);
  });
  if (STOP <= 1) return;

  // 2. The schedule of the amendment
  const creating = p.getByRole("dialog", { name: /^Insérer/ });
  const insert = async (below, label) => {
    await steady(await cell(planning, below, "Libellé"));
    await v.click(await cell(planning, below, "Libellé"), { left: 220, after: 0.4 });
    await p.keyboard.press("Insert"); await creating.waitFor(); await v.pause(0.7);
    await p.keyboard.type(label, { delay: 45 }); await v.pause(0.5); await p.keyboard.press("Enter");
    await creating.waitFor({ state: "hidden" }); await settled(planning);
  };
  await v.say("Descendons jusqu’à la production. Nous y ajoutons deux tâches : l’étude du kit d’installation, puis la fabrication des quarante kits.", async () => {
    await reach(planning, AFTER, 0.3);
    await insert(AFTER, STUDY);
  });
  await v.say("Une tâche s’insère d’une touche, sous la ligne choisie. Elle naît d’un jour, sans prédécesseur.", async () => {
    await insert(STUDY_ROW, MAKING);
  });
  await v.say("Donnons quinze jours à l’étude, qui suivra la recette usine du lot 3.", async () => {
    await enter(planning, await cell(planning, STUDY_ROW, "Durée"), "15 j");
    await enter(planning, await cell(planning, STUDY_ROW, "Prédécesseurs"), await number(planning, LOT3));
  });
  await v.say("Et vingt jours à la fabrication, qui suivra l’étude.", async () => {
    await enter(planning, await cell(planning, MAKING_ROW, "Durée"), "20 j");
    await enter(planning, await cell(planning, MAKING_ROW, "Prédécesseurs"), await number(planning, STUDY_ROW));
  });
  await v.say("La recette du projet devra attendre les kits : ajoutons la fabrication aux prédécesseurs de la préparation de la recette.", async () => {
    await v.aim(await cell(planning, PREPARATION, "Libellé"), { left: 160 }); await v.pause(2);
    const before = (await (await cell(planning, PREPARATION, "Prédécesseurs")).innerText()).trim();
    const making = await number(planning, MAKING_ROW);
    await enter(planning, await cell(planning, PREPARATION, "Prédécesseurs"), `${before};${making}`, { delay: 90, check: making });
  });
  await away();
  await v.say("« Écarts seulement » ne garde que ce que l’avenant change. Les tâches qu’il ajoute portent un plus ; celles qu’il modifie, un M.", async () => {
    await v.pause(0.6); await differences(planning);
    await v.aim(line(planning, STUDY_ROW).getByRole("gridcell").first()); await v.pause(1.8);
    await v.aim(line(planning, PREPARATION).getByRole("gridcell").first());
  });
  await v.say("La recette prononcée passe ainsi du 11 février au 8 mars 2027 : au survol, la grille rappelle la date du projet. Le soutien en service se décale à sa suite.", async () => {
    await v.aim(await cell(planning, ACCEPTED, "Libellé"), { left: 120 }); await v.pause(1.2);
    await v.aim(await cell(planning, ACCEPTED, "Fin")); await v.pause(3.6);
    await v.aim(await cell(planning, /Soutien en service — année 1/, "Début"));
  });
  if (STOP <= 2) return;

  // 3. The estimate of the amendment
  await away();
  const adding = p.getByRole("dialog", { name: "Insérer une ligne" });
  const addLine = async (task, nature, kind, typed, option, quantity) => {
    await settled(estimate); await steady(await cell(estimate, task, "Libellé"));
    await v.click(await cell(estimate, task, "Libellé"), { after: 0.3, left: 220 });
    await p.keyboard.press("Insert"); await adding.waitFor();
    await v.click(adding.getByRole("button", { name: nature, exact: true }), { after: 0.4 });
    if (kind === "Rôle") { const node = adding.getByLabel("Nœud", { exact: true }); await v.aim(node); await node.selectOption({ index: 0 }); await p.waitForTimeout(300); }
    await v.click(adding.getByRole("combobox", { name: kind }), { after: 0.2 });
    await p.keyboard.type(typed, { delay: 80 });
    await v.click(p.getByRole("option", { name: option }).first(), { after: 0.3 });
    await v.type(adding.getByRole("textbox", { name: "Quantité" }), quantity, { delay: 70 });
    await v.click(adding.getByRole("button", { name: "Insérer", exact: true }), { after: 0.4 });
    await adding.waitFor({ state: "hidden" }); await settled(estimate);
  };
  await v.say("Reste à chiffrer l’avenant, dans sa grille de devis.", async () => {
    await v.click(side("Chiffrage et devis")); await p.waitForURL(/\/estimate\?/); await estimate.waitFor({ timeout: 60_000 }); await v.settle(); await settled(estimate);
    // The key figures, folded, leave their room to the grid.
    const fold = main.getByText("Chiffres clés", { exact: true }).first();
    if (await main.getByText("Indicateurs du devis").first().isVisible().catch(() => false)) await v.click(fold, { after: 0.5 });
    await differences(estimate);
  });
  await v.say("Sous l’étude, nous insérons une ligne de main-d’œuvre : un ingénieur de conception mécanique, pour cent soixante heures.", async () => {
    await addLine(STUDY_ROW, "Main-d'œuvre", "Rôle", "conception méc", /Ingénieur conception mécanique/, "1");
    await enter(estimate, await cell(estimate, /—\s*Ingénieur conception mécanique/, "Charge (h)"), "160");
  });
  await v.say("Sous la fabrication, un achat de pièces mécaniques : quarante kits, à mille quatre cent cinquante euros l’unité.", async () => {
    await addLine(MAKING_ROW, "Achats d'équipements", "Catégorie", "méca", /Pièces mécaniques/, "40");
    await enter(estimate, await cell(estimate, /Pièces mécaniques/, "Débours unit."), "1450");
  });
  await v.say("Le montant de l’avenant suit chaque saisie. C’est l’écart net qu’il fait au projet : un peu moins de soixante-quinze mille euros, ventilés par nature de coût.", async () => {
    await v.aim(amount); await v.pause(4.5);
    await v.aim(main.getByText(/^Achats d'équipements \+/).first());
  });
  if (STOP <= 3) return;

  // 4. Meanwhile, the project goes on
  await v.say("Un avenant se négocie, et pendant ce temps le projet avance. Revenons à l’onglet « Projet » : la structure principale compte toujours trois cent cinquante-deux tâches. L’avenant ne l’a pas touchée.", async () => {
    await v.pause(3.4);
    await v.click(banner.getByRole("tab", { name: "Projet" }));
    await p.waitForURL((u) => !u.search.includes("structure=")); await estimate.waitFor({ timeout: 60_000 }); await v.settle(); await settled(estimate);
    await v.aim(main.getByText(/Structure principale/).first(), { left: 80 });
  });
  const todo = p.getByRole("region", { name: "Non démarrées" });
  const doing = p.getByRole("region", { name: "Démarrées", exact: true });
  const card = todo.getByRole("listitem").filter({ hasText: STARTED });
  await v.click(side("Kanban — démarrage des tâches")); await p.waitForURL(/\/kanban/); await v.settle();
  await todo.getByRole("listitem").first().waitFor(); await p.waitForTimeout(400);
  await v.say("Le suivi continue dans la révision en cours. Au Kanban, le câblage des cartes du lot 4 est démarré, à la date du 15 décembre.", async () => {
    await v.pause(1.8);
    await v.click(card.getByText(STARTED), { after: 0.5 });
    await v.click(card.getByRole("button", { name: /^Gestes de la tâche/ }), { after: 0.5 });
    await v.click(p.getByRole("menuitem", { name: "Démarrer" }));
    await date(card.getByLabel("Date de l’événement"), "15122026");
    await v.click(card.getByRole("button", { name: "Démarrer" }));
    await doing.getByRole("listitem").filter({ hasText: STARTED }).waitFor({ timeout: 30_000 });
    await v.aim(doing.getByRole("listitem").filter({ hasText: STARTED }).getByText(STARTED));
  });
  await v.say("Le planning du projet évolue, lui aussi.", async () => {
    await v.click(side("Planification")); await p.waitForURL(/\/planning/); await planning.waitFor({ timeout: 60_000 }); await v.settle(); await settled(planning);
    await reach(planning, REPLANNED, 0.3);
  });
  await v.say("L’intégration des coffrets du lot 4 est replanifiée : treize jours au lieu de dix. La livraison des derniers équipements glisse au 19 janvier, et la recette prononcée au 16 février.", async () => {
    await v.aim(await cell(planning, REPLANNED, "Libellé"), { left: 160 }); await v.pause(1.6);
    await enter(planning, await cell(planning, REPLANNED, "Durée"), "13 j");
    await v.pause(0.8); await v.aim(await cell(planning, DELIVERY, "Fin")); await v.pause(2.2);
    await v.aim(await cell(planning, ACCEPTED, "Fin"));
  });
  if (STOP <= 4) return;

  // 5. The amendment is out of date: its update
  const row = dependents.getByRole("row").filter({ hasText: AMENDMENT });
  await v.say("Retour à la gestion des révisions. L’avenant figure au tableau des avenants et chiffrages des risques, avec son montant. Son état : à actualiser. Le projet a changé depuis que l’avenant en a pris copie.", async () => {
    await v.click(side("Gestion des révisions")); await p.waitForURL(/\/revisions(\?|$)/); await dependents.waitFor(); await v.settle();
    await v.aim(row.getByRole("link", { name: AMENDMENT })); await v.pause(3);
    await v.aim(row.getByText(/^\+/).first()); await v.pause(2.2);
    await v.aim(row.getByText(/À actualiser depuis/));
  });
  await v.say("La mise à jour reporte dans l’avenant ce que le projet a reçu depuis, sans rien changer de ce que nous y avons saisi. Elle précède toujours la contractualisation.", async () => {
    await v.pause(1); await v.aim(row.getByText(/Sa contractualisation commence/)); await v.pause(5.5);
    await v.aim(row.getByRole("link", { name: AMENDMENT }));
  });
  const notice = main.getByRole("status").filter({ hasText: "mis à jour d’office" });
  await v.say("Ouvrons l’avenant. Ici, la mise à jour ne signale rien : Waterfall l’applique d’office, et le dit.", async () => {
    await v.pause(0.6);
    await v.click(row.getByRole("link", { name: AMENDMENT }));
    await p.waitForURL(/\/planning\?structure=/, { timeout: 60_000 }); await planning.waitFor({ timeout: 60_000 });
    await notice.waitFor({ timeout: 60_000 }); await v.settle(); await settled(planning);
    await v.aim(notice, { left: 300 });
  });
  await v.say("Si le projet et l’avenant avaient changé la même valeur, celle de l’avenant serait gardée, et un compte rendu serait présenté, à confirmer.");
  await v.say("L’avenant repose désormais sur le projet d’aujourd’hui. Ce qu’il désigne n’a pas changé ; sa base, elle, a suivi : la recette prononcée, que le projet place maintenant au 16 février, passe au 8 mars avec l’avenant.", async () => {
    await differences(planning); await away(); await v.pause(1.5);
    await v.aim(line(planning, STUDY_ROW).getByRole("gridcell").first()); await v.pause(2.5);
    await v.aim(await cell(planning, ACCEPTED, "Libellé"), { left: 120 }); await v.pause(1);
    await v.aim(await cell(planning, ACCEPTED, "Fin"));
  });
  if (STOP <= 5) return;

  // 6. Making it contractual: the merge
  const merging = main.getByRole("form", { name: "Contractualiser l’avenant" });
  await away();
  await v.say("Le client a signé l’avenant. « Contractualiser l’avenant » présente d’abord le compte rendu de la fusion : le montant, puis ce qui rejoindra le projet — deux tâches, deux lignes de devis et trois liaisons.", async () => {
    await v.pause(1.6);
    await v.click(main.getByRole("button", { name: "Contractualiser l’avenant" }));
    await merging.getByRole("list", { name: "Écarts par objet" }).waitFor({ timeout: 60_000 }); await p.waitForTimeout(500);
    await v.aim(merging.getByText("Compte rendu de la fusion"), { left: 40 }); await v.pause(2.2);
    await v.aim(merging.getByText("Montant de l’avenant :"), { left: 60 }); await v.pause(2.4);
    await v.aim(merging.getByRole("list", { name: "Écarts par objet" }), { left: 60 });
  });
  await v.say("La fusion marque la révision en cours, et lui demande donc un nom de version : « Avenant n°2 ». Une description peut l’accompagner.", async () => {
    await v.pause(2.6);
    await v.type(merging.getByRole("textbox", { name: "Nom de version" }), VERSION, { delay: 70 });
    const description = merging.getByRole("textbox", { name: /^Description/ });
    await v.click(description, { after: 0.2 });
    await p.keyboard.type("Quarante kits d’installation sur véhicule léger : étude et fabrication. Recette prononcée reportée au 8 mars 2027.", { delay: 22 });
  });
  const done = main.getByRole("status").filter({ hasText: "est la nouvelle révision de référence" });
  await v.say("Confirmons la fusion. Elle est confiée au traitement de fond.", async () => {
    await v.pause(0.8);
    await v.click(merging.getByRole("button", { name: "Confirmer la fusion" }), { after: 0.1 });
    // The focus comes back to « Contractualiser l’avenant », whose tooltip would open: it is taken away at once.
    await v.offCamera(async () => { await merging.waitFor({ state: "hidden", timeout: 30_000 }).catch(() => {}); await p.evaluate(() => document.activeElement?.blur()); await p.waitForTimeout(700); });
    await away();
  });
  await v.offCamera(async () => {
    await done.waitFor({ timeout: 240_000 }); await v.settle();
    await p.getByText(/^Tâche terminée\s*:\s*Fusion/).first().waitFor({ timeout: 8000 }).catch(() => {});
    await p.evaluate(() => document.activeElement?.blur());
    await tidy(); await p.waitForTimeout(500);
  });
  await v.say("La fusion est terminée. La révision produite, « Avenant n°2 », se lit désormais en lecture seule : elle est la nouvelle référence du projet.", async () => {
    await v.aim(done, { left: 300 }); await v.pause(3.4);
    await v.aim(banner.getByRole("button").first());
  });
  if (STOP <= 6) return;

  // 7. The history
  await v.say("Dans l’historique des révisions, l’avenant numéro deux porte la marque « Référence ». Le budget de référence et les dates contractuelles du projet sont désormais les siens ; l’ancienne référence reste consultable.", async () => {
    await v.click(done.getByRole("link", { name: "Voir les révisions" })); await p.waitForURL(/\/revisions(\?|$)/); await history.waitFor(); await v.settle();
    const marked = history.getByRole("row").filter({ hasText: VERSION }).first();
    await v.aim(marked.getByText(VERSION, { exact: true }).first()); await v.pause(2.6);
    await v.aim(marked.getByText("Référence", { exact: true }).first());
  });
  await v.say("La colonne « Avenants » en garde le parcours : créé et fusionné dans cette révision. Et le projet conserve ce qu’il a reçu entre-temps : le démarrage du câblage, et la replanification du lot 4.", async () => {
    await v.aim(history.getByRole("row").filter({ hasText: VERSION }).first().getByText(/créé et fusionné/).first());
  });
  await away();
  await v.say("Préparer à part, laisser le projet avancer, mettre à jour, puis fusionner : dans Waterfall, l’avenant déplace la référence sans interrompre le suivi.");
  await v.pause(1);
}
