// SPDX-FileCopyrightText: 2026 waterfall-project
// SPDX-License-Identifier: AGPL-3.0-only
/**
 * How a journey reads a download: through the stream Playwright gives, which works with the remote
 * browser of the paths. The chain plays the browser in the work image of the paths (US-1900), where
 * the file it saved has no path the runner can read, so `download.path()` is refused.
 */
import { inflateSync } from "node:zlib";

import { type Download, expect } from "@playwright/test";

/** The bytes of a download, read through its stream. */
export async function downloaded(download: Download): Promise<Buffer> {
  const chunks: Buffer[] = [];
  for await (const chunk of await download.createReadStream()) {
    chunks.push(chunk as Buffer);
  }
  return Buffer.concat(chunks);
}

/** The width and the height of the PNG image a download saved, its signature checked. */
export async function pngSize(download: Download): Promise<[number, number]> {
  const image = await downloaded(download);
  expect(image.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  return [image.readUInt32BE(16), image.readUInt32BE(20)];
}

/** The data of a PNG image, its `IDAT` chunks joined and inflated. */
function inflated(image: Buffer): Buffer {
  const data: Buffer[] = [];
  for (let at = 8; at < image.length;) {
    const length = image.readUInt32BE(at);
    if (image.toString("ascii", at + 4, at + 8) === "IDAT") {
      data.push(image.subarray(at + 8, at + 8 + length));
    }
    at += length + 12;
  }
  return inflateSync(Buffer.concat(data));
}

/** The predictor of the filter Paeth of PNG. */
function paeth(left: number, up: number, corner: number): number {
  const estimate = left + up - corner;
  const [a = 0, b = 0, c = 0] = [left, up, corner].map((each) => Math.abs(estimate - each));
  if (a <= b && a <= c) {
    return left;
  }
  return b <= c ? up : corner;
}

/** A line of a PNG image unfiltered, from its filtered bytes and the line above, unfiltered. */
function unfiltered(filter: number, line: Buffer, above: Buffer, channels: number): Buffer {
  const out = Buffer.from(line);
  for (let x = 0; x < out.length; x += 1) {
    const left = x >= channels ? (out[x - channels] ?? 0) : 0;
    const up = above[x] ?? 0;
    const corner = x >= channels ? (above[x - channels] ?? 0) : 0;
    const predictor = [0, left, up, Math.floor((left + up) / 2), paeth(left, up, corner)][filter];
    out[x] = ((out[x] ?? 0) + (predictor ?? 0)) & 0xff;
  }
  return out;
}

/**
 * How many pixels of each colour, `#rrggbb`, a PNG image holds: an image of eight bits by channel,
 * in RGB or RGBA, not interlaced — what the worker draws (Pillow, mode RGB). Read here rather than
 * in the browser, whose policy of contents may refuse an image of data.
 */
export function pngColourCounts(image: Buffer, colours: readonly string[]): Record<string, number> {
  expect(image.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  const width = image.readUInt32BE(16);
  const height = image.readUInt32BE(20);
  const [depth, kind, , , interlace] = image.subarray(24, 29);
  expect([depth, interlace], "eight bits by channel, not interlaced").toEqual([8, 0]);
  expect([2, 6], "RGB or RGBA").toContain(kind);
  const channels = kind === 6 ? 4 : 3;
  const raw = inflated(image);
  const stride = width * channels;
  const counts = Object.fromEntries(colours.map((colour) => [colour, 0]));
  let above: Buffer = Buffer.alloc(stride);
  for (let y = 0; y < height; y += 1) {
    const start = y * (stride + 1);
    const line = unfiltered(
      raw[start] ?? 0,
      raw.subarray(start + 1, start + 1 + stride),
      above,
      channels,
    );
    for (let x = 0; x < stride; x += channels) {
      const hex = `#${line.subarray(x, x + 3).toString("hex")}`;
      if (hex in counts) {
        counts[hex] = (counts[hex] ?? 0) + 1;
      }
    }
    above = line;
  }
  return counts;
}
