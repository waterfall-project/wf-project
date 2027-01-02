// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 4 — Tracking the project: starting tasks, remaining to commit, ending a task, comparing revisions.
// Start: the state `demo-loaded` — ./state.sh restore demo-loaded before each take (the whole scenario writes).
// To tune it: FAST=1 STOP=n node engine.mjs scenarios/v4-project-tracking.mjs
//   1 Kanban · 2 remaining-to-commit grid · 3 workload · 4 marking · 5 comparison (schedule) · 6 comparison (remaining to commit)
const PROJECT = "Station de communication tactique";
const STOP = Number(process.env.STOP ?? 99);
const FROM = Number(process.env.FROM ?? 1); // FROM=5: replays the comparison on a state where the review of January is already marked
const STARTED = "Recette usine du lot 3"; // the task we start, no. 601
const FINISHED = "Intégration des coffrets du lot 3"; // the one we end, no. 599
const REVIEW = "Revue de janvier 2027";
const PREVIOUS = "Revue de décembre 2026";

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const banner = p.getByRole("region", { name: "Contexte de lecture" });
  const away = () => v.aim(main.getByRole("heading", { level: 1 }).first());
  // The headers of the computed columns carry a mark in their accessible name: they are found by their text.
  const col = async (grid, name) => {
    const at = await grid.getByRole("columnheader").evaluateAll((all, wanted) => all.find((c) => c.innerText.trim() === wanted)?.cellIndex ?? -1, name);
    if (at < 0) throw new Error(`no column « ${name} »`);
    return at;
  };
  const head = async (grid, name) => grid.getByRole("columnheader").nth(await col(grid, name));
  // A row by its text (the number and the label follow each other without a blank in the text of the row).
  const line = (grid, row) => grid.getByRole("row").filter({ hasText: row }).first();
  const cell = async (grid, row, column) => line(grid, row).getByRole("gridcell").nth(await col(grid, column));
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  // The notices of the background tasks that ended are closed.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.click({ timeout: 2000 }).catch(() => {}); await p.waitForTimeout(250);
    }
  };
  // Columns checked (or unchecked) in the « Colonnes » menu; `film`: at the pace of the film, otherwise at once.
  const columns = async (names, shown, film) => {
    const button = main.getByRole("button", { name: "Colonnes" });
    for (const name of names) {
      if (!(await p.getByRole("menu").count())) { if (film) await v.click(button, { after: 0.4 }); else { await button.click(); await p.waitForTimeout(300); } }
      const item = p.getByRole("menuitemcheckbox", { name, exact: true });
      if (((await item.getAttribute("aria-checked")) === "true") === shown) continue;
      if (film) await v.click(item, { after: 0.45 }); else { await item.click(); await p.waitForTimeout(300); }
    }
    if (await p.getByRole("menu").count()) await p.keyboard.press("Escape");
    await p.waitForTimeout(400);
  };
  // A grid scrolled, smoothly, until the row is about `share` of its height.
  const reveal = async (grid, row, share = 0.5, seconds = 1.6) => {
    // The window of the grid is the ancestor that scrolls, not the table, which is taller.
    const g = await grid.evaluate((table) => {
      let e = table;
      while (e && !(/auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 4)) e = e.parentElement;
      const b = (e ?? table).getBoundingClientRect();
      return { x: b.x, y: b.y, width: b.width, height: Math.min(b.height, innerHeight - b.y) };
    });
    await v.point(g.x + 420, g.y + g.height * 0.55);
    // Long grids only render the rows near the window: down until the row exists.
    for (let i = 0; i < 40 && !(await line(grid, row).count()); i++) await v.scroll(240, 0.4);
    const r = await line(grid, row).boundingBox();
    if (!r) return;
    const delta = r.y - (g.y + g.height * share);
    if (Math.abs(delta) > 30) await v.scroll(delta, seconds);
    await p.waitForTimeout(300);
  };
  // A date typed in a native field: day, month, year.
  const date = async (field, digits) => {
    await v.click(field, { left: 24, after: 0.3 });
    await p.keyboard.type(digits, { delay: 110 });
    await p.waitForTimeout(500);
  };

  await v.signIn("mathieu.lacroix@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("Le suivi du projet", "Démarrer les tâches, estimer le reste à engager, comparer les révisions");
  const remaining = p.getByRole("treegrid", { name: "Grille de reste à engager" });
  const cmds = main.getByRole("region", { name: "Commandes" });
  const history = main.getByRole("table", { name: "Historique des révisions" });
  if (FROM >= 5) {
    // Without a revision in progress, the project opens on its reference: the review of January is picked in the banner.
    await v.offCamera(async () => {
      await p.goto(v.FRONT + "/"); await v.settle();
      await main.getByText(PROJECT).first().click(); await p.waitForURL(/\/planning/); await v.settle();
      await side("Gestion des révisions").click(); await p.waitForURL(/\/revisions(\?|$)/); await v.settle();
      await banner.getByRole("button").first().click(); await p.waitForTimeout(500);
      await p.getByText(REVIEW).last().click(); await p.waitForTimeout(1500); await v.settle();
    });
  }
  if (FROM < 5) {
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(PROJECT).first().click(); await p.waitForURL(/\/planning/); await v.settle();
    // Display preferences of the account: the remaining-to-commit grid fits the window without the outlays.
    await side("Estimation du reste à engager").click(); await p.waitForURL(/\/remaining/); await remaining.waitFor(); await v.settle();
    await columns(["Lignes propres ouvertes", "Objet désactivé", "Débours unit. à la revue précédente", "Débours unit."], false);
    await side("Kanban — démarrage des tâches").click(); await p.waitForURL(/\/kanban/); await v.settle();
    await p.getByRole("region", { name: "Non démarrées" }).getByRole("listitem").first().waitFor(); await p.waitForTimeout(1200);
  });

  // 1. The Kanban: starting a task
  const todo = p.getByRole("region", { name: "Non démarrées" });
  const doing = p.getByRole("region", { name: "Démarrées", exact: true });
  const finished = p.getByRole("region", { name: "Terminées" });
  await away();
  await v.say("La station de communication tactique est un projet en cours, piloté contre sa référence. Son suivi se fait dans la révision en cours, issue de la revue de décembre.", async () => {
    await v.pause(5); await v.aim(banner.getByRole("button").first());
  });
  await v.say("Première étape, le Kanban. Il répartit les tâches en trois colonnes : non démarrées, démarrées, terminées. Aucun pourcentage ne se saisit : une tâche est démarrée, ou elle ne l’est pas.", async () => {
    await v.pause(2.5); await v.aim(todo.getByRole("heading").first()); await v.pause(1.3);
    await v.aim(doing.getByRole("heading").first()); await v.pause(1.1); await v.aim(finished.getByRole("heading").first());
  });
  const card = todo.getByRole("listitem").filter({ hasText: STARTED });
  await v.say("La recette usine du lot 3 a commencé. Nous choisissons sa carte, puis, dans son menu, « Démarrer ».", async () => {
    await v.pause(2); await v.click(card.getByText(STARTED), { after: 0.8 });
    await v.click(card.getByRole("button", { name: /^Gestes de la tâche/ }), { after: 0.8 });
    await v.click(p.getByRole("menuitem", { name: "Démarrer" }));
  });
  await v.say("Waterfall demande la date de l’événement, et propose celle du jour. Indiquons le 15 décembre, puis validons.", async () => {
    await v.pause(3.5);
    await date(card.getByLabel("Date de l’événement"), "15122026");
    await v.click(card.getByRole("button", { name: "Démarrer" }));
    await doing.getByRole("listitem").filter({ hasText: STARTED }).waitFor({ timeout: 30_000 });
  });
  await v.say("La carte rejoint la colonne « Démarrées ». La tâche garde sa date de démarrage, et ses lignes sont désormais proposées à la réestimation.", async () => {
    await v.aim(doing.getByRole("listitem").filter({ hasText: STARTED }).getByText(STARTED));
  });
  if (STOP <= 1) return;

  // 2. The remaining-to-commit grid: re-estimating, ending
  await v.click(side("Estimation du reste à engager")); await p.waitForURL(/\/remaining/); await remaining.waitFor(); await v.settle(); await settled(remaining);
  const indicators = main.getByRole("region", { name: "Indicateurs du reste à engager" });
  await v.say("La grille de reste à engager ne présente, par défaut, que les tâches démarrées. La recette usine du lot 3 vient d’y entrer, avec ses deux lignes.", async () => {
    await reveal(remaining, new RegExp(STARTED), 0.6);
    await v.aim(await cell(remaining, new RegExp(STARTED), "Libellé"), { left: 200 });
  });
  await v.say("Chaque ligne se lit de gauche à droite : son montant budgété, celui de la référence ; sa charge et son montant réestimés à la revue précédente ; enfin sa charge courante et son montant réestimé.", async () => {
    await v.pause(2.6); await v.aim(await head(remaining, "Montant budgété")); await v.pause(2.6);
    await v.aim(await head(remaining, "Charge (h) à la revue précédente")); await v.pause(1.2); await v.aim(await head(remaining, "Réestimé à la revue précédente")); await v.pause(2);
    await v.aim(await head(remaining, "Charge (h)")); await v.pause(1.2); await v.aim(await head(remaining, "Montant réestimé"));
  });
  await v.say("La réestimation se saisit sur les grandeurs. La recette demandera cent quarante heures de technicien d’essais, au lieu de cent vingt : le montant réestimé suit, et passe de huit mille cinq cent soixante-huit à neuf mille neuf cent quatre-vingt-seize euros.", async () => {
    await v.pause(3);
    await v.click(await cell(remaining, /Technicien d'essais usine/, "Charge (h)"), { after: 0.4 });
    await p.keyboard.type("140", { delay: 140 }); await v.pause(0.5); await p.keyboard.press("Enter"); await settled(remaining);
    await v.pause(2.5); await v.aim(await cell(remaining, /Technicien d'essais usine/, "Montant réestimé"));
  });
  await v.say("En tête de page, les indicateurs suivent. Le reste à engager du projet augmente d’autant, comme l’écart à la revue précédente ; la marge sur le budget de référence baisse du même montant.", async () => {
    await v.aim(indicators.getByText("Reste à engager", { exact: true }), { left: 30 }); await v.pause(3.6);
    await v.aim(indicators.getByText("Écart à la revue précédente"), { left: 30 }); await v.pause(2.4);
    await v.aim(indicators.getByText("Marge sur le budget de référence"), { left: 30 });
  });
  await v.say("L’intégration des coffrets du lot 3, elle, est achevée. Saisissons un reste à engager nul sur sa dernière ligne ouverte.", async () => {
    await v.aim(await cell(remaining, new RegExp(FINISHED), "Libellé"), { left: 200 }); await v.pause(3);
    await v.click(await cell(remaining, /Monteur câbleur/, "Charge (h)"), { after: 0.4 });
    await p.keyboard.type("0", { delay: 140 }); await v.pause(0.5); await p.keyboard.press("Enter");
  });
  const asking = p.getByRole("dialog", { name: "Terminer la tâche" });
  await asking.waitFor({ timeout: 20_000 });
  await v.say("Waterfall comprend que la tâche se termine, et demande la date de sa terminaison : le 14 décembre.", async () => {
    await v.pause(3.2);
    await date(asking.getByLabel("Date de terminaison"), "14122026");
    await v.click(asking.getByRole("button", { name: "Terminer la tâche" }));
    await asking.waitFor({ state: "hidden", timeout: 30_000 }); await settled(remaining);
  });
  await v.say("La tâche est terminée : elle ne compte plus dans le reste à engager, et ses lignes ne se modifient plus. La rouvrir passerait par le Kanban.", async () => {
    await v.aim(await cell(remaining, new RegExp(FINISHED), "Montant réestimé")); await v.pause(3);
    await v.aim(indicators.getByText("Reste à engager", { exact: true }), { left: 30 });
  });
  await v.say("Le bouton « Tâches non démarrées » fait apparaître les autres tâches : l’une d’elles peut être réestimée avant même d’avoir commencé.", async () => {
    await v.aim(main.getByRole("button", { name: "Tâches non démarrées", exact: true }));
  });
  if (STOP <= 2) return;

  // 3. The workload and the spending projection, on the remaining to commit
  await v.say("Depuis cette page, « Charge » et « Dépenses » ouvrent le plan de charge et la projection de dépenses, calculés cette fois sur le reste à engager de la révision en cours.", async () => {
    await v.aim(main.getByRole("link", { name: "Dépenses", exact: true })); await v.pause(1);
    await v.click(main.getByRole("link", { name: "Charge", exact: true }));
    await p.waitForURL(/\/workload/); await main.getByRole("figure", { name: "Charge par rôle et par mois" }).getByRole("img").first().waitFor({ timeout: 60_000 }); await v.settle();
    await v.aim(main.getByLabel("Base", { exact: true }));
  });
  await v.pause(0.8);
  if (STOP <= 3) return;

  // 4. Marking the review of the month
  await v.click(side("Gestion des révisions")); await p.waitForURL(/\/revisions(\?|$)/); await v.settle();
  await v.say("La revue du mois est faite. Nous marquons la révision, en la nommant comme les précédentes : « Revue de janvier 2027 ».", async () => {
    await v.pause(1.5);
    await v.click(cmds.getByRole("button", { name: "Marquer la révision" }));
    const form = cmds.getByRole("form", { name: "Marquer la révision" });
    await v.type(form.getByRole("textbox", { name: "Nom de version" }), REVIEW);
    const description = form.getByRole("textbox", { name: "Description (facultative)" });
    await v.click(description, { after: 0.2 }); await p.keyboard.press("ControlOrMeta+a");
    await p.keyboard.type("Recette usine du lot 3 démarrée, réestimée à 140 heures. Intégration des coffrets du lot 3 terminée.", { delay: 24 });
    await v.click(form.getByRole("button", { name: "Marquer", exact: true }));
    await away(); // otherwise the tooltip of « Marquer la révision », now disabled, opens under the pointer
  });
  await v.offCamera(async () => {
    await history.getByRole("row").filter({ hasText: REVIEW }).filter({ hasText: "Marquée" }).first().waitFor({ timeout: 120_000 });
    await v.settle();
    // Off camera and without moving the pointer: the focus comes back to « Marquer la révision », whose tooltip opens,
    // and the notice of the background task is closed by its button.
    await p.getByText(/^Tâche terminée\s*:\s*Marquage/).first().waitFor({ timeout: 8000 }).catch(() => {});
    await p.evaluate(() => document.activeElement?.blur());
    for (let i = 0; i < 4; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.evaluate((button) => button.click()).catch(() => {}); await p.waitForTimeout(300);
    }
    await p.waitForTimeout(500);
  });
  await v.pause(1); await tidy(); await away();
  await v.say("La revue de janvier rejoint l’historique, en lecture seule. Le projet n’a plus de révision en cours : la prochaine s’ouvrira pour la revue suivante.", async () => {
    await v.aim(history.getByRole("row").filter({ hasText: REVIEW }).first().getByText(REVIEW)); await v.pause(4.5);
    await v.aim(main.getByRole("button", { name: "Ouvrir une révision en cours" }));
  });
  await away(); await v.pause(0.5);
  if (STOP <= 4) return;
  }

  // 5. Comparing the review of January with that of December: the schedule
  const planning = p.getByRole("treegrid", { name: "Grille de planning" });
  const only = p.getByRole("button", { name: "Écarts seulement" });
  await v.say("Qu’a changé cette revue ? Dans l’historique, sur la ligne de la revue de décembre, « Comparer à la révision lue » propose trois grilles. Choisissons la planification.", async () => {
    // From the left of the row: a tooltip open on the row above would cover the button.
    await v.aim(history.getByRole("row").filter({ hasText: PREVIOUS }).first().getByText(PREVIOUS)); await v.pause(2.2);
    await v.click(history.getByRole("row").filter({ hasText: PREVIOUS }).first().getByRole("button", { name: /^Comparer à la révision lue/ }), { after: 2.6 });
    await v.click(p.getByRole("menuitem", { name: "Planification" }));
    await p.waitForURL(/base_revision_id=/, { timeout: 90_000 }); await planning.waitFor({ timeout: 90_000 }); await v.settle(); await settled(planning);
  });
  await away();
  await v.say("Le bandeau le rappelle : la revue de janvier, que nous lisons, est comparée à sa base, la revue de décembre. Les lignes qui diffèrent sont surlignées, et marquées d’un M lorsqu’elles sont modifiées, d’un plus lorsqu’elles sont ajoutées.", async () => {
    await v.aim(banner.getByRole("button").first()); await v.pause(2.2);
    await v.aim(banner.getByRole("button", { name: /changer de base/ })); await v.pause(3.4);
    await v.aim(main.getByText("Modifié", { exact: true }).last());
  });
  await v.say("« Écarts seulement » replie tout ce qui n’a pas changé.", async () => {
    if ((await only.getAttribute("aria-pressed")) !== "true") await v.click(only);
    await settled(planning); await v.settle(); await away();
  });
  await v.say("Affichons l’avancement et les dates réelles de démarrage et de terminaison.", async () => {
    await columns(["Avancement", "Démarrée le", "Terminée le"], true, true);
    await settled(planning);
  });
  await v.say("Nos deux gestes sont là : l’intégration des coffrets, terminée le 14 décembre, et la recette usine, démarrée le 15. Au survol d’une cellule modifiée, Waterfall rappelle la valeur de la base : ici, non démarrée.", async () => {
    await reveal(planning, new RegExp(STARTED), 0.7);
    await v.aim(await cell(planning, new RegExp(FINISHED), "Terminée le")); await v.pause(3.4);
    await v.aim(await cell(planning, new RegExp(STARTED), "Démarrée le")); await v.pause(3);
    // The « Avancement » column has an icon for its only header: it comes before « Démarrée le ».
    await v.aim(planning.getByRole("row", { name: new RegExp(STARTED) }).first().getByRole("gridcell").nth((await col(planning, "Démarrée le")) - 1));
  });
  if (STOP <= 5) return;

  // 6. The same comparison on the remaining to commit, then against the reference
  await away();
  await v.say("La comparaison nous suit d’une grille à l’autre. Sur le reste à engager, avec la même base, la charge du technicien d’essais : cent quarante heures, contre cent vingt en décembre.", async () => {
    await v.click(side("Estimation du reste à engager")); await p.waitForURL(/\/remaining\?.*base_revision_id=/, { timeout: 90_000 }); await remaining.waitFor({ timeout: 90_000 }); await v.settle(); await settled(remaining);
    await reveal(remaining, /602\s*Technicien d'essais usine/, 0.6);
    await v.aim(await cell(remaining, /602\s*Technicien d'essais usine/, "Charge (h)"));
  });
  const amounts = main.getByRole("button", { name: "Écarts de montants" });
  await v.say("Au pied de la grille, le total, celui de la base, et leur écart. « Écarts de montants » ventile cet écart par nature de coût et par sous-projet.", async () => {
    await v.aim(remaining.getByText(/^Écart : Total/).first()); await v.pause(2.6);
    await v.click(amounts);
  });
  const dialog = p.getByRole("dialog", { name: "Écarts de montants à la base" });
  await v.pause(2.6);
  await v.click(dialog.getByRole("button", { name: "Fermer" }));
  await v.say("La base se change depuis le bandeau. Choisissons la référence du projet, l’avenant numéro un : la comparaison mesure alors tout ce qui sépare le projet de son engagement.", async () => {
    await v.pause(1.6);
    await v.click(banner.getByRole("button", { name: /changer de base/ }), { after: 1.6 });
    await v.click(p.getByRole("menu").getByText("Avenant n°1 (référence)"));
    await banner.getByRole("button", { name: /Avenant n°1.*changer de base/ }).waitFor({ timeout: 120_000 });
    await v.settle(); await settled(remaining); await away();
  });
  await v.say("Démarrer, réestimer, terminer, marquer, puis comparer : dans Waterfall, chaque revue garde ce qu’elle a changé, et le montre.");
  await v.pause(1);
}
