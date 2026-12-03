// Scene-graph inspection and surgical edits over raw protobuf nodes.
//
// Everything here works on the raw node tree, never on a typed schema, so an
// untouched message is re-emitted byte-for-byte and fields the model does not
// understand survive edits. That is why the workbench can handle all 25 faces
// while a strict typed parser only manages 17.

import { parse, serialize, classify, getField, getAll, num } from "./protobuf.mjs";
import { imageId } from "./container.mjs";

export const GROUP_BACKGROUND = 0;
export const GROUP_TIME = 1;
export const GROUP_DAY = 2;
export const GROUP_WIDGETS = 3;

export const FIELD_NAMES = {
  50: "unidentified",
  51: "unidentified",
  52: "day_of_week",
  53: "weather_condition",
  54: "unidentified",
  59: "hours_tens",
  60: "hours_ones",
  61: "minutes_tens",
  62: "minutes_ones",
  63: "seconds_tens",
  64: "seconds_ones",
  70: "day_tens",
  71: "day_ones",
  73: "temperature_unit",
  86: "unidentified",
  92: "unidentified",
  134: "opaque",
  135: "unidentified",
  138: "opaque",
  149: "opaque",
  150: "unidentified",
  153: "unidentified",
  154: "unidentified",
  163: "unidentified",
  164: "unidentified",
  169: "opaque",
  244: "unidentified",
  245: "unidentified",
  246: "unidentified",
  247: "unidentified",
};

export const FORM_NAMES = {
  0: "textbox",
  1: "image",
  2: "glyphs",
  3: "number",
  5: "hand",
  6: "quad-image",
  7: "hand-wide",
  10: "textbox-wide",
};

// Parse a length-delimited node's payload as a message, caching the result.
function message(node) {
  if (!node._nodes) node._nodes = parse(node.value);
  return node._nodes;
}

function setMessage(node, nodes) {
  node._nodes = nodes;
  node.value = serialize(nodes);
}

function asString(node) {
  return node ? node.value.toString("latin1") : null;
}

function setString(node, text) {
  node.value = Buffer.from(text, "latin1");
}

function numOf(node) {
  return node ? num(node.value) : null;
}

function groupsOf(nodes) {
  return getAll(nodes, 1).map((node) => {
    const body = message(node);
    return { node, body, id: numOf(getField(body, 1)) };
  });
}

// ---- read-only views -------------------------------------------------------

// A display tree: strings, nested messages, opaque bytes. Depth-limited so a
// hostile file cannot explode the UI.
export function toTree(nodes, { depth = 6, maxNodes = 4000 } = {}) {
  let budget = maxNodes;
  const walk = (list, level) => {
    const out = [];
    for (const node of list) {
      if (budget-- <= 0) {
        out.push({ field: node.field, wire: node.wire, kind: "truncated" });
        break;
      }
      if (node.wire === 0) out.push({ field: node.field, wire: 0, kind: "varint", value: num(node.value) });
      else if (node.wire !== 2) out.push({ field: node.field, wire: node.wire, kind: "fixed", bytes: node.value.length });
      else {
        const c = classify(node);
        if (c.kind === "string") out.push({ field: node.field, wire: 2, kind: "string", text: c.text });
        else if (c.kind === "message" && level < depth) {
          out.push({ field: node.field, wire: 2, kind: "message", children: walk(c.nodes, level + 1) });
        } else if (c.kind === "message") {
          out.push({ field: node.field, wire: 2, kind: "message", children: [], truncated: true });
        } else out.push({ field: node.field, wire: 2, kind: "bytes", length: node.value.length });
      }
    }
    return out;
  };
  return walk(nodes, 0);
}

function slotView(slotNodes) {
  const form = numOf(getField(slotNodes, 2));
  const view = { index: numOf(getField(slotNodes, 1)), form, formName: FORM_NAMES[form] ?? "unknown" };
  if (form === 1) {
    const img = message(getField(slotNodes, 4));
    view.image = asString(getField(img, 1));
    view.position = point(getField(img, 2));
  } else if (form === 2) {
    const glyphs = message(getField(slotNodes, 5));
    view.table = getAll(glyphs, 1).map(asString);
    view.position = point(getField(glyphs, 2));
    view.field = numOf(getField(glyphs, 3));
    view.fieldName = FIELD_NAMES[view.field] ?? "unidentified";
  } else if (form === 0) {
    const box = message(getField(slotNodes, 3));
    view.box = rect(getField(box, 1));
    view.field = numOf(getField(box, 3));
    view.fieldName = FIELD_NAMES[view.field] ?? "unidentified";
    view.selector = numOf(getField(box, 5));
  } else if (form === 3) {
    const number = message(getField(slotNodes, 6));
    view.digits = getAll(number, 1).map(asString);
    view.position = point(getField(number, 3));
    view.selector = numOf(getField(number, 5));
  }
  return view;
}

function point(node) {
  if (!node || node.wire !== 2) return null;
  const body = message(node);
  return { x: numOf(getField(body, 1)) ?? 0, y: numOf(getField(body, 2)) ?? 0 };
}

function rect(node) {
  if (!node || node.wire !== 2) return null;
  const body = message(node);
  return {
    x: numOf(getField(body, 1)) ?? 0,
    y: numOf(getField(body, 2)) ?? 0,
    w: numOf(getField(body, 3)) ?? 0,
    h: numOf(getField(body, 4)) ?? 0,
  };
}

export function summary(sceneRaw) {
  const nodes = parse(sceneRaw);
  const title = asString(getField(nodes, 2));
  const theme = asString(getField(nodes, 3));
  const groups = [];
  const imageIds = new Set();
  const fields = new Map();
  let slotCount = 0;
  let widgetCount = 0;
  const time = [];
  for (const group of groupsOf(nodes)) {
    const slots = getAll(group.body, 5).map((n) => slotView(message(n)));
    const widgets = getAll(group.body, 8).map((n) => message(n));
    const groupImage = asString(getField(group.body, 4));
    if (groupImage) imageIds.add(groupImage);
    const forms = {};
    for (const slot of slots) {
      slotCount++;
      forms[slot.form] = (forms[slot.form] ?? 0) + 1;
      for (const id of slotIds(slot)) imageIds.add(id);
      if (slot.field != null) fields.set(slot.field, (fields.get(slot.field) ?? 0) + 1);
      if (group.id === GROUP_TIME && slot.form === 2) time.push(slot);
    }
    for (const widget of widgets) {
      widgetCount++;
      for (const child of getAll(widget, 6)) {
        const slot = slotView(message(child));
        slotCount++;
        for (const id of slotIds(slot)) imageIds.add(id);
        if (slot.field != null) fields.set(slot.field, (fields.get(slot.field) ?? 0) + 1);
      }
    }
    groups.push({
      id: group.id,
      slots: slots.length,
      widgets: widgets.length,
      forms,
      image: groupImage || null,
      time: group.id === GROUP_TIME ? slots : undefined,
    });
  }
  return {
    title,
    theme,
    groups,
    time,
    slotCount,
    widgetCount,
    imagesReferenced: [...imageIds].filter(Boolean).sort(),
    fields: [...fields.entries()].map(([id, count]) => ({ id, count, name: FIELD_NAMES[id] ?? "unidentified" })),
  };
}

function slotIds(slot) {
  if (slot.form === 1) return slot.image ? [slot.image] : [];
  if (slot.form === 2) return slot.table ?? [];
  if (slot.form === 3) return slot.digits ?? [];
  return [];
}

// ---- edits -----------------------------------------------------------------

// Repoint the background group at `newImageId`: the group-level f4 image and
// every form-1 layer image. Returns how many references changed.
export function repointBackground(sceneRaw, newImageId) {
  const nodes = parse(sceneRaw);
  let changed = 0;
  for (const group of groupsOf(nodes)) {
    if (group.id !== GROUP_BACKGROUND) continue;
    const body = message(group.node);
    const ref = getField(body, 4);
    if (ref && ref.wire === 2) {
      setString(ref, newImageId);
      changed++;
    }
    for (const slotNode of getAll(body, 5)) {
      const slot = message(slotNode);
      if (numOf(getField(slot, 2)) !== 1) continue;
      const img = getField(slot, 4);
      if (!img) continue;
      const imgBody = message(img);
      const ref2 = getField(imgBody, 1);
      if (ref2) {
        setString(ref2, newImageId);
        changed++;
      }
      setMessage(img, imgBody);
      setMessage(slotNode, slot);
    }
    setMessage(group.node, body);
  }
  return { sceneRaw: serialize(nodes), changed };
}

// Set the y position of the hour/minute glyph slots (fields 59-62) in group 1.
export function moveTime(sceneRaw, y) {
  const nodes = parse(sceneRaw);
  let changed = 0;
  for (const group of groupsOf(nodes)) {
    if (group.id !== GROUP_TIME) continue;
    for (const slotNode of getAll(group.body, 5)) {
      const slot = message(slotNode);
      if (numOf(getField(slot, 2)) !== 2) continue;
      const glyphNode = getField(slot, 5);
      if (!glyphNode) continue;
      const glyphs = message(glyphNode);
      const field = numOf(getField(glyphs, 3));
      if (![59, 60, 61, 62].includes(field)) continue;
      const ptNode = getField(glyphs, 2);
      if (!ptNode) continue;
      const pt = message(ptNode);
      const yNode = getField(pt, 2);
      if (!yNode) continue;
      yNode.value = BigInt(y);
      setMessage(ptNode, pt);
      setMessage(glyphNode, glyphs);
      setMessage(slotNode, slot);
      changed++;
    }
    if (changed > 0) setMessage(group.node, group.body);
  }
  return { sceneRaw: serialize(nodes), changed };
}

export function setTitle(sceneRaw, title) {
  const nodes = parse(sceneRaw);
  const node = getField(nodes, 2);
  if (!node) return { sceneRaw, changed: 0 };
  setString(node, title);
  return { sceneRaw: serialize(nodes), changed: 1 };
}

export function titleOf(sceneRaw) {
  return asString(getField(parse(sceneRaw), 2));
}

// Convenience: format an image id for a blob index.
export function nextImageId(container) {
  return imageId(container.entries.length);
}
