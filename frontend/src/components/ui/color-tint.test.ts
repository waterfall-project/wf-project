// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { DARK_INK, FRIEZE_BACKGROUNDS, LIGHT_INK, NO_COLOUR, PALETTE } from "./color-palette";
import {
  contrastRatio,
  isHexColor,
  labelInk,
  labelTint,
  needsRim,
  normalizeHexColor,
  relativeLuminance,
} from "./color-tint";

const AA = 4.5;

describe("la teinte du libellé", () => {
  it("garde lisible le libellé d'une couleur sombre comme d'une couleur claire [WF-PLA-0140-A]", () => {
    expect(labelTint("#1e3a8a")).toBe("light");
    expect(labelTint("#000000")).toBe("light");
    expect(labelTint("#f5e6c8")).toBe("dark");
    expect(labelTint("#ffffff")).toBe("dark");
    for (const colour of ["#1e3a8a", "#000000", "#f5e6c8", "#ffffff"]) {
      expect(contrastRatio(colour, labelInk(colour))).toBeGreaterThanOrEqual(AA);
    }
  });

  it("garde les deux encres aux deux bouts, que le repli du champ du navigateur change ou non [WF-PLA-0140-A]", () => {
    // Un contraste de 4,58:1 au pire tient à ces deux encres : un noir un peu moins noir passerait
    // sous 4,5:1 sur les tons moyens (#6156). `NO_COLOUR` est le repli du champ, qui peut changer.
    expect(DARK_INK).toBe("#000000");
    expect(LIGHT_INK).toBe("#ffffff");
    expect(NO_COLOUR).toMatch(/^#[0-9a-f]{6}$/);
    expect(contrastRatio(DARK_INK, LIGHT_INK)).toBeCloseTo(21, 10);
  });

  it("tient le contraste AA sur chaque teinte de la palette [WF-PLA-0140-A]", () => {
    for (const hue of PALETTE) {
      expect(contrastRatio(hue.value, labelInk(hue.value)), hue.key).toBeGreaterThanOrEqual(AA);
    }
  });

  it("tient le contraste AA sur une couleur libre, quelle qu'elle soit [WF-PLA-0140-A]", () => {
    let worst = Number.POSITIVE_INFINITY;
    for (let red = 0; red < 256; red += 15) {
      for (let green = 0; green < 256; green += 15) {
        for (let blue = 0; blue < 256; blue += 15) {
          const colour = `#${[red, green, blue].map((c) => c.toString(16).padStart(2, "0")).join("")}`;
          worst = Math.min(worst, contrastRatio(colour, labelInk(colour)));
        }
      }
    }
    expect(worst).toBeGreaterThanOrEqual(AA);
  });

  it("calcule la luminance relative de WCAG et le contraste du noir sur le blanc", () => {
    expect(relativeLuminance("#000000")).toBe(0);
    expect(relativeLuminance("#ffffff")).toBeCloseTo(1, 10);
    expect(contrastRatio("#000000", "#ffffff")).toBeCloseTo(21, 10);
  });

  it("refuse ce qui n'est pas une couleur du contrat", () => {
    expect(() => labelTint("rouge")).toThrow();
    expect(isHexColor("#ABCDEF")).toBe(false);
    expect(isHexColor("#abcdef")).toBe(true);
  });

  it("met en forme ce qu'on tape dans le champ hexadécimal", () => {
    expect(normalizeHexColor("#ABCDEF")).toBe("#abcdef");
    expect(normalizeHexColor(" 2563eb ")).toBe("#2563eb");
    expect(normalizeHexColor("#f0a")).toBe("#ff00aa");
    expect(normalizeHexColor("#12345")).toBeUndefined();
    expect(normalizeHexColor("#gggggg")).toBeUndefined();
  });

  it("borde d'un liseré le trait d'une teinte claire, non celui d'une teinte sombre [US-4300] (WCAG 1.4.11, #6225)", () => {
    // Le jaune, la menthe, le rose clair et le vert clair de la palette s'effacent sur le fond
    // clair de la frise ; le bleu, le rouge, le violet et le fuchsia tiennent 3:1 sur les deux.
    for (const colour of ["#facc15", "#99f6e4", "#f9a8d4", "#86efac"]) {
      expect(needsRim(colour), colour).toBe(true);
    }
    for (const colour of ["#2563eb", "#dc2626", "#8b5cf6", "#c026d3"]) {
      expect(needsRim(colour), colour).toBe(false);
    }
    // Un bleu marine tient 3:1 sur le fond clair, non sur le fond sombre, `FRIEZE_BACKGROUNDS[1]` :
    // le retrait de celui-ci de `FRIEZE_BACKGROUNDS` ferait échouer ce test.
    expect(contrastRatio("#1e3a8a", FRIEZE_BACKGROUNDS[0] ?? "")).toBeGreaterThanOrEqual(3);
    expect(contrastRatio("#1e3a8a", FRIEZE_BACKGROUNDS[1] ?? "")).toBeLessThan(3);
    expect(needsRim("#1e3a8a")).toBe(true);
  });

  it("offre une trentaine de teintes, de noms et de valeurs distincts", () => {
    expect(PALETTE.length).toBeGreaterThanOrEqual(28);
    expect(PALETTE.length).toBeLessThanOrEqual(36);
    expect(new Set(PALETTE.map((hue) => hue.key)).size).toBe(PALETTE.length);
    expect(new Set(PALETTE.map((hue) => hue.value)).size).toBe(PALETTE.length);
    for (const hue of PALETTE) {
      expect(isHexColor(hue.value), hue.key).toBe(true);
    }
  });
});

describe("le fichier de cas commun au front et au service [US-4630]", () => {
  const file = "fixtures/planning/label_ink_cases.json";
  interface InkCase {
    name: string;
    background: string;
    ink: string;
    rim: boolean;
  }

  function readCases(): InkCase[] {
    const parsed: unknown = JSON.parse(
      readFileSync(`${import.meta.dirname}/../../../../${file}`, "utf-8"),
    );
    const raw = (parsed as { cases?: unknown } | null)?.cases;
    if (!Array.isArray(raw)) {
      throw new Error(`${file} : la clé « cases » doit être une liste`);
    }
    return raw.map((item: unknown, index: number): InkCase => {
      const c = (item ?? {}) as Record<string, unknown>;
      const label = `${file}, cas ${String(index)} (${String(c.name)})`;
      if (typeof c.name !== "string" || c.name === "") {
        throw new Error(`${label} : « name » manquant`);
      }
      if (typeof c.background !== "string" || !/^#[0-9a-f]{6}$/i.test(c.background)) {
        throw new Error(`${label} : « background » doit être #rrggbb`);
      }
      if (typeof c.ink !== "string") {
        throw new Error(`${label} : « ink » doit être une chaîne`);
      }
      if (typeof c.rim !== "boolean") {
        throw new Error(`${label} : « rim » doit être un booléen`);
      }
      return { name: c.name, background: c.background, ink: c.ink, rim: c.rim };
    });
  }

  const cases = readCases();

  it("garde lisible le libellé d'une tâche colorée, à l'écran et dans l'image [US-4630]", () => {
    // Chaque teinte de la palette a son cas : une teinte ajoutée sans cas fait échouer le test.
    const backgrounds = new Set(cases.map((item) => item.background.toLowerCase()));
    for (const hue of PALETTE) {
      expect(backgrounds.has(hue.value.toLowerCase()), `${hue.key} : cas manquant`).toBe(true);
    }
    for (const item of cases) {
      expect(labelInk(item.background), `${item.name} : encre`).toBe(item.ink);
      expect(needsRim(item.background), `${item.name} : liseré`).toBe(item.rim);
    }
  });
});
