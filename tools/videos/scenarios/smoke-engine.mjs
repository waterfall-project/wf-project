// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// Smoke test of the engine against the platform: an account signs in, a title card, three lines of narration, a
// dialog filled and left open. It writes nothing: node engine.mjs scenarios/smoke-engine.mjs
export default async function (v) {
  const p = v.page;
  await v.signIn("sophie.garnier@acme.example");
  await v.offCamera(async () => { await p.goto("about:blank"); });
  await v.title("Le cycle de vie d’un projet", "De la création à la clôture, et la gestion des révisions");
  await v.offCamera(async () => { await p.goto(v.FRONT + "/"); await v.settle(); });
  await v.say("Bienvenue dans Waterfall. La page d’accueil liste les projets dont vous êtes contributeur.");
  await v.say("Créons un nouveau projet.", async () => { await v.click(p.getByRole("button", { name: /Créer un projet/ })); });
  const d = p.getByRole("dialog");
  await v.say("Un libellé, un client et une activité suffisent : le code projet peut attendre la commande.", async () => {
    await v.type(d.getByLabel("Libellé"), "Banc de test radar");
    await v.type(d.getByLabel("Client"), "Aérolis Défense");
  });
  await v.pause(0.5);
}
