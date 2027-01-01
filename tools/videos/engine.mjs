// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only

// The engine of the videos: plays a scenario in a headless Chromium, captures its frames without loss, synthesises
// the narration (Piper) and mounts the film (ffmpeg): node engine.mjs scenarios/<name>.mjs
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { asset, chromium, FRONT, home, password, PIPER, VOICE } from "./lib.mjs";

const W = 1920, H = 1080;
// The interface drawn larger than life, for a film read on a small screen. It breaks the layout of the application:
// the ten scenarios were shot at 1 (NOTES.md, « Leçons de la vidéo 1 »).
const SCALE = Number(process.env.SCALE ?? 1);
// A pass to tune a scenario: nothing waits for the end of a line, and the subtitles overlap.
const FAST = Boolean(process.env.FAST);

// What Piper reads otherwise than the subtitle writes it.
const SPOKEN = [[/Waterfall/g, "[[ wɔtœʁfɔl ]]"]];

const CURSOR = `(() => {
  if (window.__cursor) return; window.__cursor = true;
  const make = () => {
    if (document.getElementById("__c")) return;
    const c = document.createElement("div"); c.id = "__c";
    c.innerHTML = '<svg width="28" height="28" viewBox="0 0 24 24"><path d="M5 2l14 11-6.5 1 3.6 7.2-2.6 1.3-3.6-7.3L5 20z" fill="#111" stroke="#fff" stroke-width="1.4" stroke-linejoin="round"/></svg>';
    c.style.cssText = "position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px);filter:drop-shadow(0 1px 2px rgba(0,0,0,.4))";
    document.documentElement.appendChild(c);
    const r = document.createElement("div"); r.id = "__r";
    r.style.cssText = "position:fixed;left:0;top:0;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #1d8fe1;z-index:2147483646;pointer-events:none;opacity:0";
    document.documentElement.appendChild(r);
    const at = sessionStorage.getItem("__cxy"); if (at) { const [x, y] = at.split(","); c.style.transform = "translate(" + x + "px," + y + "px)"; }
  };
  const move = (e) => { make(); document.getElementById("__c").style.transform = "translate(" + (e.clientX - 5) + "px," + (e.clientY - 2) + "px)"; sessionStorage.setItem("__cxy", (e.clientX - 5) + "," + (e.clientY - 2)); };
  const down = (e) => { make(); const r = document.getElementById("__r"); r.style.transition = "none"; r.style.transform = "translate(" + e.clientX + "px," + e.clientY + "px) scale(.4)"; r.style.opacity = "1";
    requestAnimationFrame(() => { r.style.transition = "transform .45s ease-out, opacity .45s ease-out"; r.style.transform = "translate(" + e.clientX + "px," + e.clientY + "px) scale(1.3)"; r.style.opacity = "0"; }); };
  addEventListener("mousemove", move, true); addEventListener("mousedown", down, true);
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", make); else make();
})();`;

// The large caption of a teaser (`v.caption`): drawn in the page, kept in the session so that it comes back after a
// navigation. Nothing is drawn until a scenario asks for one.
const CAPTION = `(() => {
  if (window.__caption) return; window.__caption = true;
  const draw = () => {
    let data = null; try { data = JSON.parse(sessionStorage.getItem("__cap") || "null"); } catch {}
    const old = document.getElementById("__cap");
    if (!data) { old?.remove(); return; }
    const box = old ?? document.createElement("div"); box.id = "__cap";
    box.style.cssText = "position:fixed;left:" + data.x + "px;bottom:" + data.bottom + "px;z-index:2147483600;pointer-events:none;background:rgba(20,35,60,.96);border-left:14px solid #1d8fe1;border-radius:0 14px 14px 0;padding:22px 44px 26px 36px;box-shadow:0 14px 44px rgba(0,0,0,.38);font-family:'Ubuntu Sans','Ubuntu','Noto Sans',sans-serif;max-width:1500px";
    box.innerHTML = "";
    const word = document.createElement("div"); word.textContent = data.word;
    word.style.cssText = "font-size:" + data.size + "px;font-weight:700;line-height:1.1;color:#fff;white-space:nowrap";
    box.appendChild(word);
    if (data.line) { const line = document.createElement("div"); line.textContent = data.line;
      line.style.cssText = "font-size:38px;line-height:1.25;color:#cfe3f7;margin-top:10px;white-space:nowrap"; box.appendChild(line); }
    if (!old) document.documentElement.appendChild(box);
  };
  window.__captionDraw = draw;
  if (document.readyState === "loading") addEventListener("DOMContentLoaded", draw); else draw();
})();`;

function wavSeconds(file) {
  return Number(execFileSync("soxi", ["-D", file]).toString().trim());
}

/** Play a scenario and mount its film under `renders/<name>/` of the home of the videos. */
export async function play(scenario, name) {
  const out = home("renders", name);
  const frames = path.join(out, "frames");
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(frames, { recursive: true });
  const voices = home("voice-cache");

  // The full browser, headless: its native controls (a file field) speak French, which the headless shell cannot.
  const browser = await chromium.launch({ channel: "chromium", args: ["--lang=fr-FR"] });
  const context = await browser.newContext({
    viewport: { width: W, height: H }, locale: "fr-FR", timezoneId: "Europe/Paris", ignoreHTTPSErrors: true,
  });
  await context.addInitScript(CURSOR);
  await context.addInitScript(CAPTION);
  // Zoomed by the style sheet: the capture stays at 1920 × 1080 real pixels, and sharp.
  if (SCALE !== 1) await context.addInitScript(`(() => { const z = () => { if (location.protocol.startsWith("http")) document.documentElement.style.zoom = "${SCALE}"; }; if (document.documentElement) z(); addEventListener("DOMContentLoaded", z); })();`);
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);

  const stamps = []; // [index, seconds of the browser's clock]
  let count = 0;
  cdp.on("Page.screencastFrame", (frame) => {
    const index = count++;
    stamps.push([index, frame.metadata.timestamp]);
    fs.writeFileSync(path.join(frames, `${String(index).padStart(6, "0")}.png`), Buffer.from(frame.data, "base64"));
    cdp.send("Page.screencastFrameAck", { sessionId: frame.sessionId }).catch(() => {});
  });

  // The clock of the film: wall time since the start, less the holes (a synthesis, a wait cut out).
  const started = Date.now() / 1000;
  const holes = []; // [from, to] in wall seconds
  const film = () => {
    const now = Date.now() / 1000;
    return now - started - holes.reduce((sum, [a, b]) => sum + (Math.min(b, now) - a), 0);
  };
  const cues = []; // { at, text, wav, seconds }
  let mouse = { x: W / 2, y: H / 2 };
  let first = 0; // the first frame kept (see `begin`)

  const v = {
    page, FRONT,
    /**
     * The film starts here: everything before (a preparation off camera) is dropped, frames included, so that the
     * very first image is the one on screen now. To call before the first `say`. Without it, the frames of a
     * preparation off camera each keep a millisecond at the head of the film.
     */
    async begin() {
      if (cues.length > 0) throw new Error("begin() comes before the first line of the narration");
      await page.waitForTimeout(150);
      first = Math.max(0, count - 1);
      holes.length = 0; holes.push([started, Date.now() / 1000]);
    },
    /** Wait, on film. */
    async pause(seconds) { await page.waitForTimeout(FAST ? 150 : seconds * 1000); },
    /** Run something off camera: the time it takes is cut out of the film. */
    async offCamera(action) { const from = Date.now() / 1000; try { return await action(); } finally { holes.push([from, Date.now() / 1000]); } },
    /** Say a sentence; `during` plays meanwhile. Returns once both are over. */
    async say(text, during) {
      let spoken = text;
      for (const [from, to] of SPOKEN) spoken = spoken.replace(from, to);
      const wav = path.join(voices, `${createHash("sha1").update(spoken).digest("hex").slice(0, 16)}.wav`);
      if (!fs.existsSync(wav)) {
        await v.offCamera(async () => execFileSync(PIPER, ["-m", VOICE, "-f", wav, "--sentence-silence", "0.35"], { input: spoken, stdio: ["pipe", "ignore", "ignore"] }));
      }
      const seconds = wavSeconds(wav);
      const at = film();
      cues.push({ at, text, wav, seconds });
      if (during) await during();
      const left = at + seconds + 0.45 - film();
      if (left > 0 && !FAST) await page.waitForTimeout(left * 1000);
    },
    /** Move the pointer to a locator, eased, then click it. `left` aims that far from its left edge (see `aim`). */
    async click(locator, { before = 0.25, after = 0.6, left } = {}) {
      await v.aim(locator, { left });
      await page.waitForTimeout(before * 1000);
      await page.mouse.down(); await page.waitForTimeout(70); await page.mouse.up();
      await page.waitForTimeout(after * 1000);
    },
    /** Move the pointer to the middle of a locator, or `left` pixels from its left edge: clear of a tooltip. */
    async aim(locator, { left } = {}) {
      await locator.scrollIntoViewIfNeeded();
      const box = await locator.boundingBox();
      if (!box) throw new Error("nothing to aim at: the locator has no box on the page");
      await v.point(left ? box.x + Math.min(left, box.width / 2) : box.x + box.width / 2, box.y + box.height / 2);
    },
    /** Move the pointer to a point of the page, eased (a place no locator names: a bar of a chart). */
    async point(x, y) {
      const to = { x, y };
      const steps = Math.max(12, Math.round(Math.hypot(to.x - mouse.x, to.y - mouse.y) / 22));
      for (let i = 1; i <= steps; i++) {
        const t = i / steps, e = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
        await page.mouse.move(mouse.x + (to.x - mouse.x) * e, mouse.y + (to.y - mouse.y) * e);
        await page.waitForTimeout(14);
      }
      mouse = to;
    },
    /** Scroll the page under the pointer, smoothly: `distance` pixels in `seconds`. */
    async scroll(distance, seconds = 2) {
      const steps = Math.max(1, Math.round(seconds * 30));
      for (let i = 0; i < steps; i++) { await page.mouse.wheel(0, distance / steps); await page.waitForTimeout(FAST ? 5 : 33); }
    },
    /** Click a field and type in it, at a human pace: what it held is replaced. */
    async type(locator, text, { delay = 45 } = {}) {
      await v.click(locator, { after: 0.2 });
      await page.keyboard.press("ControlOrMeta+a");
      await page.keyboard.type(text, { delay });
      await page.waitForTimeout(350);
    },
    /** A title card, shown in the page itself. */
    async title(title, subtitle, seconds = 4) {
      const html = `<html><body style="margin:0;height:100vh;overflow:hidden;background:#f2f4f8;font-family:'Ubuntu Sans','Ubuntu','Noto Sans',sans-serif;position:relative">
        <img src="${asset("hero-industry.jpg", "image/jpeg")}" style="position:absolute;right:0;top:0;height:100%;width:1082px;object-fit:cover;-webkit-mask-image:linear-gradient(to right,transparent 0,#000 38%)">
        <div style="position:absolute;left:150px;top:0;height:100%;width:1000px;display:flex;flex-direction:column;justify-content:center">
          <img src="${asset("waterfall_logo.svg", "image/svg+xml")}" style="width:400px;margin-bottom:90px">
          <div style="font-size:80px;font-weight:700;line-height:1.12;color:#14233c">${title}</div>
          <div style="width:120px;height:6px;background:#1d8fe1;margin:44px 0 40px"></div>
          <div style="font-size:36px;line-height:1.35;color:#4a5a72;max-width:860px">${subtitle ?? ""}</div>
        </div></body></html>`;
      await page.setContent(html);
      await page.waitForTimeout(seconds * 1000);
    },
    /**
     * A neutral illustration laid over the current page (which stays loaded underneath): a white card on a
     * dimmed backdrop, holding the HTML given. `endIllustration()` takes it away. For what cannot be filmed
     * (a file opened in another program): it must read as an illustration, never as a fake interface.
     */
    async illustration(html, { width = 1560 } = {}) {
      await page.evaluate(({ html, width }) => {
        document.getElementById("__ill")?.remove();
        const back = document.createElement("div"); back.id = "__ill";
        back.style.cssText = "position:fixed;inset:0;z-index:2147483000;background:rgba(20,35,60,.72);display:flex;align-items:center;justify-content:center;padding-bottom:84px;box-sizing:border-box;opacity:0;transition:opacity .35s ease;font-family:'Ubuntu Sans','Ubuntu','Noto Sans',sans-serif";
        const card = document.createElement("div");
        card.style.cssText = `width:${width}px;max-height:900px;overflow:hidden;background:#fff;color:#14233c;border-radius:14px;padding:34px 44px 38px;box-shadow:0 18px 60px rgba(0,0,0,.35);box-sizing:border-box`;
        card.innerHTML = html;
        back.appendChild(card); document.documentElement.appendChild(back);
        requestAnimationFrame(() => { back.style.opacity = "1"; });
      }, { html, width });
      await page.waitForTimeout(450);
    },
    /** Fade the illustration out, then take it off the page. */
    async endIllustration() {
      await page.evaluate(() => { const back = document.getElementById("__ill"); if (back) back.style.opacity = "0"; });
      await page.waitForTimeout(400);
      await page.evaluate(() => document.getElementById("__ill")?.remove());
    },
    /**
     * A large caption over the page, readable with the sound off (a teaser): a key word and, under it, a short line.
     * It stays across navigations until `caption(null)` takes it away. `x`, `bottom`: its left and bottom, in pixels.
     * Not on `about:blank`, which has no session storage to keep it in.
     */
    async caption(word, line, { x = 0, bottom = 168, size = 84 } = {}) {
      await page.evaluate((data) => {
        if (data) sessionStorage.setItem("__cap", JSON.stringify(data)); else sessionStorage.removeItem("__cap");
        window.__captionDraw?.();
      }, word ? { word, line: line ?? "", x, bottom, size } : null);
    },
    /** Sign in off camera, and land on the home page. */
    async signIn(mail) {
      await v.offCamera(async () => {
        // The sign-in page has not always answered right after the platform was given its state back: tried thrice.
        for (let attempt = 1; ; attempt++) {
          try {
            await page.context().clearCookies();
            await page.goto(FRONT + "/");
            await page.waitForURL(/\/auth\/realms\//, { timeout: 30_000 });
            await page.locator("#username, input[name=username]").fill(mail);
            await page.locator("input[type=password]").fill(password());
            await page.locator("button[type=submit], input[type=submit]").first().click();
            await page.waitForURL((u) => u.href.startsWith(FRONT), { timeout: 30_000 });
            await page.waitForLoadState("networkidle");
            return;
          } catch (error) {
            if (attempt === 3) throw error;
            await page.waitForTimeout(5000);
          }
        }
      });
    },
    /** Wait until the page has stopped loading, on film. */
    async settle() { await page.waitForLoadState("networkidle"); await page.waitForTimeout(400); },
  };

  await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 1 });
  try {
    await scenario(v);
    await page.waitForTimeout(800);
  } finally {
    // Mounted even when the scenario fails: the film of what was played shows where it stopped.
    await cdp.send("Page.stopScreencast").catch(() => {});
    const end = film();
    await browser.close();
    mount({ out, frames, stamps, holes, started, cues, end, name, first });
  }
}

function mount({ out, frames, stamps, holes, started, cues, end, name, first = 0 }) {
  if (stamps.length === 0) throw new Error("no frame was captured");
  // The browser's clock and the wall clock differ by a constant: the first frame anchors them.
  // Frames carry the browser's clock; the film's clock removes the holes.
  const offset = stamps[0][1] - started; // approximately: the first frame comes right after the start
  const onFilm = (clock) => {
    const wall = clock - offset - started; // seconds since the start, wall
    const absolute = started + wall;
    let cut = 0;
    for (const [a, b] of holes) { if (absolute >= b) cut += b - a; else if (absolute > a) cut += absolute - a; }
    return wall - cut;
  };
  const times = stamps.filter(([index]) => index >= first).map(([index, clock]) => [index, Math.max(0, onFilm(clock))]);
  let list = "";
  for (let i = 0; i < times.length; i++) {
    const next = i + 1 < times.length ? times[i + 1][1] : end;
    const duration = Math.max(0.001, next - times[i][1]);
    list += `file '${path.join(frames, `${String(times[i][0]).padStart(6, "0")}.png`)}'\nduration ${duration.toFixed(4)}\n`;
  }
  list += `file '${path.join(frames, `${String(times.at(-1)[0]).padStart(6, "0")}.png`)}'\n`;
  fs.writeFileSync(path.join(out, "frames.txt"), list);

  // Subtitles: a cue cut in pieces of two lines at most, each given its share of the time.
  const stamp = (s) => { const ms = Math.round(s * 1000); const p = (n, w = 2) => String(n).padStart(w, "0"); return `${p(Math.floor(ms / 3600000))}:${p(Math.floor(ms / 60000) % 60)}:${p(Math.floor(ms / 1000) % 60)},${p(ms % 1000, 3)}`; };
  let srt = "", number = 1;
  for (const cue of cues) {
    // Balanced pieces of 84 characters at most, never cut before a French double punctuation mark.
    const cut = (text, parts) => {
      if (parts <= 1) return [text];
      const target = text.length / parts; let best = -1;
      for (let i = text.indexOf(" "); i >= 0; i = text.indexOf(" ", i + 1)) {
        if (/^[:;?!»]/.test(text.slice(i + 1))) continue;
        if (best < 0 || Math.abs(i - target) < Math.abs(best - target)) best = i;
      }
      return best < 0 ? [text] : [text.slice(0, best), ...cut(text.slice(best + 1), parts - 1)];
    };
    const pieces = cut(cue.text.trim(), Math.ceil(cue.text.trim().length / 92));
    const total = pieces.reduce((n, p) => n + p.length, 0);
    let at = cue.at;
    for (const p of pieces) {
      const seconds = cue.seconds * (p.length / total);
      const shown = p.length > 44 ? cut(p, 2).join("\n") : p;
      srt += `${number++}\n${stamp(at)} --> ${stamp(at + seconds - 0.05)}\n${shown}\n\n`;
      at += seconds;
    }
  }
  fs.writeFileSync(path.join(out, `${name}.srt`), srt);

  const args = ["-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", path.join(out, "frames.txt")];
  for (const cue of cues) args.push("-i", cue.wav);
  const style = "FontName=DejaVu Sans,FontSize=10,PrimaryColour=&H00FFFFFF,OutlineColour=&H002D1B0F,BackColour=&H002D1B0F,BorderStyle=3,Outline=3,Shadow=0,MarginV=16";
  const titles = cues.length > 0 ? `subtitles='${path.join(out, `${name}.srt`)}':force_style='${style}',` : "";
  let filter = `[0:v]fps=30,scale=1920:1080:flags=lanczos,${titles}format=yuv420p[v]`;
  if (cues.length > 0) {
    cues.forEach((cue, i) => { filter += `;[${i + 1}:a]adelay=${Math.round(cue.at * 1000)}:all=1[a${i}]`; });
    filter += `;${cues.map((_, i) => `[a${i}]`).join("")}amix=inputs=${cues.length}:normalize=0,loudnorm=I=-16:TP=-1.5,apad[a]`;
  }
  args.push("-filter_complex", filter, "-map", "[v]");
  if (cues.length > 0) args.push("-map", "[a]", "-c:a", "aac", "-b:a", "160k");
  args.push("-c:v", "libx264", "-crf", "18", "-preset", "medium", "-t", end.toFixed(3), "-movflags", "+faststart", path.join(out, `${name}.mp4`));
  execFileSync("ffmpeg", args, { stdio: "inherit" });
  console.log(`${path.join(out, `${name}.mp4`)} — ${end.toFixed(1)} s, ${stamps.length} frames, ${cues.length} lines`);
}

const file = process.argv[2];
if (file) {
  const scenario = (await import(path.resolve(file))).default;
  await play(scenario, path.basename(file, ".mjs"));
} else {
  console.error("usage: node engine.mjs scenarios/<name>.mjs");
  process.exitCode = 2;
}
