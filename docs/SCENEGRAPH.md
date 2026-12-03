# Scene-graph schema specification -- HUAWEI Band 6 `.hwt`

Target: a later engineer writes an **emitter** that builds a scene graph from scratch.
Sections 1–14 are derived from the bytes of **four** real faces in `reference/samples/`.

> ## ⚠ Sections 15 and 16 supersede parts of 1–14
>
> A later corpus of **25** faces (`watchfaces/`, 19 further vendor faces) refuted seven
> claims made below. Section 15.1 lists which:
>
> | Refuted below | Corrected in |
> |---|---|
> | Slot form codes are `0,1,2,3` (§5) — **5 and 6 exist** | §15.3 |
> | Widget type codes are `10,11,17,21` (§3.4, §9.1) — **18 codes** | §15.4 |
> | 12 distinct data fields (§8) — **22** | §15.5 |
> | Background group holds only form-1 slots (§10.1) — **4 faces put a glyph slot there** | §15.3 |
> | `T_GROUP.f6` never observed (§3.2) — **observed** | §15.1 |
> | `T_WIDGET.f7` always present and empty (§3.4) — **6 faces omit it** | §16.2 |
> | Fields 52–73 and 134–169 may be disjoint namespaces (§8.3, §13 #4) — **one namespace** | §15.5 |
>
> **Sections 19–20 are hardware readings from a Band 6 and supersede three more claims.**
> They are the only evidence in this document that came off a device rather than out of a
> file, and each one refuted something this document asserted:
>
> | Refuted below | Measured on the band | Corrected in |
> |---|---|---|
> | §9.2 "the pair `(f8.f8, f5)` **is** the metric selector" | 18 type codes, `f5` held at 0 → **all 18 rendered the same metric**; and 10 selectors at one type code → **ten different metrics** | **§20.6** |
> | §13 #8 `T_SLOT.f1` may be load-bearing | indices written 5, 3, 1, 0 → all four digits rendered | **§20.2** |
> | §4.3 #7 compositing never exercised | 50% alpha red renders **darker** than opaque — alpha is honoured | **§20.1** |
>
> A fourth claim was corrected rather than refuted: §19.2's widget box minimums, which came
> from `BLACKRED`'s geometry and were wrong.
>
> Refuted claims are also marked **in place** with a `⚠ REFUTED` note, so reading a
> section top-down cannot miss it. What **survived** the larger corpus: the container
> layout, the image codec, entry 0 being a real thumbnail, wire types being `0`/`2` only,
> and ascending field order — see §15.1.

## How to read this document

Every claim carries an evidence tag:

| Tag | Meaning |
|---|---|
| **[P]** | **Proved.** Directly readable from the bytes, or confirmed by decoding image pixels / the vendor preview. Reproducible with `analysis/sg_dump.py`. |
| **[I]** | **Inference.** Consistent with every observation, but not uniquely determined by them. The supporting evidence and the competing reading are both stated. |
| **[U]** | **Unknown.** Recorded faithfully; no meaning asserted. |

Evidence is cited as `face / group f1=N / <container> / <field>`, e.g.
`IA19E / group f1=3 / f8 idx=2 / f6 idx=0 / f6.f5 = 9`.

Face shorthand used throughout:

| Shorthand | File | Title (from `description.xml`) | Index entries | Addressable images | Scene graph |
|---|---|---|---|---|---|
| `IA19E` | `ia19e-623876-e4fe678a13.hwt` | "Info Active" | 93 | 92 | 1160 B |
| `BELOVED` | `beloved-IA19E-FULL.hwt` | "Info Active" (derived build) | 104 | 103 | 274 B |
| `BLACKRED` | `blackred.hwt` | "Reds" | 22 | 21 | 697 B |
| `BIGCLOCK` | `BigClock.hwt` | "BigClock" | 34 | 33 | 368 B |

The two image columns differ by one because index entry 0 is the gallery thumbnail, which
is real but outside the addressable id space. Section 4 explains why conflating them is an
easy way to build a face that is right in bytes and wrong in behaviour.

---

## 1. Verification status

The parser in `analysis/sg_dump.py` was checked against every face:

| Face | Scene graph re-serialised byte-identically | Header arithmetic | Index contiguous, ends at `binlen` |
|---|---|---|---|
| `IA19E` | **OK** (1160 B) | OK | OK |
| `BELOVED` | **OK** (274 B) | OK | OK |
| `BLACKRED` | **OK** (697 B) | OK | OK |
| `BIGCLOCK` | **OK** (368 B) | OK | OK |

No face failed. Reproduce with:

```
python3 analysis/sg_dump.py reference/samples/<face>.hwt --roundtrip --check-index
```

The re-serialiser is a pure byte round-trip: it preserves field order, varint
encodings, and **present-but-zero-length** length-delimited fields. It does not
canonicalise, because the loader was written against these exact bytes.
Verify with:

```
for f in reference/samples/*.hwt; do python3 analysis/sg_dump.py "$f" --roundtrip --check-index; done
```

Additional invariants confirmed on all four faces **[P]**:

* `16 + xmllen + indexlen + binlen == len(com.huawei.watchface)`
* `index[i].offset + index[i].size == index[i+1].offset` for all `i < N-1` — **including
  `i = 0`**, where entry 0's span really does end where image 1 begins because entry 0 is a
  real thumbnail (section 4)
* `index[N-1].offset + index[N-1].size == binlen`
* `header.pad == 0` (fourth `u32`, never observed non-zero)

**A builder with no thumbnail to put in entry 0 must still satisfy the `i = 0` case.** The
only pair that both names no span and keeps the chain is one whose offset equals entry 1's,
so `(0, 0)`. Writing the corpus's offset `8` with size `0` satisfies *neither*: the entry
claims to end at byte 8 while image 1 sits at byte 0.

**Python 3.14 / LP64 note [P].** The header must be read as
`struct.unpack('<2H3L', raw[:16])`. The prefix-less form `2H3L` raises on
3.14 because native mode aligns `L` to 8 bytes. All four faces parse with the
explicit `<`.

---

## 2. Corrections to previously recorded facts

These contradict `PLAN.md` and the IA19E handoff notes. The bytes win.

| # | Previously recorded | Actual | Evidence |
|---|---|---|---|
| 1 | "`blackred` group `f1=0` holds **two** positioned background layers" | **`BLACKRED` group `f1=0` holds exactly ONE layer** (one `f5` slot, 25 B total group message). It is **`BIGCLOCK`** that has two: `BIGCLOCK / g0` has `f4 = "004"` at group level *plus* `f5` idx 0 (1x1 image at 0,0) and `f5` idx 1 (5x5 image at 96,183). | raw hex of `BLACKRED / g0` is 25 B: `08 00 10 00 22 00 2a 11 ...` = exactly one `f5` |
| 2 | "BigClock draws its colon via a slot whose payload is `f4=[image id]`" | The payload is a **message** `{ f1 = "008", f2 = {f1=13, f2=63} }`, not a repeated field. | `BIGCLOCK / g1 / f5 idx=1` |
| 3 | Glyph list is a per-value lookup, indexing convention unstated | Indexing is **0-based by the field's value**: `table[value]`. Proved on all four faces (section 6). | section 6 |
| 4 | Field 52 has 7 glyphs (MON-SUN) | Field 52 has **8** entries: `[MON, MON, TUE, WED, THU, FRI, SAT, SUN]`. Day-of-week is **1-based** (`1=MON .. 7=SUN`); index 0 is filler. | `IA19E / g2 / f5 idx=0`, see section 6.2 |
| 5 | Fields 70 and 71 undocumented | They are **day-of-month tens** (4 glyphs, 0-3) and **day-of-month ones** (10 glyphs, 0-9). | `IA19E / g2 / f5 idx=1,2`, see section 8 |
| 6 | The `f4` single-image slot form is a `BigClock`-only discovery | It is used by **all four** faces for the background and for static decoration (the "%" glyph, the colon). | section 10.2 |
| 7 | Data field ids only exist on the glyph-list form | They exist on the text-box form too, at the **same field number 3** in the payload message. Whether they share the same numeric namespace is an inference (section 8). | `BLACKRED / g2 / f5 idx=0..2 / f3.f3` |
| 8 | Widget `f8` inner structure is IA19E-specific | There are **two structurally different widget bodies** (form A text-box, form D number) and the `f8.f8` widget type code is **shared across faces**. | section 9 |
| 9 | Widget `f8.f5` assumed to be a box in all faces | `IA19E` widget containers carry `f5 = {x,y,w,h}`; **`BLACKRED` widget containers have no `f5` at all**. | `BLACKRED / g3 / f8 idx=0..3` |
| 10 | `blackred`'s hours-ones glyph widths are "44/53/55/55/60/64/56/66/64/48, all 108 px tall" | Correct in substance, but the list is shifted by one: it is ids `"004"`..`"013"` (indices 3..12), not the slot's actual table. `BLACKRED / g1 / f5 idx=0` lists ids `"003"`..`"012"` = indices 2..11, widths **68/44/53/55/55/60/64/56/66/64**, all 108 px tall. The leading glyph is the widest (68), which is what makes the font look "variable". | `BLACKRED / g1 / f5 idx=0`; widths decoded from the blob |

---

## 3. Message-type catalogue

The scene graph is a **protocol-buffer message**. It is *not* XML despite the
field name `xmllen` in the header.

Wire types used: `0` (varint) and `2` (length-delimited) only. No `1`, `5`, or
group wire types occur in any of the four faces. **[P]**

**Field ordering [P].** Every message in all four faces writes its fields in
**ascending field-number order**. Groups (`f1`) are emitted first, then the
top-level `f2` title, then the top-level `f3` theme id. An emitter may rely on
this.

### 3.1 `T_TOP` -- the scene-graph root

| Field | Wire | Type | Meaning | Evidence |
|---|---|---|---|---|
| `f1` | 2 | `T_GROUP`, **repeated** | One group. Emitted in ascending id order in `BELOVED`/`BIGCLOCK` (`0, 1`) but as `0, 3, 2, 1` in `IA19E`/`BLACKRED`. Any subset is accepted by the loader -- `BELOVED` and `BIGCLOCK` ship with only groups 0 and 1. **[P]** | all four |
| `f2` | 2 | `string` | Face title. | `"Info Active"`, `"Reds"`, `"BigClock"` |
| `f3` | 2 | `string` | Theme / font-pack id. | `"IA19E"`, `"Reds"`, `"BigClock"` |

Group **emission order is not sorted by id** -- `IA19E` and `BLACKRED` both emit
`0, 3, 2, 1`. Reproduce that order if you want byte-identical output. **[P]**

Group message byte sizes (the `f1` payload length):

| Face | g0 | g1 | g2 | g3 |
|---|---|---|---|---|
| `IA19E` | 27 | 329 | 166 | 607 |
| `BELOVED` | 27 | 222 | - | - |
| `BLACKRED` | 25 | 329 | 122 | 199 |
| `BIGCLOCK` | 48 | 295 | - | - |

### 3.2 `T_GROUP`

| Field | Wire | Type | Meaning | Observed values |
|---|---|---|---|---|
| `f1` | 0 | varint | Group id | `0`, `1`, `2`, `3` |
| `f2` | 0 | varint | Always `0`. Purpose unknown. **[U]** | `0` in all 12 groups across 4 faces |
| `f3` | 0 | varint | Always `0`, and **only present** in `IA19E` and `BELOVED`. **[U]** | `0`; **absent** in all `BLACKRED`/`BIGCLOCK` groups |
| `f4` | 2 | `string` | Optional group-level image id. Present-but-empty in most groups; `BIGCLOCK / g0` sets `f4 = "004"` (the real background). See section 10.1. **[P]** | `<empty>`, or `"004"` |
| `f5` | 2 | `T_SLOT`, repeated | Time / static slots. Only in groups 0, 1, 2. | see section 7 |
| `f6` | 2 | `T_SLOT`, repeated | ~~**Never observed.**~~ **[U]** ⚠ **REFUTED — observed.** See §15.1 | 25-face corpus |
| `f7` | 2 | -- | **⚠ NOT IN THE 4-FACE SCHEMA.** A second widget descriptor; 38 instances, 8 faces. §15.2 | see §15.2 |
| `f8` | 2 | `T_WIDGET`, repeated | Data widgets. Only in group 3. | see section 7 |
| `f9` | 2 | -- | **⚠ NOT IN THE 4-FACE SCHEMA.** A multi-image element with a zeroed `f11..f17` tail. §15.3b | 2 instances |

Groups observed, by id **[P]**:

| `f1` | `IA19E` | `BELOVED` | `BLACKRED` | `BIGCLOCK` |
|---|---|---|---|---|
| 0 background | yes | yes | yes | yes |
| 1 time | yes | yes | yes | yes |
| 2 day / text | yes | - | yes | - |
| 3 data widgets | yes | - | yes | - |

**`BIGCLOCK` and `BELOVED` ship with only groups 0 and 1.** Groups 2 and 3 are
optional. **[P]**

### 3.3 `T_SLOT` -- one positioned element

The same message type is used as `f5` inside a group and as `f6` inside a
widget container.

| Field | Wire | Type | Meaning |
|---|---|---|---|
| `f1` | 0 | varint | Slot index within its container. **[P]** Observed 0..7; a pure label -- the loader is not observed to depend on it, but every face numbers slots contiguously from 0 in emission order, so do the same. **[I]** |
| `f2` | 0 | varint | **Form code** -- selects which payload field is present. Values `0`, `1`, `2`, `3`; see section 5. **[P]** |
| `f3` | 2 | `T_TEXTBOX` | Payload when `f2 = 0`. **[P]** |
| `f4` | 2 | `T_IMG` | Payload when `f2 = 1`. **[P]** |
| `f5` | 2 | `T_GLYPHS` | Payload when `f2 = 2`. **[P]** |
| `f6` | 2 | `T_NUMBER` | Payload when `f2 = 3`. **[P]** |

Exactly one payload field is present per slot. **[P]**

### 3.4 `T_WIDGET` -- the `f8` container inside group 3

| Field | Wire | Type | Meaning | Evidence |
|---|---|---|---|---|
| `f1` | 0 | varint | Container index. Contiguous from 0 in emission order. | `IA19E` 0..4, `BLACKRED` 0..3 |
| `f2` | 0 | varint | Always `0`. **[U]** | 9 containers, 2 faces |
| `f3` | 0 | varint | **Never observed.** **[U]** | -- |
| `f4` | 2 | -- | **Never observed.** **[U]** | -- |
| `f5` | 2 | `T_RECT` | Container box `{x, y, w, h}`. Present in all 5 `IA19E` containers; **absent in all 4 `BLACKRED` containers**. | `IA19E / g3 / f8 idx=0..4 / f5`; `BLACKRED / g3 / f8 idx=0..3` |
| `f6` | 2 | `T_SLOT`, repeated | Child slots. 1..3 per container. | `IA19E / g3 / f8 idx=2` has 3 |
| `f7` | 2 | `string` | ~~**Always present and always empty** (zero length).~~ ⚠ **REFUTED.** That describes 9/9 containers in 4 faces; **6 vendor faces write containers without `f7` entirely.** Absent and present-but-empty are different byte sequences and only one round-trips, so it must stay `str \| None`. §16.2 | 9/9 in 4 faces; **omitted in 6 vendor faces** |
| `f8` | 0 | varint | **Widget type code.** ~~Values `10`, `11`, `17`, `21`~~ ⚠ **REFUTED — there are 18:** `1, 2, 8, 10, 11, 12, 15, 16, 17, 18, 21, 24, 25, 26, 28, 29, 30, 36`. The four documented are simply the four most common, which is how 4 faces make them look like an enumeration. §15.4 | 25-face corpus |

### 3.5 `T_PT` -- a position `{x, y}`

Two varints. **[P]** Appears as `f2` in `T_IMG`/`T_GLYPHS` and as `f3` in
`T_NUMBER`. Always exactly `f1`, `f2`.

"Exactly f1, f2" is a claim about the **field numbers**, not only about how many there
are, and a strict parser must check both. `{f1, f1}` has the right arity and the right
wire types: it parses, re-serialises byte-identically, and yields a model that re-emits to
those same bytes -- so a face built from it round-trips perfectly while describing a
position the firmware would never read. `{f2, f1}` is the same failure reordered. An
emitter that validates only the count cannot tell any of these apart from a valid point.

### 3.6 `T_RECT` -- a 4-tuple

Four varints `f1..f4`. **[P]** Used with two different meanings:

* inside `T_WIDGET.f5` and `T_TEXTBOX.f1` -- `{x, y, w, h}` (see section 10.5)
* inside `T_TEXTBOX.f2` -- `{r, g, b, a}` (see section 10.5)

### 3.7 `T_IMG` -- single static image (slot form 1)

| Field | Wire | Type | Meaning |
|---|---|---|---|
| `f1` | 2 | `string` | Image id, 3 ASCII digits, 1-based (section 4) |
| `f2` | 2 | `T_PT` | Top-left position |

Evidence: `IA19E / g0 / f5 idx=0`, `IA19E / g3 / f8 idx=2 / f6 idx=1` (the "%"),
`BLACKRED / g0 / f5 idx=0`, `BIGCLOCK / g0 / f5 idx=0,1`,
`BIGCLOCK / g1 / f5 idx=1,3,5,7` (four copies of the colon).

### 3.8 `T_GLYPHS` -- per-value glyph lookup (slot form 2)

| Field | Wire | Type | Meaning |
|---|---|---|---|
| `f1` | 2 | `string`, **repeated** | The glyph table. One entry per distinct field value, in **ascending value order**. |
| `f2` | 2 | `T_PT` | Top-left position of the selected glyph |
| `f3` | 0 | varint | **Data field id** |

Exactly one glyph is drawn, chosen by `table[value]`. Section 6 proves this.

Entries are **unpacked** repeated fields (`0x0a len id`), not a packed
varint run. **[P]**

Evidence: every time slot in all four faces; plus `IA19E / g3 / f8 idx=3 / f6 idx=0`
(field 53), `IA19E / g3 / f8 idx=4 / f6 idx=0` (field 73), `IA19E / g3 / f8 idx=2 / f6 idx=2` (field 54).

### 3.9 `T_NUMBER` -- multi-digit number (slot form 3)

| Field | Wire | Type | Meaning | Observations |
|---|---|---|---|---|
| `f1` | 2 | `string`, repeated | **Digit font** -- one glyph per digit character. | 10 entries in all 4 instances |
| `f2` | 2 | `string` | Auxiliary glyph. Empty in 2 of 4. | `<empty>`, `"049"`, `<empty>`, `"092"` |
| `f3` | 2 | `T_PT` | Position. | `(70,182)`, `(70,219)`, `(71,259)`, `(134,313)` |
| `f4` | 0 | varint | Unknown; the only field that differs between the one anomalous instance and the other three. | `0`, `0`, `0`, `2` |
| `f5` | 0 | varint | Pairs 1:1 with the container's widget type `f8.f8`. See section 9.2. | `0`, `2`, `9`, `4` |
| `f6` | 2 | `string` | Auxiliary glyph. Present in 1 of 4. | `<empty>`, `<empty>`, `<empty>`, `"092"` |

**There is no explicit data-field id anywhere in `T_NUMBER`.** See section 9.2
for how the metric is selected.

Only `IA19E` uses this form: `IA19E / g3 / f8 idx=0,1,2 / f6 idx=0` and
`IA19E / g3 / f8 idx=4 / f6 idx=1`.

### 3.10 `T_TEXTBOX` -- metric text box (slot form 0)

| Field | Wire | Type | Meaning | Observations |
|---|---|---|---|---|
| `f1` | 2 | `T_RECT` | Box `{x, y, w, h}` | 7 instances |
| `f2` | 2 | `T_RECT` | Colour `{r, g, b, a}` | 7 instances |
| `f3` | 0 | varint | **Data field id** | `134` x4, `138`, `149`, `169` |
| `f4` | 0 | varint | Constant `1` in all 7 `BLACKRED` instances. **[U]** | `1` |
| `f5` | 0 | varint | Selector; in the four `f8`-hosted instances it pairs with the widget type exactly as `T_NUMBER.f5` does (section 9.2). | `0`, `9`, `2`, `4` (widget-hosted); `17`, `232`, `231` (group-2) |

Only `BLACKRED` uses this form: `BLACKRED / g3 / f8 idx=0..3 / f6 idx=0` and
`BLACKRED / g2 / f5 idx=0..2`.

---

## 4. Image references

Image ids in the scene graph are **3-character ASCII decimal strings**, and they
are **1-based**: `id "093"` -> index 92. **[P]**

Proof **[P]**: in each face the maximum referenced id equals the number of *index entries*
exactly, and no face references `"000"` or a 4-digit id.

| Face | index entries | id range referenced | max id == entry count |
|---|---|---|---|
| `IA19E` | 93 | `"002"`..`"093"` | yes |
| `BELOVED` | 104 | `"094"`..`"104"` | yes |
| `BLACKRED` | 22 | `"002"`..`"022"` | yes |
| `BIGCLOCK` | 34 | `"002"`..`"034"` | yes |

**The column is the *proof*, not a rule an emitter must satisfy.** Two different counts are
in play and conflating them is an easy way to build a face that is right in bytes and wrong
in behaviour:

* **index entries** includes entry 0, the thumbnail. `IA19E` has 93 entries, blobs 0..92.
* **addressable images** excludes it. `IA19E` has 92 of those, blobs 1..92.

Since ids are 1-based, `n` addressable images have legal ids `"002" .. "n+1"` -- so an upper
bound on a maker's table is `n + 1`, **not** `n`. The four samples happen to satisfy
`max_id == index entry count` because every image they contain is referenced; a builder that
appends ten digits and references four is correct, not broken. `hwt.container.image_index`
is where that arithmetic lives, in one place, because `maker/build.py` and the preview
resolver previously each had their own answer and disagreed about `"001"`.

**Index entry 0 is a real image -- the gallery thumbnail -- outside the id space [P].**

This corrects an earlier version of this section, which said entry 0's blob bytes are "the
header + scene graph + index themselves, not an image" and that "reinterpreting them as an
image header gives a nonsense `126x238`". **The bytes are an image and the dimensions are
not nonsense.** Measured across all four faces, `blob[8 : 8+size]` decodes as:

| Face | `(offset, size)` | decoded | magic | `min_run` | ends where entry 1 begins |
|---|---|---|---|---|---|
| `IA19E` | `(8, 20692)` | 126x238 | `0xf5652345` (pair) | 2 | yes |
| `BELOVED` | `(8, 20692)` | 126x238 | `0xf5652345` (pair) | 2 | yes |
| `BLACKRED` | `(8, 36184)` | 126x238 | `0xf5652345` (pair) | 4 | yes |
| `BIGCLOCK` | `(8, 31348)` | 126x238 | `0xf5652345` (pair) | 4 | yes |

It re-encodes byte-identically in all four. Rendered, it is the face's gallery thumbnail:
`IA19E`'s shows that face's live `10:08` layout at 35.7% coverage and `BigClock`'s is a
different design, so it is per-face and not a fixed asset. **`PLAN.md` correction 1 and
`hwt/container.py`'s `Entry` docstring carry this; the earlier claim here contradicted
both and them in turn.**

The original notes' "spans the header + scene graph + index" is separately refuted by the
arithmetic: `8 + 20692 = 20700`, which is not `bin_start` in any face (1920, 1122, 889,
656), and the derived `BELOVED` still carries `IA19E`'s 20692 despite its own `bin_start`
of 1122.

**It is unaddressable rather than unused, and that is the property an emitter needs.**
Scene-graph ids are 1-based and count from index 1, so the lowest id in any face is `"002"`
and no face contains `"001"`. So a tool must still special-case index 0 -- but because the
id space skips it, not because it is not an image. Concretely, for `n` addressable images
the legal ids are `"002" .. "n+1"`, and `hwt.container.image_index` refuses anything lower.

**What is still [U]:** why slot zero is unreachable. Whether the firmware reserves it for
this thumbnail and declines to draw it, or slot zero is a legacy resource the format has
outgrown, cannot be settled from four files. Both readings produce identical bytes and
neither changes a build. See `PLAN.md`, "Unresolved, recorded rather than fixed".

Spot checks that the 1-based mapping is right **[P]** (dimensions decoded from
the blob):

| Reference | id | index | decoded size | expected |
|---|---|---|---|---|
| `IA19E / g0 / f5 idx=0 / f4.f1` | `"093"` | 92 | 194x368 | full-screen background |
| `BELOVED / g0 / f5 idx=0 / f4.f1` | `"094"` | 93 | 194x368 | full-screen background |
| `BLACKRED / g0 / f5 idx=0 / f4.f1` | `"002"` | 1 | 194x368 | full-screen background |
| `BIGCLOCK / g0 / f4` | `"004"` | 3 | 194x368 | full-screen background |
| `BIGCLOCK / g1 / f5 idx=1 / f4.f1` | `"008"` | 7 | 104x141 | colon |
| `IA19E / g1 / f5 idx=0` | `"002"`..`"004"` | 1..3 | 55x66 | large digits |

**1x1 images are used as null/no-op references [P]**:
`BIGCLOCK / g0 / f5 idx=0` references a 1x1 image (12 bytes).

---

## 5. Slot form enumeration (`f2`)

`f2` inside `T_SLOT` selects the payload field. ~~All four values are confirmed **[P]**~~ ⚠
**REFUTED — there are six.** Forms `5` (18 instances, 7 faces: an analogue clock *hand*,
§15.3) and `6` (3 instances, 1 face, uncharacterised) also occur. The payloads of `0`–`3`
are structurally distinct in every case, so the mapping for those four is not ambiguous.

| `f2` | Payload field | Form name | What it draws | Instances |
|---|---|---|---|---|
| `0` | `f3` = `T_TEXTBOX` | text box | A firmware-rendered metric value inside a box, in an explicit RGBA colour. No glyph images. | 7 (all `BLACKRED`) |
| `1` | `f4` = `T_IMG` | single static image | One image at a position. No data binding. | 10 (`IA19E` 2, `BELOVED` 1, `BLACKRED` 1, `BIGCLOCK` 6) |
| `2` | `f5` = `T_GLYPHS` | glyph lookup | Exactly one image from a per-value table. | 26 (`IA19E` 12, `BELOVED` 4, `BLACKRED` 6, `BIGCLOCK` 4) |
| `3` | `f6` = `T_NUMBER` | multi-digit number | One glyph per decimal digit of a live value, from a 10-entry digit font. | 4 (all `IA19E`) |

47 slots total across the four faces.

How the form was determined **[P]** -- by payload shape, not by assumption:

* `f2 = 0` payloads contain **no image id at all**, only two 4-tuple messages
  and three varints (`BLACKRED / g2 / f5 idx=0`).
* `f2 = 1` payloads contain **one image id and a position, nothing else**
  (`BIGCLOCK / g1 / f5 idx=1`).
* `f2 = 2` payloads contain **N image ids, a position, and a data-field varint**
  (`IA19E / g1 / f5 idx=0`).
* `f2 = 3` payloads contain **N image ids, two extra image-id-or-empty strings,
  a position, and two varints, but no data-field varint** (`IA19E / g3 / f8 idx=0 / f6 idx=0`).

Forms `0` and `3` are the "undocumented" pair from `PLAN.md`, now pinned to
`BLACKRED` and `IA19E` respectively. **`BIGCLOCK` uses only forms 1 and 2**;
`BELOVED` uses only forms 1 and 2.

---

## 6. The glyph lookup rule

### 6.1 The rule **[P]**

For a `T_GLYPHS` slot, **exactly one glyph is drawn**, at position `f2`, and it
is `table[value]` where `value` is the value of data field `f3` and `value`
indexes the table **from 0**.

The `f1` list is **not** a horizontal strip and **not** a sequence of
characters. It is a lookup table indexed by the field's value.

### 6.2 Proof

Method: decode every referenced image to pixels, then compare against the
vendor's own `preview/cover.jpg` (present only in `IA19E`) at 194x368. The
cover renders a face whose live values are readable by eye, which pins
value -> table index -> glyph.

`IA19E / g1` (time). Cover shows `10` over `08`, i.e. 10:08.

| Slot | Field | Table len | Table contents (decoded) | Value | Index used | Glyph shown | Renders correctly? |
|---|---|---|---|---|---|---|---|
| `g1` 0 | 59 | 3 | `"0","1","2"` | hours tens = 1 | 1 | `"1"` | yes |
| `g1` 1 | 60 | 10 | `"0".."9"` | hours ones = 0 | 0 | `"0"` | yes |
| `g1` 2 | 61 | 6 | `"0".."5"` | minutes tens = 0 | 0 | `"0"` | yes |
| `g1` 3 | 62 | 10 | `"0".."9"` | minutes ones = 8 | 8 | `"8"` | yes |

`IA19E / g1` slots 4-5 (seconds) and `IA19E / g2` (day + date). The cover shows
`36` seconds, `18` for the date, and `FRI` below.

| Slot | Field | Table len | Contents | Value | Index | Glyph |
|---|---|---|---|---|---|---|
| `g1` 4 | 63 | 6 | `"0".."5"` | seconds tens = 3 | 3 | `"3"` |
| `g1` 5 | 64 | 10 | `"0".."9"` | seconds ones = 6 | 6 | `"6"` |
| `g2` 0 | 52 | 8 | `MON,MON,TUE,WED,THU,FRI,SAT,SUN` | Friday | 5 | `FRI` |
| `g2` 1 | 70 | 4 | `"0","1","2","3"` | day tens = 1 | 1 | `"1"` |
| `g2` 2 | 71 | 10 | `"0".."9"` | day ones = 8 | 8 | `"8"` |

`IA19E / g3` (widgets). Cover shows `7645`, `97`, `80%` and `24 degC`.

| Container | Slot | Form | Metric | Cover shows | Field id present? |
|---|---|---|---|---|---|
| `f8 idx=0` (type 10) | 0 | 3 | steps | `7645` | **no** -- implied by the widget type |
| `f8 idx=1` (type 11) | 0 | 3 | heart rate | `97` | **no** |
| `f8 idx=2` (type 17) | 0 | 3 | battery | `80` | **no** |
| `f8 idx=2` (type 17) | 1 | 1 | -- | `%` | n/a (static image) |
| `f8 idx=4` (type 21) | 0 | 2 | temperature unit | `degC` | yes, `f3 = 73` -> index 0 |

**Consequence for field 52 [P].** The 8-entry table with `FRI` at index 5 proves
day-of-week is **1-based**: `1=MON, 2=TUE, 3=WED, 4=THU, 5=FRI, 6=SAT, 7=SUN`,
and index 0 duplicates index 1, a slot no live value can select. A 0-based
table would have selected `SAT`.

**Independent confirmation without the cover [P].** The same rule holds in the
three faces that ship **no preview**, purely from the table shapes:

* `BLACKRED / g1`: fields 59/60/61/62 use one contiguous 10-entry digit font
  (ids `"003"`..`"012"` -> indices 2..11 = `"0"`..`"9"`). Fields 59, 61 draw
  subsets of it (3 and 6 entries) starting at `"0"`. That is exactly the
  0-based reading: hours tens range 0-2, minutes tens 0-5.
* `BIGCLOCK / g1`: field 59 = ids `"005","006","007"` -> indices 4,5,6; field 60
  = ids `"009"`..`"018"` -> indices 8..17. Index 4 decodes to `"0"`,
  index 5 to `"1"`, index 6 to `"2"`, indices 8..17 to `"0"`..`"9"`.
  Fields 61/62 repeat the pattern with indices 18..23 (`"0"`..`"5"`) and
  24..33 (`"0"`..`"9"`).
* `BELOVED / g1`: ids `"095"`..`"104"` are the ten rebuilt 44x52 digits
  `"0"`..`"9"`; fields 59 and 61 take prefixes of length 3 and 6.

### 6.3 Table length equals the value domain **[P]**

| Field | Domain | Table length | Faces |
|---|---|---|---|
| 52 | 1..7 (+unused 0) | 8 | `IA19E` |
| 53 | 0..10 | 11 | `IA19E` |
| 54 | 0..10 (inferred) | 11 | `IA19E` |
| 59 | 0..2 | 3 | all four |
| 60 | 0..9 | 10 | all four |
| 61 | 0..5 | 6 | all four |
| 62 | 0..9 | 10 | all four |
| 63 | 0..5 | 6 | `IA19E`, `BLACKRED` |
| 64 | 0..9 | 10 | `IA19E`, `BLACKRED` |
| 70 | 0..3 | 4 | `IA19E` |
| 71 | 0..9 | 10 | `IA19E` |
| 73 | 0..1 | 2 | `IA19E` |

### 6.4 Table entries need not be distinct **[P]**

`IA19E / g3 / f8 idx=2 / f6 idx=2` (field 54) is
`["070","070","070","070","070","070","070","070","070","070","071"]` --
10 copies of one image plus a second. The domain is 0..10 and only index 10
draws anything visible. **An emitter must not assume distinct entries.**

---

## 7. Cross-face comparison

### 7.1 By group

| | `IA19E` | `BELOVED` | `BLACKRED` | `BIGCLOCK` |
|---|---|---|---|---|
| **g0** (background) | `f3=0`, `f4=<empty>`, 1 slot: form 1 -> `"093"` @ (0,0). ⚠ **but see §15.3** — 4 vendor faces put a form-2 *glyph* slot in g0, so g0 is a general layer list | same shape -> `"094"` @ (0,0) | **no `f3`**, `f4=<empty>`, 1 slot: form 1 -> `"002"` @ (0,0) | **no `f3`**, **`f4="004"`**, **2 slots**: form 1 -> `"002"` (1x1) @ (0,0) and form 1 -> `"003"` (5x5) @ (96,183) |
| **g1** (time) | `f3=0`, 6 slots: form 2 x6 (fields 59-64) | `f3=0`, 4 slots: form 2 x4 (fields 59-62) | 6 slots: form 2 x6 (fields 59-64) | 8 slots: form 2 x4 (fields 59-62) + **form 1 x4** (the colon, `"008"` at (13,63) (83,95) (13,185) (83,219)) |
| **g2** (day/text) | 3 slots: form 2 x3 (fields 52, 70, 71) | -- | 3 slots: **form 0 x3** (fields 138, 149, 169) | -- |
| **g3** (widgets) | 5 `f8` containers, types `10,11,17,21,21`; each has `f5` box + `f7=<empty>`; bodies: 3x form 3, 1x form 1 + 1x form 2, 1x form 2, 1x form 2 + 1x form 3 | -- | 4 `f8` containers, types `10,17,11,21`; **no `f5` box**; each `f7=<empty>`; all bodies form 0 | -- |

### 7.2 By form

| Form | `IA19E` | `BELOVED` | `BLACKRED` | `BIGCLOCK` |
|---|---|---|---|---|
| 0 text box | 0 | 0 | **7** | 0 |
| 1 static image | 2 | 1 | 1 | **6** |
| 2 glyph lookup | 12 | 4 | 6 | 4 |
| 3 multi-digit number | **4** | 0 | 0 | 0 |

Counts are total slots of each form per face, verified by a direct walk over
all four scene graphs.

### 7.3 By data field

`BLACKRED` is the only face with fields outside 52..73, and `BIGCLOCK` is the
only face that reaches no field above 64.

---

## 8. Data-field vocabulary

Complete list of every distinct data-field id found **in the 4-face sample**. "Glyph
count" is the table length for form-2 slots; form-0 slots have no glyph table, so "n/a".

⚠ **This list is not complete.** The 25-face corpus contains **22** distinct ids, adding
`50, 51, 86, 92, 135, 150, 153, 154, 164, 244–247`. §15.5.

### 8.1 Confirmed -- appears in 2+ faces with consistent structure

| Field | Faces | Count | Meaning | Evidence |
|---|---|---|---|---|
| 59 | all 4 | 3 | **hours tens**, 0..2 | `IA19E/g1/0`, `BELOVED/g1/0`, `BLACKRED/g1/1`, `BIGCLOCK/g1/0` |
| 60 | all 4 | 10 | **hours ones**, 0..9 | `IA19E/g1/1`, `BELOVED/g1/1`, `BLACKRED/g1/0`, `BIGCLOCK/g1/2` |
| 61 | all 4 | 6 | **minutes tens**, 0..5 | `IA19E/g1/2`, `BELOVED/g1/2`, `BLACKRED/g1/2`, `BIGCLOCK/g1/4` |
| 62 | all 4 | 10 | **minutes ones**, 0..9 | `IA19E/g1/3`, `BELOVED/g1/3`, `BLACKRED/g1/3`, `BIGCLOCK/g1/6` |
| 63 | `IA19E`, `BLACKRED` | 6 | **seconds tens**, 0..5 | `IA19E/g1/4`, `BLACKRED/g1/4` |
| 64 | `IA19E`, `BLACKRED` | 10 | **seconds ones**, 0..9 | `IA19E/g1/5`, `BLACKRED/g1/5` |

The 3/10/6/10 pattern for 59-62 is what marks a **24-hour clock**: tens fields
have 3 and 6 entries, ones fields have 10. **[I]**

### 8.2 Observed once -- single face, but internally consistent and pixel-verified

| Field | Face | Count | Image dims | Meaning | Confidence |
|---|---|---|---|---|---|
| 52 | `IA19E` | 8 | 28x80 (indices 21..27) | **day of week, 1-based, 1=MON..7=SUN**; index 0 duplicates index 1 | **[P]** structure and pixel contents; **[P]** 1-based base from the cover |
| 70 | `IA19E` | 4 | 14x17 (indices 28..31) | **day-of-month tens**, 0..3 | **[P]** index 28 has a coverage mask identical to index 11 and differs only in colour; both decode to `"0"` |
| 71 | `IA19E` | 10 | 14x17 (indices 28..37) | **day-of-month ones**, 0..9 | **[P]** same font as 70; shares its first four entries |
| 53 | `IA19E` | 11 | 48x40 (indices 71..78, 8 distinct) | **weather condition**, 0..10; index 0 is an explicit "?" / unknown glyph | **[I]** -- the 8 distinct images decode to weather symbols (unknown ?, sun, cloud, rain, heavy rain, thunderstorm, snow, fog). No preview-free confirmation. |
| 73 | `IA19E` | 2 | 35x23 (indices 79, 80) | **temperature unit**: `0 = degC`, `1 = degF` | **[P]** -- both images decode to literal `degC` and `degF`; the cover renders `degC` |
| 54 | `IA19E` | 11 | 85x25 (indices 69, 70) | **UNKNOWN** | **[U]** -- domain 0..10; indices 69 (blank 85x25) repeated 10x, index 70 is an **opaque solid 85x25 rectangle**. Nothing visible in the cover, so no live value is pinned. |

Note on 70/71 **[P]**: they are a tens/ones pair for the same reason 59-62 are.
Fields 70 and 71 share their first four glyphs exactly (ids `"029"`..`"032"`),
field 70 stops at 4 and field 71 continues to 10 -- the same 0..3 / 0..9 shape
as 59/60. The cover shows `18` for the date with `FRI` beneath it, and
`description.xml` says "on the left under the seconds there is the date".

Note on colour **[P]**: several `IA19E` glyph sets are the *same outlines in
different colours*. Comparing decoded coverage (alpha) masks:

* indices 38..47, 48..57 and 58..67 are three 10-digit sets with
  **identical alpha masks** and different RGB -- blue `(93,187,255)`, pink
  `(255,61,112)`, green `(0,254,189)`. They back the steps / heart-rate /
  battery rows, matching the cover exactly.
* indices 81..90 have an alpha mask identical to 38..47 (the temperature digits
  reuse the steps outlines in white).
* indices 11 and 28 have identical alpha masks; RGB is white vs
  `(255,61,112)`. Index 11 is the seconds `"0"`, index 28 the date `"0"` --
  which is why the cover shows `36` in white and `18` in pink.

An emitter must therefore treat glyph colour as part of the image, not as a
`tint` parameter; nothing in the scene graph sets a text colour for form-2
slots.

### 8.3 Unknown numeric ids

| Field | Face | Occurrences | Meaning |
|---|---|---|---|
| 134 | `BLACKRED` | 4 | **UNKNOWN** |
| 138 | `BLACKRED` | 1 | **UNKNOWN** |
| 149 | `BLACKRED` | 1 | **UNKNOWN** |
| 169 | `BLACKRED` | 1 | **UNKNOWN** |

**No semantics are asserted for 134/149/138/169.** What *is* established:

* **`BLACKRED` group `f1=3`**: all four widget containers carry the **same**
  `f3.f3 = 134` while having four different widget types (10, 17, 11, 21) and
  four different `f5` selectors (0, 9, 2, 4). **[P]**
  Reading **[I]**: field 134 is a generic "complication value" whose *meaning* is
  chosen by the widget type, not by the field id. This is the same mechanism
  that lets `T_NUMBER` omit a data field entirely (section 9.2).
  Competing reading: 134 is a real field and the four widgets coincidentally
  share it -- but then four different metric boxes would all show one value.
* **`BLACKRED` group `f1=2`**: slots 0, 1, 2 carry `f3.f3` = 138, 149, 169 with
  boxes `(87,29,50,29)`, `(86,73,50,25)`, `(52,324,60,29)` and colours
  white / `(204,0,0,255)` / white. Three distinct ids, one per box. **[P]**
* **Namespace question.** ~~These namespaces may be disjoint. **[I]** Unresolved.~~ ⚠
  **RESOLVED — one namespace.** `appeladlen`, `paper` and `superhb6` each use low ids
  (50, 51, 52, 59–64, 70, 71) *and* high ids (135, 150, 153, 164, 244–247) in the same
  face, which refutes the disjoint-range reading outright. §15.5.

Also unknown **[U]**: `T_GROUP.f3` and `T_GROUP.f2` (always 0), `T_WIDGET.f2`
(always 0), `T_WIDGET.f7` (always empty), `T_TEXTBOX.f4` (always 1),
`T_NUMBER.f2`/`f6` (auxiliary glyphs), `T_NUMBER.f4`.

---

## 9. Widget type codes

### 9.1 `f8.f8` values

| Code | Faces | `IA19E` | `BLACKRED` | Inferred meaning |
|---|---|---|---|---|
| 10 | both | `f8 idx=0`, box `(0,175,194,37)`, `f5=0`, renders `7645` | `f8 idx=0`, `f3.f5 = 0` | **steps** |
| 11 | both | `f8 idx=1`, box `(0,212,194,37)`, `f5=2`, renders `97` | `f8 idx=2`, `f3.f5 = 2` | **heart rate** |
| 17 | both | `f8 idx=2`, box `(0,253,194,37)`, `f5=9`, renders `80%` | `f8 idx=1`, `f3.f5 = 9` | **battery** |
| 21 | both | `f8 idx=3` (box `(30,310,30,30)`) **and** `f8 idx=4` (box `(84,301,90,50)`) | `f8 idx=3`, `f3.f5 = 4` | **weather / temperature family** |

The codes are **shared across both faces that use `f8`** and the same four
values appear in each. **[P]** That they are a stable enumeration, not a
per-face index, is proved by `BLACKRED` emitting them in the order
`10, 17, 11, 21` -- i.e. not its own container order.

⚠ **But they do not select the metric** — see §20.6. Eighteen distinct codes produced
identical output on hardware. Their meaning is **[U]** and is now known *not* to be a metric
choice, which narrows what they can be.

Meanings for 10/11/17 are **[I]**, well supported:

* `IA19E / description.xml / briefinfo` (vendor text, `en_US`): *"In the upper
  part on the right there is the time while on the left under the seconds there
  is the date. **The central part is made up of data relating to steps taken,
  heart rate and remaining battery.** The lower part is enriched by information
  relating to **weather and temperature**."* **[P]** (the string is in the file)
* The three full-width 194x37 containers are stacked at y = 175, 212, 253
  (mid-face). **[P]**
* The vendor cover renders them top to bottom as a shoe + `7645`, a heart +
  `97`, a lightning bolt + `80%`. **[P]** (pixels decoded from the preview)

Mapping the middle strip to the brief's order gives 10 = steps, 11 = heart rate,
17 = battery. Code 21 is used twice in `IA19E` with different body shapes
(icon-only vs unit + digits), so it is a **family**, not a single metric, and
**21 is not pinned to one meaning**.

**The indicator icons are baked into the background image, not drawn by the
firmware [P].** `IA19E` background index 92 (194x368) has 8808 non-transparent
pixels; its alpha map shows the shoe at x 20..46 / y 188..202, the heart at
x 22..40 / y 220..238, the lightning bolt at x 24..40 / y 258..282, and the
weather card at x 19..175 / y 296..352. **No image in the container is a shoe,
heart or bolt.** This corrects an earlier guess that the firmware draws them from
the widget type code.

### 9.2 The `(widget type, f5)` pair

`T_NUMBER.f5` and `T_TEXTBOX.f5` take the values `0, 2, 9, 4`, and they pair
**perfectly** with the container's `f8.f8`:

| Widget type `f8.f8` | `f5` in body | `IA19E` container that supplies it | `BLACKRED` container that supplies it |
|---|---|---|---|
| 10 | 0 | `f8 idx=0` / `f6 idx=0` (form 3) | `f8 idx=0` / `f6 idx=0` (form 0) |
| 11 | 2 | `f8 idx=1` / `f6 idx=0` (form 3) | `f8 idx=2` / `f6 idx=0` (form 0) |
| 17 | 9 | `f8 idx=2` / `f6 idx=0` (form 3) | `f8 idx=1` / `f6 idx=0` (form 0) |
| 21 | 4 | `f8 idx=4` / `f6 idx=1` (form 3) | `f8 idx=3` / `f6 idx=0` (form 0) |

8 pairs, zero mismatches, across two structurally different body forms and two
independent faces. **[P]**

`IA19E / g3 / f8 idx=3` contributes **no** pair: its single sub-slot is form 2,
whose payload `f5` is a `T_GLYPHS` message carrying `f3 = 53` (an explicit data
field) and no selector. Form-2 bodies always name their field directly and never
use the selector. **[P]**

> ⚠ **REFUTED ON HARDWARE — §20.6.** Everything below this line is the reasoning that was
> wrong. **`f5` alone is the metric selector; the type code does not participate.**
>
> A Band 6 was given 18 rows of widgets, one per type code, holding `f5 = 0` constant:
> **all eighteen rendered the same metric.** It was then given 10 rows at a *single* type
> code with `f5` varied over 0..9, and returned **ten different metrics**. The pairs
> `(10,0)`, `(11,2)`, `(17,9)`, `(21,4)` are a convention designers follow, not a
> mechanism.
>
> The error is worth recording precisely because it is the same shape as several others in
> this file: **a correlation across four points, in a corpus where the two fields never varied
> independently, was read as causation.** Every face that uses `f8` uses the conventional
> pair, so "`f5` selects" and "the pair selects" were indistinguishable from the bytes. Only
> a probe that holds one constant separates them.

This resolves the puzzle of why `T_NUMBER` has no data field ~~**[I]**: the pair
`(f8.f8, f5)` *is* the metric selector~~ — ⚠ **the puzzle resolves the other way: `f5` alone
is the selector, and the type code is inert for selection.** The observed vocabulary is
exactly four pairs -- `(10,0)`, `(11,2)`, `(17,9)`, `(21,4)`.

**An emitter must copy the pair verbatim.** ⚠ **SUPERSEDED — set `f5` alone; the type code is
optional and inert for selection (§20.6).** `BLACKRED` reorders its containers
(`10,17,11,21`) while keeping `f5` bound to the type, so `f5` is not a positional
index either. Whether `f5` is itself a data-field id, a per-metric variant
selector, or an enum is **[U]** — though §20.6 answers the practical half: it is a **metric
selector**, with six of ten values now identified.

`BLACKRED / g2` slots are *not* inside an `f8` container, so they have no widget
type, and their `f5` values are unrelated: `17`, `232`, `231`. **[P]**

### 9.3 Container box `f8.f5`

`IA19E` supplies `{x,y,w,h}` per container; `BLACKRED` supplies nothing. **[P]**
For `IA19E` the box is **not** the glyph rect:

| Container | Box | Glyphs inside | Actual glyph extent |
|---|---|---|---|
| `f8 idx=0` | `(0,175,194,37)` | 20x23 digits @ `(70,182)` | fits inside |
| `f8 idx=3` | `(30,310,30,30)` | 48x40 icon @ `(25,305)` | **larger than the box** |

Its purpose is **[U]**. An emitter can copy it verbatim.

---

## 10. Widget / element forms -- exact layouts

All layouts below are transcribed from real bytes. `f5` in a group and `f6` in a
widget are both `T_SLOT`.

### 10.1 Background group (`f1 = 0`)

**Form BG-A -- background as slot 0.** Used by `IA19E`, `BELOVED`, `BLACKRED`.

```
GROUP {
  f1: 0            # varint, group id
  f2: 0            # varint, always 0
  f3: 0            # varint, only IA19E + BELOVED; OMIT for BLACKRED/BIGCLOCK shape
  f4: ""           # length-delimited, zero length  <-- REQUIRED, must be empty
  f5: SLOT {       # form A: one layer
    f1: 0          # slot index
    f2: 1          # form code: single static image
    f4: IMG {
      f1: "093"   # image id, 3 ASCII digits, 1-based
      f2: PT { f1: 0, f2: 0 }
    }
  }
}
```

**Form BG-B -- background at group level plus overlay layers.** Used by
`BIGCLOCK`.

```
GROUP {
  f1: 0
  f2: 0
        # no f3
  f4: "004"        # <-- the background image, at group level
  f5: SLOT { f1: 0, f2: 1, f4: IMG { f1: "002", f2: PT { f1: 0,   f2: 0   } } }
  f5: SLOT { f1: 1, f2: 1, f4: IMG { f1: "003", f2: PT { f1: 96,  f2: 183 } } }
}
```

There is no evidence that the group-level `f4` means anything other than "an
image for this group", because `BIGCLOCK` is the only face that sets it and it
sets it exactly once. **[I]** Emitters should support both forms; `BG-A` is the
form that three of four faces use.

### 10.2 `f4` single static image (slot form 1)

```
SLOT {
  f1: <slot index, varint>
  f2: 1
  f4: IMG {
    f1: "008"      # image id string
    f2: PT { f1: <x>, f2: <y> }
  }
}
```

Live example -- `BIGCLOCK`'s colon, four slots sharing one image:

```
f5 { f1: 1, f2: 1, f4 { f1: "008", f2: { f1: 13, f2: 63  } } }
f5 { f1: 3, f2: 1, f4 { f1: "008", f2: { f1: 83, f2: 95  } } }
f5 { f1: 5, f2: 1, f4 { f1: "008", f2: { f1: 13, f2: 185 } } }
f5 { f1: 7, f2: 1, f4 { f1: "008", f2: { f1: 83, f2: 219 } } }
```

`BIGCLOCK / g1` also shows that slot index and emission order are independent:
slots are emitted `0,1,2,...,7` and numbered identically, interleaving form-2
digit slots with form-1 colon slots.

### 10.3 `f1` glyph-list form (slot form 2)

```
SLOT {
  f1: <slot index>
  f2: 2
  f5: GLYPHS {
    f1: "002"      # repeated, unpacked, ascending value order, one per value
    f1: "003"
    f1: "004"
    f2: PT { f1: <x>, f2: <y> }
    f3: 59         # data field id
  }
}
```

`IA19E / g1 / f5 idx=0` verbatim (29-byte slot message):

```
08 00 10 02 2a 17 0a 03 30 30 32 0a 03 30 30 33 0a 03 30 30 34 12 04 08 3a 10 15 18 3b
```

i.e. `f1=0`, `f2=2`, `f5` payload of 0x17 = 23 bytes = three glyph ids
`"002"`,`"003"`,`"004"`, `f2={f1:58 f2:21}`, `f3=59`.

### 10.4 `f8` data widget, body A -- multi-digit number (slot form 3)

`IA19E / g3 / f8 idx=1` (heart rate) verbatim:

```
GROUP f1=3
  f8 {                                  # container
    f1: 1                               # container index
    f2: 0                               # always 0
    f5: RECT { f1: 0, f2: 212, f3: 194, f4: 37 }
    f6: SLOT {                          # child slot, form 3
      f1: 0
      f2: 3
      f6: NUMBER {
        f1: "049"                       # digit font, 10 entries
        f1: "050"
        ... (10 total)
        f2: "049"                       # auxiliary glyph (empty in 2 of 4 cases)
        f3: PT { f1: 70, f2: 219 }
        f4: 0
        f5: 2                           # pairs with f8.f8 == 11
        f6: ""                          # auxiliary glyph (absent-or-empty elsewhere)
      }
    }
    f7: ""                              # always present, always empty
    f8: 11                              # widget type
  }
```

A container may mix bodies -- `IA19E / g3 / f8 idx=2` has three child slots
(form 3 digits, form 1 "%" glyph, form 2 glyph table).

**Known anomaly [P].** In 3 of the 4 form-3 instances the number's **left edge**
lands on `f3.f1`, allowing for the glyph's left side bearing. Measured against
the vendor cover at face resolution:

| Instance | declared `f3.f1` | measured first-digit ink start | delta |
|---|---|---|---|
| `f8 idx=0 / f6 idx=0` (steps) | 70 | 73.0 | +3.0 |
| `f8 idx=1 / f6 idx=0` (heart rate) | 70 | 72.3 | +2.3 |
| `f8 idx=2 / f6 idx=0` (battery) | 71 | 73.0 | +2.0 |
| `f8 idx=4 / f6 idx=1` (temperature) | 134 | 96.4 | **-37.6** |

In the 4th the number is two 20 px digits, so its measured **right** edge is
133 -- essentially the declared 134. `f4` is the only body field that differs
between the three left-anchored instances and the right-anchored one
(`0,0,0` vs `2`). **[I]** `f4` is the horizontal anchor code, 0 = left,
2 = right -- one observation, no confirmation. **Unresolved; an emitter should
reproduce the bytes, not the guess.**

### 10.5 `f8` data widget, body B -- text box (slot form 0)

`BLACKRED / g3 / f8 idx=1` verbatim (49-byte container message):

```
08 01 10 00 32 27 08 00 10 00 1a 21 0a 0a 08 9a 01 10 d9 01 18 28 20 14 12 0c
08 ff 01 10 ff 01 18 ff 01 20 ff 01 18 86 01 20 01 28 09 3a 00 40 11
```

```
f8 {
  f1: 1                                  # container index
  f2: 0                                  # always 0
       # NOTE: no f5 box field at all
  f6 {                                   # child slot, form 0
    f1: 0
    f2: 0
    f3: TEXTBOX {
      f1: RECT { f1: 154, f2: 217, f3: 40, f4: 20 }   # x, y, w, h
      f2: RECT { f1: 255, f2: 255, f3: 255, f4: 255 } # r, g, b, a
      f3: 134                             # data field id  [UNKNOWN]
      f4: 1                               # always 1  [UNKNOWN]
      f5: 9                               # pairs with f8.f8 == 17
    }
  }
  f7: ""                                  # always present, always empty
  f8: 17                                  # widget type
}
```

The same body appears directly in group 2 (`BLACKRED / g2 / f5 idx=0..2`), where
there is no `f8` container and therefore no widget type -- only `f3.f3` names the
metric.

**The box reading `{x, y, w, h}` is [I], strongly supported:**

* all 7 boxes stay on the 194x368 panel. `x+w` ranges 39..194 and `y+h` ranges
  20..354, i.e. every box is fully on-panel with at least 14 px to spare;
* `BLACKRED / g3 / f8 idx=1` has `x=154, w=40` -> `x+w = 194`, exactly the
  right edge of the panel;
* `BLACKRED / g3 / f8 idx=0` has `x=127, y=334, h=20` -> `y+h = 354`, leaving
  14 px of bottom margin.

**The colour reading `{r, g, b, a}` is [I], well supported:** all 7 `f2` messages
have `f3` (blue) `= 0` and `f4` (alpha) `= 255`. The red and green components
vary over `{255, 0, 204}` and `{255, 0}`, and only four distinct quadruples occur:

| Quadruple | Occurrences |
|---|---|
| `(255, 0, 0, 255)` -- red | 1 (`g3 idx=0`) |
| `(204, 0, 0, 255)` -- dark red | 1 (`g2 idx=1`) |
| `(0, 0, 0, 255)` -- black | 1 (`g3 idx=2`) |
| `(255, 255, 255, 255)` -- white | 4 |

A red-only palette in a face called "Reds" is exactly what this reading predicts.

---

## 11. Rules an emitter must follow

1. **Explicit little-endian.** `struct.unpack('<2H3L', raw[:16])`. The
   prefix-less form raises on Python 3.14 / LP64. **[P]**
2. **Printable-ASCII heuristic.** A wire-type-2 payload whose bytes are all in
   32..126 is raw data, not a sub-message. Image ids (`b'093'`), the title and
   the theme id all depend on it. Without it, `b'093'` parses as field 0/wire 3
   and the walk desynchronises. **[P]**
3. **Present-but-zero-length length-delimited fields are mandatory.**
   `T_GROUP.f4`, `T_WIDGET.f7`, and `T_NUMBER.f2` / `T_NUMBER.f6` all contain
   zero-length payloads that must be *emitted*, not skipped, to reproduce the
   bytes. **[P]**
4. **Ascending field order** within every message. Groups are emitted `0, 3, 2, 1`
   in `IA19E` and `BLACKRED` and `0, 1` in `BELOVED` and `BIGCLOCK`; copy the
   order of the face you are deriving from. **[P]**
5. **Image ids are 1-based and zero-padded to 3 characters** (`"007"`, not `"7"`), and the
   lowest addressable id is `"002"` -- index 0 is the gallery thumbnail and index 1 is the
   first image a scene graph may name. **[P]** See section 4; validate in **both**
   directions, since a parser that accepts what the emitter refuses can read a face into a
   model that will not re-emit.
6. **Glyph tables are unpacked repeated strings**, one per value, in ascending
   value order, and entries may repeat. **[P]**
7. **Only one payload field per slot**, chosen by `f2`. **[P]**
8. **Groups 2 and 3 are optional.** `BELOVED` and `BIGCLOCK` ship with 0 and 1
   only and both are real, installable faces. **[P]**

---

## 12. Worked example -- the smallest complete scene graph

`BELOVED`'s 274-byte scene graph is the smallest of the four and is the Phase 0 /
Phase 2 byte-identity target. Full hex:

```
0000  0a 1b 08 00 10 00 18 00 22 00 2a 11 08 00 10 01  ........".*.....
0010  22 0b 0a 03 30 39 34 12 04 08 00 10 00 0a de 01  "...094.........
0020  08 01 10 00 18 00 22 00 2a 1e 08 00 10 02 2a 18  ......".*.....*.
0030  0a 03 30 39 35 0a 03 30 39 36 0a 03 30 39 37 12  ..095..096..097.
0040  05 08 02 10 a2 02 18 3b 2a 41 08 01 10 02 2a 3b  .......;*A....*;
0050  0a 03 30 39 35 0a 03 30 39 36 0a 03 30 39 37 0a  ..095..096..097.
0060  03 30 39 38 0a 03 30 39 39 0a 03 31 30 30 0a 03  .098..099..100..
0070  31 30 31 0a 03 31 30 32 0a 03 31 30 33 0a 03 31  101..102..103..1
0080  30 34 12 05 08 2e 10 a2 02 18 3c 2a 2d 08 02 10  04........<*-...
0090  02 2a 27 0a 03 30 39 35 0a 03 30 39 36 0a 03 30  .*'..095..096..0
00a0  39 37 0a 03 30 39 38 0a 03 30 39 39 0a 03 31 30  97..098..099..10
00b0  30 12 05 08 64 10 a2 02 18 3d 2a 42 08 03 10 02  0...d....=*B....
00c0  2a 3c 0a 03 30 39 35 0a 03 30 39 36 0a 03 30 39  *<..095..096..09
00d0  37 0a 03 30 39 38 0a 03 30 39 39 0a 03 31 30 30  7..098..099..100
00e0  0a 03 31 30 31 0a 03 31 30 32 0a 03 31 30 33 0a  ..101..102..103.
00f0  03 31 30 34 12 06 08 90 01 10 a2 02 18 3e 12 0b  .104.........>..
0100  49 6e 66 6f 20 41 63 74 69 76 65 1a 05 49 41 31  Info Active..IA1
0110  39 45                                            9E
```

Decoded:

```
GROUP f1=0 {                       # 0x1b = 27 bytes
  f1=0  f2=0  f3=0
  f4=""                            # zero length, REQUIRED
  f5 { f1=0 f2=1 f4 { f1="094" f2={f1=0 f2=0} } }
}
GROUP f1=1 {                       # 0xde 0x01 = 222 bytes
  f1=1  f2=0  f3=0
  f4=""
  f5 { f1=0 f2=2 f5 { f1="095" f1="096" f1="097"
                      f2={f1=2   f2=290} f3=59 } }
  f5 { f1=1 f2=2 f5 { f1="095".."104"
                      f2={f1=46  f2=290} f3=60 } }
  f5 { f1=2 f2=2 f5 { f1="095".."100"
                      f2={f1=100 f2=290} f3=61 } }
  f5 { f1=3 f2=2 f5 { f1="095".."104"
                      f2={f1=144 f2=290} f3=62 } }
}
TOP f2 = "Info Active"              # 0x12 0x0b
TOP f3 = "IA19E"                    # 0x1a 0x05
```

Note `"100"`..`"104"` here: the id strings are still **3 characters** wide and
mean indices 99..103. **Image-id width is fixed at 3 zero-padded digits in all
four faces** (237 id-shaped strings across the four scene graphs, all length 3),
so the format caps a face at **999 index entries**: `image_id(999)` returns
`"1000"`, four digits, which `hwt.container.image_index` rejects as it does any
id outside `"002"`..`"999"`. **[P]** Emitters pad to 3, always.

---

## 13. Everything still unknown

Ordered by how much it would cost to get wrong.

| # | Unknown | What is known | Evidence that would resolve it |
|---|---|---|---|
| 1 | **`T_NUMBER.f4`** (`0,0,0,2`) | Correlates perfectly with the number's horizontal anchor (left for 0, right for 2) but has one data point. | A fifth face with a form-3 slot at a non-zero `f4`, or an `f4` value other than 0/2. |
| 2 | **`T_NUMBER.f2` / `T_NUMBER.f6`** (auxiliary glyphs) | `f2` is `""`, `"049"` (the `0` of the same digit table), `""`, `"092"` (a degree sign); `f6` is `""` x3 then `"092"`. | A face where the auxiliary glyph visibly renders. `IA19E`'s temperature instance renders `24` with `degC` supplied by a *separate* form-2 slot, so `f2`/`f6` there appear unused. |
| 3 | ~~**Data fields 134 / 138 / 149 / 169**~~ **PARTLY CLOSED** | Structure only (8.3). ⚠ The 100-plus ids are a **real populated namespace**, not `BLACKRED` anomalies: `135, 150, 153, 154, 164, 244–247` also occur, same structural position. Meanings still unknown. §15.5 | A Huawei data-field reference, a second preview to pin a glyph table against a rendered value, or **the Band 6 firmware**. ⚠ Note these are **not** the Health data-sync IDs in GadgetBridge (`STEPS_GOAL = 900200006`, `BLOOD_PRESSURE_CLASS = 10002`) — that is a different namespace. Searched and ruled out 2026-10-03 |
| 4 | ~~**Whether 134..169 and 52..73 are one namespace**~~ **ANSWERED: yes** | ⚠ `appeladlen`, `paper`, `superhb6` each use low *and* high ids in one face. §15.5 | — resolved |
| 5 | **`T_GROUP.f3`** | Always `0`, present only in `IA19E`/`BELOVED`. | A face with a non-zero value. |
| 6 | **`T_GROUP.f2`, `T_WIDGET.f2`** | Always `0`; 12 group occurrences and 9 widget occurrences. | A face with a non-zero value. |
| 7 | **`T_WIDGET.f7`** | Always present, always zero-length, 9 occurrences. | Presumably a reserved slot; already byte-compatible. |
| 8 | ~~**`T_GROUP.f6`**~~ **OBSERVED** | ⚠ Occurs in the 25-face corpus; needs no special handling once unknown fields are preserved. §16 | — resolved |
| 9 | **`T_WIDGET.f5` (box)** | Present in `IA19E`, absent in `BLACKRED`, and *not* the glyph rect. | A face where its effect is visible. |
| 10 | **`T_TEXTBOX.f4`** | Always `1`, 7 occurrences. | A face with `0` or another value. |
| 11 | **Field 54** (`IA19E`) | 11 entries; index 70 is an opaque 85x25 rectangle; never visible in the cover. | A capture of the face in the state that selects index 10. |
| 12 | **Field 53 exact enum** | 8 distinct images decode to weather symbols; the 11-entry table uses image 72 twice and image 78 three times. | A second face with field 53. |
| 13 | ~~**Whether `f1` (slot index) is load-bearing**~~ **ANSWERED: no — a pure label** | Four digits written with indices **5, 3, 1, 0** all rendered, in order, none colliding (§20.2). Numbering contiguously from 0 is a readability convention, not a format requirement. | — resolved |
| 13a | **`f5` = 1, 5, 7, 8 unidentified** | Six of ten now known (§20.6). `1` → 321; `5` → `--` *even with weather flowing*, so not a weather field; `7`, `8` → **empty box**, a third state distinct from `--` (no data) and from a value. | Push the matching data, or one probe per selector |
| 13b | **Is `f5` the whole vocabulary?** | 10 values observed (0..9); whether the enum extends past 9 is unknown. | A face using `f5` >= 10 |
| 14 | ~~**Whether the `(widget type, f5)` pair is exhaustive**~~ **REFUTED — it is not the selector at all** | 18 type codes at one `f5` → **one** metric; 10 `f5` at one type code → **ten** metrics. §20.6 | — resolved (refuted) |
| 14a | **What the 18 widget type codes mean** | They exist (18, §15.4) and are **now known not to select the metric** (§20.6). That narrows what they can be — layout hints, not data binding — but nothing more. | A face where two codes sharing one `f5` render differently |
| 15 | ~~**Compositing semantics**~~ **PARTLY CLOSED** | **Per-pixel alpha in the background image is honoured** — 50% alpha red renders darker than opaque, measured (§20.1). Still open: translucency on **widget bodies and glyph layers**, and layer order with two overlapping translucent layers. | A face with two overlapping translucent layers |

---

## 14. Reproducing this analysis

```
# Scene graph, images resolved to index + pixel dimensions
python3 analysis/sg_dump.py reference/samples/ia19e-623876-e4fe678a13.hwt --images

# Compact slot index, good for diffing two faces
python3 analysis/sg_dump.py reference/samples/blackred.hwt --annotate

# Codec proof + header/index invariants
for f in reference/samples/*.hwt; do
  python3 analysis/sg_dump.py "$f" --roundtrip --check-index
done

# Raw protobuf tree, when you want to see every field
python3 analysis/sg_dump.py reference/samples/BigClock.hwt --raw
```

`--dump-scene PATH` writes the raw scene-graph bytes for offline inspection.

The tool imports nothing from `hwt/`; it is self-contained on purpose.

### Corroborating material inside `reference/`

* `tools/survey.py` -- the schema-agnostic walker used for section 15. Independent of
  `hwt/` on purpose, and it round-trips every face it reads.
* `reference/docs/how_to_redo_it_you_next_AI.md` -- the original handoff. Its
  scene-graph section is a subset of this document; see section 2 for the
  corrections.
* `reference/node/sg.js` -- the Node pretty-printer whose `isPrintable()`
  heuristic this document adopts.
* `IA19E / description.xml / briefinfo` -- the vendor's own description, quoted
  in section 9.1. It is the only in-corpus statement of what the widgets mean.
* `IA19E / preview/cover.jpg` -- the only vendor render in the sample set
  (`blackred` and `BigClock` ship an empty `preview/`). It is what pins the
  glyph-index rule in section 6.2 and the widget meanings in section 9.1.

---

# Section 15 — Second corpus: 21 vendor faces

*Appended to `SCENEGRAPH.md`. Everything above it was derived from four faces; this
section records what 19 further vendor faces broke.*

Everything in sections 1–14 was derived from four faces. A later folder, `watchfaces/`,
holds **25** `.hwt` files: the four reference faces, two of my own builds, and **19
further vendor faces**. Nineteen independent scenes is enough to break a schema that four
faces cannot, and this section records what broke.

Method and tool: `tools/survey.py`. It walks the protobuf as bytes and decides
sub-message vs. string by **re-encoding and comparing**, not by a printable-ASCII test.
That is stricter than the rule in section 11.2 and it is deliberate: a survey that
inherits the parser's heuristics cannot report the parser's blind spots. All 25 scene
graphs **re-serialise byte-identically**, so the walk is trustworthy — a survey whose own
decoder has not round-tripped has no standing to correct anyone else's.

Reproduce:

```
python3 tools/survey.py --census watchfaces/*.hwt     # field positions, union over all faces
python3 tools/survey.py watchfaces/yellowanalog-*.hwt # full annotated tree for one face
```

## 15.1 What held up **[P]**

| Claim in this document | Result over 25 faces |
|---|---|
| Wire types are `0` and `2` only (§3) | **Holds.** Thousands of varints and length-delimited fields, zero of wire type 1, 3, 4 or 5. |
| `T_TOP` is `f1` groups + `f2` title + `f3` theme | **Holds.** All 25. Group id always in `0..3`; `f2`/`f3` always length-delimited. |
| `T_GROUP` scalars are `f1` id, `f2`, `f3`, `f4` | **Holds**, including optionality: `f1` and `f2` in 77/77 groups, `f4` in 46, `f3` in 24. |
| Group ids are only 0..3 | **Holds.** 25/25 have 0 and 1; 16 have 2; 19 have 3. |
| Slot form codes are 0, 1, 2, 3 | **BROKEN** — §15.3 |
| Widget type codes are 10, 11, 17, 21 | **BROKEN** — §15.4 |
| 12 distinct data fields | **BROKEN** — §15.5 |
| Background group holds only form-1 slots | **BROKEN** — §15.3 |
| Entry 0 is a 126×238 pair image | **Holds** for 23 of 25 — §15.6 |

## 15.2 `T_GROUP.f7` — a second widget descriptor **[P]**

38 instances in 8 faces, **always in group 3**, always this shape:

```
f7 { f1: <index, contiguous from 0>   f3: ""   f4: ""   f5: <code> }
```

`f3` and `f4` are present and zero-length in every instance, so like `T_WIDGET.f7` they
are emitted for the bytes alone.

**`f5` is drawn from the same vocabulary as `T_WIDGET.f8`** (the widget type code), not
from the `{0, 2, 9, 4}` selector set that `T_NUMBER.f5` / `T_TEXTBOX.f5` use. Observed
`f5`: `10, 11, 15, 16, 18, 21, 25, 26, 28, 29, 30, 33, 34, 36`. Observed `f8` type:
`1, 2, 8, 10, 11, 12, 15, 16, 17, 18, 21, 24, 25, 26, 28, 29, 30, 36`. The sets overlap
heavily and neither contains the other.

**Reading [I]:** `f8` is the *rich* form — box, child slots, a glyph table or digit font,
so it says both what to draw and how. `f7` carries only a code, so it is the *terse*
form: declare a complication, let the firmware pick the rendering. `appeladlen` uses both
(20 `f8` containers, 10 `f7` descriptors), which is what a face mixing hand-tuned widgets
with firmware defaults looks like. **[U]** whether `f7` and `f8` can address the same
complication, and which wins if they do.

§13 item 14 asked whether the `(widget type, f5)` pair was exhaustive. **It is not**, and
this is why.

## 15.3 Slot form codes 5 and 6 **[P]**, and glyph slots in group 0 **[P]**

| `f2` | Instances | Faces | Status |
|---|---|---|---|
| 0 text box | 3 | 2 | known |
| 1 static image | 50 | 21 | known |
| 2 glyph lookup | 163 | 24 | known |
| **5** | **18** | **7** | **new** |
| **6** | **3** | **1** | **new** |

**Form 5** is an analogue-clock *hand*. Payload:

```
f8 { f1: "005"                                   # ONE image id
     f2: RECT { f1: 48, f2: 135, f3: 102, f4: 102 }   # dial box, square
     f3: { f1: 5, f2: 51 }                       # a 2-tuple, constant f1
     f4: 0
     f5: 360                                     # a full sweep, degrees
     f6: 150 }
```

`yellowanalog` is the proof. Its two form-5 slots reference `"005"` and `"006"`, which
decode to **13×65** and **13×85** — thin tall needles, not the 102×102 that `f2` declares,
so `f2` is the dial's bounding box, not the image rect. Its `preview/cover.jpg` shows
exactly two such hands on an analogue dial: the `f2` rect `(48,135,102,102)` has centre
`(99,186)` against a panel centre of `(97,184)`.

`f5 = 360` in both instances **[P]**. **[I]** the hand is rotated about the dial centre by
an angle derived from a live field, 360 being the sweep.

**[U] the angle mapping.** The one available cover shows the hands at roughly 300° and 60°
while the digits read 12 and 6 — not the angles a real 12:06 clock gives (3° and 36°). The
vendor's cover is a marketing render, not a live capture, so it cannot pin the mapping.
`f3 = {f1: 5, f2: 51}` and `{f1: 5, f2: 70}` share a constant `f1`, consistent with either
a field id or a literal; nothing here separates them. **Not guessed.**

**Form 6** appears only in `paper`, 3 instances, payload shape `f1:len f2:len f3:var`.
**[U]** entirely — one face, no preview.

**Background groups are not restricted to form 1.** Four faces (`14e2n`, `14it`,
`pixelated`, `something`) put a **form-2 glyph slot directly in group 0**. This is what my
parser refuses first: a data-driven element can live in the background layer, not just
decoration. **[I]** the background group is an ordinary layer list that happens to usually
hold one full-panel image.

## 15.4 Widget type codes: 18, not 4 **[P]**

| Code | n | Faces | Code | n | Faces | Code | n | Faces |
|---|---|---|---|---|---|---|---|---|
| 1 | 3 | 3 | 16 | 5 | 5 | 24 | 5 | 4 |
| 2 | 2 | 2 | 17 | 17 | 16 | 25 | 3 | 3 |
| 8 | 1 | 1 | 18 | 8 | 8 | 26 | 2 | 2 |
| 10 | 13 | 12 | 21 | 12 | 10 | 28 | 2 | 2 |
| 11 | 13 | 13 | | | | 29 | 1 | 1 |
| 12 | 5 | 5 | | | | 30 | 1 | 1 |
| 15 | 2 | 2 | | | | 36 | 3 | 3 |

The four codes previously documented (10, 11, 17, 21) are simply the four most common.
**§9.1's inference that they are a stable enumeration is confirmed — they are shared
across faces — but it is not the whole enumeration.** Meanings of 14 of them are **[U]**.

## 15.5 Data fields: 22 distinct **[P]**

| Field | n | Field | n | Field | n | Field | n |
|---|---|---|---|---|---|---|---|
| 50 | 6 | 62 | 20 | 92 | 1 | 164 | 2 |
| 51 | 7 | 63 | 8 | 135 | 1 | 244 | 1 |
| 52 | 14 | 64 | 11 | 150 | 1 | 245 | 1 |
| 59 | 20 | 70 | 13 | 153 | 1 | 246 | 1 |
| 60 | 21 | 71 | 13 | 154 | 1 | 247 | 1 |
| 61 | 21 | 86 | 4 | | | | |

**§13 item 3 is partly closed.** Fields `135`, `150`, `153`, `154`, `164`, `244`–`247` all
appear in the `100`-and-up range alongside `blackred`'s `134`/`138`/`149`/`169`, in the
**same structural position** (`f3` of a payload message). So the 100-plus ids are a real,
populated namespace, not three one-off anomalies in a single face.

**§13 item 4 is answered: one namespace, not two.** `appeladlen`, `paper` and `superhb6`
each use low ids (50, 51, 52, 59–64, 70, 71) *and* high ids in the same face. The
disjoint-range reading is refuted.

**Still [U]:** what any of them mean. The corpus has no second preview that would let a
glyph table be matched against a rendered value the way §6.2 pinned 59–64. The codes are
recorded, not interpreted.

## 15.6 Entry 0 **[P]**

23 of 25 are the documented 126×238 pair image. The two exceptions are both mine:

| File | entry 0 | Note |
|---|---|---|
| `crazy.hwt` | `(0, 60752)` | real 126×238 thumbnail, but at **offset 0** where every vendor face uses 8 |
| `jetbrains.hwt` | `(0, 0)` | the `(0,0)` no-span form, i.e. a build with no thumbnail |

Both keep the index chain intact, which is the invariant that matters (§1). The
offset-0-vs-8 difference is **[U]**: consistent with offset 8 meaning "skip the 8-byte
per-image header of the entry that overlaps itself", but with two faces of evidence and no
vendor face at offset 0, it is not established.

## 15.7 What this costs, honestly

`hwt.emit.parse_face` accepts **8 of 25**. The 17 rejections are six distinct causes:

| Cause | Faces |
|---|---|
| glyph slot in a background group | 4 |
| `T_GROUP.f7` unmodelled | 3 (+1 walker limit) |
| `T_GROUP.f9` unmodelled | 2 |
| slot form 5 / 6 payload unmodelled | 2 |
| `T_NUMBER.f7` unmodelled | 2 |
| walker's own sub-message heuristic | 4 |

**This is a real product limitation, not a cosmetic one.** Template mode cannot read 17 of
19 vendor faces, so "open this face and tweak it" fails for two thirds of real-world input.
A builder that silently dropped these fields would be worse — it would emit a face that
installs and renders wrong — so the strictness is right. But the schema needs extending
before template mode is usable on the wider corpus.

The three walker failures (`appeladlen`, `clover`, `watchdin`) are **not** schema findings:
the survey's own sub-message test rejects a payload that does not re-encode exactly, and
those three hit it. They need a separate look.

## 16. Closing the 17-of-25 gap — design, and two traps

Section 15.7 leaves `hwt.emit.parse_face` accepting 8 of 25. This section records the
design that closes it, and **two traps that a partial implementation falls into**. Both
were hit and measured; neither is hypothetical.

The mechanism is **opaque preservation**: an unrecognised field is stored as the exact
bytes it was read from (`protobuf.encode_node`) and written back by concatenation. Nothing
can be normalised or dropped in between, which is what makes "read a vendor face and
write it back unchanged" provable rather than hopeful.

Three tiers, because one mechanism does not cover all of it:

| Tier | Applies to | Carried as |
|---|---|---|
| **per-field** | message skeleton known, some fields unknown — `T_GROUP.f7`/`f9`, `T_NUMBER.f7`, widget extras | `extra: tuple[(field_no, bytes)]` on each model type |
| **whole message** | skeleton *itself* unknown — slot forms 5 and 6, `T_NUMBER` missing `f1..f6`, widgets missing `f2`/`f7`/`f8`, text-box bodies with siblings | `OpaqueSlot(raw)` / `OpaqueWidget(raw)` |
| **sub-message heuristic** | `protobuf.try_parse` mis-classifying a payload | separate; not attempted |

Per-field is not enough where the skeleton is unknown, because there is then no field
number to attach bytes to. That distinction is the whole design.

### 16.1 Trap 1 — preserved fields must be merged in field order, not appended **[P]**

`appeladlen` carries **both** `T_GROUP.f7` and `T_GROUP.f8` in the same group. A preserved
`f7` appended after the known `f8` emits `f8` before `f7`.

Protobuf readers are supposed to accept either order, so this may be harmless — but the
corpus writes ascending order in **every** message across all 25 faces, and a builder
that emits descending order is relying on reader leniency that has not been verified here.
The fix is a **stable** sort by field number, so known nodes keep their relative order
among equal numbers and a preserved field always follows the known one it collides with.

### 16.2 Trap 2 — group 0 cannot be stored as "layers plus the rest" **[P]**

`14e2n` writes group 0 as `layer, glyphSlot, layer, layer, …` with the glyph slot at
**index 1** — a third of the way in, not at the end. Modelling that as two collections
(`layers` for form-1, `slots` for the rest) and concatenating them on the way out
reorders it.

Measured: the moment this split was introduced, `14e2n`, `14it` and `zr_b6_free_3_en` all
stopped re-emitting byte-identically — their output was 4 bytes shorter and diverged from
the first interleaved slot. The fix is **one authoritative ordered tuple** with the two
convenience views derived from it, so a hand-built `BackgroundGroup` needs neither view
set to be exact.

### 16.3 Status, honestly

An implementation reached **21 of 25 parsing, with 18 of those 21 re-emitting
byte-identically**, and was then reverted: it broke 95 existing tests, and two of its own
guarantees did not survive the corpus (traps 16.1 and 16.2). The revert is deliberate —
a half-wired preservation path is worse than none, because it silently changes behaviour
in 95 places.

`protobuf.encode_node` / `decode_node` are committed and tested; the parser side is not.

### 16.3a What shape-first dispatch achieves, and what it cannot

A third implementation, dispatching on **shape** rather than on caught exceptions --
`emit.UnknownStructure` for "I do not model this", `SceneGraphError` for "this is invalid",
decided from the form code and the set of field numbers present, with no `except` in the
decision -- reached **25 of 25 parsing and 20 of 25 byte-identical**. Reverted, because it
broke 50 existing tests. Three things it settled, and one it could not.

**Settled.** The shape/boundary is implementable. Group 0's layers are not decoration-only
(4 faces), slot forms 5 and 6 exist, `T_WIDGET.f2`/`f7` can be absent (6 faces), and a
text-box body can have siblings (2 faces). All four are decided by *field presence and form
code*, with no value read.

**Settled.** A corpus sweep also caught something a precise test could not: **1,134 damaged
probes re-emit byte-identically**, because damage inside a preserved field is re-emitted
verbatim. An earlier version of that test asserted only `out != damaged`, so those cases
**passed silently** -- the gate was hiding the very failure it was built to catch. It now
asserts on both directions separately.

**Settled.** Rejecting non-minimal varints. Protobuf permits a varint longer than its value
needs; the format does not use it -- **zero** non-minimal varints across all 25 scene
graphs -- and permitting it lets one flipped byte lengthen a group so it swallows the rest
of the buffer.

**[U] and unfixable: silent damage inside an opaque field.** Preservation keeps unknown
fields as the exact bytes read, so damage inside one is **indistinguishable from a
legitimately unknown field**. No check can separate them; any parser that preserves unknown
bytes has this property. It is the price of reading faces the schema does not model, and the
only mitigation is to model more.

So trap 3 below is fixed in its *specific* failure -- a malformed image id is refused again,
which the shape-first boundary restores -- but not in general. The test suite now states both
halves rather than asserting a property that cannot hold.

### 16.4 Trap 3 — the opaque fallback cannot tell *unknown* from *corrupt* **[P]**

The second attempt reached **25 of 25 parsing, 21 of 25 byte-identical**, and both of the
traps above were designed around rather than discovered. It was reverted anyway, for a
reason that only showed up at the end.

The fallback in `_parse_slot` / `_parse_widget` catches **every** `SceneGraphError` and
returns the whole message opaquely. That is correct for the cases it was written for — a
form-5 body, a `T_NUMBER` missing `f1..f6`, a widget without `f7` — but it also catches
genuine corruption, and a `SceneGraphError` does not distinguish the two.

Measured consequence:

```
test_the_parser_refuses_an_image_id_the_emitter_would_refuse['00X']
  before:  SceneGraphError  (refused)
  after:   parses
```

A malformed image id inside a slot now raises inside `_read_image_id`, the slot falls
through to `OpaqueSlot`, and **the corrupted face round-trips byte-identically instead of
being refused.** That is strictly worse than the original problem: the face installs and
renders wrong, and nothing says so. It also violates spec rule 5, which requires the
parser and emitter to refuse the same ids precisely because a parser that accepts what the
emitter refuses produces "a model that will not re-emit".

**So the fallback must not be a blanket `except SceneGraphError`.** It needs to distinguish:

| Condition | Correct behaviour |
|---|---|
| Form code not in the known set, or a known-required field absent | **preserve opaquely** — unknown structure |
| A field *is* present but its *value* is invalid — a malformed id, a bad quad, a repeated field number, two payload fields | **refuse** — corruption |

In practice that means the fallback has to be driven by the *shape* (which form code, which
fields present) rather than by whether validation raised. A cheap and honest first cut is
two exception types: `UnknownStructure` for "I do not model this" and the existing
`SceneGraphError` for "this is invalid", with only the first caught.

Until that distinction exists, opaque preservation is a net loss on any face that is
actually damaged, and 25/25 parsing is not worth it. That is the trade this section exists
to record: **21 of 25 was reachable and was still the wrong move.**

### 16.4 The 4 non-schema rejections — fixed **[P]**

`appeladlen`, `clover`, `watchdin` and `turbocharged3` failed *inside*
`protobuf.try_parse`, not in the schema. The cause was not the printable-ASCII heuristic.

`try_parse` is documented to **return `None`** when a payload is not a valid message —
that is the contract the entire format rests on, since a wire-type-2 payload is a
sub-message if it returns a list and raw bytes otherwise. But `read_varint` *raises* on a
truncated or over-long varint, and nothing caught it. The exception propagated through
`parse()` and made a whole face unreadable, instead of the one bad field being treated as
opaque bytes — which is all it needed to be.

Because the damage sits in a *nested* payload, which is the common case, this is not a
corner. Fix: `try_parse` wraps its body and returns `None` on `ValueError`.

**After the fix all 25 faces reach the schema layer, and all 17 rejections are
`SceneGraphError`.** Zero are protobuf-layer errors.

One existing test changed, and it is worth being explicit about why. It asserted that
`pb.parse(damaged)` raises for a face with one byte flipped inside a nested slot. Under the
corrected contract the payload simply becomes opaque bytes and the top-level parse
succeeds — so `pb.parse` no longer raises. The property the test's own docstring cares
about is *"used to yield a model with y=34, and no error anywhere"*, and that still holds:
`emit.parse_face` now refuses with `glyphs f2: f2 must be a sub-message, but its payload
is b'...'`, naming the damaged element, where before the error came from a varint deep in
the tree and said nothing. The test now asserts that, at the layer where the property
lives.

505 tests green.

---

## 17. `ability.xml` and `hashCode` — two members the format has and the tool ignored

Found by asking a question this project had never asked: **what else is in the ZIP?**
`.hwt` has been opened as an archive since hour one, but only `com.huawei.watchface`,
`description.xml` and `preview/` were ever looked at.

Across all 25 faces:

| Member | Faces |
|---|---|
| `com.huawei.watchface`, `description.xml`, `preview/*` | 25 / 25 |
| **`ability.xml`** | **1** — `floweyundertale1.1` |
| **`hashCode`** | **1** — `floweyundertale1.1` |

Both are optional. Neither is in `did_use.md`, which lists the archive contents as four
entries and calls that the layout.

### 17.1 `hashCode` — fully decoded **[P]**

Four comma-separated, **uppercase hex SHA-256** digests. Three reproduce exactly, in this
order:

```
[0] sha256(description.xml)
[1] sha256(com.huawei.watchface)
[2] sha256(ability.xml)
[3] UNKNOWN
```

**[U] digest 3.** Tested and *excluded*: every archive member, every pairwise and triple
concatenation of members in all orders, the three digests re-joined with and without
separators in both cases, and the raw 32-byte digests in both orders. None matches. It is
plausibly a signature over a store-side key, or a hash of a record that is not in the
archive. **Not guessed.**

**This has a consequence for any builder.** `digest[1]` is a hash *of the watchface*, so
editing the scene graph or any image **invalidates it**. Carrying `hashCode` through
unchanged leaves a *stale* hash — the "reports success while using stale inputs" failure
the original handoff warns about, in a new place. `cli.py repack` now recomputes the three
it can and prints that it cannot do the fourth.

### 17.2 `ability.xml` — capability bitmaps **[P]** structure, **[U]** meaning

```xml
<attribute>
    <dataType>00000000000000000010000001000100,00001000000000000000000000000000,...</dataType>
    <valueType>00000000000000000000000000000000,00000000000011000000011110100000,...</valueType>
    <xmlType>00001100000000000000000000000000,00</xmlType>
</attribute>
```

Comma-separated groups of 32 bits, MSB-first:

| Tag | Bits | Set in `floweyundertale` |
|---|---|---|
| `dataType` | 86 | 18, 25, 29, 36 |
| `valueType` | 580 | 44, 45, 53, 54, 55, 56, 58, 64, 65, 66 |
| `xmlType` | 34 | 4, 5 |

So the face **declares which data types and value types it uses**, as bitmasks. That is a
real capability vocabulary and it is the right shape of thing — but it does **not** decode
to the payload field ids, and that was measured rather than assumed:

* `floweyundertale` uses payload fields `{50, 51, 59, 60, 61, 62, 64, 70, 71}`;
* MSB-first `valueType` overlaps on **one** id (64);
* byte-reversed within each group overlaps on **two** (50, 51).

Neither bit order explains it. So `ability.xml` is a *different* vocabulary — most likely
the theme-store submission's capability declaration, including capabilities beyond what the
scene graph binds — and the field-id mapping is still **[U]**.

Recorded because a negative result with a measurement attached is worth more than a
speculation, and because one file in twenty-five carrying something unexamined is a
reminder that "I have read every member of every sample" was never true.

### 17.3 The bug this found

`cli.py repack` had a **hardcoded four-member list**. An unpack/edit/repack cycle of
`floweyundertale` reported success and produced an archive **missing `ability.xml` and
`hashCode`** — silent data loss, in the same family as the stale-`bg.rgba` bug the original
handoff lists first among the ones that cost time.

`repack` now carries through every other file in the staged tree, excludes its own output
when that is written inside the tree (`repack d d/out.hwt` is a natural thing to do), and
recomputes `hashCode`. Two regression tests in `tests/test_corpus.py`.


---

## 18. Byte-level audit across all 25 faces

Run because "have you checked the bytes" is a fair question to ask twice. Everything in
sections 1–3 is a byte-level claim; this section is the sweep that confirms or breaks each
one against all 25 faces at once, and records the two places where the sweep found
something the four-face analysis had not.

### 18.1 Holds on 25/25 **[P]**

| Claim | Result |
|---|---|
| header magic is `2` | 25/25 |
| header `pad` (5th u32) is `0` | 25/25 |
| `16 + xmllen + indexlen + bloblen == filesize` | 25/25, zero exceptions |
| index chains contiguously **including `i = 0`** | 25/25, zero breaks |
| last entry ends exactly at `binlen` | 25/25 |
| index length is a multiple of 8 | 25/25 |
| image magics are only `0x88882345` and `0xf5652345` | **1610 images: 1568 + 42, no third** |

Index entry counts span 7 (`yellowanalog`) to 126 (`14e2n`) — a 18x range, so none of the
above is an artefact of one face's size.

### 18.2 Entry 0, measured again **[P]**

| `(offset, is_image)` | Faces |
|---|---|
| `(8, True)` | **23** — every vendor face |
| `(0, True)` | 1 — `crazy.hwt`, mine |
| `(0, False)` | 1 — `jetbrains.hwt`, mine |

Unchanged from §3.2 and still **[U]** why 8: with no vendor face at any other offset and
only two of my own, "skip the 8-byte per-image header of the entry that overlaps itself"
stays a hypothesis with no support beyond its own reasoning.

### 18.3 The ZIP layer: FOUR packers, not one **[P]** — and the cause was not a ZIP field

> ⚠ **SUPERSEDED BY §21.** The conclusion below ("ZIP timestamps and Huawei toolchain
> flags") was **wrong**, and wrong in an instructive way: it was a *correlation* read as a
> cause. Which faces round-tripped was observed; the fields that differ were not.
> Decomposing the mismatch one field at a time shows every ZIP metadata field this project
> writes **already matches** on the `pack.js` family, and the sole difference is the
> compressed stream — because Python here links **zlib-ng**. §21 has the measurements and
> §21.3 the corrected table. What follows is kept so the error is not repeated.

This is what the audit found that four-face analysis had not. Grouping all 113 entries of
all 25 faces by `(flag_bits, len(extra_field))`:

| flags / extra | Faces | Meaning |
|---|---|---|
| `(0, 0)` | **11** | plain, no data descriptor, no extra |
| `(0, 36)` | **9** | carries an NTFS timestamp field (header id `0x000a`, 32-byte payload) |
| `(0,0)` **and** `(8,0)` | **5** | mixed: some entries use a trailing data descriptor |

So the container is not one shape. `hwt/archive.py` writes **one** — flags `0`, no extra
field — which is why whole-file byte-identity is **2 of 25** while the payload inside is
**25 of 25** (`WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md` §2).

~~So the container is not one shape. `hwt/archive.py` writes one — flags `0`, no extra
field — which is why whole-file byte-identity is 2 of 25.~~ **§21 supersedes this**: the
"one shape" was right about what the writer emits and wrong about why it fails to match.

**The NTFS payload is a placeholder, and that is worth knowing.** 41 distinct payloads
across the corpus, but the high dword of all three FILETIMEs in every one of them is the
same constant (`0x01d86855`); only the low dword varies. A real timestamp would move the
high dword between faces. So the packer wrote a fixed date with varying sub-second junk —
reproducible in *shape* but not in *value*, and not worth reproducing. **[U]** what the
fixed date is supposed to mean.

`reference/docs/did_use.md` records the original author hand-writing a ZIP writer for
"forward slashes, deflate 9, fixed DOS timestamp for reproducibility". That fixed-timestamp
choice is precisely what makes byte-identity achievable at all, and this section says which
one is achievable.

---

## 19. Hardware readings — the widget box is narrower than the evidence said

Read off a Band 6, 2026-10-04.

### 19.1 The firmware clips, and does not clear **[P]**

A type-10 (steps) widget with a **60 px** box drew a step count of **6774 as `677`**.

* **20 px per digit.** Three digits fitted in 60 px, so the firmware's textbox font is
  20 px wide. That is the only figure in `maker/config.py` that came off the device rather
  than out of somebody's design.
* **The box is not cleared before drawing.** Reported independently as the "0 1 bug" and the
  "6 7 bug": when a value changes width, **the previous value stays visible** behind the new
  one. So this is not only clipping -- it is a stale-pixel compositing behaviour, which is
  the first direct evidence about §4.3 item 7.

### 19.2 `WIDGET_MIN_WIDTH` corrected **[P]**

`{10: 60, 11: 40, 17: 40, 21: 30}` was derived from `BLACKRED`'s geometry, and its own
comment said so: *"evidence, not a proved limit"*. The Band 6 proved it wrong. Now sized
from 20 px/digit for each metric's largest value:

| type | metric | max digits | px |
|---|---|---|---|
| 10 | steps | 5 (99 999) | **100** |
| 11 | heart rate | 3 (250) | **60** |
| 17 | battery | 3 (100) | **60** |
| 21 | weather / temperature | 3 | **60** |

**This rejects `crazy.toml` as written** -- all four of its widget boxes are too narrow, and
they shipped. The gate did its job: the comment above it already predicted this, *"a short
value renders perfectly and a long one loses digits"*, and `crazy.toml` was built when the
gate was satisfied by 60 px.

### 19.3 Other readings **[P]**

* **Weather renders `--`** when the phone has sent no weather data, with no crash and no
  blank box. Consistent with GadgetBridge replying `WEATHER_DISABLED`. So a textbox widget
  with no data draws a firmware-supplied placeholder, which is worth knowing before
  offering weather in the UI.
* **Heart rate rendered in its configured colour** (`255, 90, 90`), so `[widgets].colour`
  reaches the panel.

### 19.4 Probes, and what they are for

`tools/make_probes.py` builds three faces into `output/`. The band is the oracle and the
reader is a human, so every probe is designed to be **read off the screen** -- no camera is
needed for any of it.

| Probe | Question | How to read the answer |
|---|---|---|
| `probe_widgets` | What does each of the 18 widget type codes draw? | read down 18 rows; **blank is a result** |
| `probe_alpha` | Does the firmware honour per-pixel alpha? | left half opaque red, right half 50% -- same brightness means alpha ignored |
| `probe_slotindex` | Is `T_SLOT.f1` load-bearing or a label? | four digits with indices 5,3,1,0 -- collide or vanish means it matters |

Two guards had to be relaxed for probe A, and both relaxations are correct in their own
right rather than being probe-specific concessions:

* the config layer accepted only the four **identified** widget codes. It now accepts all
  **18 that the corpus proves exist** (`WIDGET_TYPES_KNOWN`), which means a face can finally
  name any of the 14 undocumented vendor widgets instead of being refused.
* `[[slots]]` gained an `index` key. Without it there was no way to write a slot index that
  is not contiguous from 0, so the question could not be asked at all.

The probes are installed **alongside** the daily driver; adding a face does not replace the
active one.

---

## 20. Hardware probe results — the Band 6 answers

Three probes, read off the panel on 2026-10-04. No camera was involved: the oracle is a
person reading the screen. All three are reproducible with `python3 tools/make_probes.py`.

### 20.1 Per-pixel alpha **is** honoured **[P]** — closes §4.3 item 7, in part

`probe_alpha` drew the left half opaque red and the right half 50% alpha red. **The right
half is darker.**

So the firmware composites the background image over its own ground using the image's alpha
channel. This is the first direct evidence about compositing in the whole project, and it is
good news: every glyph in the 25-face corpus is opaque-or-transparent, so **no corpus byte
ever exercised this**, and the assumption was untested until now.

What it does *not* settle: whether a widget body or a glyph layer can be translucent, and
whether layer order is honoured when two translucent layers overlap. Those need a probe with
two overlapping translucent layers.

### 20.2 `T_SLOT.f1` is **not** load-bearing **[P]** — closes §13 item 8

`probe_slotindex` wrote four digits at x = 6, 53, 100, 147 with slot indices **5, 3, 1, 0**
instead of 0, 1, 2, 3.

**The band rendered `0 8 1 3`** — all four digits, left to right, none colliding and none
missing. (The reading also fixes the wall-clock at **08:13** at the moment of the test,
since the four fields are hours-tens, hours-ones, minutes-tens, minutes-ones.)

So `T_SLOT.f1` is a pure label. Every emitter may number slots as it likes, and the
"number contiguously from 0" advice in §11 is a convention for readability, not a
requirement. That is the opposite of what 25 faces suggested, because **nothing in the
corpus ever varied it** — all 25 number contiguously, which is why the question looked
unanswerable from bytes.

### 20.3 The widget **type code does not select the metric** **[P]** — refutes §9.2

This is the significant one, and it contradicts the spec.

`probe_widgets` drew **18 rows**, one per widget type code, holding `selector = 0` and
`field = 134` constant across every row and varying **only** the type code.

**All eighteen rows rendered the same value, with no exceptions.** The test was at 08:1x
with a step count of **9489**, and steps is the metric `selector = 0` selects — so all
eighteen drew *steps*.

Confirmed on re-reading: the only other number visible on the panel was the **minutes-tens
digit from the time slot**, which is not one of the eighteen boxes. So there were zero
exceptions across eighteen distinct type codes — not "most matched" and not "a few
differed".

**Therefore:**

* `T_WIDGET.f8` — the type code — **does not select the metric.** It is not part of the
  selector. Eighteen different codes produced identical output.
* §9.2's central claim is refuted. It read *"the pair `(f8.f8, f5)` **is** the metric
  selector"* from four observed pairs in two faces, and inferred a stable enumeration from
  them. The pairs are real; the inference that the *type* participates is wrong. A
  four-point correlation cannot distinguish "the pair selects" from "`f5` selects and the
  type happens to co-vary in every face that uses it" — and the corpus co-varies because
  designers use the conventional pair, which is exactly the kind of agreement that looks
  like causation in a small sample.
* `f5` alone is the selector, which is **simpler** than the pair and is what an emitter can
  actually rely on.

### 20.6 `T_WIDGET.f5` IS the metric selector — the table, read off the device **[P]**

`probe_selector` (probe D) held the type code at **10** for all ten rows and varied `f5` over
**0..9**. The Band 6 returned:

| `f5` | Rendered | Metric | Confidence |
|---|---|---|---|
| 0 | **9490** | **steps** | **[P]** — checked against the band's own counter; moved 9489 → 9490 → 9490 across probes, so the binding is live |
| 1 | 321 | **[U]** | three digits, no data source identified |
| 2 | **78 → 88** | **heart rate** (bpm) | **[P]** — checked against the watch, and it moved 78 → 88 between runs |
| 3 | **21** | **stress** (latest reading) | **[P]** — checked, correct |
| 4 | **-12** | **temperature** | **[P]** — drew `--` until weather was pushed to the band, then `-12`. Negative, so Celsius |
| 5 | `--` | **[U]** | still no data after weather was pushed, so it is not a weather field |
| 6 | **50** | **wind speed** (km/h) | **[P]** — also `--` until weather was pushed. Two digits, so plausibly km/h rather than m/s; **[U]** on the unit |
| 7 | *(empty box)* | **[U]** | box drawn, nothing in it |
| 8 | *(empty box)* | **[U]** | box drawn, nothing in it |
| 9 | **81** | **battery %** | **[P]** — checked against the band |

**Six of ten are now [P]: steps, heart rate, stress, temperature, wind speed, battery.**

Two of them (`f5=4`, `f5=6`) were `--` until weather was pushed and became live values
immediately after. That is a clean demonstration that the `--` rows were a **missing data
source, not an invalid selector** — which distinguishes two explanations the reading alone
could not separate, and is why pushing weather was worth doing.

**`f5` alone selects the metric. The type code does not participate.**

This is decisive rather than suggestive, because it was run at a *single* type code. My
spec's four observed pairs were `(10,0)` steps, `(11,2)` heart, `(17,9)` battery,
`(21,4)` weather. Probe D used **type 10 on every row** and got **steps at `f5=0`, heart at
`f5=2`, battery at `f5=9`, weather at `f5=4`** — the same `f5` values, with the type no
longer co-varying. The pairs are a convention designers follow, not a mechanism.

**§9.2 is therefore wrong and is superseded by this table.** Its error is worth naming
precisely, because it is a mistake this project has made before: it read causation out of a
four-point correlation in a corpus where the two fields never varied independently. Every
face that uses `f8` uses the conventional pair, so "the pair selects" and "`f5` selects"
were indistinguishable from the bytes — and only a probe that holds one constant can tell
them apart.

**What this unlocks.** A widget can now be authored from `f5` alone: steps, heart rate,
stress and battery are available with live values, and weather renders a placeholder rather
than failing. `maker/config.py` treats `type_code` as required and the selector as derived
from it by `WIDGET_SELECTORS[type_code]` — that coupling is now known to be backwards, and
is the next thing to fix.

**Still open:** `f5=1` (321), `f5=5` (`--` even with weather flowing, so not a weather
field), and `f5=7` and `8` (empty boxes). Six of ten identified is enough to author a face
showing real health and weather data with no guessing — and `f5=7`/`f5=8` drawing an **empty
box** rather than `--` suggests the binding resolved to something that renders nothing, which
is a different state from "no data" and may be worth a separate probe.

The next probe worth building: **one face, all six [P] selectors side by side**, so the
whole known vocabulary is visible at once and any future reading can be compared against a
baseline face. That is also the first face in this project that would be genuinely useful as
a daily driver rather than as an instrument.

### 20.4 Gallery previews: present, and alpha-correct — one discrepancy measured **[P]**

The probe faces **do** show a preview in the gallery — the missing-thumbnail problem of
§19 is not reproduced, and entry 0 is a real 126×238 image in all three. But the **colours in
the thumbnail do not match the face**.

So the thumbnail is rendered by a path whose colour handling differs from the panel's. Worth
knowing before treating the preview as ground truth for anything but layout: a user picks a
face from the gallery and gets slightly different colours on the wrist.

**Measured, and the flattening is not the bug.** `probe_alpha` has a known-correct source --
left half opaque red, right half 50% alpha red -- so it can be checked rather than eyeballed:

| | left | right |
|---|---|---|
| source PNG | (255, 0, 0, 255) | (255, 0, 0, **128**) |
| entry 0 thumbnail | (255, 0, 0, 255) | (140, 12, 12, 255) |
| `preview/cover.jpg` | (254, 0, 0) | (140, 12, 11) |
| `preview/icon_small.jpg` | (254, 0, 0) | (140, 12, 11) |

Both JPEGs flatten against the **black** ground, giving dark red -- not the pale pink a
flatten against white would produce, which was the plausible bug. So the alpha path is right
in all three members.

**One real discrepancy:** the composite lands at **(140, 12, 11)** where a straight sRGB-space
blend of 50% red over black gives **(127, 0, 0)**. Red is 13 high and green and blue are 12
high where they should be 0 -- a small lift across all three channels, which is the
signature of a blend in the wrong colour space rather than a rounding error. It is cosmetic
at this magnitude and **[U]** as to cause.

The user-reported "preview colours are all wrong" is therefore **not yet reproduced** on the
one face whose correct rendering is known. Needs the specific face and what was expected.

### 20.5 What is now settled, and what is still open

| Question | Status |
|---|---|
| Per-pixel alpha in the background | **honoured** |
| `T_SLOT.f1` load-bearing? | **no — a label** |
| Does the widget type code select the metric? | **no** — refutes §9.2 |
| `T_WIDGET.f5` alone selects the metric? | **[P]** — §20.6, probe D ran; six of ten identified |
| 18 widget type codes — what do they mean? | **[U]** — and now known *not* to be the metric |
| Translucency on widget bodies / glyph layers | **[U]** |
| Layer order with two translucent layers | **[U]** |
| Thumbnail colour mismatch | **[U]** |
| Data field ids 50…247 | **[U]** — unchanged; firmware closed |
| Whole-file byte-identity gap | **[P]** — one cause, and it is not a ZIP field. §21 |

---

## 21. The ZIP wrapper decomposed — four packers, and one cause **[P]**

Run because §18.3's explanation of the 2/25 whole-file gap ("ZIP timestamps and Huawei
toolchain flags") was **never decomposed**. It was read off which faces happened to match.
That is the same mistake §9.2 made and §20.6 corrected: a correlation in a corpus where
the fields never varied independently, read as causation. Holding the member payloads
constant and varying one ZIP field at a time gives a completely different answer.

```
python3 tools/zip_audit.py            # raw walk of every header
python3 tools/zip_diff.py             # the same, attributed field by field
python3 tools/zip_diff.py --deflate   # check every stream against reference zlib
pytest tests/test_zip_layer.py -q     # 13 tests; the claims as gates
```

### 21.1 The corpus is four packers, not one **[P]**

The central directory's **`version made by`** field splits all 25 faces into four groups,
with **no face carrying two values** and none ambiguous:

| `version made by` | Faces | Host | Reads as |
|---|---|---|---|
| `0x000a` | 6 | 0 (MS-DOS) | version 10 — older than ZIP 2.0 features these files use |
| `0x0014` | 5 | 0 (MS-DOS) | version 20 — **the value `hwt/archive.py` emits** |
| `0x003f` | 9 | 0 (MS-DOS) | version 63 |
| `0x032d` | 5 | **3 (Unix)** | version 813 |

Three of the four stamps are **not a Huawei host**, which is the first thing wrong with
"the Huawei toolchain". The ZIP recipe per packer, measured:

| `made by` | central extra len | flags | stored member | `preview/` dir entry |
|---|---|---|---|---|
| `0x000a` | 0 | 0 | none | 5 of 6 |
| `0x0014` | 0 | 0 | none | 0 of 5 |
| `0x003f` | **36** | 0 | `preview/` | 9 of 9 |
| `0x032d` | 0 | **0 and 8** | `preview/` | 5 of 5 |

**`0x000a` and `0x0014` are not separable on those three fields** — identical extra length,
flags and stored members, differing only in the stamp and in directory-entry presence. So
even "the packer" was not a sufficient variable on its own.

**One field is not predicted by the packer at all.** Whether a `preview/` directory entry
is present is a per-face decision: 19 of 25 have one, and among the six that do not, five
are `0x0014` but one is `14e2n` at `0x000a` like five faces that *do*. Asserting a
packer-level uniformity here would have been wrong, and one test does assert the
exception by name.

### 21.2 The NTFS extra field is **central-directory only** **[P]**

§18.3 reported the 36-byte extra field as if it were a property of an entry generally. It
is not — it appears in **41 central directory entries** and in **zero local file headers**:

| | `(flags 0, extra 0)` | `(flags 0, extra 36)` | `(flags 8, extra 0)` |
|---|---|---|---|
| **local** headers | 91 | **0** | 22 |
| **central** entries | 50 | **41** | 22 |

`zipfile` never surfaces this difference, because it reads the central directory. Any
audit built on `zipfile` therefore cannot see the asymmetry that distinguishes the `0x003f`
family — which is why §18.3 got the grouping wrong in the first place.

### 21.3 The cause was not a ZIP field at all **[P]**

Decomposing the mismatch on the `0x0014` family, field by field:

| Field | Our writer vs. original |
|---|---|
| local file header, first 18 bytes | **identical** |
| local name / extra field | **identical** |
| central `version made by`, flags, method, extra length | **identical** |
| EOCD — all fields **except** `cdoff` | **identical** |
| EOCD `cdoff` | differs, *because* the streams are shorter |
| **compressed stream, every member** | **differs** |

So the ZIP metadata was **already correct** and needed no reverse-engineering at all. What
remained is the deflate stream, and the cause is that **this interpreter's `zlib` is
zlib-ng** — a different, equally correct implementation that emits different bytes at the
same level:

| implementation | level 9 on the 500,482-byte member | reproduces the original? |
|---|---|---|
| **reference zlib** (node 22, `process.versions.zlib = 1.3.1-e00f703`) | **218,376** | **yes, byte for byte** |
| **zlib-ng** (`ZLIB_RUNTIME_VERSION = 1.3.1.zlib-ng`) | 212,495 | no |

Verified directly: `zlib.deflateRawSync(data, {level: 9})` in node against the member
extracted from `beloved-IA19E (FULL).hwt` returns **`true`** for buffer equality.

**Reference zlib is not reachable from Python on this machine.** `/usr/lib/libz.so.1` is
also zlib-ng; `python3-zlib-ng`, `isal` and `backports.zlib` are all absent. Node links
reference zlib, so `hwt.archive.reference_deflate` shells out to it, and
`hwt.archive.zlib_is_reference()` makes the runtime askable rather than assumed.

### 21.4 What the whole-file number actually is

It **depends on which zlib is linked**, and quoting it without that qualifier is what made
§18.3 wrong:

| runtime | `pack.js` family (3 faces) | this project's own builds (2) | total |
|---|---|---|---|
| zlib-ng | 0 | 2 | **2/25** |
| reference zlib | **3** | 0 | **3/25** |

The three `beloved-IA19E*` faces become byte-identical under reference zlib — measured,
not asserted (`test_reference_deflate_reproduces_the_packjs_bytes_when_node_is_available`).
The 20 faces from the other three packers differ in ZIP fields a builder would have to
reproduce: the `0x003f` family's NTFS placeholder timestamps, the `0x032d` family's
trailing data descriptors, and their different `version made by` stamps. That work is now
**specified** rather than guessed at, and it is not worth doing — reproducing a vendor
packer's placeholder timestamps buys nothing a builder needs.

### 21.5 One bug this found, in my own new code

`reference_deflate`'s first version returned the members **unchanged** when node failed,
"so a caller always gets a valid archive". It does the opposite: `write` cannot tell an
uncompressed payload from a deflate stream, so the caller fed 500 KB of raw data in as the
compressed stream and produced an archive of **580,964 bytes** against an original of
**297,936** — larger than the input, silently invalid, and reported as success.

That is the "reports success while using stale or reduced inputs" failure the original
handoff warns about, arriving in new code written while fixing exactly that class of bug.
It now **raises** `ReferenceZlibUnavailable`, because a build that cannot deflate correctly
should stop rather than write something else.
