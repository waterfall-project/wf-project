// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * The walk by the keyboard of the accessibility of the screens (`tab-walk.ts`), proved on pages
 * written for it: each fault it must name, named, and what it must let pass, let pass. A tool of
 * the harness, which proves no requirement itself.
 */
import { expect, type Page, test } from "@playwright/test";

import { finishInPage, finishWalk, readInPage, readWalk, startWalk } from "./focus-probe";
import { BATCH, faults, lost, NO_FAULTS, walkByTab } from "./tab-walk";

/** A page of its own, written in the window of the harness. */
async function write(page: Page, body: string): Promise<void> {
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.setContent(`<!doctype html><html lang="fr"><body>${body}</body></html>`);
}

/**
 * The page, its trips to the browser counted: each `evaluate`, each press of a key. Every other
 * property reads as the page's own, its methods called on the page itself.
 */
function counted(page: Page): { page: Page; trips: { evaluate: number; press: number } } {
  const trips = { evaluate: 0, press: 0 };
  const keyboard = new Proxy(page.keyboard, {
    get(target, key) {
      const value: unknown = Reflect.get(target, key, target);
      if (key === "press") {
        return (...args: Parameters<Page["keyboard"]["press"]>) => {
          trips.press += 1;
          return target.press(...args);
        };
      }
      return typeof value === "function"
        ? (value as (...args: unknown[]) => unknown).bind(target)
        : value;
    },
  });
  const proxy = new Proxy(page, {
    get(target, key) {
      if (key === "keyboard") {
        return keyboard;
      }
      const value: unknown = Reflect.get(target, key, target);
      if (key === "evaluate") {
        return (...args: Parameters<Page["evaluate"]>) => {
          trips.evaluate += 1;
          return target.evaluate(...args);
        };
      }
      return typeof value === "function"
        ? (value as (...args: unknown[]) => unknown).bind(target)
        : value;
    },
  });
  return { page: proxy, trips };
}

test("goes to the browser once for each element, by its press of Tab, reading what the page measured a batch at a time, and ends on the first element again", async ({
  page,
}) => {
  const elements = 3 * BATCH + 5;
  await write(
    page,
    Array.from({ length: elements }, (_, index) => `<button>B${String(index)}</button>`).join(""),
  );
  const { page: watched, trips } = counted(page);
  const walk = await walkByTab(watched);
  expect(walk.reached).toEqual(
    Array.from({ length: elements }, (_, index) => `button « B${String(index)} »`),
  );
  expect(walk.missed).toEqual([]);
  expect(walk.trapped).toBeUndefined();
  // Every element, the leave of the document, the first again: so many presses, read by batches,
  // beside the three trips of the walk itself — the probe given, the start, the end.
  const presses = elements + 2;
  const batches = Math.ceil(presses / BATCH);
  expect(trips.press).toBe(batches * BATCH);
  expect(trips.evaluate).toBe(3 + batches);
  // The presses past the return to the first element moved nothing: the focus is on it still.
  expect(await page.evaluate(() => document.activeElement?.textContent)).toBe("B0");
});

test("names what a narrower window takes out of the reach of the keyboard", async ({ page }) => {
  await write(
    page,
    `<style>@media (max-width: 1000px) { .wide { display: none; } }</style>
     <button>Toujours</button><button class="wide">Large seulement</button><a href="#">Lien</a>`,
  );
  const wide = await walkByTab(page);
  await page.setViewportSize({ width: 911, height: 512 });
  const narrow = await walkByTab(page);
  expect(wide.reached).toContain("button « Large seulement »");
  expect(narrow.missed).toEqual([]);
  expect(lost(wide.reached, narrow.reached)).toEqual(["button « Large seulement »"]);
});

test("takes an indicator of the focus for one only when the focus brings it, and it shows", async ({
  page,
}) => {
  await write(
    page,
    `<style>
       button { outline: none; margin: 8px; }
       #black:focus-visible { outline: 2px solid rgb(0, 0, 0); }
       #inset:focus-visible { box-shadow: inset 0 0 0 2px rgb(0, 0, 255); }
       #cut:focus-visible { outline: 2px solid rgb(0, 0, 255); }
       #inner:focus-visible { outline: 2px solid rgb(0, 0, 255); outline-offset: -2px; }
     </style>
     <button id="black">Contour noir</button>
     <button style="box-shadow: 0 0 0 2px rgb(0, 0, 255)">Anneau permanent</button>
     <button id="inset" style="padding: 0">
       <span style="display: block; padding: 8px; background: rgb(240, 240, 240)">Anneau dessous</span>
     </button>
     <div style="overflow: auto; width: 150px; border: 1px solid rgb(0, 0, 0)">
       <button id="cut" style="display: block; box-sizing: border-box; width: 150px; margin: 0">
         Contour coupé
       </button>
     </div>
     <button id="inner" style="border: 0; padding: 0">
       <span style="position: relative; display: block; padding: 8px; background: rgb(240, 240, 240)">
         Contour dessous
       </span>
     </button>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toHaveLength(5);
  expect(walk.unmarked).toEqual([
    "button « Anneau permanent »",
    "button « Anneau dessous »",
    "button « Contour coupé »",
    "button « Contour dessous »",
  ]);
});

test("takes a transparent outline for no indicator of the focus", async ({ page }) => {
  await write(
    page,
    `<style>#t:focus-visible { outline: 2px solid transparent; }</style>
     <button>Visible</button><button id="t">Transparent</button>`,
  );
  const walk = await walkByTab(page);
  expect(walk.unmarked).toEqual(["button « Transparent »"]);
});

test("judges an element born during the walk once it is left, and says when it cannot", async ({
  page,
}) => {
  await write(
    page,
    `<button>Avant</button>
     <div id="group" role="radiogroup" aria-label="Choix" tabindex="0"></div>
     <div id="gone" tabindex="0" aria-label="Passage"></div>
     <button>Après</button>
     <script>
       const group = document.getElementById("group");
       group.addEventListener("focus", () => {
         const radio = document.createElement("button");
         radio.setAttribute("role", "radio");
         radio.tabIndex = -1;
         radio.style.outline = "none";
         radio.textContent = "Oui";
         group.replaceChildren(radio);
         radio.focus();
       });
       const gone = document.getElementById("gone");
       gone.addEventListener("focus", () => {
         const button = document.createElement("button");
         button.textContent = "Éphémère";
         button.addEventListener("blur", () => button.remove());
         gone.replaceChildren(button);
         button.focus();
       });
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual([
    "button « Avant »",
    "radio « Oui »",
    "button « Éphémère »",
    "button « Après »",
  ]);
  expect(walk.unmarked).toEqual(["radio « Oui »"]);
  expect(walk.unjudged).toEqual(["button « Éphémère »"]);
});

test("sees an element only when nothing hides it: a transparent ancestor, a layer the pointer passes through", async ({
  page,
}) => {
  await write(
    page,
    `<button>Visible</button>
     <div style="opacity: 0"><button>Transparent</button></div>
     <div style="position: relative; display: inline-block">
       <button>Recouvert</button>
       <div style="position: absolute; inset: 0; background: rgb(255, 255, 255); pointer-events: none"></div>
     </div>
     <div style="overflow: hidden; width: 10px; height: 10px">
       <button style="position: fixed; top: 200px; left: 200px">Fixe</button>
     </div>
     <a href="#" style="position: absolute; left: -9999px">Hors champ</a>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toHaveLength(5);
  expect(walk.unseen).toEqual([
    "button « Transparent », hidden or transparent",
    "button « Recouvert », under div «  »",
    "a « Hors champ », out of the window",
  ]);
});

test("sees a link wrapped over two lines by its first line, not by the middle of the box around both", async ({
  page,
}) => {
  // The middle of the box around both lines falls between them, where the paragraph is alone: the
  // lines are far taller than the text of the link (#784).
  await write(
    page,
    `<p style="width: 200px; margin: 0; line-height: 40px">
       Un texte assez long, avant <a href="#">un lien replié sur deux lignes</a>.
     </p>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual(["a « un lien replié sur deux lignes »"]);
  expect(walk.unseen).toEqual([]);
  expect(walk.covered).toEqual([]);
});

test("names a transparent layer that takes the pointer from an element, not one it passes through", async ({
  page,
}) => {
  await write(
    page,
    `<div style="position: relative; display: inline-block">
       <button>Capté</button><div style="position: absolute; inset: 0"></div>
     </div>
     <div style="position: relative; display: inline-block">
       <button>Traversé</button><div style="position: absolute; inset: 0; pointer-events: none"></div>
     </div>`,
  );
  const walk = await walkByTab(page);
  expect(walk.unseen).toEqual([]);
  expect(walk.covered).toEqual(["button « Capté », under div «  »"]);
});

/**
 * A page whose second button is laid under a line of totals as it takes the focus, until what the
 * script `uncovered`, run at that moment, does takes it away.
 */
const underTotals = (uncovered: string) =>
  `<style>button:focus-visible { outline: 2px solid rgb(0, 0, 255); outline-offset: -2px; }</style>
   <button>Avant</button>
   <div style="position: relative; display: inline-block">
     <button id="cell">Débours</button>
     <div id="totals" hidden style="position: absolute; inset: 0; background: rgb(255, 255, 255)">Total</div>
   </div>
   <button>Après</button><button>Fin</button>
   <script>
     const totals = document.getElementById("totals");
     document.getElementById("cell").addEventListener("focus", () => {
       totals.hidden = false;
       ${uncovered}
     });
   </script>`;

test("names an element that stays covered once the page is rendered with the focus on it, once, and goes on from it [US-5820]", async ({
  page,
}) => {
  await write(page, underTotals(""));
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual([
    "button « Avant »",
    "button « Débours »",
    "button « Après »",
    "button « Fin »",
  ]);
  expect(walk.covered).toEqual(["button « Débours », under div « Total »"]);
  expect(walk.unseen).toEqual(["button « Débours », under div « Total »"]);
  expect(walk.unmarked).toEqual(["button « Débours »"]);
  expect(walk.trapped).toBeUndefined();
  expect(walk.missed).toEqual([]);
});

test("finds no fault with an element the page uncovers by the second frame after its focus, as the totals of a grid follow the scroll it brought [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    underTotals(
      "requestAnimationFrame(() => requestAnimationFrame(() => { totals.hidden = true; }));",
    ),
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual([
    "button « Avant »",
    "button « Débours »",
    "button « Après »",
    "button « Fin »",
  ]);
  expect(faults(walk)).toEqual(NO_FAULTS);
});

/**
 * The script that runs `then` a frame after a look of the probe at the element of this id while it
 * has the focus, which the page hears by what the probe asks it: whenever the next press comes,
 * the wait is under way.
 */
const onLook = (id: string, then: string) =>
  `<script>
     {
       const looked = document.getElementById("${id}");
       looked.checkVisibility = (options) => {
         if (document.activeElement === looked) {
           requestAnimationFrame(() => { ${then} });
         }
         return Element.prototype.checkVisibility.call(looked, options);
       };
     }
   </script>`;

test("says what it first saw of an element at fault that passes the focus on before the page is rendered, and reads the one it passed it to [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    `<style>
       button:focus-visible { outline: 2px solid rgb(0, 0, 255); }
       #passing:focus-visible { outline: none; }
     </style>
     <button>Avant</button><button id="passing">Passe</button><button id="next">Suivant</button>
     <button>Fin</button>
     ${onLook("passing", 'document.getElementById("next").focus();')}`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual([
    "button « Avant »",
    "button « Passe »",
    "button « Suivant »",
    "button « Fin »",
  ]);
  expect(faults(walk)).toEqual({ ...NO_FAULTS, unmarked: ["button « Passe »"] });
});

test("says an element of a dialog removed while it is waited for at fault, not outside the dialog [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    `<style>
       button:focus-visible { outline: 2px solid rgb(0, 0, 255); }
       #leaving:focus-visible { outline: none; }
     </style>
     <div role="dialog" aria-label="Boîte">
       <button>Un</button><button id="leaving">Passe</button><button>Trois</button>
     </div>
     ${onLook("leaving", "looked.remove();")}`,
  );
  const walk = await walkByTab(page, page.getByRole("dialog"));
  expect(walk.reached).toEqual(["button « Un »", "button « Passe »", "button « Trois »"]);
  expect(faults(walk)).toEqual({ ...NO_FAULTS, unmarked: ["button « Passe »"] });
});

test("judges an element the page takes the focus from after the second frame as it is rendered then, and swallows whole the press that went down during the wait [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    `<style>
       button:focus-visible { outline: 2px solid rgb(0, 0, 255); }
       #late:focus-visible { outline: none; }
       #late.drawn:focus-visible { outline: 2px solid rgb(0, 0, 255); }
     </style>
     <button id="late">Tard</button><button id="next">Suivant</button>
     ${onLook(
       "late",
       `looked.classList.add("drawn");
        requestAnimationFrame(() => requestAnimationFrame(() => document.getElementById("next").focus()));`,
     )}`,
  );
  await startWalk(page);
  await page.keyboard.press("Tab");
  await page.keyboard.down("Tab");
  await expect(page.getByRole("button", { name: "Suivant" })).toBeFocused();
  await page.keyboard.up("Tab");
  const { focuses, swallowed } = await readWalk(page);
  expect(focuses).toMatchObject([{ said: "button « Tard »", marked: true }]);
  expect(swallowed).toBe(1);
  await finishWalk(page, focuses.length);
});

// The page takes the focus from an element at fault and gives it to one the walk read already.
for (const { title, then, reached, trapped } of [
  {
    title: "takes for no trap an element removed that gives the focus back to one already reached",
    then: 'looked.remove(); document.getElementById("middle").focus();',
    reached: ["button « Avant »", "button « Milieu »", "button « Passe »", "button « Fin »"],
    trapped: undefined,
  },
  {
    title: "ends the walk when the element at fault gives the focus back to the first one",
    then: 'looked.remove(); document.getElementById("first").focus();',
    reached: ["button « Avant »", "button « Milieu »", "button « Passe »"],
    trapped: undefined,
  },
  {
    title: "still says the trap of an element at fault that gives the focus back each time",
    then: 'document.getElementById("middle").focus();',
    reached: ["button « Avant »", "button « Milieu »", "button « Passe »"],
    trapped: "button « Passe »",
  },
]) {
  test(`${title} [US-5820]`, async ({ page }) => {
    await write(
      page,
      `<style>
         button:focus-visible { outline: 2px solid rgb(0, 0, 255); }
         #passing:focus-visible { outline: none; }
       </style>
       <button id="first">Avant</button><button id="middle">Milieu</button>
       <button id="passing">Passe</button><button>Fin</button>
       ${onLook("passing", then)}`,
    );
    const walk = await walkByTab(page);
    expect(walk.reached).toEqual(reached);
    expect(walk.unmarked).toEqual(["button « Passe »"]);
    expect(walk.trapped).toBe(trapped);
  });
}

test("waits eight times at most for one press: a page that hands the focus to a new element at fault each time is read as it is [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    `<style>button { outline: none; }</style><button id="born">Née</button>
     <script>
       let born = 0;
       const passOn = (button) => {
         let passed = false;
         button.checkVisibility = (options) => {
           if (!passed && born < 40 && document.activeElement === button) {
             passed = true;
             requestAnimationFrame(() => {
               born += 1;
               const next = document.createElement("button");
               next.textContent = "Née " + born;
               passOn(next);
               button.after(next);
               next.focus();
             });
           }
           return Element.prototype.checkVisibility.call(button, options);
         };
       };
       passOn(document.getElementById("born"));
     </script>`,
  );
  await startWalk(page);
  await page.keyboard.press("Tab");
  const { focuses } = await readWalk(page);
  expect(focuses).toHaveLength(9);
  await finishWalk(page, focuses.length);
});

test("waits for an element born during the walk that shows no indicator yet, before it keeps its look to judge it once left [US-5820]", async ({
  page,
}) => {
  await write(
    page,
    `<style>
       button:focus-visible { outline: 2px solid rgb(0, 0, 255); }
       #born:focus-visible { outline: none; }
       #born.drawn:focus-visible { outline: 2px solid rgb(0, 0, 255); }
     </style>
     <button id="first">Avant</button><button>Fin</button>
     <script>
       const first = document.getElementById("first");
       first.addEventListener("focus", () => {
         if (document.getElementById("born") !== null) {
           return;
         }
         const born = document.createElement("button");
         born.id = "born";
         born.textContent = "Née";
         born.addEventListener("focus", () => {
           requestAnimationFrame(() => requestAnimationFrame(() => born.classList.add("drawn")));
         });
         first.after(born);
       });
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual(["button « Avant »", "button « Née »", "button « Fin »"]);
  expect(faults(walk)).toEqual(NO_FAULTS);
});

test("waits for an element at fault without counting the presses it swallows: a page of faults is walked to its end [US-5820]", async ({
  page,
}) => {
  const elements = 100;
  await write(
    page,
    `<style>button { outline: none; }</style>${Array.from(
      { length: elements },
      (_, index) => `<button>B${String(index)}</button>`,
    ).join("")}`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toHaveLength(elements);
  expect(walk.unmarked).toEqual(walk.reached);
  expect(walk.trapped).toBeUndefined();
});

test("names what lies beyond the edge of a box that hides it, and the links, buttons and boxes to check — elements or roles — out of the order of the keyboard but in a widget of their own", async ({
  page,
}) => {
  await write(
    page,
    `<div style="overflow: hidden; width: 200px; white-space: nowrap">
       <span style="display: inline-block; width: 300px"></span><button>Au-delà</button>
     </div>
     <div style="overflow-x: hidden; overflow-y: auto; height: 40px">
       <div style="height: 100px"></div><button>Plus bas</button>
     </div>
     <div style="overflow: hidden; width: 200px">
       <div id="far" style="overflow: auto; width: 600px; white-space: nowrap">
         <span style="display: inline-block; width: 400px"></span><button>Loin</button><span
           style="display: inline-block; width: 600px"></span>
       </div>
     </div>
     <button tabindex="-1">Hors du clavier</button>
     <div role="button" aria-label="Rôle de bouton"></div>
     <span role="checkbox" aria-checked="false" aria-label="Case"></span>
     <div role="toolbar" aria-label="Outils"><button>Un</button><button tabindex="-1">Deux</button></div>
     <div role="toolbar" aria-label="Sans arrêt">
       <button tabindex="-1">Trois</button><button tabindex="-1">Quatre</button>
     </div>
     <div inert>
       <div role="toolbar" aria-label="Inerte"><button tabindex="-1">Cinq</button></div>
     </div>
     <script>document.getElementById("far").scrollLeft = 250;</script>`,
  );
  // Scrolled before the walk, the box of « Loin » still shows it where its edge would cut it.
  const walk = await walkByTab(page);
  expect(walk.clipped).toEqual(["button « Au-delà »", "button « Loin »"]);
  expect(walk.untabbable).toEqual([
    "button « Hors du clavier »",
    "button « Rôle de bouton »",
    "checkbox « Case »",
  ]);
  expect(walk.stopless).toEqual(["toolbar « Sans arrêt »"]);
});

test("names what Tab may reach and never reaches, a loop back to the first taking it away", async ({
  page,
}) => {
  await write(
    page,
    `<button>A</button><button id="b">B</button><button>C</button><button>D</button>
     <script>
       document.getElementById("b").addEventListener("keydown", (event) => {
         if (event.key === "Tab") {
           event.preventDefault();
           document.querySelector("button").focus();
         }
       });
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.trapped).toBeUndefined();
  expect(walk.reached).toEqual(["button « A »", "button « B »"]);
  expect(walk.missed).toEqual(["button « C »", "button « D »"]);
});

test("takes a field made of fields for no trap, and a loop that never comes back to the first for one", async ({
  page,
}) => {
  await write(
    page,
    `<label>Date <input type="date"></label><button>Après</button>
     <div id="loop"><button>Boucle A</button><button>Boucle B</button></div>
     <script>
       document.querySelectorAll("#loop button")[1].addEventListener("keydown", (event) => {
         if (event.key === "Tab") {
           event.preventDefault();
           document.querySelectorAll("#loop button")[0].focus();
         }
       });
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.trapped).toBe("button « Boucle A »");
  expect(walk.reached).toEqual([
    "input « Date »",
    "button « Après »",
    "button « Boucle A »",
    "button « Boucle B »",
  ]);
});

test("takes an element that keeps the focus on Tab for a trap", async ({ page }) => {
  await write(
    page,
    `<button>Avant</button><textarea aria-label="Notes"></textarea>
     <script>
       document.querySelector("textarea").addEventListener("keydown", (event) => {
         if (event.key === "Tab") {
           event.preventDefault();
           event.target.setRangeText("\\t", event.target.selectionStart, event.target.selectionEnd, "end");
         }
       });
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.trapped).toBe("textarea « Notes », holding the focus");
});

test("takes a widget that hands the focus to one of its items for reached, and nothing else", async ({
  page,
}) => {
  await write(
    page,
    `<button>Avant</button>
     <div id="group" role="radiogroup" aria-label="Choix" tabindex="0">
       <button role="radio" aria-checked="true" tabindex="-1">Oui</button>
     </div>
     <div id="card" role="button" tabindex="0" aria-label="Carte"><a href="#">Ouvrir</a></div>
     <button>Après</button>
     <script>
       const group = document.getElementById("group");
       group.addEventListener("focus", () => group.querySelector("button").focus());
       const card = document.getElementById("card");
       card.addEventListener("focus", () => card.querySelector("a").focus());
     </script>`,
  );
  const walk = await walkByTab(page);
  expect(walk.reached).toEqual([
    "button « Avant »",
    "radio « Oui »",
    "a « Ouvrir »",
    "button « Après »",
  ]);
  expect(walk.missed).toEqual(["button « Carte »"]);
});

test("ends the walk of the probe when a read fails, so that Tab moves the focus again", async ({
  page,
}) => {
  await write(page, Array.from({ length: 3 }, (_, i) => `<button>B${String(i)}</button>`).join(""));
  // The first read of the readings fails, one batch of presses in, when the focus has come back to
  // the first button already: the call is picked by the function it runs in the page, whatever
  // calls the probe makes before it (#1718).
  let reads = 0;
  const failing = new Proxy(page, {
    get(target, key) {
      const value: unknown = Reflect.get(target, key, target);
      if (key === "evaluate") {
        return (...args: Parameters<Page["evaluate"]>) => {
          if (args[0] === readInPage) {
            reads += 1;
            return Promise.reject(new Error("read failed"));
          }
          return target.evaluate(...args);
        };
      }
      return typeof value === "function"
        ? (value as (...args: unknown[]) => unknown).bind(target)
        : value;
    },
  });
  await expect(walkByTab(failing)).rejects.toThrow("read failed");
  expect(reads).toBe(1);
  expect(await page.evaluate(() => document.activeElement?.textContent)).toBe("B0");
  await page.keyboard.press("Tab");
  expect(await page.evaluate(() => document.activeElement?.textContent)).toBe("B1");
});

test("walks what a dialog holds alone, its return to its first element the end of the walk — its one element kept, for a dialog that holds no other —, and names what it reached outside it", async ({
  page,
}) => {
  // A dialog that brings the focus back into itself, as a modal dialog of Radix does, and a page
  // around it the walk does not judge.
  await write(
    page,
    `<button>Dehors</button><button tabindex="-1">Hors du clavier, dehors</button>
     <div role="dialog" aria-label="Boîte" id="kept">
       <button>Un</button><button>Deux</button><button disabled>Inactif</button>
     </div>
     <div role="dialog" aria-label="Ouverte" id="open"><button>Trois</button></div>
     <button>Après</button>
     <script>
       const kept = document.getElementById("kept");
       document.addEventListener("focusin", (event) => {
         if (window.trapping && !kept.contains(event.target)) {
           kept.querySelector("button").focus();
         }
       });
     </script>`,
  );
  await page.evaluate(() => {
    (window as unknown as { trapping: boolean }).trapping = true;
  });
  const kept = await walkByTab(page, page.getByRole("dialog", { name: "Boîte" }));
  expect(kept.reached).toEqual(["button « Un »", "button « Deux »"]);
  expect(kept.trapped).toBeUndefined();
  expect(kept.missed).toEqual([]);
  expect(kept.untabbable).toEqual([]);
  expect(kept.escaped).toEqual([]);
  // A dialog that holds a single element keeps the focus on it: the walk is back, not trapped.
  await page.evaluate(() => {
    const kept = document.getElementById("kept");
    kept?.replaceChildren(...[...kept.children].slice(0, 1));
  });
  const single = await walkByTab(page, page.getByRole("dialog", { name: "Boîte" }));
  expect(single.reached).toEqual(["button « Un »"]);
  expect(single.trapped).toBeUndefined();
  await page.evaluate(() => {
    (window as unknown as { trapping: boolean }).trapping = false;
  });
  // From « Un », where the walk before came back: Tab goes on from the element it left.
  const open = await walkByTab(page, page.getByRole("dialog", { name: "Ouverte" }));
  expect(open.reached).toContain("button « Trois »");
  expect(open.escaped).toEqual(["button « Après »", "button « Dehors »", "button « Un »"]);
});

/** The page, its read of the readings failing, and its end of the walk failing as `ended` says. */
function failingEnd(page: Page, ended: Error): Page {
  return new Proxy(page, {
    get(target, key) {
      const value: unknown = Reflect.get(target, key, target);
      if (key === "evaluate") {
        return (...args: Parameters<Page["evaluate"]>) => {
          if (args[0] === readInPage) {
            return Promise.reject(new Error("read failed"));
          }
          if ((args[0] as unknown) === finishInPage) {
            return Promise.reject(ended);
          }
          return target.evaluate(...args);
        };
      }
      return typeof value === "function"
        ? (value as (...args: unknown[]) => unknown).bind(target)
        : value;
    },
  });
}

test("lets go of the end of a walk cut short only when the page closed as the test ended, and says any other failure with what cut the walk (#1808)", async ({
  page,
}) => {
  await write(page, "<button>B0</button><button>B1</button>");
  for (const ended of ["Test ended.", "Test timeout of 90000ms exceeded."]) {
    await expect(walkByTab(failingEnd(page, new Error(`page.evaluate: ${ended}`)))).rejects.toThrow(
      /^read failed$/,
    );
  }
  await expect(walkByTab(failingEnd(page, new Error("probe lost")))).rejects.toThrow(
    "the probe could not end a walk cut short by « read failed »: probe lost",
  );
});
