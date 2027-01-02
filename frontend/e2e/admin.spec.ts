// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { WORKING } from "./bounds";
import { menuButton, openAudit, openFilters, pick } from "./check-menu";
import { expect, type Page } from "@playwright/test";

import { compile } from "./compile";
import { openMenu, setExpanded, sortUntilAddress } from "./hydration";
import { inService, test } from "./mode";
import { grantRole } from "./service/realm";

// The fake back serves the first example of each read: the session, whose role grants the whole
// catalogue, so that every function is offered; the accounts, the roles, the catalogue of the
// permissions, the state of the platform and its backups of the witness. Each screen is reached
// from the navigation, no project opened. The other states — a page of a list, a backup failed —
// are proven by the tests of the pages.

/** The screens of the reference data and of the administration, as the navigation reaches them. */
const SCREENS = [
  ["Paramètres applicatifs", "Paramètres de coûts", "/reference/costs"],
  ["Paramètres applicatifs", "Paramètres de ressources", "/reference/resources"],
  ["Paramètres applicatifs", "Paramètres de risques", "/reference/risks"],
  ["Paramètres applicatifs", "Paramètres d’indicateurs", "/reference/indicators"],
  ["Administration", "Gestion des utilisateurs", "/admin/users"],
  ["Administration", "Gestion des rôles d’habilitation", "/admin/access-roles"],
  ["Administration", "Surveillance de l’état du système", "/system"],
  ["Administration", "Sauvegarde et restauration", "/admin/backups"],
  ["Administration", "Journal d’audit", "/admin/audit-log"],
] as const;

/**
 * Follow a link of the navigation, opening first the block of the FBS it is in, once React
 * answers the press (`setExpanded`).
 */
async function open(page: Page, block: string, name: string) {
  const nav = page.getByRole("navigation", { name: "Fonctions" });
  await setExpanded(nav.getByRole("button", { name: block, exact: true }), true);
  await nav.getByRole("link", { name, exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(name);
}

test("reaches every screen of the reference data and of the administration with no project opened (US-0250)", async ({
  page,
}) => {
  // Each screen, reached by a click, compiled first (`e2e/compile.ts`).
  await compile(page.request, ...SCREENS.map(([, , route]) => route));
  await page.goto("/");
  for (const [block, name, route] of SCREENS) {
    await open(page, block, name);
    await expect(page).toHaveURL(route);
    // No project was opened: there is none to go back to.
    await expect(page.getByRole("link", { name: "Retour au projet" })).toHaveCount(0);
  }
});

// Played in service too (`@shared @administration`, US-1330): under the account that reads the
// administration and the state, the one the service serves; what the fake back says of its seven
// accounts and eight backups is asserted against it alone.
test("reads the accounts, the matrix of the permissions, the state of the platform and the backups (US-0250) @shared @administration", async ({
  page,
}) => {
  await page.goto("/admin/users");
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  if (inService) {
    // The accounts of the run, as many as it made: the header, one or more, the totals.
    await expect(accounts.getByRole("row").last()).toHaveText(/^\d+ comptes?$/, {
      timeout: WORKING,
    });
  } else {
    // The header, the seven accounts, the totals: how many the server retained.
    await expect(accounts.getByRole("row")).toHaveCount(9);
    // The node before the roles (#379), each a list the session may choose from: the cell names it.
    await expect(
      accounts.getByRole("row", {
        name: /^\d+ — poignée de la ligne Moreau Alix alix\.moreau@example\.com Créé dans Waterfall.*Rattachement de .*Alix Moreau.*Rôles de/,
      }),
    ).toHaveCount(1);
    await expect(accounts.getByRole("row").last()).toHaveText("7 comptes");
  }

  await page.goto("/admin/access-roles");
  const matrix = page.getByRole("table", { name: "Permissions par fonction" });
  // A header, the forty-one permissions of the functions — the functions in reading alone, the
  // state of the system, the journal of audit and the views of the portfolio, have their
  // consultation alone (#739), the installation its reading and its modification (WF-ADM-0100-A)
  // —, and the ten permissions of their own.
  await expect(matrix.getByRole("row")).toHaveCount(52);
  await expect(
    matrix.getByRole("rowheader", { name: "Journal d’audit", exact: true }),
  ).toBeVisible();
  // The session may modify the roles: each cell is the checkbox of a permission for a role,
  // checked when the role holds it.
  const restore = matrix.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "Restaurer la plateforme", exact: true }),
  });
  if (inService) {
    // The reader of the administration writes no role: each cell says whether the role holds the
    // permission. The column of a role is found by its header, as other paths compose roles whose
    // labels begin the same way: the cells come after the headers of the permission itself.
    const headers = await matrix.getByRole("columnheader").allInnerTexts();
    const cells = restore.getByRole("cell");
    const lead = headers.length - (await cells.count());
    for (const [role, held] of [
      ["Administrateur", "Accordée"],
      ["Administrateur (parcours)", "Non accordée"],
    ] as const) {
      const column = headers.findIndex((header) => header.trim() === role);
      expect(column, `the column of the role ${role}`).toBeGreaterThanOrEqual(lead);
      await expect(cells.nth(column - lead)).toHaveAccessibleName(held);
    }
  } else {
    await expect(restore.getByRole("checkbox")).toHaveCount(7);
    for (const [role, held] of [
      ["Administrateur", true],
      ["Auditeur", false],
      ["Chef de projet", false],
      ["Chiffreur", false],
      ["Direction de projet", true],
      ["Manager", false],
      ["Pilotage de projet", false],
    ] as const) {
      await expect(
        matrix.getByRole("checkbox", {
          name: `«\u00a0Restaurer la plateforme\u00a0» pour «\u00a0${role}\u00a0»`,
          exact: true,
        }),
      ).toBeChecked({ checked: held });
    }
  }
  await expect(
    matrix.getByRole("rowheader", { name: "Sauvegarde et restauration", exact: true }),
  ).toBeVisible();

  // The state of the system, served since EP-13 (`getSystemStatus`, #2307): what the service
  // renders of it is read by the path below; the fake back says its example here.
  if (!inService) {
    await page.goto("/system");
    await expect(page.getByText(/^Version installée\s: 1\.0\.0$/)).toBeVisible();
    // The storage version, announced by Garage, shown like the others (US-4400, WF-CMP-0020-A).
    await expect(page.getByRole("row", { name: /^Stockage des fichiers/ })).toContainText("2.6.0");
    const operations = page.getByRole("table", { name: "Dernières opérations" });
    // Each instant in the local time of the workstation, once the browser has written it.
    await expect(
      operations.getByRole("row", { name: /^Test de restauration/ }).locator("time"),
    ).not.toBeEmpty();
    // The copy of the last backup outside the platform, verified (WF-EXP-0050, #488).
    await expect(
      operations.getByRole("row", { name: /^Copie externe de la sauvegarde/ }),
    ).toContainText("Réussie");
    await expect(page.getByText("Aucune alerte en cours.")).toBeVisible();
  }

  await page.goto("/admin/backups");
  if (inService) {
    // The backups of the platform, as many as the runs made: none on a new one.
    await expect(page.getByRole("region", { name: "Sauvegardes", exact: true })).toBeVisible({
      timeout: WORKING,
    });
  } else {
    const backups = page.getByRole("grid", { name: "Sauvegardes" });
    // The header, the eight backups, the totals: how many the server retained.
    await expect(backups.getByRole("row")).toHaveCount(10);
    await expect(backups.getByRole("row").last()).toHaveText("8 sauvegardes");
    await expect(page.getByText("7 sauvegardes conservées")).toBeVisible();
    // Each scheduled backup copied to the location the installation declares, read only (#488).
    await expect(
      page.getByText("Vers secours-lyon, dossier waterfall/sauvegardes — 30 copies gardées"),
    ).toBeVisible();
  }
});

// Played in service too (`@shared @administration`, US-2890/L2, #2307): the reader of the
// administration holds no role in any project, and the state of the platform is shown to it all the
// same, outside any project (WF-ADM-0130). What the service measures varies from one run to the
// next — the components, the spaces, the alerts, the versions: only what holds whatever it
// measures is asserted, the example of the fake back being read above.
test("shows the state of the system to a user who holds the permission and contributes to no project [WF-ADM-0130-A] @shared @administration", async ({
  page,
}) => {
  await page.goto("/system");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Surveillance de l’état du système",
    { timeout: WORKING },
  );
  await expect(page).toHaveTitle("Surveillance de l’état du système — Waterfall");
  // The version installed, whatever it is, and the five sections of the state.
  await expect(page.getByText(/^Version installée\s: \S+/)).toBeVisible();
  for (const section of [
    "Alertes en cours",
    "Composants",
    "Espace de stockage",
    "Paramètres d’exploitation",
    "Dernières opérations",
  ]) {
    await expect(page.getByRole("region", { name: section, exact: true })).toBeVisible();
  }
  // No project is opened, nor offered: there is none to go back to.
  await expect(page.getByRole("link", { name: "Retour au projet" })).toHaveCount(0);
});

test("starts a backup, marks one to be kept, downloads one and restores the platform from one, confirmed by its identifier typed [WF-ADM-0160-A]", async ({
  page,
}) => {
  await page.goto("/admin/backups");
  const backups = page.getByRole("grid", { name: "Sauvegardes" });
  const lastNight = backups.getByRole("row").nth(1);
  // A command names its backup by its date once the browser has written it: the page is hydrated.
  const keep = lastNight.getByRole("button", { name: /^Conserver la sauvegarde du \d/ });
  await expect(keep).toBeVisible();
  const told = page.getByRole("main").getByRole("status").filter({ hasText: /\S/ });

  // A backup started now goes to the tracker of the shell, as any background task: its button
  // counts it.
  await page.getByRole("button", { name: "Sauvegarder maintenant" }).click();
  await expect(told).toHaveText(/^Sauvegarde lancée/);
  await expect(
    page.getByRole("button", { name: /^Tâches et messages\s: 1 tâche suivie/ }),
  ).toBeVisible();

  // Marked to be kept, the backup is shown as the server answered it: the fake back keeps nothing.
  await keep.click();
  await expect(told).toHaveText(/^La sauvegarde du .+ est marquée à conserver\.$/);
  await expect(
    lastNight.getByRole("button", { name: /^Ne plus conserver la sauvegarde du / }),
  ).toBeVisible();
  await expect(lastNight).toContainText("Marquée à conserver");

  // Downloaded as an attachment, by the route of the front that hands it on as a stream,
  // under the name the contract gives it (the example of Content-Disposition, L42h).
  const downloaded = page.waitForEvent("download");
  await lastNight.getByRole("link", { name: /^Télécharger la sauvegarde du / }).click();
  expect((await downloaded).suggestedFilename()).toBe("waterfall-backup-20260603T010000Z.tar");

  // Restored only once its identifier is typed, the dialog naming its date and what is lost.
  const kept = backups.getByRole("row").nth(8);
  await kept
    .getByRole("button", { name: /^Restaurer la plateforme depuis la sauvegarde du / })
    .click();
  const dialog = page.getByRole("dialog", { name: "Restaurer la plateforme" });
  await expect(dialog).toContainText(/sauvegarde du .*2026.*sans retour possible/);
  const restore = dialog.getByRole("button", { name: "Restaurer" });
  await expect(restore).toBeDisabled();
  await dialog
    .getByRole("textbox", { name: "Pour confirmer, saisissez l’identifiant de la sauvegarde" })
    .fill("01926f3a-7c00-7000-8000-000000000900");
  await restore.click();
  await expect(dialog).toBeHidden();
  // Queued, the restoration gives way to the screen of its maintenance (US-0440), which follows
  // it to its end; the tracker of the shell does not.
  await expect(
    page.getByRole("status", { name: "Restauration de la plateforme en cours" }),
  ).toBeVisible();
  await expect(page.getByText(/^Tâche lancée\s: Restauration/)).toHaveCount(0);
});

test("sets the schedule of the backups whole, its time in universal time, after testing the external location of its copy", async ({
  page,
}) => {
  await page.goto("/admin/backups");
  // A command names its backup by its date once the browser has written it: the page is hydrated.
  await expect(
    page.getByRole("button", { name: /^Conserver la sauvegarde du \d/ }).first(),
  ).toBeVisible();
  const schedule = page.getByRole("region", { name: "Planification" });
  await schedule.getByRole("button", { name: "Modifier la planification" }).click();
  const form = page.getByRole("dialog", { name: "Modifier la planification" });
  // The time in universal time, as the contract gives it, the local time it stands for beside.
  await expect(form.getByLabel("Heure (UTC)")).toHaveValue("01:00");
  await expect(form.getByLabel("Heure (UTC)")).toHaveAccessibleDescription(
    /^Soit \d\d:\d\d à l’heure de ce poste\.$/,
  );
  // The location the installation declares, tested in the folder of the copies.
  await expect(form.getByLabel("Copie externe vers")).toHaveValue("secours-lyon");
  await form.getByRole("button", { name: "Tester l’emplacement" }).click();
  await expect(form.getByRole("status")).toHaveText(
    /^«\ssecours-lyon\s» éprouvé le .+, dossier waterfall\/sauvegardes\s: le fichier témoin a été écrit puis effacé\.$/,
  );
  // Fourteen kept on the platform, the thirty copies outside it at least as many (WF-EXP-0050).
  await form.getByRole("textbox", { name: "Sauvegardes conservées" }).fill("14");
  await form.getByRole("button", { name: "Enregistrer" }).click();
  await expect(form).toBeHidden();
  await expect(schedule.getByRole("status")).toHaveText("Planification enregistrée.");
  await expect(schedule).toContainText("14 sauvegardes conservées");
});

test("sorts and filters the backups by the server, under the names of the contract, back to their first page", async ({
  page,
}) => {
  await page.goto("/admin/backups?offset=5");
  const backups = page.getByRole("grid", { name: "Sauvegardes" });
  // The most recent first unless asked (EP-14/L43f); a header asks the server for its sort, back
  // to the first page.
  await expect(backups.getByRole("columnheader", { name: /^Date/ })).toHaveAttribute(
    "aria-sort",
    "descending",
  );
  await sortUntilAddress(
    backups.getByRole("columnheader", { name: /^Taille/ }),
    backups,
    "/admin/backups?sort_by=size_bytes&sort_order=asc",
  );
  // An origin and a marking chosen keep the sort, under the names of the contract; the filters are
  // folded into a panel, closed until the bar opens it (#2916).
  await openFilters(page);
  await pick(page, "Filtrer par déclenchement", "Planifiée");
  await expect(page).toHaveURL(
    "/admin/backups?sort_by=size_bytes&sort_order=asc&origins=scheduled",
    {
      timeout: WORKING,
    },
  );
  await expect(menuButton(page, "Filtrer par déclenchement")).toContainText("Planifiée");
  const retention = page.getByRole("combobox", { name: "Conservation" });
  await retention.selectOption({ label: "Marquées à conserver" });
  await expect(retention).toHaveValue("true");
  await expect(page).toHaveURL(/origins=scheduled&is_retained=true$/, { timeout: WORKING });
  // A bound of the size, in bytes, as the contract counts it.
  const bounds = page.getByRole("form", { name: "Bornes des sauvegardes" });
  const sizeMost = bounds.getByRole("textbox", { name: "Taille (octets), au" });
  await sizeMost.fill("2000000000");
  await sizeMost.press("Enter");
  await expect(page).toHaveURL(/is_retained=true&size_bytes_max=2000000000$/, {
    timeout: WORKING,
  });
  // The fake back answers its example whatever is asked: what the screen asks is what this proves.
  await expect(backups.getByRole("row").last()).toHaveText("8 sauvegardes");
});

test("sorts, searches and filters the accounts by the server, under the names of the contract, back to their first page [WF-IHM-0060-A]", async ({
  page,
}) => {
  await page.goto("/admin/users?offset=2");
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  // A header asks the server for its sort, back to the first page.
  await sortUntilAddress(
    accounts.getByRole("columnheader", { name: "Rattachement" }),
    accounts,
    "/admin/users?sort_by=org_node&sort_order=asc",
  );
  // The filters are folded into a panel, closed until the bar opens it (#2916).
  const toggle = page.getByRole("button", { name: /^Filtres( \(|$)/ });
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(menuButton(page, "Filtrer par origine")).toBeHidden();
  await setExpanded(toggle, true);
  // An origin chosen keeps the sort; a second keeps the first, in the order of the contract.
  await pick(page, "Filtrer par origine", "Importé de l’annuaire");
  await expect(page).toHaveURL("/admin/users?sort_by=org_node&sort_order=asc&origins=directory", {
    timeout: WORKING,
  });
  await expect(menuButton(page, "Filtrer par origine")).toContainText("Importé de l’annuaire");
  await pick(page, "Filtrer par origine", "Créé dans Waterfall");
  await expect(page).toHaveURL(
    "/admin/users?sort_by=org_node&sort_order=asc&origins=local%2Cdirectory",
    { timeout: WORKING },
  );
  await page
    .getByRole("searchbox", { name: "Rechercher dans «\u00a0Comptes utilisateurs\u00a0»" })
    .fill("Mor");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/origins=local%2Cdirectory&search=Mor$/, { timeout: WORKING });
  // A role chosen, under the name of the contract, by its identifier.
  await pick(page, "Filtrer par rôle", "Manager");
  await expect(page).toHaveURL(/search=Mor&access_role_ids=01926f3a-7c00-7000-8000-000000000702$/, {
    timeout: WORKING,
  });
  await expect(menuButton(page, "Filtrer par rôle")).toContainText("Manager");
  // « Sans rôle » beside the roles, in union with them, under the name of the contract
  // [WF-ADM-0180-A].
  await pick(page, "Filtrer par rôle", "Sans rôle");
  await expect(page).toHaveURL(
    /search=Mor&access_role_ids=01926f3a-7c00-7000-8000-000000000702&without_access_role=true$/,
    { timeout: WORKING },
  );
  await expect(menuButton(page, "Filtrer par rôle")).toContainText("2 sélectionnés");
  // The active accounts alone, by the box « Actif » of the state, under the name of the contract.
  await pick(page, "État du compte", "Actif");
  await expect(menuButton(page, "État du compte")).toContainText("Actif");
  await expect(page).toHaveURL(/without_access_role=true&is_active=true$/, { timeout: WORKING });
  // The fake back answers its example whatever is asked: what the screen asks is what this proves.
  await expect(accounts.getByRole("row").last()).toHaveText("7 comptes");
  // The filters on are told as chips, the panel closed or open, and counted by the button.
  await expect(toggle).toHaveAccessibleName("Filtres (3)");
  await setExpanded(toggle, false);
  const chips = page.getByRole("list", { name: "Filtres actifs" });
  await expect(chips.getByRole("listitem")).toHaveCount(3);
  await expect(chips).toContainText("Origine : Créé dans Waterfall, Importé de l’annuaire");
  // A chip lifted changes the address, the server filtering still.
  await chips.getByRole("button", { name: /^Retirer le filtre État du compte/ }).click();
  await expect(page).not.toHaveURL(/is_active/, { timeout: WORKING });
  await expect(toggle).toHaveAccessibleName("Filtres (2)");
  // The cross lifted took the focus with it: it goes to the cross of the previous chip.
  await expect(chips.getByRole("button", { name: /^Retirer le filtre Rôles/ })).toBeFocused();
  // All lifted, the search kept: it has its own field in the bar.
  await page.getByRole("button", { name: "Effacer les filtres" }).click();
  await expect(page).toHaveURL(/search=Mor$/, { timeout: WORKING });
  await expect(page.getByRole("list", { name: "Filtres actifs" })).toHaveCount(0);
  await expect(toggle).toBeFocused();
});

test("offers the reading of the accounts of the identity provider in a region of its own, with its command and its periodicity, and no button to open its state and commands [US-2100]", async ({
  page,
}) => {
  await page.goto("/admin/users");
  await expect(page.getByRole("button", { name: "Créer un compte local" })).toBeVisible();
  const reading = page.getByRole("region", {
    name: "Lecture des comptes du fournisseur d’identité",
    exact: true,
  });
  await expect(reading.getByRole("button", { name: "Lire les comptes" })).toBeVisible();
  await expect(reading.getByText("Périodicité de la lecture")).toBeVisible();
  await expect(page.getByRole("button", { name: /état et commandes/ })).toHaveCount(0);
});

test("attaches a declared technical account under its label, asking no secret, and filters the accounts on the technical origin [WF-ADM-0210-A] [US-5290]", async ({
  page,
}) => {
  // The fake back answers the attachment by its example and keeps nothing: what is proven is the
  // way through the screen, and what it says.
  await page.goto("/admin/users");
  const dialog = page.getByRole("dialog", { name: "Rattacher un compte technique" });
  await openMenu(page.getByRole("button", { name: "Rattacher un compte technique" }), dialog);
  const declared = dialog.getByRole("combobox", { name: "Compte déclaré" });
  await declared.selectOption("suivi-engagements");
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
  await dialog.getByRole("textbox", { name: "Libellé" }).fill("Suivi des engagements");
  await dialog.getByRole("button", { name: "Rattacher", exact: true }).click();
  await expect(dialog).toBeHidden({ timeout: WORKING });
  await expect(page.getByRole("status", { name: "Commandes des comptes" })).toContainText(
    "Compte technique «\u00a0Suivi des engagements\u00a0» rattaché",
  );

  await openFilters(page);
  await pick(page, "Filtrer par origine", "Compte technique");
  await expect(page).toHaveURL("/admin/users?origins=technical", { timeout: WORKING });
});

test("writes whether the panel of the filters of the accounts is open with the settings of the grid [WF-IHM-0060-A]", async ({
  page,
}) => {
  // The fake back keeps nothing: that the write leaves with the state is what this proves; that it
  // is read again is proven by the tests of the table, and against the service.
  await page.goto("/admin/users");
  const toggle = page.getByRole("button", { name: /^Filtres( \(|$)/ });
  const written = page.waitForRequest(
    (request) =>
      request.method() === "POST" && (request.postData() ?? "").includes('"filters_open":true'),
  );
  await setExpanded(toggle, true);
  await written;
});

test("enters the table of the accounts — a state on its switch, the roles of an account, a local account created, a link given, a deactivated one anonymised once confirmed — and offers to delete none [WF-ADM-0060-A]", async ({
  page,
}) => {
  // The fake back answers each write by its example, and keeps nothing: the accounts written are
  // those the examples write — Noé Vidal deactivated, Alix Moreau anonymised, a role given to Sacha
  // Lefèvre, Léa Garnier created —, shown as answered over the page read anew.
  await page.goto("/admin/users");
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  const told = page.getByRole("status", { name: "Commandes des comptes" });
  await expect(page.getByRole("main").getByRole("button", { name: /Supprimer/ })).toHaveCount(0);
  // No project is opened here, nothing witnesses the hydration: the switch is pressed again until
  // React answers.
  const vidal = accounts.getByRole("switch", { name: "Compte de «\u00a0Noé Vidal\u00a0» actif" });
  await expect(async () => {
    await vidal.click();
    await expect(told).toHaveText("«\u00a0Noé Vidal\u00a0» désactivé.", { timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  await expect(vidal).not.toBeChecked();

  // A deactivated account lists its anonymisation — Alix Moreau, and Noé Vidal once deactivated —;
  // the active ones do not. Irreversible, it is confirmed first (WF-ADM-0060).
  await expect(accounts.getByRole("button", { name: /^Anonymiser «/ })).toHaveCount(2);
  await accounts.getByRole("button", { name: "Anonymiser «\u00a0Alix Moreau\u00a0»" }).click();
  const confirmation = page.getByRole("alertdialog", {
    name: "Anonymiser «\u00a0Alix Moreau\u00a0»\u00a0?",
  });
  await expect(confirmation).toContainText("est irréversible");
  await confirmation.getByRole("button", { name: "Anonymiser" }).click();
  await expect(told).toHaveText("Compte anonymisé.");

  // The last administrator, as the account lists its commands: her deactivation unavailable,
  // naming the condition she lacks (WF-ADM-0120).
  const camille = accounts.getByRole("switch", {
    name: "Compte de «\u00a0Camille Martin\u00a0» actif",
  });
  await expect(camille).toHaveAttribute("aria-disabled", "true");
  await expect(camille).toHaveAccessibleDescription(
    "Condition non remplie\u00a0: un autre compte actif d’une personne portant les permissions d’administration.",
  );

  // A role of the installation given to an account that held none, in its cell.
  await accounts
    .getByRole("button", { name: "Rôles de «\u00a0Sacha Lefèvre\u00a0» : Aucun rôle", exact: true })
    .click();
  const roles = page.getByRole("group", { name: "Rôles de «\u00a0Sacha Lefèvre\u00a0»" });
  await roles.getByRole("checkbox", { name: "Chiffreur" }).click();
  await expect(told).toHaveText("Rôles de «\u00a0Sacha Lefèvre\u00a0» attribués.");
  await expect(roles.getByRole("checkbox", { name: "Chiffreur" })).toBeChecked();
  await page.keyboard.press("Escape");

  // A local account created from its names and its address.
  await page.getByRole("button", { name: "Créer un compte local" }).click();
  const creation = page.getByRole("form", { name: "Créer un compte local" });
  await creation.getByLabel("Nom", { exact: true }).fill("Garnier");
  await creation.getByLabel("Prénom", { exact: true }).fill("Léa");
  await creation.getByLabel("Adresse électronique").fill("lea.garnier@example.com");
  await creation.getByRole("button", { name: "Créer", exact: true }).click();
  // No invitation went, as the fake back answers: the link is offered at once (#816).
  await expect(told).toHaveText(/^Compte «\u00a0Léa Garnier\u00a0» créé\u00a0; aucune invitation/);
  await page.getByRole("button", { name: "Remettre le lien" }).click();
  const given = page.getByRole("dialog", {
    name: "Lien de fixation du mot de passe de «\u00a0Léa Garnier\u00a0»",
  });
  await expect(given.getByRole("textbox", { name: "Lien" })).toHaveValue(/^https:\/\//);
  await given.getByRole("button", { name: "Fermer" }).click();
  await expect(given).toHaveCount(0);

  // The link of a local account, given once, to hand over by another channel (WF-ADM-0140).
  await accounts
    .getByRole("button", {
      name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
    })
    .click();
  const link = page.getByRole("dialog", {
    name: "Lien de fixation du mot de passe de «\u00a0Camille Martin\u00a0»",
  });
  await expect(link.getByRole("textbox", { name: "Lien" })).toHaveValue(
    /^https:\/\/auth\.waterfall\.example\.net\/realms\/waterfall\//,
  );
  await link.getByRole("button", { name: "Fermer" }).click();
  await expect(link).toHaveCount(0);
});

test("deletes an access role from its row once confirmed, its deletion unavailable while an account holds it, and sorts the roles by the server", async ({
  page,
}) => {
  await page.goto("/admin/access-roles");
  const roles = page.getByRole("grid", { name: "Rôles d’habilitation" });
  await sortUntilAddress(
    roles.getByRole("columnheader", { name: "Comptes porteurs" }),
    roles,
    "/admin/access-roles?sort_by=holder_count&sort_order=asc",
  );
  // A role an account holds is not deleted: its deletion is unavailable.
  await expect(
    roles.getByRole("button", { name: "Supprimer «\u00a0Chiffreur\u00a0»" }),
  ).toHaveAttribute("aria-disabled", "true");
  // Final, the deletion is confirmed first. The fake back answers it, and keeps nothing: the page
  // read anew lists the role still.
  await roles.getByRole("button", { name: "Supprimer «\u00a0Administrateur\u00a0»" }).click();
  const confirmation = page.getByRole("alertdialog", {
    name: "Supprimer «\u00a0Administrateur\u00a0»\u00a0?",
  });
  await expect(confirmation).toContainText("est définitive");
  await confirmation.getByRole("button", { name: "Supprimer" }).click();
  await expect(page.getByRole("status", { name: "Commandes des rôles d’habilitation" })).toHaveText(
    "«\u00a0Administrateur\u00a0» supprimé.",
  );
  await expect(page.getByRole("button", { name: "Nouveau rôle" })).toBeVisible();
  // A column of the matrix for each role the table retains, each cell a checkbox.
  const matrix = page.getByRole("table", { name: "Permissions par fonction" });
  await expect(matrix.getByRole("columnheader")).toHaveCount(9);
  await expect(
    matrix.getByRole("checkbox", {
      name: "«\u00a0Restaurer la plateforme\u00a0» pour «\u00a0Administrateur\u00a0»",
    }),
  ).toBeChecked();
});

test("filters the access roles by their kind and between bounds of their holders, under the names of the contract [US-0380]", async ({
  page,
}) => {
  await page.goto("/admin/access-roles");
  const roles = page.getByRole("grid", { name: "Rôles d’habilitation" });
  // Nothing witnesses the hydration: the sort is pressed again until React answers it.
  await sortUntilAddress(
    roles.getByRole("columnheader", { name: "Libellé" }),
    roles,
    "/admin/access-roles?sort_by=label&sort_order=asc",
  );
  await openFilters(page);
  const kind = page.getByRole("combobox", { name: "Nature" });
  await kind.selectOption({ label: "Rôles composés" });
  await expect(kind).toHaveValue("false");
  await expect(page).toHaveURL(
    "/admin/access-roles?sort_by=label&sort_order=asc&is_predefined=false",
    {
      timeout: WORKING,
    },
  );
  const bounds = page.getByRole("form", { name: "Bornes des rôles d’habilitation" });
  const holdersMost = bounds.getByRole("textbox", { name: "Comptes porteurs, au" });
  await holdersMost.fill("0");
  await holdersMost.press("Enter");
  await expect(page).toHaveURL(/is_predefined=false&holder_count_max=0$/, { timeout: WORKING });
  // The fake back answers its example whatever is asked: what the screen asks is what this proves.
  await expect(roles.getByRole("row").last()).toHaveText("7 rôles");
});

test("sorts the access roles by the author of their last modification, names each author — the platform by its own label — and filters them on the author of their creation, under the names of the contract [WF-IHM-0060-A]", async ({
  page,
}) => {
  await page.goto("/admin/access-roles");
  const roles = page.getByRole("grid", { name: "Rôles d’habilitation" });
  await sortUntilAddress(
    roles.getByRole("columnheader", { name: "Modifié par" }),
    roles,
    "/admin/access-roles?sort_by=updated_by&sort_order=asc",
  );
  // A role delivered with the installation, by the platform; one composed since, by its account.
  await expect(roles.getByRole("row", { name: /^Administrateur/ })).toContainText("La plateforme");
  await expect(roles.getByRole("row", { name: /^Auditeur/ })).toContainText("Camille Martin");
  await openFilters(page);
  await openAudit(page);
  await pick(page, "Créé par", "La plateforme", "radio");
  await expect(page).toHaveURL(
    "/admin/access-roles?sort_by=updated_by&sort_order=asc&created_by_kind=platform",
    { timeout: WORKING },
  );
});

/** The role that lets the manager of a worker read and modify the accounts, made once. */
const ACCOUNT_ADMINISTRATION = "Gestion des comptes (parcours)";

test("enters the node an account is attached to in its cell, among the active nodes of the chart, and removes it @shared", async ({
  page,
  manager,
}) => {
  // Against the service the account written is the manager's own, one for each worker: no path
  // depends on another, and the attachment is removed once asserted. The fake back answers its
  // example whatever is written, and keeps nothing.
  const email = manager?.email ?? "lucas.petit@example.com";
  if (manager !== undefined) {
    grantRole(manager.email, ACCOUNT_ADMINISTRATION, [
      "users.read",
      "users.write",
      "resource_settings.read",
    ]);
  }
  await page.goto(`/admin/users?search=${encodeURIComponent(email)}`);
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  const row = accounts.getByRole("row").filter({ hasText: email });
  const button = row.getByRole("button", { name: /^Rattachement de/ });
  await expect(button).toBeVisible();
  const told = page.getByRole("status", { name: "Commandes des comptes" });
  // No project is opened here, nothing witnesses the hydration: the list is opened again until
  // React answers. Enter on the cell opens it; the active nodes of the chart and none are offered,
  // a deactivated node is not.
  const list = page.getByRole("listbox", { name: /^Rattachement de/ });
  // `has` is relative to the cell: the button is looked for inside it.
  const cell = row
    .getByRole("gridcell")
    .filter({ has: page.getByRole("button", { name: /^Rattachement de/ }) });
  await expect(async () => {
    await cell.focus();
    await page.keyboard.press("Enter");
    await expect(list).toBeVisible({ timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  await expect(list.getByRole("option", { name: "Aucun" })).toHaveCount(1);
  const achats = list.getByRole("option", { name: /Service des achats/ });
  await expect(achats).toHaveCount(1);
  await expect(list.getByRole("option", { name: /Cellule robotique/ })).toHaveCount(0);
  await achats.click();
  await expect(told).toContainText("Rattachement de", { timeout: WORKING });
  await expect(button).not.toHaveAttribute("aria-busy", "true");
  if (inService) {
    await expect(button).toContainText("Service des achats");
    await button.click();
    await list.getByRole("option", { name: "Aucun" }).click();
    await expect(button).toContainText("Aucun");
  }
});

test("picks accounts one by one or all at once, and lifts the selection from the bar above the table #2916", async ({
  page,
}) => {
  await page.goto("/admin/users");
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  const handles = accounts.getByRole("gridcell", { name: /poignée de la ligne/ });
  await expect(handles.first()).toBeVisible({ timeout: WORKING });
  const bar = page.getByRole("group", { name: "Actions sur la sélection" });
  await expect(bar).toHaveCount(0);
  const frame = accounts.locator("xpath=..");
  const top = async () => (await handles.nth(0).boundingBox())?.y;
  await handles.nth(0).scrollIntoViewIfNeeded();
  const rowsAt = await top();
  const frameAt = await frame.boundingBox();
  // The handles are cells of the grid: the pointer picks the first and the third, not the second.
  // The page hydrates meanwhile: a click before it is lost, so the pick is made until it shows.
  await expect(async () => {
    await handles.nth(0).click();
    await handles.nth(2).click({ modifiers: ["ControlOrMeta"] });
    await expect(bar).toContainText("2 comptes sélectionnés", { timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  await expect(accounts.getByRole("row", { selected: true })).toHaveCount(2);
  // The bar lies over the bar of the grid: the rows did not move when it came, so that the second
  // click fell on the row aimed at.
  expect(await top()).toBe(rowsAt);
  expect(await frame.boundingBox()).toEqual(frameAt);
  const all = accounts.getByRole("checkbox", { name: "Sélectionner toutes les lignes affichées" });
  await expect(all).toHaveAttribute("aria-checked", "mixed");
  await all.click();
  await expect(all).toHaveAttribute("aria-checked", "true");
  await expect(bar).toContainText("7 comptes sélectionnés");
  await bar.getByRole("button", { name: "Annuler la sélection" }).click();
  await expect(bar).toHaveCount(0);
  await expect(accounts.getByRole("row", { selected: true })).toHaveCount(0);
});

test("welcomes the accounts that arrived without a role: filtered « Créé par le fournisseur d’identité » and « Sans rôle », all picked, a role added to each [WF-ADM-0180-A] [US-1860] #2917", async ({
  page,
}) => {
  // The fake back answers its example whatever is asked, and one role for any account: what this
  // proves is the address the filters write and the calls the bar chains, one for each account:
  // those modified and those already in the state asked make the number of accounts picked.
  await page.goto("/admin/users");
  const accounts = page.getByRole("grid", { name: "Comptes utilisateurs" });
  await expect(accounts.getByRole("row").last()).toHaveText("7 comptes", { timeout: WORKING });
  const toggle = page.getByRole("button", { name: /^Filtres( \(|$)/ });
  await setExpanded(toggle, true);
  await pick(page, "Filtrer par origine", "Créé par le fournisseur d’identité");
  await expect(page).toHaveURL("/admin/users?origins=identity_provider", { timeout: WORKING });
  await pick(page, "Filtrer par rôle", "Sans rôle");
  await expect(page).toHaveURL("/admin/users?origins=identity_provider&without_access_role=true", {
    timeout: WORKING,
  });
  await setExpanded(toggle, false);
  const bar = page.getByRole("group", { name: "Actions sur la sélection" });
  const all = accounts.getByRole("checkbox", { name: "Sélectionner toutes les lignes affichées" });
  const role = bar.getByRole("combobox", { name: "Ajouter un rôle" });
  // The page hydrates meanwhile: the pick is made until the bar shows.
  await expect(async () => {
    await all.click();
    await expect(bar).toContainText("7 comptes sélectionnés", { timeout: 1_000 });
  }).toPass({ timeout: WORKING });
  await expect(role).toBeVisible();
  await role.selectOption({ label: "Chiffreur" });
  await bar.getByRole("button", { name: "Appliquer : Ajouter un rôle" }).click();
  const told = page.getByRole("status", { name: "Commandes des comptes" });
  // No refusal: the summary of a partial write does not end there.
  const summary =
    /(?:(\d+) comptes? modifiés?|Aucun compte modifié)(?:, (\d+) comptes? déjà dans l’état demandé)?\./;
  await expect(told).toContainText(summary, { timeout: WORKING });
  const [, changed = "0", same = "0"] = summary.exec(await told.innerText()) ?? [];
  expect(Number(changed) + Number(same)).toBe(7);
  // « Rattacher à », « Activer » and « Désactiver » stand beside it.
  await expect(bar.getByRole("combobox", { name: "Rattacher à" })).toBeVisible();
  await expect(bar.getByRole("button", { name: "Activer", exact: true })).toBeVisible();
  await expect(bar.getByRole("button", { name: "Désactiver" })).toBeVisible();
});
