# faceforge

HUAWEI Band 6 `.hwt` watch-face **reverse-engineering workbench**. Node 26+, **zero dependencies**, ESM.

A `.hwt` is a plain ZIP containing `com.huawei.watchface` — a 16-byte header + protobuf scene graph + image index + RLE image blob — plus `description.xml`, two preview JPEGs, and occasionally `ability.xml` + `hashCode`. The format is documented in [`docs/REVERSED_ENGINEERED.md`](../docs/REVERSED_ENGINEERED.md) and [`docs/SCENEGRAPH.md`](../docs/SCENEGRAPH.md).

## Run

```sh
node bin/faceforge.mjs inspect face.hwt
node bin/faceforge.mjs roundtrip face.hwt      # byte-identity checks
node bin/faceforge.mjs render face.hwt --scale 3 --out preview.png
node bin/faceforge.mjs scene face.hwt          # protobuf tree
node bin/faceforge.mjs survey path/to/corpus   # roundtrip a whole directory
node bin/faceforge.mjs extract face.hwt out/   # members + every image as PNG + manifest
node bin/faceforge.mjs unpack face.hwt dir && node bin/faceforge.mjs repack dir out.hwt
node bin/faceforge.mjs build base.hwt -o out.hwt --background panel.png --time-y 300 --title Midnight
node bin/faceforge.mjs serve --port 8770       # web workbench (drag-drop, preview, scene tree, rebuild)
```

`npm test` runs the `node:test` suite, including byte-identity against the 4 reference faces in `test/fixtures/` and the 25-face corpus in `../watchfaces/` when present.

## What "better" means here

- **Raw-protobuf core, not a lossy typed schema.** Roundtrip is guaranteed at the wire level: container re-serialize 25/25, protobuf re-emit 25/25, **every image re-encodes byte-identical (1610/1610 on the corpus)**, unknown fields survive edits. The previous Python port's strict *typed* scene re-emit reached 17/25; this app sidesteps it — see `docs/` for the analysis.
- **Byte-identity is a tested contract**, not a claim. `roundtrip` reports container / protobuf / per-image / whole-ZIP separately, because whole-file ZIP identity additionally depends on the original packer + zlib build (not the payload).
- **Edits are surgical.** `build` appends a panel, repoints the background reference, moves clock glyphs (`timeY`), retitles, and recomputes `hashCode` digests 0–2 (digest 3 preserved); every unknown field is preserved verbatim.
- **Preview is honest.** The renderer draws what the scene graph proves and marks firmware-drawn sensor values with a magenta outline. It is an emulator, not the device; compositing details are open in the format record.
- **No build step, no dependencies, no telemetry.** Everything runs in the browser tab or locally; nothing is uploaded.

## CLI

See `node bin/faceforge.mjs --help`.

## Library

`src/` modules: `protobuf`, `image`, `container`, `zip`, `png`, `scene`, `render`, `hash`, `face`. Import them directly (`import * as face from "faceforge/src/face.mjs"`).

## Scope honestly

v1 is a **reverse-engineering workbench + template rebuilder**. It does not re-implement the old Python app's full *maker* (TOML config schema, FreeType glyph rendering, JPEG cover rendering, photo resampling). `build` rebuilds from a base face with a 194×368 RGBA/PNG panel, `timeY` and `title`; the background image it reuses is the face's own, or a caller-supplied 194×368 PNG. Producing JPEG covers from scratch is left out (no zero-dep JPEG encoder); existing covers are carried through. Sideloading onto real hardware is unverified in this environment (no device).

## License

MIT.
