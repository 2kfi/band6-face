# how_to_redo_it_you_next_AI.md

Handoff document. You are picking up a **finished, working** pipeline for customising a
HUAWEI Band 6 watch face. The format is fully reverse-engineered and the write path is
proven byte-exact. You do not need to reverse anything again.

**Read this first:** the two companion docs in the same folder —
- `how_did_i_do_it.md` — the reasoning, the dead ends, why the format is trustworthy
- `did_use.md` — the full tool inventory

---

## 0. What the thing is

A `.hwt` file is a ZIP containing a proprietary binary (`com.huawei.watchface`) that
describes a watch face as a protobuf scene graph plus a table of RLE-compressed images.
The original face ("Info Active", a black digital face) was rewritten to show a photo
background with a single-line time and nothing else.

**Device:** HUAWEI Band 6 — AMOLED, **194 × 368** px, LiteOS.

**Shipped result:** a 194×368 photo background with `10:08` in large white digits at the
bottom, over a soft dark gradient.

---

## 1. Quick start

```powershell
cd C:\Users\Home\Documents\lost+found\tools

# reproduce the shipped configuration exactly
.\build_all.ps1 -OutName "beloved-IA19E (FULL).hwt"
```

That is the whole thing. It is self-contained — it does **not** need the original `.hwt` or
the source photo, because both are preserved in `tools/` (see §3).

**Always look at the preview before shipping:**
`%LOCALAPPDATA%\Temp\opencode\hwt_work\build\final_3x.png`

---

## 2. The two modes

### `-LayoutOnly` (default safe path — no photo needed)
Reuses the preserved `tools\photo194.rgba`. Use for anything that isn't the crop:
time position, shadow strength, colon, sharpening, glyph size.

```powershell
.\build_all.ps1 -LayoutOnly -TimeY 305 -OutName "lower.hwt"
.\build_all.ps1 -LayoutOnly -Sharpen 0.8 -Shadow 0.45 -OutName "crisp.hwt"
```

### Full mode (needs the source photo)
Re-crops and re-resamples from the original photo. The original is **not in the folder any
more** — if you want a different crop you must re-supply it via `-Photo`. It was a
**757 × 1334** JPEG, and the crop coordinates below assume those dimensions.

```powershell
.\build_all.ps1 -Photo "C:\path\to\photo.jpg" -CropX 110 -CropY 130 -CropH 760 -OutName "wider.hwt"
```

---

## 3. What's in `tools\` (599 KB, self-contained)

| File | What it is |
|---|---|
| **`build_all.ps1`** | The runner. One command. Use this. |
| **`orig_com.huawei.watchface`** | Pristine 182,068-byte original. The build base **and** the format reference. Replaces the need for the source `.hwt`. |
| **`photo194.rgba`** | The photo already resampled to 194×368, raw RGBA. Makes `-LayoutOnly` work forever. |
| **`glyph_0..9.rgba`** | 10 × 44×52 white digit glyphs. |
| `description.xml` | Original theme metadata (title "Info Active"). Change `<title>`/`<author>` here to rename the face in the gallery. |
| `dumpcrop.ps1` | Photo → 16-bit raw crop region |
| `hq.js` | Float64 exact area-average resample + unsharp mask |
| `glyphs.ps1` | Originals' 55×66 digits → 44×52 (regenerates the glyphs) |
| `post.ps1` | Shadow gradient + baked colon → `bg.rgba` |
| `build.js` | **The core.** Protobuf parse/edit/re-serialise, image append, index rebuild, file reassembly |
| `verify.js` | Re-parses the *built* file and renders the final composite |
| `pack2.ps1` | Stages files + regenerates `cover.jpg` (506×960) and `icon_small.jpg` (206×390) |
| `pack.js` | Hand-written ZIP writer (forward slashes, deflate 9) |
| `roundtrip.js` | **Sanity tool** — proves the codec byte-exact. Run this if you touch the codec. |
| `sg.js` | Pretty-prints the scene graph |
| `extract.js`, `sheet.js` | Dumps all images to PNG + contact sheet |

---

## 4. Parameters that matter

| Param | Default | Range / notes |
|---|---|---|
| `-CropX` | 128 | Her face centre is ~x=310 in the 757-wide source. Larger = face moves left. |
| `-CropY` | 110 | **Higher = more headroom above her head.** 110 was chosen because lower values clip her crown. |
| `-CropH` | 700 | Source pixels tall. Width is always derived as `CropH * 194/368`. Bigger = more zoomed out. |
| `-TimeY` | 290 | Top of the 44×52 digits. 290 → spans 290–342, ~26px bottom margin. Max ~310. |
| `-Sharpen` | 0.55 | Unsharp amount. 0 = none, 0.8 = crisper. Watch for haloing above ~1.0. |
| `-Shadow` | 0.62 | Max darkening at the very bottom, 0–1. This is what makes white text readable over a bright photo. |
| `-ShadowY0` | 168 | Where the shadow ramp starts. |
| `-OutName`, `-DestDir` | — | Output filename / directory. |

**The crop trade-off:** zooming in makes her face bigger but risks clipping her head and
fills the bottom with busy forearm. Zooming out shrinks her face. 700 is the balance point.

---

## 5. The format (so you don't have to re-derive it)

### `com.huawei.watchface`
```
0      16 B    header: u16 magic(2) | u16 xmllen | u32 indexlen | u32 binlen | u32 pad
16     xmllen  scene graph (protobuf)
+      indexlen  image index: N x (u32 offset, u32 size)
+      binlen    image blob
```
Original: `xmllen=1160, indexlen=744, binlen=180148` (93 images).
Invariants that must hold: `16 + xmllen + indexlen + binlen == filesize`, and every index
entry chains (`off[i] + size[i] == off[i+1]`) with the last ending at EOF.
Index offsets are relative to `binStart`. Entry 0 is special — `(8, 20692)`, it spans the
header+scene graph+index. **Image IDs in the scene graph are 1-based.**

### Image blob entry
```
u32 magic   0x88882345 = normal | 0xf5652345 = horizontal-pair variant
u16 width
u16 height
pixels...   BGRA, RLE
```
RLE escape: `89 67 45 23` + `B G R A` + `u32 LE count` → emit `count` pixels. A literal
pixel equal to `0x23456789` is always an escape. **The encoder emits an escape for any run
of length ≥ 2** (not ≥ 3) — this is required for byte-exactness.

The `f5652345` variant expands every element to **2 horizontal pixels** (data is `w/2 × h`).
Only two images used it. Don't use it for a photo.

### Scene graph
Four top-level `f1` groups plus `f2`=title, `f3`=theme id.

| Group | Contents |
|---|---|
| `f1=0` | Background: a single image ID |
| `f1=1` | Time / text slots |
| `f1=2` | Day-of-week + text |
| `f1=3` | Static elements with `f5={x,y,w,h}` boxes |

Time slot:
```
f5 { f1=<slot index>, f2=2, f5={ f1=[glyph IDs...], f2={f1=x, f2=y}, f3=<data field> } }
```

**`f1` inside the innermost is a per-value glyph lookup, not a strip.** Counts: field 59 has
3 glyphs (hours tens, 0–2), 60 has 10 (hours ones), 61 has 6 (mins tens, 0–5), 62 has 10
(mins ones). That 3/10/6/10 pattern is what identifies them as a 24-hour clock.

---

## 6. What the build changes

| Change | Detail |
|---|---|
| Background | New 194×368 image appended as index 93 (ID `"094"`), normal format |
| Group `f1=3` | Removed (stats icons, numbers, weather panel) |
| Group `f1=2` | Removed (MON–SUN) |
| Fields 63, 64 | Removed (seconds) |
| Fields 59–62 | Repositioned to a single row at y=`TimeY` |
| Glyph IDs | Remapped `002–011` → `095–104` (the 44×52 set) |
| Colon | Baked into the background — a static colon can't be driven by a data field |

To put something *back* (e.g. seconds), you would need to un-delete that slot in `build.js`
and re-append its glyphs. The `MOVES` / `KEEP` / `REMAP` constants near the top of
`build.js` are the edit surface.

---

## 7. Bugs that already cost time — don't repeat them

1. **A stale `bg.rgba` silently ships.** PowerShell variables are case-insensitive; a local
   `$out` clobbered the `$OUT` *path* and the build reported success with old data.
   `build_all.ps1` now deletes `bg.rgba` before step 5 and asserts it exists after. Keep that.
2. **The protobuf serializer must recurse** into submessages. A non-recursive version
   shrank the scene graph from 1160 → 37 bytes. `build.js` asserts a byte-exact round-trip
   of the *untouched* tree before editing. Don't remove that assert.
3. **When slicing nested protobuf buffers, slice from the local `buf`, not the outer
   file buffer.** This bug made `verify.js` report an empty scene graph.
4. **PowerShell 5.1 reads files as Windows-1252.** A UTF-8 em-dash in a `.ps1` string
   becomes `"` and breaks parsing. All scripts in `tools/` are now ASCII-only — keep it
   that way. Non-ASCII in the *data* file `description.xml` is fine (it's read, not parsed).
5. **Invoke external PowerShell as `& powershell -NoProfile -ExecutionPolicy Bypass -File
   <path>`, not `& $PS "<path>"`** where `$PS` holds the whole command line — the latter
   treats the entire string as one command name.
6. **Never ship a `.ps1` that calls `New-Object System.Drawing.Bitmap($w,$h)`** without
   explicit `[int]` casts — PowerShell resolves the `(int, PixelFormat)` overload and throws.

---

## 8. Verify after any change

`build_all.ps1` runs all of this, but if you edit stages by hand:

```powershell
node .\verify.js          # header arithmetic, index contiguity, scene graph, pixel counts
node .\roundtrip.js <path-to-any-orig-com.huawei.watchface>   # codec byte-exactness
node .\sg.js <path-to-com.huawei.watchface>                    # eyeball the scene graph
```

Then **open `final_3x.png`** and look at it. A build can be structurally perfect and still
look wrong — that happened, and only the visual check caught a clipped head.

---

## 9. Known risks (unresolved, and untestable from here)

1. **Sideloading may be blocked.** Huawei now gates `.hwt` through the Themes platform,
   which is whitelisted certified designers only. A local file may show
   "Nothing to install" in HUAWEI Health → Watch Faces → Add watch faces. **This gates
   everything else and has never been tested on hardware.**
2. **File size.** ~291 KB vs 144 KB for the original. Device storage is ~16 MB so it's
   probably fine, but no per-file cap is published. Fallback: posterize the photo
   (quantise channels) to shrink it — add that to `hq.js`.
3. **Deleted element groups.** If the loader requires groups `f1=2`/`f1=3` to exist, keep
   them and repoint their images at a 1×1 transparent image instead of deleting them.
4. **Face count cap** is device-side and unknown for the Band 6.

### The single highest-value next action
Build a **control file**: re-zip the *pristine* `orig_com.huawei.watchface` with the
original `description.xml` and untouched `preview/`, using `pack2.ps1` + `pack.js`. Install
it. If it installs, sideloading works and any failure is in the scene-graph edits (→ risk 3).
If it doesn't, sideloading is blocked (→ risk 1) and no format work will help.

```powershell
Copy-Item .\orig_com.huawei.watchface "$env:LOCALAPPDATA\Temp\opencode\hwt_work\build\com.huawei.watchface"
# also need matching preview jpgs; then run pack2.ps1 + pack.js
```

---

## 10. If something is wrong

| Symptom | Likely cause |
|---|---|
| `verify.js` reports non-`OK` header arithmetic | `build.js` wrote a bad `xmllen`/`binlen` |
| `index ... not contiguous` | index offsets desynced from the blob |
| `complete=false` on an image | RLE encoder regression — run `roundtrip.js` |
| `glyph refs out of range` | a slot references an image index that wasn't appended |
| `PathTooLong` in PowerShell | you're back to the `$out`/`$OUT` collision |
| PowerShell parse error near a string | non-ASCII crept into a `.ps1` |
| Output looks like the previous build | stale `bg.rgba` — delete it and rerun |
