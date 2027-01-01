// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 2 — Creating a project by an MS Project import, then going through the planning and estimate grids.
// To tune it: FAST=1 LABEL="Essai V2 x" STOP=n node engine.mjs scenarios/v2-import-and-grids.mjs
import path from "node:path";
import { ASSETS } from "../lib.mjs";
const LABEL = process.env.LABEL ?? "Contrôle-commande d’une centrale hydroélectrique";
const STOP = Number(process.env.STOP ?? 99);
const FILE = path.join(ASSETS, "centrale-hydroelectrique.xml");

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const col = (grid, name) => grid.getByRole("columnheader", { name }).first().evaluate((c) => c.cellIndex);
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const away = () => v.aim(main.getByRole("heading", { level: 1 }).first());
  // The notices of the background tasks that ended are closed.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.click({ timeout: 2000 }).catch(() => {}); await p.waitForTimeout(250);
    }
  };

  await v.signIn("sophie.garnier@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("De MS Project aux grilles de Waterfall", "Importer un planning, puis parcourir les grilles de planning et de devis");
  await v.offCamera(async () => { await p.goto(v.FRONT + "/"); await v.settle(); });

  // 1. Creation
  await v.say("Vous avez déjà un planning dans MS Project ? Waterfall sait le reprendre. Créons un projet, et démarrons-le à partir de ce fichier.", () =>
    v.click(p.getByRole("button", { name: /Créer un projet/ })));
  const d = p.getByRole("dialog", { name: "Créer un projet" });
  await v.say("Notre exemple : la rénovation du contrôle-commande d’une centrale hydroélectrique, pour l’activité Énergie.", async () => {
    await v.type(d.getByRole("textbox", { name: "Libellé" }), LABEL);
    await v.type(d.getByRole("textbox", { name: "Client" }), "Énergies du Val Clair");
    await v.aim(d.getByLabel("Activité")); await d.getByLabel("Activité").selectOption({ label: "EN — Énergie" });
  });
  await v.click(d.getByRole("button", { name: "Créer" }));
  await v.offCamera(async () => { await p.waitForURL(/\/settings/); await v.settle(); await main.getByRole("region", { name: "Lotissement" }).waitFor(); });
  await v.pause(0.8);
  if (STOP <= 1) return;

  // 2. Starting by the import
  await v.click(p.getByRole("banner").getByRole("link", { name: LABEL }).or(p.getByRole("navigation").getByRole("link", { name: LABEL })).first());
  await p.getByRole("region", { name: "Démarrer le projet" }).waitFor(); await v.settle();
  const start = p.getByRole("region", { name: "Démarrer le projet" });
  await v.say("La page du projet propose deux façons de démarrer le planning : l’engendrer depuis le lotissement, ou importer un fichier MS Project. Choisissons l’import.", async () => {
    await v.aim(start.getByText("Planning automatique depuis le lotissement").first()); await v.pause(1.5);
    await v.click(start.getByRole("button", { name: "Importer un fichier MS Project" }));
  });
  const apply = main.getByRole("button", { name: "Appliquer l’import" });
  await v.say("Nous déposons le fichier XML enregistré depuis MS Project. Waterfall commence par l’analyser, sans rien modifier.", async () => {
    const chooser = p.waitForEvent("filechooser");
    await v.click(main.getByRole("button", { name: "Choisir un fichier" }));
    await (await chooser).setFiles(FILE);
    await main.getByText(/lignes lues/).waitFor({ timeout: 90_000 });
    await v.settle();
    await p.getByText(/^Tâche terminée/).first().waitFor({ timeout: 8000 }).catch(() => {}); await tidy();
  });
  if (STOP <= 2) return;
  await v.say("Le compte rendu précède l’application. Trente-cinq lignes lues, aucune rejetée, et le détail de ce qui sera ajouté : les tâches, puis leurs liaisons.", async () => {
    await v.aim(main.getByText(/lignes lues/).first());
    await v.scroll(700, 3); await v.pause(1.2); await v.scroll(1500, 4);
  });
  await v.say("Il signale aussi ce que l’import ignore : ici, le calendrier du fichier, car Waterfall date les tâches sur ses propres calendriers.", async () => {
    await main.getByText("Éléments ignorés par l’import").scrollIntoViewIfNeeded();
    await v.aim(main.getByText("Éléments ignorés par l’import"));
  });
  await v.say("Tout est conforme. Nous appliquons l’import, en une seule opération.", async () => {
    await apply.scrollIntoViewIfNeeded();
    await v.click(apply);
    await v.click(p.getByRole("button", { name: "Confirmer l’application" }));
  });
  await p.waitForURL(/\/exchanges/, { timeout: 90_000 }); await v.settle();
  await v.offCamera(async () => { await p.getByText(/^Tâche terminée : Application/).first().waitFor({ timeout: 60_000 }).catch(() => {}); await tidy(); });
  if (STOP <= 3) return;

  // 3. The planning grid
  await v.click(side("Planification")); await v.settle();
  const planning = p.getByRole("treegrid", { name: "Grille de planning" });
  const pcell = async (label, column) => planning.getByRole("row", { name: new RegExp(label) }).first().getByRole("gridcell").nth(await col(planning, column));
  const enter = async (grid, cell, text) => { await v.click(cell, { after: 0.25 }); await p.keyboard.type(text, { delay: 90 }); await v.pause(0.4); await p.keyboard.press("Enter"); await settled(grid); };
  await away();
  await v.say("Le planning est là, dans une première révision, et le projet est passé à l’état Chiffrage.", () => v.aim(p.getByRole("complementary").getByText("Chiffrage", { exact: true }).first()));
  await v.say("Trente-cinq tâches, avec leurs durées, leurs dates et leurs prédécesseurs. Récapitulatives, tâches et jalons se distinguent d’un coup d’œil.", away);
  await v.say("À droite, le Gantt. Élargissons-le : le chemin critique y apparaît en rouge.", async () => {
    const sep = p.getByRole("separator", { name: "Largeur du Gantt" });
    const b = await sep.boundingBox();
    await v.aim(sep); await p.mouse.down();
    for (let x = b.x + 5; x > 1090; x -= 12) { await p.mouse.move(x, b.y + b.height / 2); await p.waitForTimeout(16); }
    await p.mouse.up(); await v.pause(0.6);
  });
  await v.say("Le Gantt se zoome, puis se réajuste au projet d’un clic.", async () => {
    await v.click(main.getByRole("button", { name: "Zoom avant" })); await v.click(main.getByRole("button", { name: "Zoom avant" })); await v.pause(1);
    await v.click(main.getByRole("button", { name: "Ajuster au projet" }));
  });
  if (STOP <= 4) return;
  await v.say("L’arbre se plie et se déplie en entier. Plié, il montre les six phases du projet.", async () => {
    await v.click(main.getByRole("button", { name: "Arbre" })); await v.click(p.getByRole("menuitem", { name: /Tout plier/ })); await v.pause(2.2);
    await v.click(main.getByRole("button", { name: "Arbre" })); await v.click(p.getByRole("menuitem", { name: /Tout déplier/ }));
  });
  const search = main.getByRole("searchbox", { name: "Rechercher un libellé" });
  await v.say("La recherche porte sur les libellés. Cherchons « essais » : il ne reste que les tâches qui correspondent, et leurs parents.", async () => {
    await v.type(search, "essais", { delay: 110 }); await p.keyboard.press("Enter"); await settled(planning); await v.settle();
  });
  await v.pause(1);
  await v.click(search, { after: 0.2 }); await p.keyboard.press("ControlOrMeta+a"); await p.keyboard.press("Backspace"); await p.keyboard.press("Enter"); await settled(planning); await v.settle();
  await v.say("Deux filtres la complètent : par lot ou poste du lotissement, et par origine, pour isoler les tâches issues d’un risque.", async () => {
    await v.click(main.getByRole("button", { name: /Lot ou poste/ })); await v.pause(1.6); await p.keyboard.press("Escape"); await p.waitForTimeout(300);
    await v.click(main.getByRole("button", { name: /Origine/ })); await v.pause(1.8); await p.keyboard.press("Escape"); await p.waitForTimeout(300);
  });
  if (STOP <= 5) return;
  await v.say("Le menu Colonnes choisit ce qui s’affiche. Ajoutons la marge : celle des tâches critiques est nulle.", async () => {
    await v.click(main.getByRole("button", { name: "Colonnes" }));
    const item = p.getByRole("menuitemcheckbox", { name: "Marge" });
    if ((await item.getAttribute("aria-checked")) !== "true") await v.click(item); else await v.aim(item);
    await v.pause(0.8); await p.keyboard.press("Escape"); await p.waitForTimeout(300); await away();
  });
  await v.say("Le volet Détails affiche la description de la tâche sélectionnée. Celle-ci vient des notes du fichier MS Project.", async () => {
    await v.click(await pcell("Relevé de l’existant", "Libellé"), { left: 120 });
    if (!(await p.getByRole("separator", { name: "Hauteur du volet « Détails »" }).count())) await v.click(main.getByRole("button", { name: "Détails" }));
    await v.pause(2.5);
  });
  await v.click(main.getByRole("button", { name: "Détails" })); await away();
  if (STOP <= 6) return;

  // 4. Entry
  await v.say("La saisie se fait au clavier, comme dans un tableur. Passons les études électriques de vingt-cinq à trente jours : les dates qui en dépendent sont recalculées aussitôt.", async () => {
    await enter(planning, await pcell("Études électriques détaillées", "Durée"), "30 j");
  });
  await v.say("Une tâche s’ajoute d’une touche : Inser, un libellé, Entrée. Donnons-lui une durée et un prédécesseur : elle prend sa place dans le planning.", async () => {
    await v.click(await pcell("Études électriques détaillées", "Libellé"), { left: 200, after: 0.4 });
    await p.keyboard.press("Insert");
    const dt = p.getByRole("dialog", { name: /^Insérer/ });
    await dt.waitFor(); await v.pause(0.8);
    await p.keyboard.type("Dossier de conception", { delay: 70 }); await v.pause(0.5); await p.keyboard.press("Enter");
    await dt.waitFor({ state: "hidden" }); await settled(planning);
    await enter(planning, await pcell("Dossier de conception", "Durée"), "5 j");
    const n = (await (await pcell("Études électriques détaillées", "N°")).innerText()).trim();
    await enter(planning, await pcell("Dossier de conception", "Prédécesseurs"), n);
  });
  await v.pause(0.8);
  const prog = (await (await pcell("Programmation des automates", "N°")).innerText()).trim();
  await v.say("Un prédécesseur se saisit par son numéro, avec un type de liaison et un décalage. Ici, le simulateur de procédé débutera cinq jours après le début de la programmation des automates.", async () => {
    await enter(planning, await pcell("Simulateur de procédé", "Prédécesseurs"), `${prog}DD+5 j`);
  });
  if (STOP <= 7) return;
  const computed = p.getByRole("dialog", { name: "Valeur calculée" });
  await v.say("Une date calculée ne se saisit pas : Waterfall le signale, et rappelle d’où elle vient.", async () => {
    await v.click(await pcell("Simulateur de procédé", "Fin"), { after: 0.3 });
    await p.keyboard.type("1", { delay: 80 });
    await computed.waitFor({ timeout: 5000 });
    await v.pause(3);
  });
  await p.keyboard.press("Escape"); await computed.waitFor({ state: "hidden" }); await p.waitForTimeout(400);
  await v.say("Enfin, chaque modification s’annule, et se rétablit.", async () => {
    await v.click(main.getByRole("button", { name: "Annuler" })); await settled(planning); await v.pause(1.2);
    await v.click(main.getByRole("button", { name: "Rétablir" })); await settled(planning);
  });
  await away();
  if (STOP <= 8) return;

  // 5. The estimate grid
  await v.click(side("Chiffrage et devis")); await v.settle();
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const ecell = async (label, column) => estimate.getByRole("row", { name: new RegExp(label) }).first().getByRole("gridcell").nth(await col(estimate, column));
  const insert = async (task, nature, kind, typed, option, quantity) => {
    await v.click(await ecell(task, "Libellé"), { after: 0.3, left: 200 });
    await p.keyboard.press("Insert");
    const dl = p.getByRole("dialog", { name: "Insérer une ligne" });
    await v.click(dl.getByRole("button", { name: nature, exact: true }), { after: 0.4 });
    if (kind === "Rôle") { const node = dl.getByLabel("Nœud", { exact: true }); await v.aim(node); await node.selectOption({ index: 0 }); await p.waitForTimeout(300); }
    await v.click(dl.getByRole("combobox", { name: kind }), { after: 0.2 });
    await p.keyboard.type(typed, { delay: 80 });
    await v.click(p.getByRole("option", { name: option }).first(), { after: 0.3 });
    await v.type(dl.getByRole("textbox", { name: "Quantité" }), quantity, { delay: 70 });
    await v.click(dl.getByRole("button", { name: "Insérer", exact: true }), { after: 0.4 });
    await settled(estimate);
  };
  await v.say("Passons au devis. La grille de devis reprend le même arbre de tâches ; sous chaque tâche, nous insérons des lignes de coût, d’une touche.");
  await v.say("Une ligne de main-d’œuvre : un rôle du référentiel, une quantité, puis une charge en heures.", async () => {
    await insert("Spécification fonctionnelle", "Main-d'œuvre", "Rôle", "Autom", /Automaticien/, "2");
    await enter(estimate, await ecell("Automaticien", "Charge (h)"), "280");
  });
  if (STOP <= 9) return;
  await v.say("Un achat d’équipements : une catégorie, une quantité et un débours unitaire.", async () => {
    await insert("Automates et entrées-sorties", "Achats d'équipements", "Catégorie", "étag", /Équipements sur étagère/, "4");
    await enter(estimate, await ecell("Équipements sur étagère", "Débours unit."), "18500");
  });
  await v.say("Et, de la même façon, des frais de déplacement pour le relevé sur site.", async () => {
    await insert("Relevé de l’existant", "Frais", "Catégorie", "dépl", /Déplacements et missions/, "3");
    await enter(estimate, await ecell("Déplacements et missions", "Débours unit."), "850");
  });
  await v.say("Ou de la sous-traitance, pour une partie des études électriques.", async () => {
    await insert("Études électriques détaillées", "Sous-traitance", "Catégorie", "étud", /Études sous-traitées/, "1");
    await enter(estimate, await ecell("Études sous-traitées", "Débours unit."), "32000");
  });
  if (STOP <= 10) return;
  await away();
  await v.say("En tête de page, les chiffres clés suivent la saisie : le total du devis, et sa répartition par nature de coût.", async () => {
    await v.aim(main.getByText("Total du devis").first()); await v.pause(1.5); await v.aim(main.getByText("Par nature de coût").first());
  });
  const esearch = main.getByRole("searchbox", { name: "Rechercher un libellé" });
  await v.say("La grille de devis offre les mêmes outils que celle du planning : filtres, colonnes, annulation, et recherche.", async () => {
    await v.aim(main.getByRole("button", { name: /Lot ou poste/ })); await v.pause(0.7);
    await v.aim(main.getByRole("button", { name: "Colonnes" })); await v.pause(0.7);
    await v.aim(main.getByRole("button", { name: "Annuler" })); await v.pause(0.7);
    await v.aim(esearch);
  });
  await v.say("Cherchons « automat » : la grille ne garde que les tâches et les lignes de coût qui correspondent, avec leurs parents.", async () => {
    await v.type(esearch, "automat", { delay: 110 }); await p.keyboard.press("Enter"); await settled(estimate); await v.settle();
    await away();
  });
  await v.click(esearch, { after: 0.2 }); await p.keyboard.press("ControlOrMeta+a"); await p.keyboard.press("Backspace"); await p.keyboard.press("Enter"); await settled(estimate); await v.settle();
  await away();
  await v.say("Un planning importé, vérifié avant d’être appliqué, puis deux grilles pour le faire vivre : c’est ainsi qu’un projet démarre dans Waterfall.");
  await v.pause(1);
}
