# R4 — Slot forms 5/6/7/10 (+0/1/2/3 recap), T_GROUP.f9, compositing/layering, T_GROUP.f7, provenance, hardware probes

Reverse-engineering report R4. **Read-only repo; nothing in `workdir/` or `docs/` was modified.**
All scratch lives in `/tmp/opencode/R4`; this report is written to `/tmp/opencode/RE/R4-forms-compositing.md`.

## 0. Method, environment, and provenance key

**Tools actually used (this checkout):**
- `workdir/hwt/` stdlib-only protobuf/container/model code (`hwt.protobuf`, `hwt.container`, `hwt.emit`, `hwt.image`, `hwt.model`).
- `workdir/analysis/sg_dump.py` (`--roundtrip`, `--annotate`, raw tree). `sg_dump`'s own `SLOT_FORMS` table **only names forms 0–3** (`sg_dump.py:385-390`); forms 5/6/7/10 print without a label.
- `workdir/tools/slot_forms.py` (raw protobuf walker; its docstring still says "Four forms are unmodelled", predating modelling).
- **Independent re-measurement**: my own raw-walk scanner over `pb.parse` (scratch `/tmp/opencode/R4/measure.py`, `reconcile_counts.py`, `measure_forms.py`, `compositing.py`, `overlap_alpha.py`, `both_partial.py`, `preserve_f7f9.py`, `dump_f9.py`, `group_extras.py`, `alpha_refine.py`), cross-checked against `hwt.emit` on accepted faces, and `pb.serialize(pb.parse(...))` round-trip. No `pip`, no hardware.

**Corpus:** `watchfaces/*.hwt` — **25 faces** (the `watchfaces/ia19e-…e4fe678a13` *unpacked directory* is present but **not** a `*.hwt` and is not counted; `workdir`'s own `reference/samples/*.hwt` are not part of this corpus). Panel 194×368 (`hwt.model.PANEL`).

**Two checkouts exist and disagree.** `docs/SCENEGRAPH.md` ≡ `workdir/docs/SCENEGRAPH.md` (byte-identical). A *second*, longer doc set lives at top-level `docs/REVERSED_ENGINEERED.md`, `docs/WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md`, `docs/reverse-engineering/R1-scene-emit.md`, `docs/reverse-engineering/R2-fields-widgets.md`. Numbers below label which source says what; **my own measured number on this corpus is called `measured`.**

**Provenance key** (matches repo `[P]/[I]/[U]` style, extended):
- **PROVEN-CORPUS** `[P-corpus]`: demonstrated from bytes of ≥1 corpus file (and usually re-emits byte-identically); no hardware needed. I re-measured these.
- **PROVEN-STRUCTURE** `[P-struct]`: field exists with this wire type/arity across the corpus; **meaning not asserted**.
- **HW-RECORDED** `[P-hw-in-repo]`: claimed in repo as read off a Band 6 on 2026-10-04; **not re-verified here — no hardware**.
- **INFERRED** `[I]`: plausible reading, not proven.
- **UNKNOWN** `[U]`: not established; needs more faces or hardware.
- **NEEDS-HARDWARE**: cannot be settled from bytes; probe described in §5.4.

---

## 1. Slot forms 5/6/7/10 — exact payload schemas, arity, semantics

### 1.0 Slot envelope (all forms) `[P-struct, measured]`

`T_SLOT` = message `f1` (varint slot index, **a pure label**; `T_SLOT.f1` not load-bearing `[P-hw-in-repo §20.2]`; numbering contiguous from 0 in emission order in corpus, `f1` range measured 0..16; docs claim 0..7 on 4-face corpus) + `f2` (varint **form code**) + **exactly one payload field**. Payload field per form (`hwt.model.SLOT_FORM_PAYLOAD`, `docs/SCENEGRAPH §11.7`):

| `f2` form | payload field | payload type | slot count (measured, standalone) | faces |
|---|---|---|---|---|
| 0 | `f3` | `T_TEXTBOX` | 43 | 11 |
| 1 | `f4` | `T_IMG` | 94 | 24 |
| 2 | `f5` | `T_GLYPHS` | 190 | 24 |
| 3 | `f6` | `T_NUMBER` | 28 | 9 |
| **5** | **`f8`** | hand (below) | **19** | **7** |
| **6** | **`f9`** | quad-image (below) | **8** | **5** |
| **7** | **`f10`** | wide hand (below) | **7** | **2** |
| **10** | **`f11`** | wide text box (below) | **3** | **3** |

Total **392 standalone slots** in 85 groups. Slots can sit in `T_GROUP.f5`, `T_GROUP.f6`, or `T_WIDGET.f8.f6`. **`T_GROUP.f6` (group-level slot list) is measured 0× and refused** (`emit.py` raises `group: f6 has never been observed…`). **Ten extra slots are nested inside `T_GROUP.f7.f2`** (§4), counted by neither `slot_forms.py` nor `hwt`, preserved as raw bytes: form0 ×2, form1 ×4, form2 ×1, **form7 ×1**, **form10 ×2** (the two nested form-10s carry an **8-field** payload, §1.4).

Ascending field order inside every message; only wire types 0 (varint) and 2 (length-delimited); no packed hands; image ids are 3-ASCII-digit, 1-based, **no `"001"`, no `"000"`**; negative varints are **10-byte two's-complement `uint64`** (§1.1). `T_PT` = exactly `{f1,f2}` varints; `T_RECT` = exactly `{f1,f2,f3,f4}` varints in order.

### 1.1 Slot form 5 — `HandSlot` (`f2=5`, payload `f8`) `[P-struct, measured]`

**19 instances in 7 faces.** Faces: `yellowanalog`, `xiaomi_band_7_pro`, `watchdin`, `appeladlen`, `prk5_odo`, `turbocharged3`, `paper`. Location measured: **group 1 ×18 + inside `T_GROUP.f3.f8` ×1** (`turbocharged3` widget; docs say group-1-only — not always). One class `HandSlot`, shared with form 7.

Exact payload schema (order `f1,f2,f3,f4,f5,f6`, all present, no extras):

```
f1 : len   image id, 3 ASCII digits ("005"), 1-based
f2 : msg   T_RECT 4 varints {f1..f4}            (4-varint quad; "rect")
f3 : msg   T_PT    2 varints {f1,f2}            (2-varint point; "pivot")
f4 : varint  TRAILING PARAM 1   (unnamed)  f4
f5 : varint  TRAILING PARAM 2   (unnamed)  f5
f6 : varint  TRAILING PARAM 3   (unnamed)  f6
```

**Arity: payload = 3 named fields + exactly 3 trailing varints** (`hwt.model.SLOT_FORM_PARAMS[FORM_HAND]=3`, `_check_params` enforces count only). `slot_forms.py` shape `((1,L),(2,M),(3,M),(4,V),(5,V),(6,V))` ×19. `emit._parse_hand` re-emits `f4..f6` positionally.

Measured value distribution (signed re-interpretation; raw `uint64` stored in model):
- **f4**: `0` ×17, **`-90` ×1**, **`-11` ×1**
- **f5**: `360` ×17, `90` ×1, **`-220` ×1**, `0` ×1 + (form7 separate, §1.2)
- **f6**: `150` ×7, `153` ×6, `154` ×5, `156` ×1 (+ form7-f8 values in form 7)
- **f3 pivot**: 14 distinct; pivot.x ∈ {5,6,7,10,11,26,27,32,38,100}; pivot.y ∈ {4,17,26,30,32,42,48,50,51,52,68,70,77,80}; **not constant**.
- **f2 rect**: 22 distinct quads.

**Negative varints — real, not damage.** `prk5_odo` form-5 `f4=-90,f5=90,f6=150` (raw `a6 ff…01` = `2^64-90`, `28 5a`, `30 96 01`); `turbocharged3` in-widget form-5 `f4=-11,f5=-220,f6=156` (raw `f5 ff…01`, `a4 fe ff…01`). hwt `read_varint` reads **unsigned `uint64`**; `emit._read_varint` returns the `2^64-k` value; re-emit `pb.write_varint(2^64-k)` reproduces the 10-byte form **byte-identically**. `hwt.emit._varint` **refuses a negative int** when *constructing* a hand, so round-trip works but you cannot hand-build a negative param; you must store the `2^64-k` spelling. `pb.write_varint` itself rejects `<0`.

**Semantics — honest status:**
- The element is an **analogue-clock hand**: one image + a dial box + a pivot + sweep params `[I]`. `docs/SCENEGRAPH §15.3` reads it that way; `REVERSED_ENGINEERED §4.1.1/§7.8` "form 7 is almost certainly an analogue clock hand".
- **`f2` (rect):** `[P-struct]` 4 varints; **`{x,y,w,h}` NOT proven** — *"no other form tags this position"*; `[I]` dial bounding box, **not** image rect (`yellowanalog` 13×65 needle inside a 102×102 `f2`; `docs` pivot check `(48,135,102,102)` centre `(99,186)` vs panel `(97,184)`). 
- **`f3` (pivot):** `[P-struct]` 2 varints; **`[I]` pivot the hand swings about**; values sit inside the rect; **not** the constant `{5,…}` `docs/SCENEGRAPH §15.3` reports for `yellowanalog` (measured f3.x not always 5); f3.f1/f3.f2 "constant f1" claim `[U]`.
- **`f4`:** `[P-struct]` varint; `[I]` start-angle offset; measured `0`/`±`. **Not named; not proven angle `[U]`.** 
- **`f5`:** `[P-struct]` varint; measured `360` ×17 + `90` + `-220` + `0`; `docs`/`model` read `360` as **full-sweep degrees `[I]`**; **not proven**. 
- **`f6`:** `[P-struct]` varint; measured `150/153/154/156`; **not named**; `model` explicitly notes f6 shares values with the data-field namespace (`150…`) but **"a coincidence of layout and not evidence" `[U]`**; not proven to be a data field.
- **Angle→time mapping: UNKNOWN `[U]`, NEEDS-HARDWARE.** `docs/SCENEGRAPH §15.3`: no cover shows a known time; `f5=360` ≠ proof; `REVERSED §7.8` proposes build-an-analogue-face-and-read-at-known-time. `hwt.model.HandSlot` names no parameter for this reason. `maker.preview` **does not draw form-5 hands at all**.
- **Arity is the only `[P]` on trailing params**; *"nothing interprets any parameter"* (`_check_params`); count-only.

### 1.2 Slot form 7 — `HandSlot` (`f2=7`, payload `f10`) `[P-struct, measured]`

**7 standalone instances in 2 faces** (`14it` ×6 + `appeladlen` ×1), **all inside `T_GROUP.f3.f8` widgets** (not group-level); **+1 nested form-7 inside `T_GROUP.f7.f2` (`superhb6`) = 8 total**, preserved raw. `14it` f8-types measured under it {10,11,12,16,21,25}; `appeladlen` {…}. Same class `HandSlot`, `type_code=7`.

Exact payload schema (order `f1..f8`, all present):

```
f1 : len   image id
f2 : msg   T_RECT 4 varints
f3 : msg   T_PT    2 varints                 (measured exactly {f1,f2}, NOT a 4-tuple — see correction)
f4 : varint  TRAILING PARAM 1                measured 24 ×6 + 27 ×1
f5 : varint  TRAILING PARAM 2                measured 4 ×6 + 10 ×1
f6 : varint  TRAILING PARAM 3                measured 0 ×6 + 5 ×1
f7 : varint  TRAILING PARAM 4                measured 360 ×7
f8 : varint  TRAILING PARAM 5                measured {143,157,158,161,163,167,172} ×1 each
```

**Arity: 3 named + exactly 5 trailing varints** (`SLOT_FORM_PARAMS[FORM_HAND_WIDE]=5`). `slot_forms.py` shape `((1,L),(2,M),(3,M),(4,V),(5,V),(6,V),(7,V),(8,V))` ×7.

**Form 7 vs form 5 (honest):** `[P-struct]` identical head `f1,f2,f3`, differ only in trailing count 3 vs 5; `model` ships one `HandSlot`. **Form-7's `f6,f7,f8` == form-5's `f4,f5,f6` shifted by the two extra front params `f4,f5`** (form-5 `f4,f5,f6` = `0,360,X`; form-7 `f6,f7,f8` = `0,360,X`). Measured extra front `f4,f5` = `24,4` ×6 + `27,10` ×1; `f7=360`. **Whether form 7 renders identically to form 5, why both spellings exist, and all 5 param meanings: `[U]`, NEEDS-HARDWARE.** `[I]` form-7==form-5 hand. *Repo `REVERSED_ENGINEERED` prints `f7=161`-varies; measured set above.*

**Correction to repo doc:** `REVERSED_ENGINEERED §4.1.1` claims form-7 `f3` is a **4-integer shape tuple `{26,16,32,24}`**. **Measured raw: `f3` is a 2-varint `T_PT`** (`{26,26}` `14it`, `{32,32}` `appeladlen`, `{0,0}` `superhb6`); `emit._read_point` requires exactly 2; slot_forms `(3,'M')`. The `{26,16,32,24}` line is wrong for this corpus. `REVERSED §7.8` separately calls those `24,4` values "a 4-integer shape tuple" — those are **f4/f5** (`24,4` measured), not `f3`.

**Count reconciliation — form 7:** `docs/REVERSED_ENGINEERED §4.1.1 & §7.8` = **"6 instances / 1 face (`14it`)"**; `slot_forms.py` = **7/2**; `hwt.model` = **7/2**; `R1` = **7/2**; **measured = 7 standalone / 2 + 1 nested = 8 total raw**. See §1.6.

### 1.3 Slot form 6 — `QuadImageSlot` (`f2=6`, payload `f9`) `[P-struct, measured]`

**8 instances in 5 faces.** Faces: `14e2n`, `14it`, `paper`, `pixelated`, `prk5_odo`. Location measured: **group 1 ×3 + inside widget f8 ×5** (not "group-level f9"; see §2 note). Exact schema (order `f1,f2,f3`, all present, no extras):

```
f1 : len   image id, 3 ASCII digits
f2 : msg   QUAD 4 varints {f1,f2,f3,f4}      (NOT a 2-pt; NOT necessarily square; NOT a point)
f3 : varint  TRAILING PARAM 1   (unnamed)    (see measured set below)
```

measured **f3 = {150, 153, 154, 161, 163}** on this corpus (`163`×4, plus `161,154,153,150`×1); `hwt.model` notes `f3` *"takes 150, 151, 153, 154, 161 and 163"* `[U]`, **not proven a data field**. **Arity: 1 trailing varint** (`SLOT_FORM_PARAMS[FORM_QUAD_IMAGE]=1`; "form6 quad-image 1 + trailing"). `slot_forms.py` `((1,L),(2,M),(3,V))` ×8. `emit._parse_quad_image` requires **field order exactly `[1,2,3]`**.

measured `f2` rects include non-square (e.g. `150,12,28,13`, `52,357,32,8`, `46,188,139,3`, `46,195,47,7`, `46,206,47,4`, `22,341,150,13`, `132,10,38,9`, `78,180,200,200`).

**f1 image:** `[P-struct]`. **f1 is a BARE image id string, NOT a nested message** — raw bytes `0a 03 30 31 37` = field1/len3/`"017"`; `hwt.model.QuadImageSlot` records the corrected misreading ("reading them as a second tag-plus-length pair is the error"). 

**Semantics honest:** `[P-struct]`; **`[I]` `f2` `{x,y,w,h}` quad** (every quad in corpus is read that way; nothing tags it); **f3 NOT proven a data field** — it shares the data-field numeric range and `model` says explicitly *"might be a data field… a coincidence of layout and not evidence… Unnamed."* `[U]`. **Not proven to render as any particular element; no preview rendering; NEEDS-HARDWARE.** `docs/SCENEGRAPH §15.3` "form 6 … `[U]` entirely" (its payload-shape guess `f1:len f2:len f3:var` is corrected here; its "paper-only" is outdated).

### 1.4 Slot form 10 — `ExtendedTextBoxSlot` (`f2=10`, payload `f11`) `[P-struct, measured]`

**3 standalone instances in 3 faces** (`clover`, `prk5_odo`, `turbocharged3`), **all inside `T_GROUP.f3.f8` widgets**; **+2 nested form-10 inside `T_GROUP.f7.f2` (`clover`) = 5 total raw**, preserved raw. Exact standalone schema (order `f1..f7`, all present):

```
f1 : msg   T_RECT 4 varints box {x,y,w,h}
f2 : msg   T_RECT 4 varints colour {r,g,b,a}    (RGBA; measured a=255 always)
f3 : varint  TRAILING PARAM 1   (unnamed)   measured data-field-like 146 / 134 / 134
f4 : varint  TRAILING PARAM 2   (unnamed)   measured 0 / 1 / 1
f5 : varint  TRAILING PARAM 3   (unnamed)   measured 5 / 6 / 5
f6 : varint  TRAILING PARAM 4   (unnamed)   measured 9 / 21 / 9
f7 : varint  TRAILING PARAM 5   (unnamed)   measured 255 / 20 / 255
```

**Arity: 2 messages + exactly 5 trailing varints** (`SLOT_FORM_PARAMS[FORM_TEXTBOX_WIDE]=5`; `emit._parse_extended_textbox` requires fields `[1,2,3,4,5,6,7]`). `slot_forms.py` `((1,M),(2,M),(3,V),(4,V),(5,V),(6,V),(7,V))` ×3. **Nested form-10 inside `T_GROUP.f7` carries an 8th field `f8` (a 4-varint rect)** — `[P-struct, measured]`, **not** parsed by `hwt` (`f7` preserved raw), **not** counted in `SLOT_FORM_PARAMS`, R2-D-15.

**Semantics honest:** `[P-struct]`. `[I]` **"form 10 is form 0 with two extra trailing parameters"** (same `T_RECT` box + `RGBA` + `f3` data-field + `f4` flag + `f5` selector as form 0, +2). measured `f5∈{5,6}`, `f3∈{134,146}`, `f4∈{0,1}`, `f6`,`f7` extra; `model` reads `f5` as live metric selector `[I]`; **f3/f4/f5/f6/f7 NOT named; NOT proven; no hardware; no preview rendering; `[U]`.** `hwt.model.ExtendedTextBoxSlot` docstring is **internally inconsistent**: prose says "`f3..f5`…form 0 with two extra parameters" but `params` says "`f3` through `f7`, in order"; **measured = `f3..f7` (5 params)**, `SLOT_FORM_PARAMS=5`. 

### 1.5 Forms 0/1/2/3 recap (re-measured raw on 25 faces) `[P-struct]`

Docs `docs/SCENEGRAPH §3.7–3.10 §5 §10`, `hwt.model`, R1 all agree on schema; counts differ by corpus. **measured standalone / +nested**:

- **form 0 `T_TEXTBOX` → `f3`, firmware-rendered metric in box, explicit RGBA.** Schema `f1 T_RECT box; f2 T_RECT {r,g,b,a}; f3 varint data-field; f4 varint flag; f5 varint selector`. **measured 43/11** (docs-4-face say 7/BLACKRED; R1 says 43; +2 nested in `f7` = 45; R2 says 45 incl nested). `f4` flag measured `{1:29,0:11,2:3}` (docs say constant 1 `[U]`; R2-D-10); `f5` selector measured `{0,1,2,4,9,15,17,26,51,142,146,234,…}` (R2-D-16 scope); `f3` data field measured `{127,134,135,144,146,148,149,163,164,165}` (docs-4-face say `134,138,149,169`; R2-D-17); **colour `a`=255 always**; colour itself `[P]`, no tint.
- **form 1 `T_IMG` → `f4`, one static image at a point, no data binding.** `f1 len id; f2 T_PT`. **measured 94/24** (docs-4-face say 10; +4 nested `f7` = 98). 1×1 image = null/no-op `[P]`.
- **form 2 `T_GLYPHS` → `f5`, exactly one image `table[value]`, per-value glyph lookup.** `f1 len id` **repeated N∈{1,2,3,4,5,6,8,10,11,12,13,14}** (ascending value order, entries may repeat); `f2 T_PT`; `f3 varint data-field`. **measured 190/24** (docs-4-face say 26; +1 nested = 191). Rule `docs/SCENEGRAPH §6` `[P]`. 0-based `table[value]`. Glyph colour is in the image, **no tint field**. **Form-2 slots can sit in group 0** (`14e2n`,`14it`,`pixelated`,`something`; group-0 ordered list), and inside widgets; `model` `BackgroundGroup.ordered`.
- **form 3 `T_NUMBER` → `f6`, one glyph per decimal digit of a live value, 10-entry digit font.** `f1 len digit` ×10 (digits 0–9); `f2 len aux` repeated 0..2 (+present-empty); `f3 T_PT`; `f4 varint anchor` measured `{0:5,1:14,2:9}` `[U]` (docs say `0,0,0,2`; R2-D-13); `f5 varint selector` measured `{0,1,2,4,9,20,21,26}` (no data-field id in `T_NUMBER`; metric from widget type/`f5`, `[P-hw-in-repo §20.3/§20.6]`); `f6 len aux` present-empty-or-id (measured 25 present); `f7,f8 varint` extra pair (measured 22). **measured 28/9** (docs-4-face say 4/IA19E-only; R1 28; R2 28). Shape variants measured. No clear/no-clear interaction (§3.3).

### 1.6 Count reconciliation — `docs` vs `tools/slot_forms.py` vs `hwt.model`, vs `measured` (this corpus)

| form | **docs** (SCENEGRAPH §15.3/§5/§3.2 + REVERSED §4.1.1/§7.8) | **`tools/slot_forms.py`** | **`hwt.model`** (`FORM_*`, comments) | **measured raw (25)** | **R1/R2 measured** |
|---|---|---|---|---|---|
| **5** | **18 instances / 7 faces** (§15.3); says analogue hand; "constant f1"; negative-varint claims; §3.2 says f9 not f8 | **19 / 7** | `FORM_HAND=5`; **19 in 7**; `PARAMS=3`; **19/19**; negative `f4=-90/f5=90`,`f4=f5=-11`; **[I]** angle `[U]`; **but** pivot-constant & `yellowanalog`-negative claims not measured here | **19 / 7** (18 g1 + 1 widget); trailing `0,360,150/153/154/156`; negatives `-90,90`,`-11,-220`; pivot not constant; rect `{x,y,w,h}` `[I]` | R1 **19/7**; R2 n/a |
| **6** | §15.3 **3 / 1 (`paper`-only)**, `f1:len f2:len f3:var` `[U]`; **§3.2 confuses slot-form-6 `f9` with `T_GROUP.f9` "2 instances"**; §5 "there are six"; REVERSED §4.1.1/§7.8 **3 payload `f9`** | **8 / 5** | `FORM_QUAD_IMAGE=6`; **8 in 5**; `PARAMS=1`; **8/8**; bare-id correction; f3 `[U]`; quad `[I]` | **8 / 5** (3 g1 + 5 widget); f3 `{150,151,153,154,161,163}`→measured `{150,153,154,161,163}`; **separate `T_GROUP.f9`=2** | R1 **8/5** + `T_GROUP.f9`=2; R2 **8**; `watchfaces` form6 5 faces |
| **7** | REVERSED §4.1.1/§7.8 **6 / 1 (`14it`)**; payload `f10`; `f6=360`; **`f3` 4-tuple `{26,16,32,24}` (WRONG)**; "two spellings" `[I]`; `[U]` equivalence | **7 / 2** | `FORM_HAND_WIDE=7`; **7 in 2**; `PARAMS=5`; **7/7**; shares `HandSlot`; `f6,f7,f8`==`f4,f5,f6`; "**26 instances**" form5+form7; `[I]`/`[U]` | **7 standalone / 2 + 1 nested = 8 raw**; all widget-hosted; trailing `24,4,0,360,X`/`27,10,5,360,X`; **`f3` 2-pt**; pivot `{26,26}`/`{32,32}` | R1 **7/2**; R2 **7** + nested-in-`f7`; REVERSED outdated |
| **10** | §5 "there are six"→8 total; **3 / 3**; REVERSED §4.1.1/§7.8 **3/3**; form10 `[I]` `[U]` | **3 / 3** | `FORM_TEXTBOX_WIDE=10`; **3 in 3**; `PARAMS=5`; **3/3**; `[I]` form0+2; **docstring `f3..f5` vs `f3..f7` contradiction**; `f5` 5/6 `[I]`; `[U]` | **3 standalone / 3 + 2 nested = 5 raw**; `f1..f7`; `f3∈{134,146}`,`f4∈{0,1}`,`f5∈{5,6}`,`f6`,`f7`; colour `a=255`; **nested has `f8`** | R1 **3/3**; R2 **3** + nested `f8`; REVERSED `f8`-type {17,21}→ measured |

**Root causes of discrepancies (honest):**
1. **Old 4-face schema vs 25-face corpus.** `docs/SCENEGRAPH §1-14` written for `IA19E/BELOVED/BLACKRED/BIGCLOCK` says forms 0-3 only, counts 7/10/26/4 etc.; §15+ re-measures 25 faces; counts there are **on a 19-face subset** in §15.3 (§15 said "second corpus 21", measured 25).
2. **`docs/SCENEGRAPH §15.3` form-5 = 18/7** vs measured **19/7**: 18 in group 1 + 1 form-5 inside `turbocharged3`'s widget `f8`; `hwt.model` (19/7) and `slot_forms` (19/7, raw walk incl. widget children) are right.
3. **`docs/SCENEGRAPH §15.3` form-6 = 3/1 (`paper`-only)** + §3.2 **`T_GROUP.f9`=2** confusion: measured **slot-form-6 = 8/5** AND **`T_GROUP.f9`=2** are **different objects** (§2). `hwt.model` 8/5 correct.
4. **`REVERSED_ENGINEERED §4.1.1/§7.8` form-7 = 6/1** vs measured **7/2**: forgot `appeladlen`. `hwt` 7/2 correct. Its `f3`-4-tuple claim corrected (§1.2).
5. **form-10 = 3/3 everywhere**, but `hwt.model.ExtendedTextBoxSlot` docstring contradicts itself on `f3..f5` vs `f3..f7`; measured **f3..f7 (5)**; **nested-in-`f7` form-10 has extra `f8`**.
6. **`SLOT_FORM_PARAMS`** (`3,1,5,5`) is **arity-only**, `[P]`, not semantics; matches measured exactly one shape per payload field.
7. **`hwt` in THIS `workdir` checkout** accepts **17/25** byte-exact via `emit.parse_face`+`to_bytes` (rejects `T_WIDGET.f4` ×8 + `f8.f3`-twice ×1); raw `pb` round-trip **25/25**. **`docs/SCENEGRAPH §16`** describes a *separate* reverted shape-first implementation (25/25 parse, 20/25 exact; 16.4 reverted at 25/25/21/25; **no `OpaqueSlot`/`UnknownStructure` in this checkout**) and a `GROUP_EXTRA_KNOWN` opaque-preservation mechanism (§4). `tools/slot_forms.py` exists precisely because those faces can't `parse_face`.
8. **`docs/SCENEGRAPH §3.2`** references **`§15.3b` which does not exist**; `T_GROUP.f9` doc lives in `GROUP_EXTRA_KNOWN` + R1 §3.3, not §15.3b.

### 1.7 What is PROVEN-from-bytes vs NEEDS-HARDWARE (forms)

**PROVEN-CORPUS `[P-corpus]`:** existence, form codes, payload field numbers, wire types, arity (`SLOT_FORM_PARAMS`), one-shape-per-field, ordering, image-id rules, 10-byte negative varints + byte-identical re-emit, `T_SLOT.f1` label-only, no extra fields, no group-`f6`, nested-in-`f7`. **Angle/pivot/f3 honesty:** **only `f3` = 2-varint + `f4`-`f6`/`f4`-`f8` = varint are proven; angle mapping, `{x,y,w,h}`, pivot role, `360` sweep, `f3`-constant, `f3`=data-field, form-7==form-5, form-10==form-0+2, form-6 f3, every trailing param name = `[I]`/`[U]`.**
**NEEDS-HARDWARE:** angle→time mapping form5/7; `f4/f5/f6` semantics; pivot interpretation; form-7==form-5 rendering; form-6 semantics; form-10 semantics; whether hwt's arity-only checks match firmware strictness; `T_SLOT.f1` (repo hardware says not load-bearing `[P-hw-in-repo]`, **not re-verified**).

---

## 2. `T_GROUP.f9` — multi-image / animation block

### 2.1 Presence `[P-corpus, measured]`

**Exactly 2 instances**, both **`T_GROUP.f9` in group 0** (background), on the 25-face corpus: **`harry_2.1.1032`** (g0, no g0 slots; group-level `f4="002"`; order `0,3,1`) and **`paper_2.1.1`** (g0 + 1 slot; order `0,3,2,1`). Field `f9` (wire 2) **never appears in groups 1/2/3**; **not a slot form** — distinct from slot-form-6 payload `T_SLOT.f9`. R1: **`T_GROUP.f9`=2 (harry,paper,g0); `T_GROUP.f6`=0**. `docs/SCENEGRAPH §3.2` says "2 instances" + zeroed `f11..f17` tail; dangling `§15.3b`; `GROUP_EXTRA_KNOWN` says "15.3b". **`T_GROUP.f9` is not called "shadow"** in repo; task term.

### 2.2 Structure `[P-struct, measured raw]`

```
T_GROUP.f9 {                                  # inside T_GROUP (field 9, wire 2)
  f1 : varint                                 harry=0 ; paper=1            [P-struct; role U]
  f2 : varint  = 11                           both                         [P-struct; role U]
  f3 {                                        # multi-image element (glyph-table + extras)
    f1 : len image-id   repeated              harry 8 ids "003".."010" ; paper 6 ids "003".."008"
    f2 : msg T_PT {f1,f2}                     harry {0,63} ; paper {0,0}   [P-struct; role U]
    f3 : varint                               harry=10 ; paper=30          [P-struct; data-field-like; U]
    f4 : varint = 100                         both                         [P-struct; U]
    f5 : varint = 1                           both                         [P-struct; U]
    f6 : varint = 0                           both                         [P-struct; U]
    f7 : varint = 0                           both                         [P-struct; U]
    f8 : varint = 0                           both                         [P-struct; U]
  }
  f4 {                                        # keyframe / animation tail
    f11 : msg { f1 varint=0 ; f2 varint=0 }   both                         [P-struct; U]
    f12 : varint = 0                          both
    f13 : varint = 0                          both
    f14 : varint = 0                          both
    f15 : varint = 0                          both
    f16 : varint = 0                          both
    f17 : varint = 0                          both
  }
}
```

Raw samples (`hwt.protobuf.encode_node`): `harry` `4a560800100b1a3a…`, `paper` `4a4c0801100b1a30…`. f9 raw len measured 88 / 78.

The `f3` sub-message is **`T_GLYPHS`-shaped plus extras**: `f1` repeated ids (**multi-image**; N=8/N=6 here), `f2 T_PT`, `f3` data-field-like, plus `f4=100,f5=1,f6=0,f7=0,f8=0`. `f9.f3.f1` images are real corpus ids. **`f3.f2` = position** (`harry {0,63}`; `paper {0,0}`). No animation timing values inside `f3`.

### 2.3 `f11..f17` zeroed tail + keyframe interpretation `[P-struct]` + `[U]`

- `[P-corpus]` `f9.f4` always contains **`f11` message `{f1=0,f2=0}` + `f12=0,f13=0,f14=0,f15=0,f16=0,f17=0`**, all zeroed, on **2/2**. `f11` is a **2-varint message**, rest varints. `docs` calls `f11..f17` "7–8 zeroed parameters"; measured **7 fields** (f11..f17). 
- **Keyframe interpretation `[U]`, NEEDS-HARDWARE.** `docs/REVERSED_ENGINEERED §7.8-6` + `docs/WHAT_HAVE_I_DONE…§5`: **"looks like a keyframe block"**; **no animation is observed** in corpus, **no frame timing, no non-zero keyframe value, no second f9**, no renderer support, no hardware reading. Task calls the block **"multi-image/animation block"**; measured it is **multi-image + zeroed keyframe skeleton**, semantics unproven. `f9.f3.f1` multi-image *is* proven; animation *is not*.
- **Nothing names `f1,f2,f3,f4,f5,f6,f7,f8,f11,f12,…,f17`.**

### 2.4 Preservation `[P-corpus, measured]`

- `hwt.model.GROUP_EXTRA_KNOWN = frozenset({7, 9})`. `emit._parse_group` routes any **group-level `f7`/`f9`** into `Group.extra` as `(field_no, pb.encode_node(node))` — **exact original encoded bytes, never re-parsed, never normalised**; `emit._group_nodes` `_merge_extra` splices back **stable-sorted ascending by field number** (`docs/SCENEGRAPH §16.1 trap 1`); modelled nodes keep relative order; `emit.to_bytes` re-emits. **Unknown field numbers still refuse.** No interpretation. 
- **Measured raw round-trip 25/25** (`pb.serialize(pb.parse(scene))==scene`, container `serialize()==raw`). 
- **`T_GROUP.f9` end-to-end `emit` preservation measured**: pre-existing scratch + my reproduction → group bytes identical (`emit._parse_group`→`_group_nodes`), **2/2**. **Synthetic minimal scene with `f7`+`f9` + `_FORM…` widget → `emit.parse_face`→`to_bytes` == raw, `f9` bytes preserved, `f7` bytes preserved** (scratch).
- **BUT in THIS `workdir` checkout, `harry` & `paper` (both `f9` faces) also carry `T_WIDGET.f4` and `emit.parse_face` refuses `f8: unexpected field f4` before `f9` preservation can complete on the whole face** (§1.6.7). Preservation of `f9` itself is byte-exact; full-face typed `emit` on those two faces is blocked by an unrelated widget gap. **`docs/SCENEGRAPH §16`** records the reverted fuller implementation (`f9` preserved "byte-exact once reached", raw pb 25/25). `sg_dump --roundtrip` raw = OK on `harry`.
- **Caveat `[U]` (`docs/SCENEGRAPH §16.3a trap3`/`§16.4`):** preservation keeps bytes verbatim ⇒ **damage inside `f9`/`f7` is indistinguishable from a legitimate unknown field; cannot detect corruption inside opaque preserved bytes; cannot tell unknown-vs-corrupt.** 1,134 damaged probes re-emitted byte-identically in repo testing.

---

## 3. Compositing / translucency / layer order — what corpus shows; PROVEN-from-bytes vs NEEDS-HARDWARE

### 3.1 Image pixel format `[P-corpus, measured]`

`hwt.image`: image blob = `u32 magic (0x88882345 normal | 0xf5652345 horizontal-pair)` + `u16 w + u16 h` + **BGRA** run-length (escape `89 67 45 23 B G R A u32le-count`, `0x23456789` literal rule); decode → **RGBA**; pair stores w/2 elements duplicated 2×. **Per-pixel `a` byte exists on every pixel.** No per-layer opacity, no tint, no blend-mode, no shadow parameter **in scene**; `T_TEXTBOX.f2`/form-10 `f2` is explicit **RGBA `a`=255 measured always**; glyph colour is in the image. 

### 3.2 Per-pixel alpha — corpus `[P-corpus, measured]`; hardware `[P-hw-in-repo]`; rest `[U]`

**measured (`hwt.image.decode`, manual re-parse agree):** **1,586 image entries** total; **1,404 have ≥1 partial-alpha pixel**; `partial-alpha` pixels **1,195,603** of 6,556,205; 254 distinct partial `a`; opaque-only 121 / partial 1404 / binary 23 / all-transparent 38. **Every face (25/25) has partial-alpha entries.** Referenced images carrying partial alpha, by slot: **form1 ×63, form2 ×1251, form3 ×260, form5 ×19, form6 ×6, form7 ×7 refs** (R4 `compositing.py`; small-glyph split partial 1001 / binary 24 / opaque 78 / transparent 28). Entry-0 thumbnails too (`docs §20.4`).
- **4-face corpus difference:** `docs/SCENEGRAPH §20.1` says on the **4-face** corpus "every glyph … opaque-or-transparent"; **true for 4-face; measured NOT true for 25-face raw** (partial-alpha glyph images). **§20.1's literal claim "no corpus byte ever exercised this" is contradicted by raw bytes on `watchfaces/*.hwt`** — but see hardware caveat.
- **HARDWARE-RECORDED `[P-hw-in-repo]`, not re-verified, NO hardware here:** `docs/SCENEGRAPH §20.1` `probe_alpha`: 50%-alpha-red right half **darker** ⇒ **firmware honours per-pixel alpha for the background image**, composited over its own ground. `§20.4`: gallery thumbnail + JPEGs flatten against **black**, alpha-correct; **measured discrepancy** `(140,12,11)` vs sRGB `(127,0,0)` (blend colour-space `[U]`). 
- **UNKNOWN `[U]` / NEEDS-HARDWARE:** translucency on **widget bodies**; translucency on **glyph layers** (form1/2/3 + hand/quad images); **layer order with two overlapping translucent layers**; blend mode (`alpha_composite` assumed, not proven); whether **all** glyph images' partial alpha is honored like background; thumbnail colour mismatch. `docs/SCENEGRAPH §13.15/§20.5`, `REVERSED §7.8`. 

### 3.3 Corpus contains real overlapping translucent layers `[P-corpus, measured]`

Not merely "possible" — measured in bytes: 
- **group 0 ordered lists** up to **10 slots**; forms `[1,2,1,1,…]`, `[1,1]`, `[2]`, `(1,2)`, `harry` empty + `f4`; `14e2n` `form1 → form2 → form1…`; `14it` `form1,form2,form1,form1,form1`. 
- **Overlap + partial alpha in overlap** measured (R4 `overlap_alpha.py`/`both_partial.py`): `14e2n` layer pairs overlapping (e.g. `010×012`,`011×012`,`012×015`,`013×015`,`014×015`,`008×010/011/012/…`), partial-alpha pixels inside overlaps; `14it` `form2×form1` `008/009` heavy overlap `L3 partial 89.6%`, `034`; **both-partial** overlaps `008×010`,`008×011`,`008×012` (`both-partial=144/112`, `only-008-partial`…). So corpus **does** put translucent layers over translucent layers in **emission order**; **what firmware does pixel-wise = NEEDS-HARDWARE** (only repo probe named: "two overlapping translucent layers").

### 3.4 Ordered background layers (`bg ordered layers`) `[P-corpus, measured]`

- Group 0 = ordinary **ordered layer list**; not decoration-only; not only form-1. `hwt.model.BackgroundGroup.ordered: tuple[Slot,...]` is **the only stored sequence; `.layers` = derived form-1 subset; `all_slots()` = `ordered`.** `emit` preserves emission order; `_merge_extra` stable field sort (§2.4). **One authoritative ordered tuple** (`docs §16.2`). 
- Emission order measured; slot index `T_SLOT.f1` **independent** of emission order `[P-hw-in-repo f1 label]`. **4 faces put a form-2 glyph slot in group 0** (`14e2n`,`14it`,`pixelated`,`something`); `pixelated` g0 is **only** form-2; `something` g0 only form-2; `14e2n/14it` interleave. 
- Two background shapes: **BG-A** (group `f4=""`, full-panel slot) and **BG-B** (group `f4=<id>` panel + overlays; measured `f4` ids `002/003/004/010/016`; `BIGCLOCK` `"004"` in 4-face; `harry` f4-only no slots + `f9`). group-`f4` meaning `[I]` "an image for this group". 1×1 null image `[P]`.
- **`maker.preview` order** (`maker/preview.py`): paint **group-`f4` first, then `background.layers`** in list order; **uses `.layers` (form-1 subset), NOT `.ordered`**; BG-B comment records a real ordering bug; then groups in `face.groups()` **emission order**; widgets only in `annotate`. `docs/SCENEGRAPH §11.4`: **copy the order of the face you derive from** (don't force order).

### 3.5 Glyph layers `[P-corpus]` + `[U]`

form-1 static, **form-2 glyph `table[value]`**, **form-3 digit-font** images are separate **ordered layers**; `hwt` draws nothing; `maker.preview` alpha-composites glyph pixels in order (form2/form3 resolved; form-0/3 emitted as annotation only; **`_draw_slot` raises `PreviewError` for form5/6/7/10**). Glyph images may carry per-pixel alpha; **no tint; colour in image; no blending proven; hardware for glyph-layer translucency `[U]`.** `[P-hw-in-repo]` `T_SLOT.f1` label-only; `WIDGET_MIN_WIDTH`; clipping.

### 3.6 Group order 0,3,2,1 vs 0,1 `[P-corpus, measured]`

`T_GROUP.f1` id ∈{0,1,2,3}; `T_TOP` repeated groups in any order; **ascending-field-order rule applies to fields *within* a message, not group order.** `hwt.model`: `GROUP_BACKGROUND=0,TIME=1,DAY=2,WIDGETS=3`; `GROUP_ORDER_WIDGETS_FIRST=(0,3,2,1)`, `GROUP_ORDER_ASCENDING=(0,1,2,3)`; `Face.group_order`. **measured distribution (25):**
- `(0,3,2,1)` **×15**
- `(0,1)` **×6** (`beloved-IA19E` ×3, `jetbrains`, `something`, `yellowanalog`; = `GROUP_ORDER_ASCENDING` restricted to present groups; **BELOVED/BIGCLOCK ship 0,1 only** `[P]`; §11.8 groups 2/3 optional)
- `(0,3,1)` **×3** (`harry`,`turbocharged3`,`xiaomi`; no group 2)
- `(0,1,2,3)` **×1** (`crazy`, `GROUP_ORDER_ASCENDING`)
Totals: g0×25,g1×25,g2×16,g3×19; **85 groups**. `docs §11.4` says IA19E/BLACKRED `0,3,2,1`, BELOVED/BIGCLOCK `0,1`. **Task's "group order 0,3,2,1 vs 0,1" = `(0,3,2,1)` widgets-first (15×) vs `(0,1)` two-group faces (6×); plus `(0,3,1)`,`(0,1,2,3)`.** Whether firmware honors group order with overlaps `[U]`/NEEDS-HARDWARE; `maker.preview` honors emission order; repo says copy source order.

### 3.7 "no-clear 20px/digit" `[P-hw-in-repo]`, NOT from corpus bytes; NOT re-verified

`docs/SCENEGRAPH §19.1` (Band 6, 2026-10-04): form-0/widget box **not cleared before drawing**; stale pixels remain when value width shrinks (**"0 1 bug"/"6 7 bug"**; type-10 60px box, value 6774 → **677**); **20 px per digit** (firmware textbox font width; the only `maker/config.py` figure from device); **clipping** to box; **`WIDGET_MIN_WIDTH`** `{10:100,11:60,17:60,21:60}` measured 20px/digit `[P-hw-in-repo §19.2]`. **Nothing in the `.hwt` bytes encodes clear/no-clear or digit width**; `maker.preview` does **not** reproduce no-clear/stale-pixel or firmware text rendering (§3.8). `form-0`/`form-10` firmware-rendered metric inside box; `form-3` uses corpus digit fonts `[P]`. The `docs §4.3 item 7` reference is **historical**; current compositing status is §20.1/§20.5. **NEEDS-HARDWARE to re-verify on this build.**

### 3.8 Preview limits `[measured environment + repo docstrings]`

`maker/preview.py` header + code, verbatim intent: **"emulator, not the device"; "preview is evidence, not proof"; not proof of firmware compositing.** Corpus bytes it can prove: parses, ids resolve, on-panel, no digit collision, layout. **Cannot:** 
- **Not runnable in this environment** — `maker.preview` requires **Pillow**; **no `pip`; `PIL` not installed; `hwt` core is stdlib-only; `sg_dump` needs no third-party.** (`maker.background` imports PIL.) 
- **Firmware-supplied live values unknown:** form-0 drawn as outline+field id; **form-3 drawn as a digit-font specimen, not a value** ("unset metric is not zero"); **form-2 with no value at fake time → outline**; `maker` `FakeTime` subset; metric names `[U]`; `annotate=False` hides firmware widgets. 
- **`_draw_slot` raises `PreviewError` for form-5/6/7/10**; `T_GROUP.f7`/`f9` extras ignored for rendering; `T_GROUP.f4`+ordered; uses **`.layers` not `.ordered`**; background-`f4` first; 
- **Compositing not fully reproduced** (repo: corpus doesn't exercise translucent two-layer; §20.1 closes part; `preview` uses PIL `alpha_composite`); no-clear not reproduced; `annotate` widget frames are synthetic; 
- **`hwt.emit` typed model in THIS checkout rejects 8/25 faces** (§1.6.7); **`maker.preview` needs `emit`**; raw `sg_dump`/`pb` always available. 
- **`docs §20.4` gallery/thumbnail vs panel colour difference** `[P-hw-in-repo]`, cause `[U]`; **thumbnail not ground truth**; 126×238 entry-0.
- **`docs §14` reproducing + `sg_dump --annotate`.**

---

## 4. `T_GROUP.f7` — "shadow descriptor"? + `GROUP_EXTRA_KNOWN`; group `f2/f3/f4/f6` recap

### 4.1 What `T_GROUP.f7` actually is `[P-struct, measured]`

**No "shadow" anywhere in repo; no shadow semantic.** Task term "shadow descriptor" is not the repo's name. Repo: **`T_GROUP.f7` — a second widget descriptor** (`docs/SCENEGRAPH §15.2`, `R1`, `R2-D-15`, `GROUP_EXTRA_KNOWN`); `model.DescriptorWidget` is the *different* `T_WIDGET.f4` thing (not `T_GROUP.f7`). `[P-shape]`, **`[U]` meaning** (§15.2 reading `[I]`: rich `f8` vs terse `f7` declare-complication-let-firmware-render; `[U]` whether `f7`+`f8` address same complication / which wins).

**measured 38 instances in 8 faces, always group 3.** Faces +counts: `appeladlen`10, `clover`9, `watchdin`9, `14it`3, `floweyundertale`3, `harry`3, `prk5_odo`2, `superhb6`1, `paper`1. (appeladlen total 10.) 

Structure (raw; **not always** the flat `{f1,f3'',f4'',f5}` of §15.2/GROUP_EXTRA_KNOWN comment, R2-D-15):
- **base `f1` varint** contiguous from 0 per face (measured 0..9); 
- **`f3`** present; empty-string **or empty-message** `""`; **non-empty image ids measured `002,006,007,009,011`** (docs example `harry f3="002"`, `flowey/superhb6`); 
- **`f4`** present; `""`; **non-empty `007,008,012`**; 
- **`f5` varint code** from same vocabulary as `T_WIDGET.f8`; measured `{10,11,15,16,18,21,25,26,28,29,30,33,34,36}` (docs list); **not** `T_NUMBER.f5`/`T_TEXTBOX.f5` selector set; `T_WIDGET.f8` set is overlapping, neither contains other; 
- **optional repeated `f2` messages** (nested **`T_SLOT`s**): measured **32/38 simple (no `f2`); 4/38 one `f2`; 2/38 three `f2`** (`clover`); nested slots incl **form0×2, form1×4, form2×1, form7×1, form10×2**; **nested form-10 has extra `f8`** (§1.4); R2-D-15; 
- sample simple raw `3a 08 08 00 1a 00 22 00 28 0b`. 
- `hwt` **does not parse inside `f7`**; **not a `T_SLOT`**; group-level `f7`≠slot `f7`/form-7.

### 4.2 `GROUP_EXTRA_KNOWN` `[P-struct]`

`GROUP_EXTRA_KNOWN = frozenset({7, 9})`. **Only `T_GROUP.f7` + `T_GROUP.f9`.** `emit` preserves raw encoded bytes in `Group.extra`, `_merge_extra` stable field-order splice, unknown group fields refuse; **`T_GROUP.f6` is NOT here** (observed-but-structured slots are parsed; in fact f6 count=0); modelled fields still validated; **shape not value; damage inside opaque `[U]` (§2.4).** `docs §16`, R1 §4.4. `emit` name for `f7` preservation: no model class. **In THIS checkout, `f7` faces also trip `T_WIDGET.f4`/`f3`-twice gaps; f7 preservation byte-exact measured at group granularity + synthetic; full-face `emit` blocked unrelatedly** (§1.6.7, §2.4).

### 4.3 `T_GROUP` field recap `f1 f2 f3 f4 f6` `[P-corpus, measured; U meaning]`

| field | wire | measured | meaning |
|---|---|---|---|
| `f1` | 0 | 85/85; id ∈{0,1,2,3} | group id `[P]`; emission order separate (§3.6) |
| **`f2`** | 0 | **85/85 = `0`** | **reserved/always-0 `[P-struct];[U]` meaning; required** (`emit` requires `f1`+`f2`); `hwt.model.reserved_f2`; named `f2 reserved` |
| **`f3`** | 0 | **24 present; always `0`; absent 61; 10 faces** (not only IA19E/BELOVED; measured `crazy,flowey,jetbrains,ia19e,pixelated,something,xiaomi,beloved×3`) | `int\|None`; **`[U]` meaning; conditionally present; re-emitted** (4-face docs say only IA19E/BELOVED; 25-face contradicts) |
| **`f4`** | 2 len | **48 present / 37 absent; `""` 39 + ids `002,003,004,010,016`** (`004` BIGCLOCK; `002`…) | **`image_ref`; `str\|None`; `[I]` "an image for this group"; BG-A vs BG-B; `[U]`**; present-but-empty ≠ absent byte-for-byte `[P]`; **must emit `""`**; `WidgetGroup` `f4` default differs |
| **`f6`** | 2 | **0 occurrences** | group-level slot list **`T_SLOT`**; **never observed in corpus; `emit` raises**; **not in `GROUP_EXTRA_KNOWN`**; `[U]`; distinct from `T_WIDGET.f6`. (docs `§3.2` "refuted — observed" refers to **field presence** in 25-face `survey`, but raw count here = 0; R1 measured `T_GROUP.f6`=0.) |

Also `T_GROUP.f7`/`f9` above; `T_GROUP.f8` `T_WIDGET` repeated **group 3 only** (134); `f5` `T_SLOT` repeated (237; groups 0/1/2).

> **Docs-vs-measurement note `f6`:** `docs/SCENEGRAPH §3.2` marks `f6` "**REFUTED — observed**" citing §15.1; `§15.1` measures **`T_GROUP` scalar `f1,f2,f3,f4`** not `f6`, and the raw group-field census (R1 §3.3, this R4) measures **`T_GROUP.f6`=0**; `emit` refuses `f6`. The `f6` that *is* observed is `T_WIDGET.f6`. Honest reading: `T_GROUP.f6` **not observed; schema slot; refused.**

---

## 5. Honest provenance table + unrun hardware probes

### 5.1 PROVEN-from-bytes `[P-corpus]` (measured this run; no hardware)

- Corpus = 25 `.hwt`; scene protobuf; raw **round-trip 25/25**; container 25/25; `sg_dump` roundtrip.
- All slot schemas + arity (§1); counts + reconciliation (§1.6); form `f2`+payload map; 1-payload; ordering; image-id rules; no packed hands; **10-byte negative `uint64` + byte-exact re-emit**; `T_SLOT.f1` range 0..16 + independence; no `T_GROUP.f6`; 392 + 10-nested.
- `T_GROUP.f9` presence/structure/zeroed `f11..f17` + preservation (§2).
- `T_GROUP.f7` presence/structure/nested + `GROUP_EXTRA_KNOWN` + `_merge_extra` + group-field census (§4).
- Pixel format BGRA-RLE→RGBA; per-pixel alpha pervasive; `a=255` for form-0/form-10 colour; no tint; ordered `f4`+layers; ordered glyph layers; group orders (§3); both-partial overlaps present in bytes.
- `hwt` typed `emit` **17/25** this checkout; no `OpaqueSlot`; raw always.
- `maker.preview` **cannot run here** (no Pillow; no pip) (§3.8).

### 5.2 INFERRED `[I]`

- Hand = analogue hand; rect=dial box; pivot=pivot; `f5=360`=sweep; `f4`=start offset; form-7==form-5; form-7 f4/f5=shape; `f6/f3` data-field *possible*; form-6 `f2` `{x,y,w,h}`; form-6 `f3` *possible* data-field; form-10==form-0+2; `f5` selector; pivot/rect *readings*; **all otherwise unnamed**.
- `T_GROUP.f7` rich-vs-terse complication `[I]`; `f4="image for group"`; `f3` purpose; `f2` reserved.
- `T_GROUP.f9` "multi-image + keyframe skeleton"; animation `[I]`-named-not-proven; `f3` glyph-like.
- `maker.preview` ordering vs firmware; `alpha_composite`; preview BG order; group-order honoring.
- **"shadow descriptor"** term ↔ `T_GROUP.f7` mapping `[task-term]; no repo shadow.`

### 5.3 UNKNOWN `[U]`

- **Every** trailing param name in forms 5/6/7/10; `f3` pivot role; rect `{x,y,w,h}` for hand/quad (docs explicitly not-proved); `f3`-constant; `f3`/`f4…`=data-field; **angle→time mapping**; `f5=360` semantics proof; negative-angle semantics; `f4` flag values; 
- form-7==form-5 rendering; why two spellings; form-6 semantics; form-10 semantics; nested-in-`f7` handling by firmware; 
- `T_GROUP.f9` `f1,f2,f3.f*,f4.f*`, **`f11..f17` keyframe semantics, animation, timing**; 
- `T_GROUP.f7` **shadow** semantics; `f5` codes' rendering; `f3/f4` image roles; nested-slot role; `f7`+`f8` same complication; 
- `T_GROUP.f2` meaning; `f3` meaning; `f4` "image" proof; **`T_GROUP.f6`**; `T_WIDGET.f2/f3`; 
- **compositing**: widget-body translucency; **glyph-layer translucency**; **overlapping-translucent order**; blend mode/color-space; no-clear re-verify; **20px/digit proof** (hardware-recorded only); thumbnail colour; 
- data-field meanings (22/32 ids, `[U]` `1,5,7,8,15,17,20,21,26,51,146,234,127,135,144,148,163,164,165,150,153,154,156,161,…`); 
- `docs §20.1` "no corpus byte" claim **vs measured partial-alpha bytes**; 
- `[U]` unfixable: **damage inside opaque-preserved `f7/f9`**; unknown-vs-corrupt `[U]`.

### 5.4 HARDWARE-RECORDED-IN-REPO `[P-hw-in-repo]`, **NOT re-verified (no hardware here)**

From `docs/SCENEGRAPH §19/§20`, `REVERSED §…`, `maker`: per-pixel alpha honoured (background, `probe_alpha`); `T_SLOT.f1` not load-bearing (`probe_slotindex`); **`T_WIDGET.f5` = metric selector; type-code not `[P-hw-in-repo §20.3/§20.6]`; six named metrics; 18 type codes meaning `[U]`**; no-clear + **20px/digit + clipping** (§19.1); `WIDGET_MIN_WIDTH`; weather `--`; heart-rate colour; gallery alpha + thumbnail discrepancy `(140,12,11)`; `[hashCode/ability]`. **We did not run any of it.**

### 5.5 Unrun hardware probes (**NEEDS-HARDWARE**, none run; repo names some; no hardware in task)

Repo probes already in-tree (`tools/make_probes.py`, `docs §19.4/§20`) — **not run here**: `probe_widgets`, `probe_alpha`, `probe_slotindex`, `probe D` (metric), §15.3 analogue-face angle test. **Additional probes needed to close R4 unknowns:**
1. **Form-5 angle→time + pivot + rect:** build analogue face; read hands at known time; vary `f4/f5/f6`, `f3`, `f2`; negative-angle cases (`-90,90`,`-11,-220`); **form-7==form-5 side-by-side**, both at known time. *(REVERSED §7.8; `[U]`.)*
2. **Form-6 rendering:** form-6 slot vs form-1; `f2` quad semantics; `f3` role; which groups; translucent image. *(3→8 corpus; `[U]`.)*
3. **Form-10 rendering:** form-10 vs form-0; `f3..f7` meanings; `f5=5/6`; colour; width; no-clear interaction; nested-in-`f7`. *(3/3; `[U]`.)*
4. **`T_GROUP.f9`:** multi-image cycling; **`f11..f17` keyframe** values non-zero; `f4` tail; `f3.f*`; `f1/f2`; animation timing; rendering; `f9`+slots. *(2/2 zeroed; `[U]`.)*
5. **`T_GROUP.f7` ("shadow"?):** what firmware renders; `f5` code; `f3/f4` images; nested slots; `f7`+`f8` conflict; **shadow semantics if any.** *(38/8; `[U]`.)*
6. **Compositing:** **two overlapping translucent layers** (order + blend); **glyph-layer** translucency; **widget-body** translucency; blend space; `a` handling on non-background; ordered-bg `ordered` incl. form2 vs preview `.layers`; **no-clear/stale-pixel + 20px/digit re-verify**; form0/form10 colour `a<255`. *(§20.1 only background; `[U]`.)*
7. **Group order `(0,3,2,1)/(0,1,2,3)/(0,3,1)/(0,1)`** rendering conflict; slot-index vs emission. 
8. **`hwt.emit` strictness vs firmware** on 8 rejected faces + opaque `f7/f9` damage.

---

## 6. `hwt` code facts (this checkout, verified read-only)

- `SLOT_FORM_PAYLOAD`, `SLOT_FORM_PARAMS`, `FORM_*`, `GROUP_EXTRA_KNOWN`, `GROUP_ORDER_*`, `BackgroundGroup.ordered`, `_merge_extra`, `_check_params`, `_body_forms`, `_FORM_OF_BODY`, `_parse_hand/_parse_quad_image/_parse_extended_textbox`, `_read_varints`, `_read_point/_read_quad`, `_read_image_id`, `pb.read_varint/write_varint`, `is_printable`, `try_parse`, `MAX_VARINT_BYTES`, printable-ASCII heuristic, `hwt.image`, `container`. `emit.parse_face==from_bytes`; `emit.to_bytes`. 
- `_varint` refuses negative; reads unsigned; negative re-emitted as `2^64-k`. `_read_varint` no signed conversion. `protobuf.write_varint` non-negative only. **Non-minimal varints rejected** `[docs §16.3a]`.
- `emit` group `f6` refuse; `GROUP_EXTRA_KNOWN`; `_FORM_OF_BODY`; `DescriptorWidget`=`T_WIDGET.f4` (≠ `T_GROUP.f7`). 
- **No `OpaqueSlot`/`UnknownStructure`/`shape-first` in this checkout** (docs describe reverted attempt). `docs/SCENEGRAPH §3.3` `f2=0,1,2,3` outdated; `sg_dump SLOT_FORMS` 0-3 only; `slot_forms` docstring stale; `docs §3.2 §15.3b` dangling; `REVERSED §4.1.1` form7 `f3`-4-tuple wrong; `REVERSED §7.8` form7-count outdated; `docs §15.3` form5/form6 counts outdated; `model` form10 docstring contradiction; `model` hand negative/pivot claims **not measured on this corpus** (measured on a different snapshot); `docs §20.1` glyph-opaque-or-transparent vs measured partial-alpha; `docs §3.2 f6 refuted` vs measured `T_GROUP.f6`=0. All flagged, not "fixed" (read-only).

---

## 7. Bottom line

Slot-form schemas are **fully byte-pinned**; forms 5/6/7/10 are **structurally proven, semantically almost entirely `[I]`/`[U]`**; `SLOT_FORM_PARAMS` is arity-only; `T_GROUP.f9` is a **multi-image + zeroed keyframe skeleton** preserved raw; `T_GROUP.f7` is a **second widget descriptor** (not "shadow") preserved raw; **per-pixel alpha is pervasive in bytes; only background-image alpha honoring is hardware-recorded; translucent glyph/widget/overlap order, hand angle mapping, f9 animation, f7 semantics, no-clear/20px, and form6/form10 rendering need hardware.** Counts reconciled in §1.6; scratch + scripts in `/tmp/opencode/R4`; **nothing in `workdir/` modified.**
