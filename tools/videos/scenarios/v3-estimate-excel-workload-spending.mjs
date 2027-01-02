// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Video 3 — The round trip of the estimate through Excel, then the workload and the spending projection.
// Start: the state `v3-start` (the end of video 2) — ./state.sh restore v3-start before each take that imports.
// To tune it: FAST=1 PARTS=AB node engine.mjs scenarios/v3-estimate-excel-workload-spending.mjs
//   A export and workbook · B import back · C estimate grid · D workload · E spending projection
//   (C, D and E alone replay on a state already imported, without restoring it).
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { ASSETS, home } from "../lib.mjs";

const LABEL = "Contrôle-commande d’une centrale hydroélectrique";
const PARTS = process.env.PARTS ?? "ABCDE";
const WORK = home("work");
const EXPORTED = path.join(WORK, "v3-export.xlsx");
const REWORKED = path.join(WORK, "devis-centrale-hydroelectrique-retravaille.xlsx"); // a French name: the file field shows it on screen
const LINES = JSON.parse(fs.readFileSync(path.join(ASSETS, "v3-lines.json"), "utf8"));

// What the illustrations show of the workbook: nothing that imitates Excel, a neutral table.
const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
const num = (n) => (n == null ? "" : n.toLocaleString("fr-FR"));
const HEAD = (title) => `<div style="display:flex;align-items:baseline;justify-content:space-between;margin-bottom:22px">
  <div style="font-size:34px;font-weight:700">${title}</div>
  <div style="font-size:19px;color:#5b6b84;letter-spacing:.04em;text-transform:uppercase">Illustration — contenu du fichier Excel</div></div>`;
const TABS = [
  ["Présentation", "Le projet, la révision, la devise, la ventilation par nature de coût", ""],
  ["Devis", "La synthèse par lot et par poste du lotissement", ""],
  ["Heures", "Les heures de main-d’œuvre par rôle", ""],
  ["Hors lot", "Les lignes de devis — un onglet par poste du lotissement ; ici, un seul", "saisie"],
  ["Tâches", "Les tâches du planning, pour la liste de saisie", "protégé"],
  ["Paramètres", "Les rôles, les catégories et les taux du référentiel", "protégé"],
];
const WORKBOOK = HEAD("Le classeur exporté : six onglets") + `<div style="display:grid;grid-template-columns:300px 1fr 150px;row-gap:12px;font-size:25px;align-items:center">` +
  TABS.map(([name, what, tag]) => `<div style="padding:13px 20px;border-radius:9px 0 0 9px;font-weight:700;background:${tag === "saisie" ? "#1d8fe1" : "#e6ebf3"};color:${tag === "saisie" ? "#fff" : "#14233c"}">${name}</div>
    <div style="padding:13px 22px;background:#f4f6fa;height:100%;box-sizing:border-box;display:flex;align-items:center">${what}</div>
    <div style="padding:13px 0;background:#f4f6fa;border-radius:0 9px 9px 0;height:100%;box-sizing:border-box;font-size:19px;color:${tag === "saisie" ? "#1d6fb0" : "#5b6b84"};display:flex;align-items:center">${tag}</div>`).join("") + `</div>`;
const KNOWN = [
  ["1.1 Relevé de l’existant sur site", "Déplacements et missions (625100)", 3, null, 850, 0],
  ["1.2 Spécification fonctionnelle", "Automaticien (AUTOM)", 2, 320, null, 0, 3],
  ["1.4 Études électriques détaillées", "Études sous-traitées (604100)", 1, null, 32000, 0],
  ["2.1 Automates et entrées-sorties", "Équipements sur étagère (607100)", 4, null, 18500, 45, 5],
];
const SHOWN = [0, 1, 3, 4, 7, 8, 13, 18, 19, 23]; // the added lines the table shows
const cell = (text, style = "") => `<td style="padding:7px 14px;border-bottom:1px solid #dfe5ee;white-space:nowrap;${style}">${text}</td>`;
const row = (line, { changed, added, wrong, id }) => `<tr style="${added ? "background:#eaf6ee" : ""}${wrong ? "background:#fdeceb" : ""}">` +
  cell(esc(line[0])) + cell(esc(line[1]), wrong ? "font-weight:700;color:#b3261e" : "") +
  [2, 3, 4, 5].map((i) => cell(num(line[i] ?? (i === 5 ? 0 : null)), `text-align:right;${changed === i ? "background:#ffe9a8;font-weight:700" : ""}`)).join("") +
  cell(id, "color:#5b6b84;text-align:center") + `</tr>`;
const TABLE = HEAD("Onglet « Hors lot », après la retouche") +
  `<table style="border-collapse:collapse;width:100%;font-size:20px"><thead><tr style="background:#e6ebf3;text-align:left">` +
  ["Tâche", "Rôle ou catégorie", "Quantité", "Heures", "Débours unitaire", "Délai de paiement (j)", "ID ligne (masquée)"].map((h, i) => `<th style="padding:9px 14px;${i > 1 && i < 6 ? "text-align:right" : i === 6 ? "text-align:center" : ""}">${h}</th>`).join("") + `</tr></thead><tbody>` +
  KNOWN.map((line) => row(line, { changed: line[6], id: "conservé" })).join("") +
  SHOWN.map((i) => row(LINES.added[i], { added: true, id: "—" })).join("") +
  `<tr style="background:#eaf6ee"><td colspan="7" style="padding:7px 14px;border-bottom:1px solid #dfe5ee;color:#3d6b4a">… et ${LINES.added.length - SHOWN.length - 1} autres lignes ajoutées</td></tr>` +
  row(LINES.added.at(-1), { wrong: true, id: "—" }) + `</tbody></table>
  <div style="display:flex;gap:34px;margin-top:20px;font-size:19px;color:#4a5a72">
    <span><span style="display:inline-block;width:18px;height:18px;background:#ffe9a8;vertical-align:-3px;margin-right:8px"></span>cellule modifiée</span>
    <span><span style="display:inline-block;width:18px;height:18px;background:#eaf6ee;border:1px solid #b9d8c2;vertical-align:-3px;margin-right:8px"></span>ligne ajoutée</span>
    <span><span style="display:inline-block;width:18px;height:18px;background:#fdeceb;border:1px solid #f0b8b3;vertical-align:-3px;margin-right:8px"></span>rôle absent du référentiel</span></div>`;

export default async function (v) {
  const p = v.page;
  const main = p.getByRole("main");
  const side = (name) => p.getByRole("complementary").getByRole("link", { name, exact: true }).first();
  const away = () => v.aim(main.getByRole("heading", { level: 1 }).first());
  const settled = async (grid) => { await p.waitForFunction((g) => g.getAttribute("aria-busy") !== "true", await grid.elementHandle(), { timeout: 20_000 }).catch(() => {}); await p.waitForTimeout(300); };
  // The notices of the background tasks that ended are closed.
  const tidy = async () => {
    for (let i = 0; i < 6; i++) {
      const close = p.locator("li, [data-sonner-toast], [role=status]").filter({ hasText: /^Tâche terminée/ }).getByRole("button").filter({ hasNotText: "Ouvrir" }).first();
      if (!(await close.count())) break;
      await close.click({ timeout: 2000 }).catch(() => {}); await p.waitForTimeout(250);
    }
  };
  const done = async (text, timeout = 60_000) => { await p.getByText(text).first().waitFor({ timeout }).catch(() => {}); await p.waitForTimeout(1200); await tidy(); };

  await v.signIn("sophie.garnier@acme.example");
  await v.offCamera(() => p.goto("about:blank"));
  await v.title("Le devis, de Waterfall à Excel et retour", "Exporter, retravailler, réimporter — puis lire le plan de charge et la projection de dépenses");
  await v.offCamera(async () => {
    await p.goto(v.FRONT + "/"); await v.settle();
    await main.getByText(LABEL).first().click(); await p.waitForURL(/\/planning/); await v.settle();
    await side("Chiffrage et devis").click(); await p.waitForURL(/\/estimate/); await v.settle();
    await p.getByRole("treegrid", { name: "Grille de devis" }).waitFor(); await p.waitForTimeout(1500);
  });
  const estimate = p.getByRole("treegrid", { name: "Grille de devis" });
  const count = main.getByText(/Structure principale · \d+ tâches, \d+ lignes/).first();

  // A. The export, and what the workbook holds
  if (PARTS.includes("A")) {
    await away();
    await v.say("Nous retrouvons le projet de la vidéo précédente : le contrôle-commande d’une centrale hydroélectrique, en phase de chiffrage. Son planning compte trente-six tâches, mais son devis n’a encore que quatre lignes.", async () => {
      await v.pause(5.5); await v.aim(count, { left: 330 }); await v.pause(1.5); await v.aim(main.getByText("Total du devis").first());
    });
    await v.say("Pour chiffrer le reste, un tableur est souvent plus commode. Exportons le devis : Waterfall prépare un classeur Excel, qui se télécharge dès qu’il est prêt.", async () => {
      await v.pause(3.5);
      const download = p.waitForEvent("download", { timeout: 90_000 });
      await v.click(main.getByRole("button", { name: /^Exporter/ }).first());
      const file = await download;
      await v.offCamera(async () => {
        await file.saveAs(EXPORTED);
        // The work of the estimator in Excel, replayed by a script: the typed columns of the tab of the lines, nothing else.
        execFileSync("uv", ["run", "-q", "--with", "openpyxl", "python", "-I", path.join(ASSETS, "v3_rework_estimate.py"), EXPORTED, REWORKED, path.join(ASSETS, "v3-lines.json")], { stdio: "inherit" });
      });
      await away();
    });
    await done(/^Tâche terminée\s*:\s*Export/, 8000);
    await v.illustration(WORKBOOK, { width: 1500 });
    await v.say("Le classeur s’ouvre sur une présentation et une synthèse du devis, puis les heures par rôle. Viennent ensuite les lignes de devis, rangées par poste du lotissement : ici, un seul onglet, « Hors lot ».");
    await v.say("Deux onglets protégés, Tâches et Paramètres, alimentent les listes de saisie : les tâches du planning, les rôles et les catégories du référentiel.");
    await v.illustration(TABLE, { width: 1720 });
    await v.say("Dans Excel, le chiffreur travaille comme il en a l’habitude. Il corrige deux lignes existantes : une charge, portée de deux cent quatre-vingts à trois cent vingt heures, et un délai de paiement, fixé à quarante-cinq jours.");
    await v.say("Et il en ajoute vingt-huit : main-d’œuvre, achats, sous-traitance, frais. Chaque ligne désigne sa tâche, puis un rôle ou une catégorie.");
    await v.say("Les lignes existantes gardent leur identifiant, dans une colonne masquée : c’est lui qui permet l’aller-retour. Notez la dernière ligne : son rôle, « Hydraulicien », n’existe pas dans notre référentiel.");
    await v.endIllustration();
  }

  // B. The import back: the analysis, the report, the application
  if (PARTS.includes("B")) {
    await v.say("Revenons dans Waterfall. Depuis la page de chiffrage, « Importer / Exporter » mène aux imports du devis.", async () => {
      await v.pause(1.5);
      await v.click(main.getByRole("link", { name: "Importer / Exporter", exact: true }));
      await p.waitForURL(/\/exchanges/); await v.settle();
    });
    const imports = main.getByRole("region", { name: "Importer un fichier" });
    const report = main.getByRole("region", { name: /^Compte rendu de l’import/ });
    await v.say("Nous choisissons le classeur retravaillé, puis nous lançons l’analyse. À ce stade, rien n’est modifié.", async () => {
      await v.click(imports.getByRole("button", { name: "Importer un devis" }));
      const form = imports.getByRole("form", { name: "Importer un devis" });
      const chooser = p.waitForEvent("filechooser");
      await v.click(form.getByLabel("Fichier à importer"), { left: 60 });
      await (await chooser).setFiles(REWORKED);
      await v.pause(0.8);
      await v.click(form.getByRole("button", { name: "Analyser le fichier" }));
      await report.getByText(/lignes lues/).waitFor({ timeout: 90_000 });
      await v.settle();
    });
    await done(/^Tâche terminée\s*:\s*Analyse/, 6000);
    const rejected = report.getByRole("table", { name: "Lignes rejetées" });
    await v.say("Le compte rendu précède l’application. Trente-deux lignes lues, dont deux inchangées. Et une ligne rejetée, avec son onglet, son numéro de ligne dans Excel et son motif : rôle de ressource inconnu.", async () => {
      await v.aim(report.getByText(/lignes lues/).first(), { left: 60 }); await v.pause(4.5);
      await v.aim(rejected.getByText(/Rôle de ressource inconnu/).first(), { left: 120 });
    });
    await v.say("Viennent ensuite les écarts avec le devis existant : deux lignes modifiées, pour leur charge et leur délai de paiement, et vingt-sept lignes ajoutées.", async () => {
      await v.aim(report.getByText(/écarts avec les données existantes/).first(), { left: 60 }); await v.pause(1.5);
      await v.scroll(520, 4);
    });
    const apply = report.getByRole("button", { name: "Appliquer l’import" });
    await v.say("Nous pourrions abandonner l’import, corriger le fichier et recommencer. Appliquons-le : les lignes valides entrent dans le devis en une seule opération, et la ligne rejetée reste de côté.", async () => {
      await apply.scrollIntoViewIfNeeded(); await v.aim(report.getByRole("button", { name: "Abandonner l’import" })); await v.pause(4);
      await v.click(apply);
      await v.pause(3);
      await v.click(report.getByRole("button", { name: "Confirmer l’application" }));
    });
    await v.offCamera(async () => { await p.getByText(/^Tâche terminée\s*:\s*Application/).first().waitFor({ timeout: 90_000 }).catch(() => {}); });
    await v.pause(1.2); await tidy();
  }

  // C. The estimate grid after the import
  if (PARTS.includes("C")) {
    if (!/\/estimate/.test(p.url())) { await v.click(side("Chiffrage et devis")); await p.waitForURL(/\/estimate/); await v.settle(); }
    await estimate.waitFor(); await settled(estimate);
    await v.say("De retour dans la grille de devis : trente et une lignes au lieu de quatre, chacune sous sa tâche.", async () => {
      await v.aim(count, { left: 330 }); await v.pause(1.2);
      await v.aim(estimate.getByRole("row").nth(8)); await v.scroll(560, 3.5);
    });
    await v.say("Les chiffres clés ont suivi. Le total du devis passe d’environ cent cinquante-neuf mille à plus de cinq cent quarante-sept mille euros, et la main-d’œuvre en représente désormais soixante pour cent.", async () => {
      await v.scroll(-560, 1.5);
      await v.aim(main.getByText("Total du devis").first()); await v.pause(6); await v.aim(main.getByText(/^Main-d'œuvre/).first());
    });
    await v.say("L’import se fonde sur les identifiants : réimporter le même classeur ne créerait aucun doublon.");
  }

  // D. The workload
  if (PARTS.includes("D")) {
    const chart = main.getByRole("figure", { name: "Charge par rôle et par mois" });
    // The middle of a month on the axis of the chart: `k` from 0 to `n - 1`, at the height `y` (a share of the height of the image).
    const month = async (figure, k, n, left, y) => {
      const b = await figure.getByRole("img").first().boundingBox();
      return [b.x + left + ((k + 0.5) * (b.width - left - 24)) / n, b.y + b.height * y];
    };
    await v.say("Le devis donne des heures, le planning donne des dates. Le plan de charge croise les deux : il répartit la charge de chaque ligne sur la durée de sa tâche, et la présente par rôle et par mois.", async () => {
      await v.pause(3.5);
      await v.click(main.getByRole("link", { name: "Charge", exact: true }));
      await p.waitForURL(/\/workload/); await chart.getByRole("img").first().waitFor(); await v.settle();
      await away();
    });
    await v.say("Au survol d’un mois, le détail par rôle. En mai deux mille vingt-sept, le projet demande huit cent quatre heures, dont quatre cent quatre-vingt-douze de développeur.", async () => {
      await v.point(...(await month(chart, 3, 11, 51, 0.8)));
    });
    const node = main.getByLabel("Nœud d’organisation");
    await v.say("Le filtre par nœud d’organisation ne garde que les rôles d’un service. Choisissons le service Logiciel.", async () => {
      await v.aim(node); await v.pause(2.5);
      await node.selectOption({ label: "LOG · Logiciel" });
      await p.waitForURL(/org_node_id=/); await chart.getByRole("img").first().waitFor(); await v.settle();
    });
    const values = chart.getByRole("table");
    await v.say("Sous le graphique, les valeurs : pour chaque rôle et chaque mois, la charge et, en regard, la capacité mensuelle du rôle. En mai, quatre cent quatre-vingt-douze heures de développeur, pour une capacité d’un peu plus de trois mille heures.", async () => {
      await v.click(main.getByText("Valeurs du graphique"));
      await v.scroll(300, 1.5); await v.pause(3);
      await v.aim(values.getByRole("row").filter({ hasText: "Développeur" }).filter({ hasText: "mai 2027" }).getByRole("cell").nth(3));
    });
    const detail = main.getByRole("region", { name: "Détail par rôle et par tâche" });
    await v.say("Plus bas, le détail par rôle et par tâche : pour chaque tâche, ses dates, sa charge et la part de cette charge dans chaque mois. Chaque tâche mène à sa ligne dans la grille de planning.", async () => {
      await v.scroll(520, 2.5); await v.pause(5);
      await v.aim(detail.getByRole("link", { name: "Programmation des automates" }).first());
    });
  }

  // E. The spending projection
  if (PARTS.includes("E")) {
    const chart = main.getByRole("figure", { name: "Dépenses par nature de coût et par mois" });
    const month = async (k, n, y) => {
      const b = await chart.getByRole("img").first().boundingBox();
      return [b.x + 74 + ((k + 0.5) * (b.width - 74 - 24)) / n, b.y + b.height * y];
    };
    await v.say("La projection de dépenses est le pendant du plan de charge, en montants : ce qu’il faudra dépenser, par nature de coût et par mois.", async () => {
      await v.click(side("Projection de dépenses"));
      await p.waitForURL(/\/spending/); await chart.getByRole("img").first().waitFor(); await v.settle();
      await away();
    });
    await v.say("Mai concentre cent soixante-dix-sept mille euros : les achats d’équipements y pèsent autant que la main-d’œuvre.", async () => {
      await v.point(...(await month(3, 11, 0.85)));
    });
    const date = main.getByLabel("Date", { exact: true });
    await v.say("Par défaut, chaque dépense est placée à sa date de consommation. Passons en date de paiement : chaque montant est décalé du délai de paiement de sa ligne.", async () => {
      await v.aim(date); await v.pause(3.5);
      await date.selectOption({ label: "Date de paiement" }); await v.pause(0.8);
      await v.click(main.getByRole("button", { name: "Afficher" }));
      await p.waitForURL(/payment_delays=true/); await chart.getByRole("img").first().waitFor(); await v.settle();
    });
    await v.say("Le pic se déplace de mai vers juin et juillet : la projection présente alors les décaissements.", async () => {
      await v.point(...(await month(4, 12, 0.85)));
    });
    await v.say("La projection se filtre aussi par sous-projet.", () => v.aim(main.getByLabel("Sous-projet", { exact: true })));
    await v.say("Sous le graphique, la grille détaille chaque nature par catégorie de coût, avec le total de chaque mois.", async () => {
      await away(); await v.scroll(560, 2.5);
    });
    await v.pause(0.6);
    await v.scroll(-560, 1.5);
  }
  await v.say("Un devis qui part dans Excel et en revient sans doublon, puis sa lecture en heures et en euros, mois par mois : c’est ainsi que Waterfall relie le chiffrage au planning.");
  await v.pause(1);
}
