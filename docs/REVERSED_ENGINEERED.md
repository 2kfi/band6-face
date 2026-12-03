# REVERSED_ENGINEERED.md — the HUAWEI Band 6 `.hwt` format, end to end

**What this is.** A single document covering everything that has been established about the
HUAWEI Band 6 `.hwt` watch-face format: the byte layout, the scene-graph schema, what the
hardware was measured to do, what has been refuted, and what is still open. Written to be
read by someone who has not seen any of the earlier notes.

**How to read it.** Every claim carries an evidence tag:

| Tag | Meaning |
|---|---|
| **[P]** | **Proved.** Readable from the bytes, decoded from image pixels, or confirmed on a Band 6. Reproducible with the tools in §12. |
| **[I]** | **Inference.** Consistent with every observation, not uniquely determined by them. The supporting evidence and the competing reading are both stated. |
| **[U]** | **Unknown.** Recorded faithfully; no meaning asserted. |

**Never trust a number here without its layer.** The single most repeated mistake in this
project was quoting a figure without saying what it measures. §1 is the layer table and it
exists because that mistake was made repeatedly, by me, for a long time.

**Reproduce everything:**

```
python3 tools/corpus.py          # state, one number per layer. RUN THIS FIRST.
python3 tools/cover_probe.py     # the vendor-cover mining. Run this second.
python3 tools/audit_bytes.py     # container invariants
python3 tools/zip_audit.py       # every ZIP header, from raw bytes
python3 tools/zip_diff.py        # which ZIP field breaks byte-identity
python3 tools/survey.py --census ../watchfaces/*.hwt
python3 -m pytest tests/ -q      # 581 passed, 34 xfailed, 16 xpassed
```

---

## 1. State, by layer

These numbers are **not** interchangeable. Quoting the wrong one is how I misled myself and
anyone reading my summaries.

| Layer | Result | Notes |
|---|---|---|
| Container + header + index invariants | **25/25** | every invariant in §3.1 |
| Images decoded | **1610/1610** | zero failures, both magics only |
| `com.huawei.watchface` payload round-trips | **25/25** | the actual format |
| **Scene graph parses** | **8/25** | ← the entire remaining gap |
| **Scene graph re-emits byte-identically** | **8/25** | |
| Whole `.hwt` byte-identical | **2/25** on zlib-ng, **3/25** on reference zlib | **not** a ZIP-field problem — §10 |
| Faces the builder can author | 3 hand-written configs | `baseline.toml`, `crazy.toml`, `band6-face.toml` |
| Metric selectors identified | **7** | §7 — 5 of the corpus's 13 values, plus 2 the vendors never use (`f5` 3 and 6) |
| Selector **shapes** read from covers | **10** of 13 | §7.4 — digit count, decimals, icons, words |
| Vendor covers mined | **21 of 21** | §7.7 — exhausted; what remains needs a *second* render |
| Widget `(type, selector)` pairs known | **13** | §7.3 — the spec documented 8 |
| Test suite | **581 passed**, 34 xfailed, 16 xpassed | 631 collected |

**About the 8/25.** That is the *scene-graph schema* layer only. The container, the codec and
all 1,610 images were solved from the start. Quoting "8/25" as the state of the
reverse-engineering was wrong and I did it repeatedly.

**About the 2/25.** See §10: the cause is that Python here links **zlib-ng**, which emits
different DEFLATE bytes at the same level than reference zlib. It is one cause, it is not a
ZIP field, and the number depends on the runtime.

---

## 2. The format in one page

`.hwt` is a **ZIP** containing:

```
com.huawei.watchface     the binary format proper
description.xml          gallery metadata
preview/cover.jpg        506 x 960, the vendor's own render of the face
preview/icon_small.jpg   206 x 390
```

Two counts that are easy to conflate and were: **21** of 25 carry `preview/cover.jpg`, and
**19** of 25 also carry a `preview/` **directory entry**. Separately, one face
(`floweyundertale1.1`) carries two members nothing documents: **`ability.xml`** and
**`hashCode`**. See §8.

`com.huawei.watchface`:

```
0      16 B    header: <2H3L> = magic(u16), scene_len(u16), index_len(u32), blob_len(u32), pad(u32)
16     scene_len    protobuf scene graph
+      index_len    N x <2L> (u32 offset, u32 size), relative to bin_start
+      blob_len     image blob
```

---

## 3. Container, index and codec

### 3.1 Container invariants — 25/25 **[P]**

* `16 + scene_len + index_len + blob_len == filesize`
* `index[i].offset + index[i].size == index[i+1].offset` for all `i < N-1`, **including i=0**
* `index[N-1].offset + size == blob_len`
* `pad == 0`, always
* index length is a multiple of 8
* header magic is always `2`

**`<2H3L>` must be explicit.** The prefix-less `2H3L` **raises on Python 3.14 / LP64**,
because native mode aligns `L` to 8 bytes. This cost real time.

### 3.2 Image index **[P]**

* Image ids in the scene graph are **3 ASCII digits, 1-based**. Lowest addressable is `"002"`;
  `image_id(999)` would be 4 digits and is rejected.
* **Entry 0 is a real image** — a 126×238 `f5652345` pair thumbnail, outside the id space
  because the ids skip it. **23 of 25** faces have one; the two exceptions are mine.
* A builder with no thumbnail must still satisfy the `i = 0` chain case. The only pair that
  names no span and keeps the chain is `(0, 0)`. Writing the corpus's offset `8` with size `0`
  satisfies neither.
* Entry 0 sits at **offset 8** in all 23 vendor faces. **[U]** why.

### 3.3 Image blob — the codec **[P]**

```
u32 magic  0x88882345 normal | 0xf5652345 horizontal-pair variant
u16 width
u16 height
pixels...  BGRA, RLE
```

* Escape: `89 67 45 23` + `B G R A` + `u32 LE count` → emit `count` pixels.
  (Independently corroborated: a third-party extractor in the wild tests exactly
  `B==137, G==103, R==69, A==35`.)
* **The encoder emits an escape for runs ≥ 2, not ≥ 3** — required for byte-exactness.
* **Runs merge across row boundaries.** Per-scanline grouping is a bug; it emitted a
  full-width run 368 times.
* `f5652345`: every stored element expands to **2 horizontal pixels**; data is `w/2 × h`.
  Proved numerically — the shortfall under ×2-on-escapes-only was exactly the single-pixel
  count.
* **Wire types are `0` and `2` only** — 25/25 faces, thousands of fields, zero exceptions.
  A claim from the 4-face era that *survived* the larger corpus.
* `MAX_IMAGE_PIXELS` = 1,048,576. Largest image in the corpus is 71,392 px.

---

## 4. The scene graph

Protobuf. Ascending field order in **every** message, 25/25 **[P]** — an emitter may rely on
it. Wire types `0` and `2` only.

### 4.1 Message catalogue

**`T_TOP`** — the root. `f1` = `T_GROUP` **repeated**, `f2` = title, `f3` = theme id. Group
ids only `0..3`; 0 and 1 always present, 2 and 3 optional.

**`T_GROUP`** — `f1` id, `f2` (always 0, **[U]**), `f3` (conditionally present, always 0,
**[U]**), `f4` group-level image id, `f5`/`f6` = `T_SLOT` repeated, `f7`/`f8` widget
descriptors, `f9` a multi-image block.

**`T_SLOT`** — `f1` index, `f2` **form code**, and exactly one payload field chosen by it.

| `f2` | Payload | What it draws | Corpus |
|---|---|---|---|
| 0 | `f3` = `T_TEXTBOX` | a firmware-rendered metric value in an explicit RGBA box | 40 |
| 1 | `f4` = `T_IMG` | one static image at a position. **No data binding.** | 50 |
| 2 | `f5` = `T_GLYPHS` | exactly one image from a per-value table | 163 |
| 3 | `f6` = `T_NUMBER` | a digit font, one glyph per digit of a live value | 28 |
| **5** | `f8` | **an analogue clock hand** | **18**, 7 faces |
| **6** | `f9` | uncharacterised | **3**, 1 face |
| **7** | **`f10`** | **see §4.1.1** | **6**, 1 face |
| **10** | **`f11`** | uncharacterised | **3**, 3 faces |

Counts are widget **child** slots (`T_WIDGET.f6`), which is where the form code appears in
every face that uses one.

### 4.1.1 Forms 7 and 10 — found by walking the corpus, not by reading a face **[P] existence, [I] meaning**

Neither form is in the four-face schema, in §15.3's extension, or in any earlier note. They
were found by `tools/cover_probe.py` asking a question nobody had asked — *what is `f2` set to
on every widget slot in the corpus?* — rather than by reading a face closely.

Verified from the raw bytes, with each slot **re-encoding exactly**, so the read is not a
misparse:

| form | payload field | instances | faces | `f8` types it appears under |
|---|---|---|---|---|
| **7** | **`f10`** | 6 | `14it` | 10, 11, 12, 16, 21, 25 |
| **10** | **`f11`** | 3 | `clover`, `prk5_odo`, `turbocharged3` | 17, 21 |

**Form 7 is almost certainly an analogue clock hand — [I], and the reasoning is worth
recording.** Its payload is near-identical across all six instances and decodes as:

```
f1 = "034"                                   an image id, the needle
f2 = RECT { x, y, 52, 52 }                   a square dial box
f3 = { 26, 16, 32, 24 }                      four shape parameters
f4 = 4
f5 = 0
f6 = 360                                    <-- the full sweep, in degrees
f7 = 161                                    varies per instance
```

`f6 = 360` is the signature §15.3 used to identify form 5 as a hand, and the square
`{_, _, 52, 52}` box and the small-integer shape tuple match the hand-generator description
there. So the corpus appears to carry **two spellings of the same element** — form 5 with the
payload in `f8`, form 7 with it in `f10` — differing in payload field number and slightly in
internal layout.

**[U]** is what the two spellings mean, why both exist, and whether the firmware renders them
identically. Confirming it needs the §15.3 experiment: build an analogue face, install it,
read the hands at a known time. That experiment is still the right one, and it now has two
forms to test rather than one.

**This is a correction to my own spec, made by a tool, on a question I had stopped asking.**
The scene-graph schema was declared "0, 1, 2, 3, then 5 and 6" and left there.

**`T_WIDGET`** — the `f8` container. `f1` index, `f5` = box rect, `f6` = child `T_SLOT`s,
`f7` present-and-empty **or absent**, `f8` = the type code.

### 4.2 The glyph lookup rule **[P]**

For a form-2 slot, **exactly one glyph is drawn**, at position `f2`, chosen by `table[value]`
where `value` is the value of data field `f3` and indexes **from 0**.

The `f1` list is **not** a strip and **not** a sequence of characters. It is a lookup table.

*Proof.* Decode every referenced image to pixels, then compare against the vendor's own
`preview/cover.jpg`. `IA19E`'s cover shows `10` over `08`, and the four clock slots resolve to
indices 1, 0, 0, 8 — hours tens, hours ones, minutes tens, minutes ones. Independent
confirmation without any preview: `BLACKRED`'s hours-tens table has **3** entries and
minutes-tens **6**, which only makes sense for a 24-hour clock.

**Consequence: field 52 (day of week) is 1-based** (`1=MON .. 7=SUN`), with index 0 a filler
duplicating index 1. Proved because an 8-entry table with `FRI` at index 5 selects `SAT` under
the 0-based reading.

**Table length equals the value's domain.** Field 59 → 3 glyphs, 60 → 10, 61 → 6, 62 → 10.
An emitter must not assume entries are distinct: `IA19E` has a 10-entry table of ten copies of
one blank image plus one visible one.

### 4.3 Data fields **[P] exists, [U] meaning**

22 distinct field ids appear: `50, 51, 52, 59–64, 70, 71, 86, 92, 134, 135, 138, 149, 150,
153, 154, 164, 169, 244–247`.

**There is one namespace, not two** — `appeladlen`, `paper` and `superhb6` each use low *and*
high ids in the same face.

**Known:** 52 day-of-week (1-based), 53 weather condition, 59–64 hours/minutes/seconds
tens/ones, 70/71 day-of-month tens/ones, 73 temperature unit (`0=degC`, `1=degF`, proved by
decoding the two glyphs).

**Unknown, and never named:** 50, 51, 86, 92, 135, 138, 149, 150, 153, 154, 164, 169,
244–247. In particular **134/138/149/169 are never given a name** — a test scans `maker/` and
`tests/` for a human-readable label attached to those constants and fails if one appears. The
failure that guards against is *this project* quietly acquiring a label.

### 4.4 Rules an emitter must follow

1. Explicit little-endian: `struct.unpack('<2H3L', ...)`.
2. Present-but-zero-length length-delimited fields are mandatory (`T_GROUP.f4`, `T_WIDGET.f7`,
   `T_NUMBER.f2`/`f6`).
3. Ascending field order within every message.
4. Image ids are 1-based, zero-padded to 3 characters, lowest addressable `"002"`.
5. Glyph tables are unpacked repeated strings, one per value, ascending, entries may repeat.
6. Exactly one payload field per slot, chosen by `f2`.
7. Groups 2 and 3 are optional.
8. Reject **non-minimal varints**. The format uses none — zero across all 25 scene graphs —
   and permitting them lets one flipped byte lengthen a group so it swallows the buffer.

---

## 5. What has been refuted

Nine of these were mine. Kept because the mistakes are the most useful part of the record.

| Claim | Reality |
|---|---|
| *"(mine)* The `(widget type, f5)` pair **is** the metric selector" | **`f5` alone selects.** 18 type codes at one `f5` all rendered the same metric; 10 `f5` at one type code gave ten different metrics. §6 |
| *"(mine)* `T_SLOT.f1` (slot index) may be load-bearing" | **A pure label.** Indices 5,3,1,0 all rendered. §6 |
| *"(mine)* The whole-file byte-identity gap is "ZIP timestamps and toolchain flags"" | **Every ZIP metadata field already matched.** The cause is zlib-ng. §10 |
| *"(mine)* Background groups hold only form-1 slots" | **4 faces put a form-2 glyph slot in group 0** — a live data element in the background layer |
| *"(mine)* Slot form codes are 0,1,2,3" | **5 and 6 exist.** 5 is an analogue clock hand |
| *"(mine)* Widget type codes are 10,11,17,21" | **18 codes**; the documented four are just the four most common |
| *"(mine)* 12 distinct data fields" | **22** |
| *"(mine)* Fields 52–73 and 134–169 may be disjoint namespaces" | **One namespace** |
| *"(mine)* `T_GROUP.f6` never observed" | Observed |
| *"(mine)* `T_WIDGET.f7` is always present and empty" | **6 vendor faces omit it** |
| Index entry 0 "spans the header + scene graph + index" | **A real 126×238 thumbnail image** |
| `[math]::Round` is round-half-up | It is **round-half-to-even** |

### 5.1 The pattern behind nine of them

**A correlation across cases where the fields never varied independently, read as
causation.** Every vendor face that uses `f8` uses the *conventional* `(type, selector)`
pair, so "`f5` selects" and "the pair selects" were indistinguishable from the bytes. Only a
probe that holds one constant separates them.

This happened three separate times, in three different subsystems, and each was found by the
same corrective:

1. the metric selector — hold the type constant, vary `f5`;
2. the whole-file gap — hold the member payloads constant, vary one ZIP field;
3. the config coupling — hold the metric constant, vary the type code.

The general rule this yields: **if two fields never vary independently in your corpus, you
have a convention, not a mechanism.**

---

## 6. Hardware readings — a Band 6, 2026-10-04

The only evidence in this document that came off a device. Every item below was read by a
person looking at the screen; no camera was involved and none is needed.

### 6.1 Per-pixel alpha **is** honoured **[P]**

`probe_alpha` drew the left half opaque red and the right half 50% alpha red. **The right
half is darker.** The firmware composites the background over its own ground using the image's
alpha channel.

This is good news: every glyph in the 25-face corpus is opaque-or-transparent, so **no corpus
byte ever exercised this**.

Still open: translucency on widget bodies and glyph layers, and layer order with two
overlapping translucent layers.

### 6.2 `T_SLOT.f1` is **not** load-bearing **[P]**

`probe_slotindex` wrote four digits at x = 6, 53, 100, 147 with slot indices **5, 3, 1, 0**.
The band rendered `0 8 1 3` — all four, left to right, none colliding.

So every emitter may number slots as it likes. "Number contiguously from 0" is a convention
for readability, not a requirement. Opposite of what 25 faces suggested, because **nothing in
the corpus ever varied it**.

### 6.3 The widget **type code does not select the metric** **[P]**

`probe_widgets` drew **18 rows**, one per type code, holding `selector = 0` and `field = 134`
constant and varying **only** the type code. **All eighteen rendered the same value**, with
zero exceptions, at a step count of 9489.

### 6.4 `T_WIDGET.f5` **is** the metric selector — the table read off the device **[P]**

`probe_selector` held the type code at **10** for all ten rows and varied `f5` over **0..9**.

| `f5` | Rendered | Metric | Confidence |
|---|---|---|---|
| 0 | 9490 | **steps** | **[P]** — moved 9489 → 9490 → 9490 across probes |
| 1 | 321 | **[U]** | three digits, no data source identified |
| 2 | 78 → 88 | **heart rate**, bpm | **[P]** — moved between runs |
| 3 | 21 | **stress**, latest reading | **[P]** |
| 4 | −12 | **temperature**, °C | **[P]** — `--` until weather was pushed, then −12 |
| 5 | `--` | **[U]** | still no data *after* weather, so not a weather field |
| 6 | 50 | **wind speed**, km/h | **[P]** — also `--` until weather was pushed |
| 7 | *(empty box)* | **[U]** | box drawn, nothing in it |
| 8 | *(empty box)* | **[U]** | box drawn, nothing in it |
| 9 | 81 | **battery %** | **[P]** |

Two of them were `--` until weather was pushed and became live immediately after. That
cleanly demonstrates `--` means a **missing data source, not an invalid selector** — which two
explanations of the reading alone could not separate.

### 6.5 The firmware clips, and does not clear **[P]**

A type-10 (steps) widget with a **60 px** box drew a step count of **6774 as `677`**.

* **20 px per digit.** The only figure in `maker/config.py` that came off the device rather
  than out of somebody's design.
* **The box is not cleared before drawing.** When a value changes width the previous value
  stays visible behind the new one. Reported independently as the "0 1 bug" and the "6 7 bug".

So `METRIC_MIN_WIDTH` is **100 for steps** (5 digits) and 60 for everything else, and boxes
must not overlap. `crazy.toml` shipped with all four boxes too narrow; the gate's own comment
had predicted it.

### 6.6 Other hardware facts **[P]**

* Band 6, 194×368. `<screen>` must be `HWHD07` = `368*194` (GadgetBridge's
  `HuaweiWatchfaceManager.Resolution` holds a 23-entry screen table and validates it against
  the device-reported resolution).
* Sideloading works via **GadgetBridge**, not the Themes platform. Installing a face **adds**
  it to the picker; it does not replace the active one. Switch with long-press → gear.
* `description.xml` needs `title_cn` **and** `font_cn` populated or the band shows the face
  unnamed.
* Weather renders `--` with no crash and no blank box when the phone has sent none.
* `[widgets].colour` reaches the panel — heart rate rendered in its configured
  `(255, 90, 90)`.
* GadgetBridge cannot download faces off the band and cannot inject health data
  (`HuaweiActivityTrackProvider` exposes `getActivityTrack` and no send path).

---

## 7. Mining the 21 vendor covers

**This is the most under-used evidence in the project, and it is a corpus-wide oracle.**

21 of the 25 faces ship a vendor-rendered `preview/cover.jpg` at **506×960** — exactly
`506/194 = 960/368 = 2.608…×` the panel. A widget's box in the scene graph therefore maps
onto a crop of the cover by multiplication. A cover is a render **with real values in it**, so
it is the only corpus-wide evidence for what a selector displays.

`tools/cover_probe.py` walks each scene graph as bytes (the strict parser only reads 8 of 25,
and a survey that inherits the parser's blind spots cannot report them), takes every widget's
box and selector, and crops the cover.

**What a cover cannot do, stated up front:** it is a marketing render at one arbitrary moment.
A widget that happened to show `0` tells you nothing. So every reading here is
*corroboration or a lead*, never proof.

### 7.1 The `f5` vocabulary is much larger than ten **[P]**

The hardware probe only ever tested 0–9. The corpus uses:

| `f5` | Faces | With cover | `f8` type | Meaning |
|---|---|---|---|---|
| 0 | 12 | 9 | 10 | **steps** |
| **1** | 5 | 2 | 12 | **[U]** — the band also could not name it |
| 2 | 13 | 10 | 11 | **heart rate** |
| **3** | **0** | — | — | **stress — the vendors never use it** |
| 4 | 10 | 7 | 21 | **temperature / weather** |
| **5** | **0** | — | — | **[U]** — never used by a vendor |
| **6** | **0** | — | — | **wind speed — never used by a vendor** |
| **7**, **8** | **0** | — | — | **[U]** — never used by a vendor |
| 9 | 11 | 7 | 17 | **battery %** |
| **15** | 2 | 0 | 15 | **[U]** |
| **17** | 2 | 2 | 1 | **[U]** |
| **20** | 1 | 1 | 21 | **[U]** |
| **21** | 1 | 1 | 21 | **[U]** |
| **26** | 4 | 2 | 16 | **[U]** |
| **142** | 1 | 1 | 25 | **SLEEP** — see §7.2 |
| **146** | 5 | 2 | 24 | **[U]** |
| **234** | 1 | 0 | 8 | **[U]** |

**This answers the open question "is `f5` the whole vocabulary?" — no.** It extends to at
least **234**.

**And a result nobody expected: `f5 = 3` (stress), `5`, `6` (wind), `7` and `8` appear in
zero vendor faces.** The six metrics the band identified are *not* the ones designers reach
for. Any confidence interval drawn from "what do vendors use" would have missed three of them
entirely — which is the strongest argument in this document for probing rather than inferring.

### 7.2 `f5 = 142` is **SLEEP** — [P] from a vendor cover

`superhb6_band6_2_1_0` has a form-0 widget with `f5 = 142`, `f8 = 25`, `field = 134`, box
`(1, 301, 126, 60)`. Cropping that box out of the vendor cover gives:

```
Sleep
7h30m          [a Zzz crescent-moon icon]
```

Read together with the box's aspect and the icon, that is a **sleep duration**. This is the
first identification of a selector the hardware could not reach, and it came from a file that
was sitting in the corpus the whole time.

### 7.3 The `(type, selector)` pair table — **13 pairs, not 8** **[P]**

The spec documented 8 observed pairs from 2 faces. Across 25 faces there are **13**, and the
two fields are in **near-perfect lockstep**:

```
f8=10  f5=0      f8=11  f5=2      f8=21  f5=4      f8=17  f5=9
f8=12  f5=1      f8=16  f5=26     f8=24  f5=146    f8=25  f5=142
f8=15  f5=15     f8=1   f5=17     f8=8   f5=234
                                                   plus f8=21 with f5=20 and f5=21
```

**Twelve of the thirteen type codes pair with exactly one selector.** This is the *conventional
pair* table — what a builder needs to match a vendor face — and it is emphatically **not** the
mechanism. §6.3 proved the type code does not select.

The one type code that does not is the interesting one: **`f8 = 21` appears with `f5` = 4, 20
and 21**, and `zr_b6_free_3_en` carries **two widgets with the same box `(11, 8, 79, 75)`
differing only in `f5`, 20 vs 21.** Same type, same geometry, one field different — the closest
thing the corpus has to a controlled experiment, and it is direct evidence that `f5` carries
information the type code does not. §6.3 showed the converse; this shows it from the bytes.

### 7.4 What the covers corroborate, and what they cannot **[P] and [I]**

Reading the crops, with the **shape** of the value weighted far more heavily than the value
itself — for reasons that §7.5 explains.

| Selector | Faces read | Crops | Reading |
|---|---|---|---|
| `f5=0` steps | clover, paper, lemon_sport, turbocharged3 | `12587`, `65535`, `10000`, `7645` | 4–5 digits, no decimal. **Corroborates steps** |
| `f5=2` heart rate | superhb6, clover, paper, turbocharged3 | `97` in a heart icon, `83`, `255`, `97` | 2–3 digits. **Corroborates heart rate** |
| `f5=4` weather | superhb6, zr_b6, turbocharged3 | a **cloud-with-? icon**, `24` | **Corrects the reading** — see below |
| `f5=9` battery | superhb6 | a battery icon | **Corroborates battery** |
| **`f5=142`** | superhb6 | **`Sleep` / `7h30m` beside a Zzz moon** | **SLEEP** — the only crop that renders *words* |
| `f5=1` | clover, lemon_sport | `525`, `1000` (band: `321`) | 3 digits, no decimal. **[U]** |
| `f5=17` | lemon_sport, turbocharged3 | `18` | 2 digits. **[U]** |
| `f5=26` | clover, paper | `100` | 3 digits. **[U]** |
| `f5=146` | clover, paper | `0.59` **in both** | **a fixed decimal point at 0.xx** — the most distinctive shape found |

**The correction.** The band rendered `f5 = 4` as a numeric temperature (−12). `superhb6`'s
vendor render draws a **weather-condition icon** in the same box, and `turbocharged3` draws
`24`. So `f5 = 4` selects the **weather widget**, which may render a condition icon, a
temperature, or both. That is direct support for §9.1's "**21 is a family, not a single
metric**", and it means the selector's name should be *weather*, not *temperature*.

**The strongest structural finding for an unidentified selector is `f5 = 146`: a rendered
value with a decimal point.** Every identified numeric metric is a plain integer; `146` is
the only one that renders `0.xx`. A metric with a fractional part and a small integer range.
Distance is the obvious candidate on a fitness band and it is **not** established — it is one
candidate among several, and the value `0.59` appears in two faces, which §7.5 shows is not
the evidence it looks like.

### 7.5 The covers are **not** independent samples — and this invalidates the obvious reading

Two measurements, both easy to miss and both fatal to the naive approach:

1. **Sample values are inherited between faces.** `turbocharged3`'s cover reads
   **`7645` / `97` / `24`** — exactly IA19E's numbers, on *different artwork*. Its cover image
   is byte-distinct from IA19E's (19 distinct images across 21 faces; only the three
   `beloved-IA19E*` derivatives are byte-identical). So the vendor tool carries a **mockup
   value set** forward while the design changes.
2. **Some faces use obvious placeholders.** `lemon_sport_ar` renders `10000`, `1000`, `1000`
   for steps, `f5=1` and heart rate — round numbers that no real face would produce.

**Consequence: an identical value in two faces is evidence of shared ancestry, not of a
metric's range.** That is what `f5 = 146` showing `0.59` in both clover and paper actually
is — and it is why the decimal point (a *shape*) carries the reading while the digits do not.

**This is why §7.4 weights shape over value.** Digits are inherited or placeholder; the
*presence of a decimal point*, the presence of a unit icon, the digit count, and above all
whether the widget renders **words** are properties of the binding rather than of the
mockup. Those are what a cover can tell you.

**A methodological note that belongs here:** every crop with a `[U]` selector was read by a
person looking at it, not decoded. That is the same oracle as the hardware probes — a human
reading a screen — and it carries the same limitation: it is reliable and it is not
mechanically reproducible. `tools/cover_probe.py` produces the crops; the reading is
[U]-until-checked.

### 7.6 A tool fix this required, and a trap worth naming

Most unidentified selectors live on **form-0** widgets, and those often carry **no container
box** — `BLACKRED`'s four containers have none. The first version of the locator only read the
container's `f5` rect, so it reported "no box" and skipped **every form-0 widget**, which is
most of the unidentified selectors: `clover` alone carries three of them.

The box is in the **textbox payload** at `f1`, as `{x, y, w, h}`. With that fallback,
`clover`, `lemon_sport`, `paper` and `turbocharged3` became readable and produced §7.4.

Worth naming because it is the same shape as several other mistakes here: **a survey that
only knows where to look reports "not found" as if it were "not present."** Nine selectors
looked unidentified-and-unlocatable until the locator was widened.

### 7.7 What the covers cannot settle

* `f5 = 5, 7, 8` — **no vendor face uses them.** There is nothing to crop, permanently, from
  this corpus. Only hardware can answer these, and the band already said `--` and *empty box*.
* `f5 = 234` — 1 face (`appeladlen`), **no cover**.
* `f5 = 15` — 2 faces, **neither has a cover**.
* `f5 = 26, 146` — both have 2 covered faces and both were read (§7.4); the readings are
  shapes, not identifications.
* `f5 = 1` — 5 faces, 2 with covers, **both now read** (`525`, `1000`).
* `f5 = 20` vs `21` — the same box, differing only in `f5`, in `zr_b6_free_3_en`. The crops
  are **identical cloud-with-? icons**, so this controlled pair did not separate them. That is
  a real negative and it is worth recording: two selectors, one geometry, one rendered image.

**So the covers are now exhausted for this corpus.** Ten selectors read, one identified beyond
the hardware's six. The remaining four (`1, 15, 17, 26, 146`, `234`) need either a **second
vendor render of the same face** — which would show the same widget with a *different* value,
and that is exactly what would separate a metric from a mockup — or the hardware.

**The most valuable single artefact nobody has: a second cover for any face.** One is worth
more than any further inference, because it converts every inherited number into evidence.

---

## 8. Two members nothing documents

Found by asking a question the project had never asked: **what else is in the ZIP?**

| Member | Faces |
|---|---|
| `com.huawei.watchface`, `description.xml`, `preview/*` | 25 / 25 |
| **`ability.xml`** | **1** — `floweyundertale1.1` |
| **`hashCode`** | **1** — `floweyundertale1.1` |

### 8.1 `hashCode` — fully decoded **[P]**

Four comma-separated uppercase-hex SHA-256 digests:

```
[0] sha256(description.xml)      -- reproduces
[1] sha256(com.huawei.watchface) -- reproduces
[2] sha256(ability.xml)          -- reproduces
[3] UNKNOWN
```

**[U] digest 3.** Tested and excluded: every archive member, every pairwise and triple
concatenation in all orders, the three digests re-joined with and without separators, and the
raw 32-byte digests in both orders.

**Consequence for any builder:** `digest[1]` hashes the watchface, so editing the scene graph
**invalidates** it. Carrying it through unchanged leaves a *stale* hash. `cli.py repack`
recomputes the three it can and says it cannot do the fourth.

### 8.2 `ability.xml` — bitmaps, [P] structure [U] meaning

```xml
<attribute>
    <dataType>00000000000000000010000001000100,00001000000000000000000000000000,...</dataType>
    <valueType>00000000000000000000000000000000,00000000000011000000011110100000,...</valueType>
    <xmlType>00001100000000000000000000000000,00</xmlType>
</attribute>
```

Comma-separated 32-bit groups, MSB-first: `dataType` 86 bits, `valueType` 580, `xmlType` 34.
The face **declares which data and value types it uses**.

It does **not** decode to the payload field ids, and that was measured rather than assumed:
`floweyundertale` uses fields `{50,51,59,60,61,62,64,70,71}`; MSB-first `valueType` overlaps
on **one** id (64), byte-reversed on **two** (50, 51). Neither bit order explains it. So it is
a different vocabulary — most likely the theme-store submission's capability declaration — and
the field-id mapping remains **[U]**.

### 8.3 The bug this found

`cli.py repack` had a **hardcoded four-member list**. An unpack/edit/repack cycle of
`floweyundertale` reported success and produced an archive **missing `ability.xml` and
`hashCode`** — silent data loss. It now carries through every other file in the staged tree,
excludes its own output when written inside the tree, and recomputes `hashCode`.

---

## 9. The builder

`cli.py build <config> -o out.hwt` and `cli.py template <face>.hwt -o face.toml`. TOML in,
`.hwt` out, with a live preview path that shares the whole library.

### 9.1 Config keys are derived, never listed **[P]**

Every table rejects an unknown key, and the accepted keys come from `_known_keys` over
`dataclasses.fields` of the dataclass the table fills. A derived set cannot drift the way a
hand-written one does — adding a field to a dataclass cannot silently add a key that does
nothing.

The partial version of this rule was worse than none: it covered `[background]` and missed
`colur`, `align_hight`, `titel`, `postion`, `strenght`, `mod` — **every one of which produced
a plausible face.** `colur = "red"` gives white digits, and the config cannot tell you it asked
for red.

### 9.2 Widgets name **metrics**, not type codes **[P]**

```toml
[[widgets]]
selector = "heart_rate"     # f5 = 2
form = "textbox"
box = [4, 196, 60, 20]
colour = [255, 90, 90, 255]
field = 134
```

`selector` is the field a config states and accepts a metric **name** or a raw `f5` integer.
`type` is **optional** — omitted, it is filled in from the conventional pair (§7.3) or
defaulted, and **nothing about what a widget displays depends on it**, which §6.3 proved.

A config naming only `type` still works, with a note. That is a **deprecation, not a break**:
every existing config and every vendor template keeps loading and nothing silently changes
meaning. With neither key it is a problem, because defaulting would draw *some* metric when the
author named none.

An **unidentified** selector is a **note**, not a problem, because refusing it would make
`tools/make_probes.py` unbuildable — the probes exist precisely to ask about `f5` = 1, 5, 7
and 8 — and refusing is the wrong *shape* of answer: the selector is valid, only its meaning
is unknown.

**Only the seven identified selectors are named.** `1, 15, 17, 20, 21, 26, 146, 234` have no
name here, and `5, 7, 8` have no name either.

### 9.3 `baseline.toml` — the first face meant to be worn **[P]**

Every other face in this project is an *instrument*: it exists to answer a question about the
format. This one is a daily driver, and it is the baseline any future hardware reading is
compared against — six widgets, one per identified metric.

It uses **none** of the unidentified selectors, and writes **no `type` key at all**. The
decoupling is visible on the wire:

```
f8 type=10  f5=0   steps          f8 type=21  f5=4   temperature
f8 type=11  f5=2   heart rate     f8 type=10  f5=6   wind speed
f8 type=10  f5=3   stress         f8 type=17  f5=9   battery
```

**One type code (10) carries three different metrics.** That is the shape §6.3 measured, and
it is what the old coupling made impossible to write: `stress` and `wind_speed` have no entry
in the conventional pair, so before this change they **could not be authored at all**.

`tools/check_baseline.py` states the layout **independently** — it re-derives the expected
metrics and geometry rather than reading them from the config, so editing one file alone cannot
make it agree with itself. It checks four things, all measured on hardware and none visible at
build time: no two boxes overlap, every box is at or above its metric's minimum, every label
sits where its value will be drawn, and nothing has acquired one of the four forbidden names.

### 9.4 Two things the maker rejects rather than warns about

Both failures are invisible at build time and visible in the user's face:

* **A glyph table that does not start at value 0**, or whose length is not the field's domain.
  A `digits = [0, 1, 2]` on field 60 built a real, installable `.hwt` that renders **blank**
  for any hour needing a value past 2 — and the preview only noticed at times that selected a
  missing entry, so it looked fine at 10:08.
* **A widget box narrower than its metric's maximum.** §6.5.

### 9.5 The background raster is memoised **[P]**

The panel pipeline — unsharp mask, shadow, vignette — depends on **none** of the things an
interactive preview changes most often. Moving a widget box, dragging the clock, switching
zoom: all of them used to re-run a full-panel unsharp mask in pure Python.

| | before | after |
|---|---|---|
| cold (photo background, sharpen, shadow, vignette) | 11,018–16,508 ms | **1,024 ms** |
| warm, clock changed | 11,000+ ms | **54–75 ms** |

The key is every input the pipeline reads, with a test per field, because the interesting bug
is the setting that is read by the pipeline and forgotten by the key. One field is deliberately
**absent** and that too is tested: `colon.copies` positions the colon as slots, and the raster
returns before reading it unless the mode is `baked`.

---

## 10. The ZIP layer: four packers, and one cause **[P]**

Grouping all 113 entries of 25 faces by the central directory's **`version made by`** splits
the corpus into **four** packers, with **no face carrying two values**:

| `version made by` | Faces | Host | ZIP recipe |
|---|---|---|---|
| `0x000a` | 6 | 0 (MS-DOS) | no extra field, flags 0, no stored member |
| `0x0014` | 5 | 0 (MS-DOS) | same — **the value our own writer emits** |
| `0x003f` | 9 | 0 (MS-DOS) | **36-byte NTFS extra field**, stored `preview/` |
| `0x032d` | 5 | **3 (Unix)** | flags **0 and 8** (data descriptors), stored `preview/` |

Three of the four are **not a Huawei host**, which is the first thing wrong with "the Huawei
toolchain".

**The NTFS extra field is central-directory only** — present in 41 central entries and **zero**
local file headers. `zipfile` cannot see that, which is why the original audit grouped it
wrongly.

### 10.1 The cause was not a ZIP field at all **[P]**

Decomposing the mismatch on the `pack.js` family, field by field:

| Field | Our writer vs. the original |
|---|---|
| local file header, first 18 bytes | **identical** |
| local name / extra field | **identical** |
| central `version made by`, flags, method, extra length | **identical** |
| EOCD — every field **except** `cdoff` | **identical** |
| EOCD `cdoff` | differs, *because* the streams are shorter |
| **compressed stream, every member** | **differs** |

The ZIP metadata was **already correct** and needed no reverse-engineering. The cause is that
**this interpreter's `zlib` is zlib-ng** — a different, equally correct implementation:

| implementation | level 9 on the 500,482-byte member | reproduces the original? |
|---|---|---|
| **reference zlib** (node) | **218,376** | **yes, byte for byte** |
| **zlib-ng** (`1.3.1.zlib-ng`) | 212,495 | no |

Reference zlib is **not reachable from Python here**: `/usr/lib/libz.so.1` is zlib-ng too, and
`python3-zlib-ng`, `isal` and `backports.zlib` are all absent. `hwt.archive.zlib_is_reference()`
makes the runtime askable; `reference_deflate()` shells out to node and **raises**
`ReferenceZlibUnavailable` rather than falling back.

So the headline number is **2/25 on zlib-ng, 3/25 on reference zlib**, and quoting it without
that qualifier is what produced the original misattribution.

---

## 11. Open questions, ordered by cost of getting wrong

| # | Unknown | What is known | What would resolve it |
|---|---|---|---|
| 1 | **The meaning of every field id above 64** | 22 ids, one namespace, same structural position. **Firmware route closed** — encrypted, app-delivered, and `HuaweiActivityTrackProvider` has no send path, so data injection is impossible. | A second vendor render of a face using them; or a face on the wrist that reveals them |
| 2 | **`f5` = 1, 15, 17, 20, 21, 26, 146, 234** | Exist, one per type code (§7.3). `142` is **sleep**. `146` renders a **decimal** (`0.59`), which no other identified metric does. `20` and `21` are indistinguishable on the one face carrying both. | **A second vendor cover** for any face — would separate a metric from an inherited mockup. Then hardware |
| 3 | **Hand angle mapping, and whether form 7 is a second spelling of form 5** | `f5 = 360` on every form-5 instance; form 7's payload carries the same 360 sweep plus a square `{_,_,52,52}` box and a 4-integer shape tuple (§4.1.1) | **Now directly testable**: build an analogue face, install it, read the hands at a known time. **Two forms to test, not one** |
| 4 | **Whether `f5` extends past 234** | The corpus reaches 234 | A face using a larger value |
| 5 | **Forms 6, 7 and 10** | 6: 3 instances, payload in `f9`. **7: 6 instances, payload in `f10`, almost certainly a hand (§4.1.1)**. 10: 3 instances, payload in `f11` | A second face for each; form 7 and form 5 side by side on hardware |
| 6 | **`T_GROUP.f9`'s `f11..f17` tail** | 7–8 zeroed parameters, looks like a keyframe block | Hardware, or more faces |
| 7 | **`T_NUMBER.f4`** (`0,0,0,2`) | Correlates with the horizontal anchor (0 left, 2 right), one data point | A fifth face with form 3 at non-zero `f4` |
| 8 | **Compositing** | Per-pixel alpha honoured in the background **[P]**. Open: widget bodies, glyph layers, layer order with two overlapping translucent layers | A face with two overlapping translucent layers |
| 9 | **The 18 widget type codes** | Exist; measured to **not** select the metric; 12 of the 13 in use pair 1:1 with a selector, and `f8=21` carries three (§7.3) | A face where one type carries two selectors *in different faces* — the corpus already has one, `zr_b6` |
| 10 | **`hashCode` digest 3** | Every in-archive construction excluded | A store-side key |
| 11 | **`ability.xml` semantics** | Bitmaps; does not decode to field ids under either bit order | A second face carrying it |

### 11.1 Dead ends — do not repeat these

**LiteOS.** `gitee.com/LiteOS/LiteOS` @ `ec2f62b`, 248 MB, 32 board targets. `HWHD07` / `HWHD`:
**0 files**. `88882345`, `f5652345`: **0 files**. `23456789`: 24 files, **all coincidental**
(`a64l.c`, `langinfo.c`, `vfprintf.c`, `tzdst.c` digit tables). `heart_rate`, `HEARTRATE`,
`SPO2`, `CALORIE`: 0 files each. The metric-ID table **does not exist**. `components/gui` is
**3 files**. Every remaining unknown lives in Huawei's closed wearable layer, not in the OS.

**The firmware.** Band 6 updates ship **only through the Huawei Health app**; there is no
unauthenticated CDN URL. And it is encrypted with no setter.

**GadgetBridge's numeric enums.** `HuaweiDataSyncGoals.java:39 STEPS_GOAL = 900200006`,
`HuaweiDictionarySyncBloodPressure.java:18 BLOOD_PRESSURE_CLASS = 10002`. Those are
**Health data-sync config IDs**, a different namespace from watch-face field IDs (50–247).
Ruled out in one grep.

**Web search.** Two independent sweeps found no public documentation of this format beyond
the original community `hwt_unpacker.py` line that confirmed the container header.

---

## 12. The tools

Everything reusable is a **file**. Several claims in earlier drafts were originally produced by
`python3 - <<'PY'` one-offs, which could not be re-run — so a stale number could not be told
from a fresh one.

| Script | What it answers |
|---|---|
| `corpus.py` | Where the corpus stands, layer by layer. **Run this first.** |
| `cover_probe.py` | **What each selector displays**, from the 21 vendor covers. Run second. |
| `audit_bytes.py` | Do the byte-level container invariants hold on every face? |
| `zip_audit.py` | Every ZIP structure read from raw bytes — local headers, central directory, EOCD |
| `zip_diff.py` | Which ZIP field breaks byte-identity; `--deflate` checks reference zlib |
| `survey.py` | What fields exist, without assuming a schema |
| `inspect_archive.py` | Archive members beyond the watchface |
| `make_probes.py` | Build the hardware probe faces |
| `make_baseline_bg.py` | Generate the labelled background for `baseline.toml` |
| `check_baseline.py` | State the baseline layout **independently** of the config |

**Why `survey.py` decides sub-message vs. string by re-encoding and comparing**, not by the
printable-ASCII heuristic `hwt/protobuf.py` uses: a survey that inherits the parser's
heuristics cannot report the parser's blind spots. All 25 scene graphs re-serialise
byte-identically, so the walk is trustworthy.

---

## 13. The web editor

`python3 web/server.py` — binds `0.0.0.0`, token required on **every** route including the
root. State in `~/.local/share/band6-face/`, not the repo, so `git clean` cannot delete work.

**The config is the only state.** The form posts TOML text, never a structured face. This was
the project's worst bug: the preview used to regenerate the textarea from the DOM on every
render, so loading a config and touching one slider silently deleted every widget and
persisted that — proven end to end at 234 lines → 52 lines → a built `.hwt` with the widgets
gone.

**The preview fits the stage.** At 1× the device is 194×368 in a roughly 900 px column, so the
face used about a fifth of the height available. That was a *default*, not a bug: nothing ever
asked the zoom to notice. It is now `fit` by default — **2.25×**, so 437×828.

**Renders are aborted when superseded** via `AbortController`. Without it, dragging a slider
queued a dozen requests that landed out of order, so the panel showed an *older* config than
the form.

**The config editor is not hidden below the fold.** It is the only control that can express
anything the form cannot, and it used to be a collapsed `<details>` at the bottom of a
scrolling column while the right-hand column held two lines of text.

**Config *notes* reach the person.** An unidentified selector renders — it has to, or the
probes could not be built — so the author would otherwise get a silently-degraded widget
while looking straight at it. Notes render below the problems, in amber with no left rule:
a different kind of statement from an error.

---

## 14. Traps, each one paid for

* **Quote the layer, not one number.** §1. This was done wrong repeatedly.
* **If two fields never vary independently in your corpus, you have a convention, not a
  mechanism.** §5.1. Three times.
* **Do not weaken the strict parser to make faces load.** A lenient parser emits faces that
  install and render *wrong*. That is the failure class this project keeps paying for.
* **A face with a narrow widget box builds fine and is wrong only once the value grows.**
  Hence a rejection, not a warning. `crazy.toml` shipped that bug.
* **A probe that cannot fail is worse than no probe.** The first malformed-id probe returned
  an inner subtree instead of propagating up, and silently tested nothing.
* **A gate that reads as one thing and compares another is worse than no gate.**
  `test_preview_and_build_agree_with_the_cli` compared `build_archive` against the web route —
  both of which call `build_archive` — and never touched the CLI. It passed for a year.
* **`dataclasses.replace` carries every field through unchanged**, so a second view of the
  same object can go stale silently.
* **Verify from the artefact.** A patch that landed in `cmd_template` when it was meant for
  `cmd_build` passed the suite, because that branch is not exercised.
* **A note nobody reads is not a note; it is a comment with extra steps.**
* **`sum()` is not a drop-in for a float accumulation loop.** CPython uses Neumaier
  compensated summation, which is *not* the same value: it moved 19 of 285,568 bytes by one
  unit. `maker/background.py` says so, because "just vectorise it" was never available for a
  function that must match `hq.js` byte for byte.
* **Do not chase the firmware.** Encrypted, app-delivered, no setter.
* **Everything reusable is a file** in `tools/`. Not a heredoc.

---

## 15. What to do next, in order

1. **A second vendor cover for any face.** §7.5 showed the corpus's mockup values are
   *inherited* between faces, which means the covers cannot distinguish a metric from a
   placeholder. A second render of one face — same design, different sample values — converts
   every one of those readings into evidence. This is the highest-value artefact nobody has,
   and it costs one person opening a tool.
2. **A second vendor render of the same face** would be worth more than any further inference.
   `f5 = 5, 7, 8` and `234` have no cover at all; a second capture would pin what they are.
3. **Probes for `f5` = 1, 5, 7, 8** — one face per selector. Weather is already flowing, so
   `--` on `f5 = 5` is now a real negative rather than an absence of data.
4. **An analogue face (slot form 5)** — install it, read the hands at a known time. The angle
   mapping has been **[U]** because the only reference was a marketing render; the panel
   removes that excuse.
5. **Finish the scene graph, 8/25 → 21/25.** The design is written up in `docs/SCENEGRAPH.md`
   §16. The blocker is that an opaque fallback catching every error cannot tell *unknown* from
   *corrupt*, so a corrupted face re-emits byte-identically instead of being refused. The fix
   is **shape-first dispatch** — decide from the form code and the set of fields present, never
   from whether validation raised. A working draft reached 25/25 parsing and 20/25 byte-identical
   with the corruption gate green, and was reverted because it broke 50 existing tests.
6. **Two overlapping translucent layers**, to close the rest of compositing.

---

## 16. Companion documents

| Document | What it is |
|---|---|
| `docs/SCENEGRAPH.md` | The full schema specification, 1831 lines, with every refutation marked in place |
| `PLAN.md` | Design and phase history |
| `tools/README.md` | What each script answers |
| `WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md` | The chronological handoff record |