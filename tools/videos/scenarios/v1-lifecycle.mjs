// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 1 — The life cycle of a project and the management of its revisions.
const LABEL = process.env.LABEL ?? "Supervision d’un parc éolien en mer";
const STOP = Number(process.env.STOP ?? 99);

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const col = (grid, name) => grid.getByRole("columnheader", { name }).first().evaluate((c) => c.cellIndex);
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();

  if (process.env.ONLY === "9") { await v.offCamera(() => p.goto("about:blank")); await story(); return; }
  await v.signIn("sophie.garnier@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("Le cycle de vie d’un projet", "De la création à la clôture, et la gestion des révisions");
  await v.offCamera(async () => { await p.goto(v.FRONT + "/"); await v.settle(); });

  // 1. Creation
  await v.say("Dans Waterfall, un projet suit un cycle de vie en six états. Deux d’entre eux, Chiffrage et En cours, ne se décident jamais d’un clic : ils découlent de ce que vous faites. Voyons-le sur un projet neuf.");
  await v.say("Créons le projet.", () => v.click(p.getByRole("button", { name: /Créer un projet/ })));
  const d = p.getByRole("dialog", { name: "Créer un projet" });
  await v.say("Un libellé, un client et une activité suffisent. Le code projet peut attendre la commande.", async () => {
    await v.type(d.getByRole("textbox", { name: "Libellé" }), LABEL);
    await v.type(d.getByRole("textbox", { name: "Client" }), "Éolia Atlantique");
    await v.aim(d.getByLabel("Activité")); await d.getByLabel("Activité").selectOption({ label: "EN — Énergie" });
  });
  await v.click(d.getByRole("button", { name: "Créer" }));
  await p.waitForURL(/\/settings/); await v.settle();
  await v.say("Le projet naît à l’état Créé, et vous en êtes le chef de projet.");
  if (STOP <= 1) return;

  // 2. The life cycle
  await v.click(side("Cycle de vie du projet")); await v.settle();
  await v.say("La page Cycle de vie dit l’état du projet, le prochain état visé et le fait qui y mène : ici, la création de la première révision.");
  if (STOP <= 2) return;

  // 3. Work breakdown and schedule
  await v.click(side("Paramètres de projets")); await v.settle();
  const sec = main.getByRole("region", { name: "Lotissement" });
  const tree = sec.getByRole("treegrid", { name: "Lotissement" });
  const add = async (label) => {
    await v.click(tree.getByRole("row", { name: /Poste$/ }).first().getByText("Poste", { exact: true }), { after: 0.3 });
    await v.click(sec.getByRole("button", { name: /^Ajouter un livrable/ }), { after: 0.3 });
    const dl = p.getByRole("dialog", { name: /^Nouveau livrable/ });
    await v.type(dl.getByRole("textbox", { name: "Libellé" }), label, { delay: 30 });
    await v.click(dl.getByRole("button", { name: "Créer" }), { after: 0.5 });
  };
  await v.say("Décrivons ce que nous vendons. Le lotissement porte déjà un lot et un poste ; ajoutons-lui trois livrables.", async () => {
    await sec.scrollIntoViewIfNeeded();
    await add("Études et spécifications");
  });
  await add("Logiciel de supervision");
  await add("Mise en service");
  if (STOP <= 3) return;
  await v.say("À partir du lotissement, Waterfall engendre le planning : une tâche par livrable, et les jalons de fin.", () =>
    v.click(p.getByRole("region", { name: "Engendrer le planning" }).getByRole("button", { name: "Engendrer le planning" })));
  await p.waitForURL(/\/revisions\/[^/]+\/planning/, { timeout: 60_000 }); await v.settle();
  await v.say("Le planning est là, dans une première révision. Et le projet est passé, de lui-même, à l’état Chiffrage.", () => v.aim(p.getByRole("complementary").getByText("Chiffrage", { exact: true }).first()));
  if (STOP <= 4) return;

  // 4. Schedule: durations and links
  const planning = p.getByRole("treegrid", { name: "Grille de planning" });
  const pcell = async (label, column) => planning.getByRole("row", { name: new RegExp(label) }).first().getByRole("gridcell").nth(await col(planning, column));
  const enter = async (grid, cell, text) => { await v.click(cell, { after: 0.15 }); await p.keyboard.type(text, { delay: 60 }); await p.keyboard.press("Enter"); await settled(grid); };
  await v.say("Donnons une durée à chaque tâche, puis enchaînons-les : la deuxième après la première, la troisième après la deuxième.", async () => {
    await enter(planning, await pcell("Études et spécifications", "Durée"), "40 j");
    await enter(planning, await pcell("Logiciel de supervision", "Durée"), "90 j");
    await enter(planning, await pcell("Mise en service", "Durée"), "30 j");
    await enter(planning, await pcell("Logiciel de supervision", "Prédécesseurs"), "3");
    await enter(planning, await pcell("Mise en service", "Prédécesseurs"), "4");
  });
  await v.pause(1);
  if (STOP <= 5) return;

  // 5. Estimate
  await v.click(side("Chiffrage et devis")); await v.settle();
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const ecell = async (label, column) => estimate.getByRole("row", { name: new RegExp(label) }).first().getByRole("gridcell").nth(await col(estimate, column));
  const line = async (task, role, option, quantity, hours, slow) => {
    await v.click(await ecell(task, "Libellé"), { after: 0.2 });
    await p.keyboard.press("Insert");
    const dl = p.getByRole("dialog", { name: "Insérer une ligne" });
    await v.click(dl.getByRole("button", { name: "Main-d'œuvre", exact: true }), { after: 0.3 });
    const node = dl.getByLabel("Nœud", { exact: true });
    await v.aim(node); await node.selectOption({ index: 0 }); await p.waitForTimeout(300);
    await v.click(dl.getByRole("combobox", { name: "Rôle" }), { after: 0.2 });
    await p.keyboard.type(role, { delay: slow ? 70 : 30 });
    await v.click(p.getByRole("option", { name: option }).first(), { after: 0.3 });
    await v.type(dl.getByRole("textbox", { name: "Quantité" }), quantity, { delay: 60 });
    await v.click(dl.getByRole("button", { name: "Insérer", exact: true }), { after: 0.4 });
    await settled(estimate);
    await enter(estimate, await ecell(option.source ?? option, "Charge (h)"), hours);
  };
  await v.say("Passons au devis. Sous chaque tâche, nous insérons une ligne de main-d’œuvre : un rôle du référentiel, une quantité et une charge en heures. Le montant se calcule avec les taux de l’activité.", () =>
    line("Études et spécifications", "Archi", /Architecte système/, "1", "400", true));
  await line("Logiciel de supervision", "Dév", /Développeur/, "2", "900");
  await line("Mise en service", "Metteur", /Metteur en service/, "1", "250");
  await v.say("En tête de page, le total du devis se met à jour.", () => v.aim(main.getByText("Total du devis").first()));
  if (STOP <= 6) return;

  // The notices of the background tasks that ended are closed, and the pointer leaves the command it just clicked.
  const tidy = async () => {
    const note = p.getByText(/^Tâche terminée/).first();
    if (process.env.DUMP && await note.count()) console.log("NOTICE:", await note.evaluate((e) => e.closest("li, [role=status], section, div[class*=toast]")?.outerHTML.slice(0, 900) ?? e.parentElement.parentElement.outerHTML.slice(0, 900)));
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.click({ timeout: 2000 }).catch(() => {}); await p.waitForTimeout(250);
    }
    await v.aim(main.getByRole("heading").first());
  };

  // 6. Marking offer v1
  const cmds = main.getByRole("region", { name: "Commandes" });
  const history = main.getByRole("table", { name: "Historique des révisions" });
  const mark = async (name, description) => {
    await v.click(cmds.getByRole("button", { name: "Marquer la révision" }));
    const f = cmds.getByRole("form", { name: "Marquer la révision" });
    await v.type(f.getByRole("textbox", { name: "Nom de version" }), name);
    const desc = f.getByRole("textbox", { name: "Description (facultative)" });
    await v.click(desc, { after: 0.2 }); await p.keyboard.press("ControlOrMeta+a"); await p.keyboard.type(description, { delay: 28 });
    await v.click(f.getByRole("button", { name: "Marquer", exact: true }));
    await history.getByRole("row").filter({ hasText: name }).filter({ hasText: "Marquée" }).first().waitFor({ timeout: 90_000 });
    await v.settle();
    await tidy();
  };
  await v.click(side("Gestion des révisions")); await v.settle();
  await v.say("L’offre est prête. Pour la figer, nous marquons la révision : elle reçoit un nom de version et une description, et ne sera plus jamais modifiée.", () =>
    mark("Offre v1", "Première offre : études, logiciel de supervision et mise en service."));
  await v.say("La révision marquée rejoint l’historique. Elle reste consultable à tout moment.");
  if (STOP <= 7) return;

  // 7. Offer v2
  const open = async () => {
    await v.click(main.getByRole("button", { name: "Ouvrir une révision en cours" }));
    await v.click(main.getByRole("button", { name: "Ouvrir la révision" }));
    await history.getByRole("row").filter({ hasText: "En cours d’élaboration" }).first().waitFor({ timeout: 90_000 });
    await v.settle();
    await tidy();
  };
  await v.say("Le client négocie. Pour revoir l’offre, nous ouvrons une nouvelle révision en cours : elle repart de la précédente.", open);
  await v.click(side("Chiffrage et devis")); await v.settle();
  await v.say("Nous réduisons la charge de développement, de neuf cents à sept cent cinquante heures.", async () => {
    await enter(estimate, await ecell("Développeur", "Charge (h)"), "750");
  });
  await v.click(side("Gestion des révisions")); await v.settle();
  await v.say("Puis nous marquons cette seconde offre.", () => mark("Offre v2", "Optimisation budgétaire : charge de développement réduite."));
  if (STOP <= 8) return;

  // 8. Reference and project code
  await v.say("Le client passe commande sur l’offre v2. Nous la désignons comme référence : c’est contre elle que le projet sera piloté.", async () => {
    await v.click(history.getByRole("row").filter({ hasText: "Offre v2" }).first().getByRole("button", { name: "Désigner comme référence" }));
    await v.click(history.getByRole("button", { name: "Confirmer la désignation" }));
    await v.settle();
  });
  await v.click(side("Cycle de vie du projet")); await v.settle();
  await v.say("Le projet est encore en Chiffrage. La page Cycle de vie dit ce qui manque pour passer à En cours : le code projet.");
  await v.say("Tant qu’il est en Chiffrage, un projet peut aussi sortir du cycle : déclaré perdu si l’offre n’est pas retenue, ou abandonné.", () => v.aim(main.getByRole("button", { name: "Déclarer le projet perdu" })));
  await v.click(side("Paramètres de projets")); await v.settle();
  await v.say("Saisissons-le.", async () => {
    await v.click(main.getByRole("button", { name: "Modifier le projet" }));
    const de = p.getByRole("dialog", { name: /^Modifier/ });
    await v.type(de.getByRole("textbox", { name: /^Code projet/ }), "EN.2701");
    await v.click(de.getByRole("button", { name: "Enregistrer" }));
    await v.settle();
  });
  await v.say("Référence désignée, code renseigné : le projet passe à En cours, sans autre geste.", () => v.aim(p.getByRole("complementary").getByText("En cours", { exact: true }).first()));
  if (STOP <= 9) return;
  await story();

  // 9. A project with a history: the Station, then the Drone
  async function story() {
    await v.offCamera(async () => { await p.context().clearCookies(); });
    await v.signIn("mathieu.lacroix@acme.example");
    await v.offCamera(async () => { await p.goto(v.FRONT + "/"); await v.settle(); });
    await v.say("Voyons maintenant un projet qui a vécu : la station de communication tactique, en cours depuis plus d’un an.", async () => {
      await v.click(main.getByText("Station de communication tactique").first(), { left: 40 }); await p.waitForURL(/\/planning/); await v.settle();
    });
    await v.click(side("Gestion des révisions")); await v.settle();
    await v.say("Son historique raconte le projet : trois offres successives, la commande, puis une révision marquée à chaque revue mensuelle, et un avenant signé en cours de route.", async () => {
      await v.pause(2); await v.scroll(900, 5); await v.pause(1); await v.scroll(1200, 5);
    });
    await v.say("Chaque révision marquée garde son planning, son devis et ses risques tels qu’ils étaient ce jour-là.", () => v.scroll(-2100, 3));
    await v.click(side("Cycle de vie du projet")); await v.settle();
    await v.say("Côté cycle de vie, l’historique des états date chaque transition : la création, le passage à Chiffrage, puis à En cours.", () => v.aim(main.getByText("Historique des états").first()));
    await v.say("Un projet en cours ne connaît plus que deux sorties : le terminer, ou l’abandonner. Elles sont définitives, et le projet devient consultable en lecture seule.", async () => {
      await v.aim(main.getByRole("button", { name: "Terminer le projet" })); await v.pause(1.6);
      await v.aim(main.getByRole("button", { name: "Abandonner le projet" }));
    });
    await v.click(side("Liste des projets")); await v.settle();
    if (await main.getByText("Effacer les filtres").count()) {
      await v.say("La liste des projets masque par défaut les projets sortis du cycle. Effaçons le filtre.", () => v.click(main.getByText("Effacer les filtres")));
      await v.settle();
    }
    await v.say("Le calculateur pour drone tactique est à l’état Terminé : son histoire reste entière, mais plus rien ne s’y modifie.", async () => {
      await v.click(main.getByText("Calculateur de charge utile pour drone tactique").first(), { left: 40 }); await v.settle();
      await v.click(side("Cycle de vie du projet")); await v.settle();
    });
    await v.say("Créé, Chiffrage, En cours, puis Terminé, Perdu ou Abandonné : dans Waterfall, l’état d’un projet dit toujours ce qui s’est réellement passé.");
    await v.pause(1);
  }
}
