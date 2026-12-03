# Band 6 Watch Face Maker — Plan

> **Reading this? Start with `REVERSED_ENGINEERED.md`.** It is the self-contained account of
> the format: byte layout, scene-graph schema, hardware readings, what has been refuted, and
> what is open. This file is the design and phase history; `docs/SCENEGRAPH.md` is the
> field-by-field specification.

Rewrite the reverse-engineered `.hwt` pipeline as a general watch face maker for the
**HUAWEI Band 6** (194 × 368 AMOLED, LiteOS), in Python, on Linux.

Origin: the IA19E session (`reference/docs/`). Those docs describe **one** face's worth of
schema. Two further real faces (`blackred.hwt`, `BigClock.hwt`) reveal more. This plan
generalizes.

## Non-negotiable constraints

| Constraint | Value | Why |
|---|---|---|
| Panel | 194 × 368 px | Physical pixel count. Stored images are 1:1 with glass. |
| `<screen>` in `description.xml` | **`HWHD07`** | GadgetBridge maps `HWHD07` → `368*194` and validates it against the device-reported resolution. Not cosmetic. |
| Sideloading | Works via GadgetBridge | Format is settled. No Themes platform, no whitelisting. |
| Proven artifact | `beloved-IA19E (FULL).hwt` (500,482 B) installs | Confirms 2-group scene graph is valid and file size is not a constraint. |

### Corrections to the original notes

Found while porting. All are now enforced by tests.

1. **Index entry 0 is a thumbnail, not a header span — and not vestigial either.**
   The notes state entry 0 "spans the header + scene graph + index", giving
   `(8, 20692)` for IA19E. That is wrong twice over.

   First, `8 + 20692 = 20700` matches no boundary: IA19E's `bin_start` is 1920, and the
   derived `beloved-IA19E-FULL` still carries 20692 despite its own `bin_start` of 1122.

   Second — and this is the correction that matters — entry 0 **is a real image**. It
   decodes as a 126x238 `f5652345` pair image, re-encodes byte-identically, and ends
   exactly where image 1 begins. Rendered, it is the face's gallery thumbnail (IA19E's
   shows the live `10:08` layout at 35.7% coverage; `BigClock`'s differs). It is
   *unaddressable* rather than unused: scene-graph ids are 1-based from index 1, the
   lowest id in every face is `"002"`, and no face contains `"001"`. So the id space
   deliberately skips slot zero.

   `Container.thumbnail()` exposes it. It is excluded from `is_image` because including
   it would put a 126x238 thumbnail in the same addressable range as the glyphs.

2. **`[math]::Round` is round-half-to-even.** The shadow gradient used PowerShell's
   `[math]::Round`, which is banker's rounding, not round-half-up. Using `floor(v + 0.5)`
   differs on all 8 exact-`.5` midpoints in the 194x368 background. Python's `round()`
   matches.

3. **The original pipeline cannot run on Linux.** It is PowerShell 5.1 + System.Drawing
   throughout, with `C:\Users\Home\...` paths hardcoded in five of the fourteen scripts.
   Hence the rewrite. The colon is a related casualty: `post.ps1` drew it with GDI+
   antialiasing, which Pillow cannot reproduce, so the shipped shape is stored as an
   alpha mask in `maker/assets/colon.json` and applied verbatim.

## File format (fully reversed — do not re-derive)

`.hwt` is a ZIP:

```
com.huawei.watchface
description.xml
preview/cover.jpg        506 × 960
preview/icon_small.jpg   206 × 390
```

### `com.huawei.watchface`

```
0      16 B    header: u16 magic(2) | u16 xmllen | u32 indexlen | u32 binlen | u32 pad
16     xmllen  scene graph (protobuf)
+      indexlen  image index: N × (u32 offset, u32 size)
+      binlen    image blob
```

Invariants: `16 + xmllen + indexlen + binlen == filesize`; every index entry chains
(`off[i] + size[i] == off[i+1]`, **including i = 0**) and the last ends at EOF. Index offsets
are relative to `binStart`. **Entry 0 is special** — it is a real 126x238 `f5652345` pair
thumbnail that no scene graph references (correction 1). **Image IDs in the scene graph are
1-based** (`"002"` → index 1), so the id space starts at `"002"` and `"001"` — entry 0 — is
unaddressable.

> **Python gotcha:** `struct.unpack('2H3L', …)` (the form in `hwt_unpacker.py`) **throws on
> Python 3.14 / LP64** — native mode aligns `L` to 8 bytes. Always use explicit `<`.

### Image entry

```
u32 magic   0x88882345 = normal | 0xf5652345 = horizontal-pair variant
u16 width
u16 height
pixels...   BGRA, RLE
```

RLE escape: `89 67 45 23` + `B G R A` + `u32 LE count` → emit `count` pixels. A literal
pixel equal to `0x23456789` is always an escape.

**Encoder rules that are required for byte-exactness** (learned the hard way):
- Runs merge **across row boundaries** — flatten, never group per-scanline.
- Escape threshold is `run >= 2`, **not** `>= 3`.
- `f5652345` expands every element to **2 horizontal pixels** (data is `w/2 × h`). Don't
  use it for photos.

### Scene graph (protobuf)

Four top-level `f1` groups, plus `f2` = title, `f3` = theme id.

| Group | Contents |
|---|---|
| `f1=0` | Background: one **or more** positioned layers |
| `f1=1` | Time slots |
| `f1=2` | Day-of-week + text |
| `f1=3` | Data widgets |

Time slot:

```
f5 { f1=<slot index>, f2=<type>, f5={ f1=[glyph IDs...], f2={f1=x,f2=y}, f3=<data field> } }
```

`f1` in the innermost message is a **per-value glyph lookup table, not a strip**. The glyph
list is indexed by the field's value.

**Confirmed data fields** (cross-checked across IA19E and BigClock):

| Field | Meaning | Usual glyph count |
|---|---|---|
| 59 | hours tens | 3 (0–2) |
| 60 | hours ones | 10 |
| 61 | minutes tens | 6 (0–5) |
| 62 | minutes ones | 10 |
| 63 | seconds tens | 6 |
| 64 | seconds ones | 10 |
| 52 | day of week | 7 (MON–SUN) |

The 3/10/6/10 pattern is what identifies a 24-hour clock.

### Schema elements the original docs missed

Found by diffing `blackred.hwt` and `BigClock.hwt` against IA19E:

1. **Multi-layer backgrounds.** `blackred` group `f1=0` holds two positioned layers.
2. **The `f4` slot type** — single static image + position. BigClock draws its colon as four
   copies of one image via this.
3. **A second `f8` widget form.** `blackred` uses `f8` containers with `f3 = 134, 149, 138,
   169` (undocumented; semantics unconfirmed). IA19E's `f8` containers use a different inner
   structure with `f3 = 53, 54, 73`.
4. **Variable-width glyphs.** `blackred`'s hours-ones slot points at 10 glyphs of widths
   44/53/55/55/60/64/56/66/64/48, all 108 px tall. Slots are positioned absolutely, so
   per-digit advance width falls out of image width. `BigClock` uses 90 × 155 digits.
5. **`BigClock` ships with only 2 groups** — same shape as our output. Confirms deleted
   groups are not required by the loader.
6. **1 × 1 images** are used as empty/null references.

## Phases

Each phase is independently shippable and gated. Do not start a phase until the previous
gate is green.

### Phase 0 — Port & reproduce ✅
Python + Pillow 12.3 replacement for PowerShell 5.1 + System.Drawing. Rebuilt
`beloved-IA19E-FULL.hwt`'s `com.huawei.watchface` **byte-for-byte** (500,482 B).
**Gate met:** `test_reproduces_shipped_watchface_byte_for_byte`.

### Phase 1 — `hwt/` format library ✅
`protobuf.py` (with the load-bearing `printable()` heuristic), `image.py` (RLE),
`container.py`, `archive.py`. Plus `cli.py` (`info` / `unpack` / `repack` /
`extract-images`).
**Gate met:** 249 images across all four faces decode→re-encode byte-identically; every
scene graph and container re-serializes byte-identically.

### Phase 2 — Model + emitter ✅
`hwt/model.py` (typed dataclasses, field vocabulary as named constants) and `hwt/emit.py`
(model ↔ protobuf, strict parser that refuses anything undocumented). `hwt/builder.py` now
goes through the model, so there is one code path.
**Gate met:** all four faces re-emit byte-identically (1160 / 274 / 697 / 368 B) and their
containers reassemble identically.

The emitter's strictness is deliberate: it raises rather than silently dropping
unrecognised fields. A tolerant parser is how a decoder comes to look correct while
agreeing with a wrong assumption.

### Phase 3 — The maker ✅
TOML config → font-rendered glyphs (per-digit widths) → background pipeline
(crop / sharpen / shadow / vignette) → **preview renderer** (emulate the scene graph to
PNG with a settable fake time) → covers → `.hwt`. Plus `build` and `preview` CLI
subcommands.

**Gate met:** `examples/face.toml` reproduces the shipped `beloved-IA19E-FULL.hwt`
**byte-for-byte through the config path** — 500,482 bytes, all of them
(`test_config_reproduces_shipped_watchface_byte_for_byte`).

`maker/config.py` accumulates every problem rather than raising on the first, and rejects
what would otherwise fail late and silently: a `screen` other than `HWHD07`, out-of-panel
coordinates (checked against the *rendered* glyph extent, not just its origin), an
unresolvable font, a glyph table that does not start at value 0, **a glyph table whose
length is not the field's value domain**, an unknown data field, and a colon position the
preserved GDI+ mask would have ignored.

That last one is the instructive one. A `[[slots]].digits = [0, 1, 2]` on field 60 built a
real, installable `.hwt` that renders **blank** for any hour needing a value past 2 — and
the preview only noticed at times that selected a missing entry, so it looked fine at
10:08. `FIELD_TABLE_LENGTHS` was already in hand for the derivation, so the default path
was always right; the explicit list, which exists precisely to *override* the derivation,
was never checked against it. Same rule now applies to a widget child's `values = [...]`.
A glyph table's length *is* its field's domain (`docs/SCENEGRAPH.md` 6.3), so "start at 0"
was only half of it.

**Every table refuses an unknown key, and the accepted keys are derived from the
dataclass the table fills** (`_known_keys` over `dataclasses.fields`), not listed. The
policy is one rule applied uniformly because the partial version of it was worse than no
version at all: it covered `[background]`, the second-most-likely place for a typo, and
missed `colur`, `align_hight`, `titel`, `postion`, `strenght` and `mod` -- every one of
which produced a *plausible* face. `colur = "red"` gives white digits, and the config
cannot tell you it asked for red. A derived set cannot drift the way a hand-written one
does, so adding a field to a dataclass cannot silently add a key that does nothing.

Two consequences worth recording:

* The colon's geometry vocabulary is exactly `position` / `diameter` / `gap`, where
  `position` is the **top-left of the first dot**, not its centre. `examples/font-face.toml`
  used to document `radius`, `centre_x` and `centre_y`, none of which `ColonConfig` reads,
  and so claimed a colon at x=102 while the parser drew it at x=95. The example is now
  written in the keys the parser honours and
  `test_the_documented_colon_geometry_is_the_geometry_that_is_drawn` reads its numbers
  back out of the file, so the two cannot drift apart again.
* A digit raster that will not load is now a *validation* problem, not a build error.
  Catching the failure and continuing meant 8 of 10 rasters validated cleanly -- the two
  missing glyphs dropped out of the on-panel extent check as well as out of the error list,
  and the author was told nothing until the build. An empty directory keeps its own single
  message, because "this directory holds no digits" is a different problem from "digit 7 is
  missing" and saying so ten times helps nobody.

The preview renderer is an emulator and says so: it establishes layout, ids and glyph
selection, and cannot establish compositing, because `docs/SCENEGRAPH.md` 13 #15 records
that as unresolved and the corpus contains no semi-transparent layer to pin it down.

The two preview JPEGs do not match the shipped bytes, and cannot: GDI+ bicubic is not
Pillow's LANCZOS and .NET's JPEG tables are not libjpeg's. Their sizes and format are
exact; the bytes are documented as approximate and no gate covers them.

Two things Phase 3 learned the hard way, recorded because both produced a *plausible
wrong face* rather than an error:

* FreeType's `getbbox` returns the **advance** box, not the ink box. Reading digit widths
  from it gives ten identical widths — precisely the `glyphs.ps1` limitation this phase
  exists to remove. The ink box has to come from the raster.
* A scene-graph id `N` is `BuiltFace.images[N - 2]`, because the list starts at blob
  index 1 and index 0 is the gallery thumbnail. Getting this wrong by one draws every image
  one slot off and raises nothing.

**What an image id *is* is defined once, in `hwt.container.image_index`, and everything
that knows an image table asks it.** The review found three functions answering that
question separately and disagreeing:

* the emitter validated id *width* on the write path only, so `from_bytes` would read a
  face into a model `to_bytes` then refused to emit — in a template workflow the error
  surfaced after the author had moved on;
* the builder's `_check_ids_resolve` compared the *maximum* id against an upper bound,
  which accepted `"001"` — blob index 0, the gallery thumbnail, outside the addressable id
  space by design — while the preview's resolver correctly refused it, so the two halves of
  the same build disagreed;
* a non-numeric id escaped `int()` as a bare `ValueError` with no mention of which slot.

The split is by what each layer can know. `hwt.emit` owns the width, because that is all a
wire parser can see, and now checks it in **both** directions. `hwt.container.image_index`
owns the id-space rules, and `_check_ids_resolve` resolves *every* referenced id through
the same `_image_index` the preview uses rather than taking a maximum — so "every
referenced id must exist" means what it says.

### 6.1 Index entry 0 and what the id space skips

Correction 1 says entry 0 is a real 126x238 `f5652345` thumbnail that no scene graph
references. The consequence is worth stating separately, because it is the rule a builder
actually enforces:

```
blob index   0        1        2        3       ...
id           "001"    "002"    "003"    "004"   ...
             ^thumb   ^first addressable
             never named by any face in the corpus
```

So with `n` addressable images the legal ids are `"002" .. "n+1"`, and the bound is
`n + 1`, **not** `n`. An earlier version of `PLAN.md` and of the `build.py` docstring
stated "the largest referenced id equals the image count", which is a *different* rule and
is wrong for a builder that appends images. The four samples satisfy
`max_referenced_id == number_of_index_entries` exactly — which is the 1-based proof in
`docs/SCENEGRAPH.md` 4 — but a face that appends ten digits and references four is correct,
not broken. The code's bound was right; the prose around it was the thing that would have
misled the next maintainer.

### Phase 4 — Template mode ✅
`cli.py template <face>.hwt> -o face.toml` — parse an existing face into an editable
config, edit, rebuild.

**Gate met:** all four sample faces round-trip. Scene-graph bytes and every image blob
come back identical, the model compares equal field for field, and re-emitting the config
is a fixed point (the TOML text is unchanged).

A *second* config schema, in `maker/template.py`. `maker/config.py` describes what to
draw; it cannot express `blackred`'s four `f8` widgets, `BigClock`'s group-level `f4`
background plus overlays, or `IA19E`'s day group. The template schema is a transcription
of `hwt.model.Face` instead, and **a key that is absent means the protobuf field is
absent** — which is the only way to tell `IA19E`'s present-and-zero `T_GROUP.f3` from
`BLACKRED`'s omission, or a present-and-empty `f4` from an absent one.

Because absence carries meaning, an **unknown** key cannot be treated as "nothing to set":
it has to be an error, or an author edits `resrved_f2 = 7`, gets a clean rebuild, and
discovers the edit is not in the file. Every level of this schema rejects unknown keys, on
the same terms as the authoring schema — which is checked, because the asymmetry was real
and the schema being machine-generated is exactly why nobody noticed.

Two things make it work that are worth knowing:

* **The escape threshold is not stored anywhere.** `hwt/image.py` recovers it by trial
  re-encoding against the original bytes, so extraction writes a `manifest.json` beside
  the PNGs recording, per image, the id, size, magic and threshold. Without it a rebuild
  decodes to the right pixels and the wrong bytes.
* **Slot indices are carried explicitly**, because `docs/SCENEGRAPH.md` 13 #13 does not
  establish that `T_SLOT.f1` is load-bearing, and a schema that re-derived them would stop
  round-tripping the moment a face did something else.

**What does not round-trip, precisely:** index entry 0 and the blob prefix it implies.
`test_index_entry_zero_is_the_only_thing_that_differs` patches entry 0 back and demands the
whole member then match, so the scope is measured rather than asserted. The two preview
JPEGs are re-rendered, as everywhere else.

**Entry 0 is now written `(0, 0)`, not `(8, 0)`, and the index chain holds at it.** The
documented rule is `offset[i] + size[i] == offset[i+1]`; the four samples satisfy it at
entry 0 because entry 0 is a *real* 126x238 thumbnail at offset 8. A hand-built face has
no thumbnail, so it wrote a zero-length span — and at offset 8, which means entry 0 claims
to end at byte 8 while entry 1 sits at byte 0. Every face the maker built from scratch or
from a template broke the format's one documented index invariant, and nothing caught it
because only the four samples were gated. A zero-length span at offset 0 satisfies the chain
with no invented bytes, so that is what both builders now write
(`maker.build.UNADDRESSED_ENTRY`).

### Phase 5 — Data widgets ✅
Both `f8` container shapes, expressed, validated, built and previewed.

**Gate met:** `tests/test_widgets.py`. `IA19E` now templates, previews and
builds end to end.

`form = "textbox"` (`blackred`) and `form = "glyphs"` (`IA19E`) are the two shapes of
`docs/SCENEGRAPH.md` 3.4; neither is a superset of the other and the corpus never mixes
them, so both are spelled out rather than one being a flag on the other.

The preview draws what it legitimately can, and the boundary is in the module docstring,
in `preview`'s own output, and in `PLAN.md`:

| form | what the preview draws | why that is all |
|---|---|---|
| 1 static image | the image | it is an image |
| 2 glyph table | `table[value]`, or an outline across the extent | the value comes from a sensor |
| 3 number | the digit font, labelled `digits` | the glyphs are real, the *choice* is the firmware's |
| 0 text box | the frame and the field id | the firmware draws it with its own fonts |

The preview also reproduces the **order** things are composited in, which is one of the
three things the module docstring lists as unestablished. It cannot, and does not, claim
to: it paints in a definite order (background panel, then its layers, then each group in
emission order) and that order happens to be right for every shape the corpus contains.

The one case where getting it wrong was *silently* wrong is BG-B. There the full-screen
image is the group-level `f4` and the positioned layers sit on top of it, so painting the
layers first and the panel last erased them. `BigClock` is the only face with that shape and
its overlays are a 1x1 and a fully transparent 5x5, so the bug produced no visible
difference in the corpus — which is how it survived a review of the code and a run of the
tests. `test_the_bg_b_panel_is_painted_under_its_overlays` uses opaque images in different
colours so the z-order is actually observable.

Values the clock cannot supply are **asked for, not assumed**: `--metric 53=0`. An unset
metric is not zero, and drawing `table[0]` would put a specific glyph on screen that
nothing could later correct.

Fields 134, 138, 149 and 169 are never given a name. `FIELD_NAMES` labels them
`opaque [U]`, the build log says `field 134 (opaque [U])`, and
`test_the_opaque_field_ids_are_never_named` scans `maker/` and `tests/` for a
human-readable label attached to a `FIELD_OPAQUE_*` constant and fails if one appears.
The failure that guards against is *this project* quietly acquiring a label.

## Layout

```
hwt/      protobuf.py image.py container.py archive.py scenegraph.py model.py emit.py
          builder.py
maker/    config.py glyphs.py background.py preview.py covers.py build.py template.py
web/      server.py
cli.py
tests/    test_roundtrip.py test_scenegraph.py test_maker.py test_template.py
          test_widgets.py
reference/ docs/ node/ samples/ assets/     # inputs only, never imported
```

`reference/node/` holds the proven Node implementation to port from. `reference/samples/`
holds the four faces used as round-trip fixtures.

## Open risks

1. **Data field IDs 134 / 149 / 138 / 169 remain unknown.** Phase 5 made them expressible
   and round-trippable, and did not make them any less unknown. The structure is right; the
   meaning is still `[U]` in `docs/SCENEGRAPH.md` 8.3 and still unverified until tested on
   hardware. Nothing in the user-facing surface names them.
2. **The preview renderer is an emulator, not the device.** Real compositing may differ in
   opacity, tint (`blackred`'s `f2` RGBA colour), or layer order.
3. **Font-rendered digits won't match hand-rasterized ones.** Expected; needs visual iteration.
4. **Nothing is installed-tested.** Every claim in this project is a byte-identity or
   structural claim about files in `reference/samples/`. The one hardware data point is the
   user's report that `beloved-IA19E-FULL.hwt` installs via GadgetBridge.

## Unresolved, recorded rather than fixed

**Index entry 0 is a decodable image, not a vestigial span.** `PLAN.md` correction 1 and
`hwt/container.py`'s `Entry` docstring both say entry 0's `(offset, size)` pair is
inherited from whatever face a file derives from and describes no boundary. Measured while
building Phase 4, for all four samples:

```
blob[8 : 8+index[0].size]  ->  hwt.image.decode()  ->  126x238, magic 0xf5652345 (pair),
                                                       min_run 2 (IA19E, BELOVED)
                                                               or 4 (BLACKRED, BIGCLOCK)
```

and `blob[8 : 8+size]` ends exactly where image 1 begins, in all four. So the pair *is*
accurate, and the region it names holds a real 126x238 pair-encoded image that no scene
graph references.

Rendered, it is the face's gallery thumbnail — IA19E's shows the live `10:08` layout at
35.7% coverage, `BigClock`'s is a different face entirely, so it is per-face rather than
a fixed asset. Correction 1 and `Container.thumbnail()` now say so.

What stays open is *why* it is unreachable. Ids are 1-based from index 1, so `"001"` is
simply never used. Whether the firmware reserves it for this thumbnail and declines to
draw it, or slot zero is a legacy resource the format has outgrown, cannot be settled
from four files. Both readings produce identical bytes and neither changes a build, so
`Entry.is_image` remains False for entry 0 — including it would put a thumbnail in the
same addressable range as the glyphs. The template rebuild copies the source's bytes for
that region rather than inventing one.

Also unaddressed on purpose: `T_GROUP.f5`, `T_GROUP.f2`, `T_WIDGET.f2`, `T_WIDGET.f7`,
`T_TEXTBOX.f4`, `T_NUMBER.f2`/`f6`/`f4` — all `[U]` in `docs/SCENEGRAPH.md` 13, all
carried verbatim by `maker/template.py`, none given a meaning.

## Test count

**573 passing, 34 xfailed, 16 xpassed** (`python -m pytest tests/ -q`) — 623 collected.

The byte-identity gates (`test_*_byte_for_byte`, `test_*_exactly`, `test_every_real_*`) run on
every invocation and there is no flag that skips them. See `tests/conftest.py`: an earlier
`--build-all` claimed to add those gates, but nothing read the option, so it did nothing and
only misdescribed what a plain `pytest` run did.

Per file, measured with `pytest tests/<file> -q`:

| file | tests | covers |
|---|---|---|
| `test_roundtrip.py` | 33 | the format: decode -> re-encode, header arithmetic, index continuity |
| `test_scenegraph.py` | 97 | the model and the strict emitter, against all four samples |
| `test_maker.py` | 128 | glyphs, config validation, preview, covers, the background raster cache |
| `test_template.py` | 113 | template mode round-trips, and the scope of what does not |
| `test_widgets.py` | 62 | both `f8` container forms, and what a preview can honestly draw |
| `test_corpus.py` | 56 | the three corpus properties: parses, re-emits, and still refuses damage |
| `test_web.py` | 48 | the server, and the page it serves, as a document |
| `test_config_keys.py` | 27 | unknown-key rejection per authoring table, and the shipped examples |
| `test_hostile_input.py` | 22 | the three CRITICAL findings, as regression tests |
| `test_zip_layer.py` | 13 | four ZIP packers, and the zlib substitution behind the 2/25 |
| `test_baseline.py` | 8 | `baseline.toml` against the hardware rules |
| `test_config_paths.py` | 10 | config paths resolve against the config, not the working directory |
| `test_config_errors.py` | 6 | a wrong image or raster is a readable problem, not a traceback |

**Do not hand-edit these numbers.** They were 436 in one place and 465 in another three lines
below, both stale, both plausible, and neither checkable — which is the same failure this
project keeps paying for in its *documentation*. Measure with
`pytest tests/ --collect-only -q | tail -1` and per file with `pytest tests/<file> -q`.
The earlier per-phase breakdown was removed for the same reason: the per-phase numbers stopped
tracking the files as tests were added to whichever area was being worked on.
`pytest tests/ --collect-only -q | tail -1` and per-file counts with
`pytest tests/<file> -q`.

## The one rule

Never trust a decoder you haven't round-tripped. A decoder that looks right will happily
agree with your wrong assumptions. Every gate above is byte-identity, not plausibility.
### Phase 6 — Web UI ✅ (LAN, token, sessions)

`python web/server.py` — binds `0.0.0.0`, token required on **every** route including the
root. State lives in `~/.local/share/band6-face/`, not the repo, so `git clean` cannot
delete someone's work.

**The config is the only state.** The form posts TOML text; it never posts a structured
face. `maker/build.py::build_archive` is now the single place an archive is assembled, and
both `cli.py build` and the server call it — `test_web.py` asserts the two produce
byte-identical `com.huawei.watchface` and `description.xml`.

Two things the web layer adds that `cli.py` does not, both because they are wrong without
it:

* **the widget width rule reaches the browser.** A 40 px step box rendered `726` and then
  lost the final digit of `7264`. That failure is invisible until the value grows, so the
  check has to run wherever the config is read.
* **examples import their assets.** A config's relative paths resolve against its own
  directory, which for a session is `~/.local/share/band6-face/<id>/`, so `assets/…` points
  at nothing. The import rewrites those to absolute paths rather than loosening the rule.

Design notes: true-black ground because that is the panel's off-state and it makes the
preview's edges disappear; no display typeface in the chrome because the preview *is* the
typography; one accent (pale cyan) so nothing competes with the photo; violet reserved for
`opaque [U]` fields so unknown never reads as known. The preview draws the device's
rounded-corner mask and dims what falls outside it — a hardware constraint that is
otherwise invisible. The corner radius is an **approximation**; no device photograph was
available to measure it, so it is adjustable in the header rather than asserted.
