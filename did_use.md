# did_use.md

Complete inventory of every tool, file, and technique used to reverse-engineer and rebuild
the Huawei Band 6 watch face in this session.

**Source:** `ia19e-623876-e4fe678a13.hwt` ("Info Active" by Croma Company, theme `IA19E`)
**Target device:** HUAWEI Band 6 — 1.47" AMOLED, **194 × 368** px, LiteOS
**Output:** `beloved-IA19E (FULL).hwt`

---

## 1. Environment

| Tool | Version / detail | Role |
|---|---|---|
| **Node.js** | v26.7.0 at `C:\Program Files\nodejs\node.exe` | Primary workhorse. All binary parsing, RLE codec, protobuf, PNG writing, ZIP writing. Built-ins used: `fs`, `zlib` (deflate/deflateRaw), `buffer`, `crypto` |
| **PowerShell 5.1** | `powershell -NoProfile -ExecutionPolicy Bypass -File …` | JPEG decode, crop, bicubic resample, alpha extraction, ellipse drawing, JPEG encode. `Add-Type -AssemblyName System.Drawing` |
| **System.Drawing** (GDI+) | .NET Framework 4.x | `Bitmap`, `Graphics`, `ImageCodecInfo`, `EncoderParameters`, `LockBits`/`UnlockBits` |
| **System.IO.Compression** | .NET | `ZipFile.OpenRead` for reading/validating `.hwt` |
| **Web search / fetch** | — | Retrieved the `hwt_unpacker.py` source that cracked the container format; Band 6 specs; sideloading policy |

**Not available:** Python (WindowsApps stub), `protoc`, `java`, `git`, `magick`, `7z`, `dotnet`, `imagemagick`. This is why everything was hand-rolled in Node.

### PowerShell 5.1 gotchas hit
- `System.Text.Encoding.Latin1` **does not exist** (added in .NET Core) → used Node instead
- `Expand-Archive` refuses `.hwt` extension → copy to `.zip` first
- `New-Object System.Drawing.Bitmap($w, $h)` resolves to the `(int, PixelFormat)` overload and throws → always pass `[int]` casts + explicit `PixelFormat`
- **`[System.IO.Compression.ZipArchiveMode]` lives in a different assembly** than `ZipArchive` → dropped PowerShell zipping for a hand-written Node ZIP writer
- **Variables are case-insensitive**: a local `$out` silently clobbered `$OUT` (the output *path*), producing a "path too long" error. Cost one wasted build.
- `CreateFromDirectory` emits **backslash** entry names on .NET Framework → violates ZIP spec

---

## 2. Files created

All in `C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\` (scratch).

### Analysis (exploration)
| File | Purpose |
|---|---|
| `scan.js` | Scan for embedded JPEG/PNG/GIF/ZIP/RIFF/BMP/TTF signatures + first protobuf walk |
| `hdr.js` | Dump 16-byte header, try protobuf starts, extract embedded JPEGs |
| `hex.js` | Hex+ASCII dump at a byte offset (used constantly) |
| `dump.js` | Recursive protobuf field walker with auto-nesting |
| `t2.js` | u32-LE dump of the 1176–1936 region — **found the 93-entry resource table** |
| `res.js` | Parse the 93 `(offset, size)` index entries, print magic + u32 heads |
| `decode.js` | First (wrong) attempt: assumed per-image `u32 + u16 w + u16 h` rows → wrote PNGs |
| `codec.js` | Tested RLE escape hypothesis against every marker |
| `scan2.js` | Scanned all 7752 `0x23456789` markers as candidate image starts → 0 decodable |
| `res.js` / `dec2.js` | Table-based decode with the pair-format hypothesis |
| `frames.js` | Located all 3527 `magic + u32(0)` occurrences; proved the "frame" reading wrong |
| `walk.js` / `gaps.js` | Byte-length vs pixel-count framing experiments |
| `sg.js` | **Final** scene-graph pretty-printer → `sg.txt` (427 lines) |
| `layout.ps1` | Failed first attempt to measure layout from `cover.jpg` |
| `sample.js` | Pixel sampling of image #92 — proved alpha + palette structure |
| `dumpres.js` | Full hex dump of individual resources (used to hand-decode #69 and #91) |

### Codec
| File | Purpose |
|---|---|
| `roundtrip.js` | **Decode → re-encode all 93 images, assert byte-identical.** The single most important validation. `minRun=2` was the last bug fixed |

### Rendering / preview
| File | Purpose |
|---|---|
| `extract.js` | Decode all images to PNG + `manifest.json` (dimensions, magic, px counts) |
| `sheet.js` | 10×10 contact sheet of every asset → **revealed the digit sets, MON–SUN, weather icons, and the two full-frame bitmaps** |
| `pair.js` | Proved the `f5652345` pair format by exact pixel-count match |
| `dbl.js`, `half.js` | Traced the exact 376-pixel deficit that revealed the ×2 rule |
| `mock.ps1` / `mock2.ps1` / `mock3.ps1` | Composition mockups (first 2 had bugs; `mock3` worked) |
| `cands.ps1` + `candsheet.js` | 4 reframe candidates → side-by-side sheet |
| `pack.ps1` | Staging + preview generation (zip portion later replaced) |

### Build pipeline (final)
| File | Purpose |
|---|---|
| `glyphs.ps1` | 55×66 → **44×52** glyphs. Alpha-coverage trick: flatten onto black, resample, then force RGB=255 and keep resampled coverage as alpha → **no colour fringing** |
| `dumpcrop.ps1` | Dump the source crop region as 16-bit-per-channel raw (`crop16.raw`) |
| `hq.js` | **Float64 exact area-average resample** (best anti-aliasing for ~1.9× reduction) + **unsharp mask** → `photo194.rgba` |
| `post.ps1` | Shadow gradient (smoothstep) + **baked colon** → `bg.rgba` + `bg_preview.png` |
| `build.js` | Protobuf parse/round-trip assert, scene-graph surgery, image append, index rebuild, file reassembly |
| `verify.js` | Independent re-parse of the *built* file; renders `final_composite.png` / `final_3x.png` from the file's own glyphs |
| `pack2.ps1` | Stage folder + `cover.jpg` (506×960) and `icon_small.jpg` (206×390) |
| `pack.js` | Hand-written ZIP writer (forward slashes, deflate level 9, fixed DOS timestamp for reproducibility) |

---

## 3. The file format (fully reversed)

### Outer container — `.hwt` is a ZIP
```
com.huawei.watchface
description.xml
preview/cover.jpg          (506 × 960)
preview/icon_small.jpg     (206 × 390)
```

### `com.huawei.watchface` layout
```
offset 0    16 bytes   header: u16 magic(2), u16 xmllen, u32 indexlen, u32 binlen, u32 blank
offset 16   1160 B     scene graph (protobuf)
offset 1176 744 B      image index: 93 × (u32 offset, u32 size)
offset 1920 180148 B   image blob
```
Verified: `16 + xmllen + indexlen + binlen == filesize`. Index entries chain exactly
(`off[i] + size[i] == off[i+1]`) and the last ends precisely at EOF.

### Image index
93 entries. Offsets are relative to `binStart`. **Entry 0 is special** — `(8, 20692)`, it
spans the header + scene graph + index itself. Image IDs in the scene graph are **1-based**,
so `"002"` = index 1.

### Image format
```
u32 magic          0x88882345 = normal | 0xf5652345 = horizontal-pair variant
u16 width
u16 height
pixels...
```
Pixels are **BGRA**, RLE-compressed. Escape sequence:
```
89 67 45 23   (the magic; also the escape marker)
B G R A       (the run colour)
u32 LE count  (number of pixels to emit)
```
A literal pixel equal to `0x23456789` is always an escape. **The encoder uses an escape for
any run of length ≥ 2** (not ≥ 3) — this was the final byte-exactness bug.

### The pair variant (`0xf5652345`)
Only images #0 and #92 used it. **Every stored element expands to 2 horizontal pixels**, so
the data holds `w/2 × h` pixels. This was proven numerically: both images decoded to *exactly*
half their `w×h`, and the 376-pixel shortfall under ×2-on-escapes-only was exactly the
single-pixel count — proving singles double too.

### Scene graph (protobuf)
4 top-level `f1` groups, plus `f2` = title and `f3` = theme id.

| Group | Meaning |
|---|---|
| `f1=0` | Background — a single image ID, originally `"093"` |
| `f1=1` | Time / text slots |
| `f1=2` | Day-of-week + other text |
| `f1=3` | Static elements (icons, numbers, weather panel) with `f5={x,y,w,h}` boxes |

Time slot structure:
```
f5 {                      slot
  f1 = <slot index>
  f2 = 2                  type = positioned image
  f5 {
    f1 = ["002","003"...]  glyph image IDs (repeated; one per possible digit)
    f2 { f1 = <x>, f2 = <y> }
    f3 = <data field id>
  }
}
```

**Glyph lists are a per-value lookup table, not a strip:**
| Field | Glyphs | Meaning |
|---|---|---|
| 59 | 0,1,2 | hours **tens** |
| 60 | 0–9 | hours **ones** |
| 61 | 0–5 | minutes **tens** |
| 62 | 0–9 | minutes **ones** |
| 63 | 0–5 | seconds tens (14×17 glyphs) |
| 64 | 0–9 | seconds ones |
| 52 | 7 entries | MON–SUN (28×80 rotated) |

The 3 / 10 / 6 / 10 glyph counts are what cracked it — they only make sense as
"tens digit can only be 0–2" for a 24-hour clock.

---

## 4. Community source that broke the deadlock

`https://raw.githubusercontent.com/wyjstar/hwt_unpacker/master/hwt_unpacker.py`

This provided the decisive confirmation:
```python
header, xmllen, indexlen, binlen, blank = struct.unpack("2H3L", tempdata)
# header, xmllen=1160, indexlen=744, binlen=180148  ← exactly what I'd measured
```
It also revealed the 8-byte blob skip and the per-image header. Before finding this I had
independently derived the identical container layout — the blog posts about it contain
OCR-style errors (`modle = struct.unpack("2H3L", modle)` is invalid Python), so the
per-image header is `u32 + u16 width + u16 height` from reading the *byte order*, not the
garbled snippet.

Also consulted: `BlackHatDevX/Huawei-Watchface-Extractor-Python` (first RLE hypothesis),
`azzhu/iconapk2hwt` (the only known *write* path, but it's for desktop themes, not watch faces).

---

## 5. Bugs found and fixed

| # | Bug | Symptom | Fix |
|---|---|---|---|
| 1 | Assumed `magic + u16w + u16h` image header | 0 images decoded | Header is `u32 + u16 + u16`; w/h found via `hwt_unpacker.py` |
| 2 | u32 reads misaligned by 2 bytes | Table looked like garbage | Header is `2H3L`, not 4 u32s |
| 3 | Assumed table entries delimited images | 70 "trunc escape" errors | Table is an index; payload runs to `off[i+1]-4` |
| 4 | `magic + u32(0)` misread as image frame | 3386/3527 chain breaks | It was transparent RLE runs (`count`), not frames |
| 5 | RLE run count ×2 hypothesis incomplete | 71016/71392 px | Singles double too — every element → 2 px |
| 6 | Encoder used per-row run grouping | Re-encode 8112 B vs 3732 B | Runs cross row boundaries; flatten |
| 7 | Escape threshold `run >= 3` | 70 images non-identical | Threshold is `run >= 2` |
| 8 | Protobuf serializer didn't recurse | Scene graph 1160 → 37 bytes | `Array.isArray(n.v) ? ser(n.v) : n.v` |
| 9 | `FillRectangle` 6-arg overload | Glyph gen flood of errors | Use LockBits byte manipulation |
| 10 | `$out` clobbered `$OUT` | "path too long" | Renamed to `$outBytes`; build silently used a stale `bg.rgba` |
| 11 | ZIP entry names used backslashes | Non-compliant | Hand-written Node ZIP writer |
| 12 | `verify.js` sliced nested submessages from the *file* buffer | 0 slots, `bgRef=null` | Use `buf.slice`, not the outer `b` |

---

## 6. Image-quality decisions

**Resolution ceiling:** 194 × 368 is the Band 6's *physical pixel count*. The stored image is
1:1 with the glass. There is no higher resolution available.

**What actually improved:**
- **Exact area-average resample in Float64** over the 369×700 crop, weighting each source
  pixel by true overlap area — best anti-aliasing for a 1.9× reduction
- **Unsharp mask** (amount 0.55, radius 1) applied *during* the resample, not after
- **Shadow + colon applied after** the resample so they aren't double-processed
- **Alpha-only glyph downscale** — avoids colour fringing entirely

**Remaining limit:** the source JPEG is only 92.7 KB for 757×1334. Its compression
artifacts are baked in; no filter can recover them. A higher-quality export would gain more
than any resampling tweak.

---

## 7. Scene-graph edits applied

| Change | Detail |
|---|---|
| Background ref | `"093"` → `"094"` (new image appended) |
| Group `f1=3` | **Removed** (shoe/heart/battery icons, numbers, weather panel) |
| Group `f1=2` | **Removed** (MON–SUN label) |
| Fields 63, 64 | **Removed** (seconds) |
| Fields 59–62 | Repositioned to `(2,290) (46,230→46,290) (100,290) (144,290)` |
| Glyph IDs | Remapped `002–011` → `095–104` (the new 44×52 set) |
| New images | index 93 = 194×368 background; indices 94–103 = 10 × 44×52 digits |
| Colon | Baked into the background at x=92 — a static colon can't be driven by a data field |

---

## 8. Verification performed

- **Codec round-trip:** all 93 original images decode → re-encode → **byte-identical**
- **Protobuf round-trip:** untouched tree re-serialises to the original 1160 bytes exactly
- **Header arithmetic:** `16 + 274 + 832 + 499360 == 500482 == filesize`
- **Index contiguity:** 104 entries chaining exactly, last ends at EOF
- **Image integrity:** background 71392/71392 pixels; all glyph refs in range
- **ZIP:** extracts cleanly; `com.huawei.watchface` SHA256 matches
- **Render:** final composite produced *from the built file's own glyphs*, not from a mockup

---

## 9. Known unresolved risks

1. **Sideloading** — Huawei now gates `.hwt` via the Themes platform, whitelisted designers
   only. A local file may show "Nothing to install." Untested; blocks everything else.
2. **File size** — 291 KB vs 144 KB original. Probably fine (device storage is ~16 MB, so
   ~1.8%), but no published per-file cap. Fallback: posterize the photo.
3. **Deleted element groups** — if the loader requires them, repoint them at a 1×1
   transparent image instead of removing them.
4. **Face count cap** — device-side limit exists, number unknown for Band 6.

---

## 10. Output

| File | Size | Note |
|---|---|---|
| `beloved-IA19E (FULL).hwt` | 291 KB | **Ship this** — reframed, HQ resample, time at y=290 |
| `beloved-IA19E.hwt` | 300.8 KB | Superseded — old tight crop |
| `beloved-IA19E - Copy.hwt` | 298.1 KB | Superseded — pre-HQ draft |

`description.xml` is **untouched** in all three, so the gallery still shows
"Info Active" by Croma Company for each.
