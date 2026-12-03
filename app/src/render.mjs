// Scene-graph preview renderer. Emulator, not the device: it draws images and
// positions that the scene graph proves, and marks firmware-drawn values it
// cannot know with a magenta outline. No fonts are rendered; every visible glyph
// is an image from the face itself.

import { parse, getField, getAll, num } from "./protobuf.mjs";
import { imageIndex, decodeEntry } from "./container.mjs";

export const PANEL = { w: 194, h: 368 };
const PLACEHOLDER = [255, 64, 200, 255];
const FRAME = [120, 120, 120, 255];
const DEFAULT_BG = [24, 24, 24, 255];

export class RenderError extends Error {}

export class FakeTime {
  constructor({ hour = 10, minute = 8, second = 36, weekday = 4, day = 18 } = {}) {
    if (hour < 0 || hour > 23) throw new RenderError(`hour ${hour} out of range`);
    if (minute < 0 || minute > 59) throw new RenderError(`minute ${minute} out of range`);
    if (second < 0 || second > 59) throw new RenderError(`second ${second} out of range`);
    if (weekday < 1 || weekday > 7) throw new RenderError(`weekday ${weekday} out of range`);
    if (day < 1 || day > 31) throw new RenderError(`day ${day} out of range`);
    Object.assign(this, { hour, minute, second, weekday, day });
  }
  static parse(text) {
    const m = /^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$/.exec(text);
    if (!m) throw new RenderError(`time ${JSON.stringify(text)} not understood; use HH:MM[:SS]`);
    return new FakeTime({ hour: Number(m[1]), minute: Number(m[2]), second: Number(m[3] ?? 0) });
  }
  valueOf(field) {
    if (field === 59) return Math.floor(this.hour / 10);
    if (field === 60) return this.hour % 10;
    if (field === 61) return Math.floor(this.minute / 10);
    if (field === 62) return this.minute % 10;
    if (field === 63) return Math.floor(this.second / 10);
    if (field === 64) return this.second % 10;
    if (field === 52) return this.weekday;
    if (field === 70) return Math.floor(this.day / 10);
    if (field === 71) return this.day % 10;
    return null;
  }
}

function message(node) {
  if (!node._nodes) node._nodes = parse(node.value);
  return node._nodes;
}
const numOf = (node) => (node ? num(node.value) : null);
const asString = (node) => (node ? node.value.toString("latin1") : null);

function point(node) {
  if (!node) return null;
  const body = message(node);
  return { x: numOf(getField(body, 1)) ?? 0, y: numOf(getField(body, 2)) ?? 0 };
}
function rect(node) {
  if (!node) return null;
  const body = message(node);
  return {
    x: numOf(getField(body, 1)) ?? 0,
    y: numOf(getField(body, 2)) ?? 0,
    w: numOf(getField(body, 3)) ?? 0,
    h: numOf(getField(body, 4)) ?? 0,
  };
}

class Canvas {
  constructor(w, h, fill) {
    this.width = w;
    this.height = h;
    this.pixels = Buffer.alloc(w * h * 4);
    for (let i = 0; i < w * h; i++) this.pixels.set(fill, i * 4);
  }
  blendPixel(x, y, r, g, b, a) {
    if (x < 0 || y < 0 || x >= this.width || y >= this.height || a === 0) return;
    const o = (y * this.width + x) * 4;
    if (a === 255) {
      this.pixels[o] = r;
      this.pixels[o + 1] = g;
      this.pixels[o + 2] = b;
      this.pixels[o + 3] = 255;
      return;
    }
    const da = this.pixels[o + 3] / 255;
    const sa = a / 255;
    const outA = sa + da * (1 - sa);
    this.pixels[o] = Math.round((r * sa + this.pixels[o] * da * (1 - sa)) / (outA || 1));
    this.pixels[o + 1] = Math.round((g * sa + this.pixels[o + 1] * da * (1 - sa)) / (outA || 1));
    this.pixels[o + 2] = Math.round((b * sa + this.pixels[o + 2] * da * (1 - sa)) / (outA || 1));
    this.pixels[o + 3] = Math.round(outA * 255);
  }
  paste(image, x, y) {
    for (let sy = 0; sy < image.height; sy++) {
      for (let sx = 0; sx < image.width; sx++) {
        const o = (sy * image.width + sx) * 4;
        this.blendPixel(x + sx, y + sy, image.pixels[o], image.pixels[o + 1], image.pixels[o + 2], image.pixels[o + 3]);
      }
    }
  }
  outline(x, y, w, h, [r, g, b, a]) {
    for (let i = 0; i < w; i++) {
      this.blendPixel(x + i, y, r, g, b, a);
      this.blendPixel(x + i, y + h - 1, r, g, b, a);
    }
    for (let i = 0; i < h; i++) {
      this.blendPixel(x, y + i, r, g, b, a);
      this.blendPixel(x + w - 1, y + i, r, g, b, a);
    }
  }
  upscale(scale) {
    if (scale === 1) return this;
    const out = new Canvas(this.width * scale, this.height * scale, DEFAULT_BG);
    for (let y = 0; y < out.height; y++) {
      for (let x = 0; x < out.width; x++) {
        const o = (Math.floor(y / scale) * this.width + Math.floor(x / scale)) * 4;
        const d = (y * out.width + x) * 4;
        this.pixels.copy(out.pixels, d, o, o + 4);
      }
    }
    return out;
  }
}

export function render(container, { time = new FakeTime(), scale = 1, annotate = true } = {}) {
  if (scale !== 1 && scale !== 3) throw new RenderError(`scale ${scale} not supported; use 1 or 3`);
  const cache = new Map();
  const resolve = (id) => {
    if (!id) throw new RenderError("empty image id");
    if (!cache.has(id)) {
      const index = imageIndex(id);
      if (index >= container.entries.length) throw new RenderError(`image id ${id} is out of range`);
      cache.set(id, decodeEntry(container, index));
    }
    return cache.get(id);
  };

  const canvas = new Canvas(PANEL.w, PANEL.h, DEFAULT_BG);
  const nodes = parse(container.sceneRaw);
  const groups = getAll(nodes, 1).map((node) => ({ node, body: message(node) }));

  // Background group first: group-level image, then ordered layers.
  for (const group of groups) {
    if (numOf(getField(group.body, 1)) !== 0) continue;
    const ref = asString(getField(group.body, 4));
    if (ref) canvas.paste(resolve(ref), 0, 0);
    for (const slotNode of getAll(group.body, 5)) {
      drawSlot(canvas, message(slotNode), resolve, time, annotate);
    }
  }

  for (const group of groups) {
    const id = numOf(getField(group.body, 1));
    if (id === 0) continue;
    if (id === 3) {
      if (!annotate) continue;
      for (const widgetNode of getAll(group.body, 8)) {
        const widget = message(widgetNode);
        const box = rect(getField(widget, 5));
        if (box) canvas.outline(box.x, box.y, box.w, box.h, FRAME);
        for (const childNode of getAll(widget, 6)) {
          drawSlot(canvas, message(childNode), resolve, time, annotate);
        }
      }
      continue;
    }
    for (const slotNode of getAll(group.body, 5)) {
      drawSlot(canvas, message(slotNode), resolve, time, annotate);
    }
  }

  const scaled = canvas.upscale(scale);
  return { width: scaled.width, height: scaled.height, pixels: scaled.pixels };
}

function drawSlot(canvas, slot, resolve, time, annotate) {
  const form = numOf(getField(slot, 2));
  if (form === 1) {
    const img = message(getField(slot, 4));
    const id = asString(getField(img, 1));
    const at = point(getField(img, 2));
    if (id && at) canvas.paste(resolve(id), at.x, at.y);
  } else if (form === 2) {
    const glyphs = message(getField(slot, 5));
    const table = getAll(glyphs, 1).map(asString);
    const at = point(getField(glyphs, 2));
    const field = numOf(getField(glyphs, 3));
    const value = time.valueOf(field);
    if (!at || table.length === 0) return;
    if (value == null) {
      const sizes = table.map((id) => resolve(id));
      const w = Math.max(...sizes.map((i) => i.width));
      const h = Math.max(...sizes.map((i) => i.height));
      canvas.outline(at.x, at.y, w, h, PLACEHOLDER);
    } else if (value < 0 || value >= table.length) {
      throw new RenderError(`field ${field} needs glyph ${value} but table has ${table.length} entries`);
    } else {
      canvas.paste(resolve(table[value]), at.x, at.y);
    }
  } else if (form === 0) {
    if (!annotate) return;
    const box = rect(getField(message(getField(slot, 3)), 1));
    if (box) canvas.outline(box.x, box.y, box.w, box.h, PLACEHOLDER);
  } else if (form === 3) {
    if (!annotate) return;
    const number = message(getField(slot, 6));
    const at = point(getField(number, 3));
    if (!at) return;
    let x = at.x;
    for (const id of getAll(number, 1).map(asString)) {
      const img = resolve(id);
      canvas.paste(img, x, at.y);
      x += img.width;
    }
  }
}
