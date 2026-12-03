# WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md

State of the HUAWEI Band 6 `.hwt` reverse-engineering, written for whoever picks this up
next. It records what is **proved**, what is **refuted**, what I **got wrong**, and what
is **still open** — because the mistakes are the useful part. Several of them cost more
than the discoveries did.

Companion documents:

| Document | What it is |
|---|---|
| **`REVERSED_ENGINEERED.md`** | **Start here.** One document covering the format, the hardware readings, what is refuted and what is open. Self-contained. |
| `docs/SCENEGRAPH.md` | The schema specification. Sections 1–14 derive from 4 faces; **section 15 onward is 25 faces** and supersedes parts of 1–14. |
| `PLAN.md` | Design and phase history. |
| `reference/docs/*.md` | The original handoff (PowerShell era). Its findings are re-verified below; two of its claims are refuted. |

Reproduce every number in this document:

```
python3 tools/corpus.py                              # status, one number per layer
python3 tools/corpus.py --full                       # + one line per face
python3 tools/audit_bytes.py                         # container + ZIP byte-level audit
python3 tools/inspect_archive.py                     # members besides the watchface
python3 tools/survey.py --census watchfaces/*.hwt    # field positions, union over 25 faces
python3 tools/survey.py watchfaces/yellowanalog-*.hwt # annotated tree for one face
python3 cli.py info watchfaces/ia19e-623876-e4fe678a13.hwt
pytest tests/ -q                                     # 573 passed, 34 xfailed, 16 xpassed
```

Every number in this document is re-derivable by running one of those. They were originally
produced by throwaway `python3 - <<'PY'` heredocs, which is why several had gone stale
without anyone noticing — see `tools/README.md`.

---

> **Note on counts.** The corpus grew from 23 to 25 faces mid-analysis (`appeladlen` and
> `watchdin` appeared, both carrying filename profile id `115170`). Every count below is
> over the full 25. The earlier 23-face figures that survive in `docs/SCENEGRAPH.md` §15
> are labelled as such there.

## 1. The one-paragraph version

The format is **fully reverse-engineered except the scene-graph schema**. The container,
header, index and all 1,610 images round-trip byte-identically for **all 25 faces**. The
scene graph — the protobuf that says what to draw — parses for **8 of 25**. A path to 21
is designed, written down, and was measured before it was reverted for breaking 95 tests.
The last 4 need one small change that is now identified.

---

## 2. State, by layer

These numbers are not interchangeable. Quoting the wrong one is how I misled myself (§5.6).

| Layer | Result | Notes |
|---|---|---|
| ZIP wrapper | **2/25** whole-file byte-identical | Depends on which zlib is linked — see §7.10. **Not** a ZIP field; `SCENEGRAPH.md` §21 |
| `com.huawei.watchface` payload | **25/25** byte-identical | The actual format |
| ├ container + header + index | **25/25** | |
| ├ images decode | **1610/1610** | |
| └ **scene graph** | **8/25** | ← the entire remaining gap |
| `.proto` files in the corpus | 0 | |
| Faces the builder can author | 4 hand-written configs | `crazy.toml`, `band6-face.toml`, + 2 |
| Corpus safety net | `tests/test_corpus.py` | 3 properties; the corruption one passes, the other two `xfail` at 8/25 |
| Test suite | **577 passed**, 34 xfailed, 16 xpassed | measured, not hand-edited — `PLAN.md` carried 436 and 465 three lines apart |
| CLI ↔ web byte-identity | **real gate** | it now runs `cli.py build`; it never did — §7.15 |
| Open traps in opaque preservation | 3 measured | `docs/SCENEGRAPH.md` 16.1-16.4 |
| Sideloading | **verified on hardware** | `crazy.hwt` and `jetbrains.hwt` both install and run |
| `f5` metric selectors | **6 of 10 identified by probe** | steps, heart rate, stress, temperature, wind speed, battery |
| Compositing | **per-pixel alpha confirmed** | 50% alpha renders darker than opaque |
| `T_SLOT.f1` | **a pure label** | indices 5,3,1,0 all rendered correctly |
| ZIP packer families | **four, identified** | `version made by` splits 25/25 with no ambiguity — §7.10 |
| Web preview latency | **11–16 s → 54–75 ms** | the page was unusable; §7.11 |
| Preview size | **fits the stage** | was 194px in a ~900px column; §7.12 |
| Zoom buttons | **2x was always broken** | `SCALES` is `(1,3)`; §7.12 |
| Widget config | **metric-named, not type-coded** | `selector = "heart_rate"`; §7.13 |
| Baseline face | **all six [P] metrics** | `baseline.toml`, built and checked; §7.14 |
| Web UI | **seen once, badly** | first screenshot exposed a 42-session leak and a rail of alt text |

**About that 2/25.** Whole-file sha256 also tests the ZIP wrapper. It is **not** the
timestamps — §18.3 of `docs/SCENEGRAPH.md` said it was, and that was a correlation read as
a cause. Decomposed field by field, every ZIP metadata field we write already matches; the
only difference is the compressed stream, because **this interpreter's zlib is zlib-ng**
and it emits different bytes at level 9 than reference zlib. `SCENEGRAPH.md` §21.
`hwt.archive.zlib_is_reference()` makes the runtime askable.

### 2.1 The 17 scene-graph refusals, by cause

| Cause | Faces | Status |
|---|---|---|
| `T_GROUP.f7` — second widget descriptor | 6 | designed, measured, reverted |
| glyph slot in a background group | 4 | **trap 2**, below |
| slot form 5/6 — analogue hands, unmodelled payload | 3 | designed, measured, reverted |
| `T_GROUP.f9` — multi-image + animation block | 2 | designed, measured, reverted |
| `T_NUMBER.f7` | 2 | designed, measured, reverted |
| protobuf classifier raising instead of returning `None` | 4 | **FIXED** — §5.5 |

---

## 3. What is proved

All verified against the 25-face corpus unless marked.

### 3.1 Container

```
0      16 B   header: <2H3L> = magic(u16), scene_len(u16), index_len(u32), blob_len(u32), pad(u32)
16     scene_len    protobuf scene graph
+      index_len    N × <2L> (u32 offset, u32 size), relative to bin_start
+      blob_len     image blob
```

Invariants, **25/25**:

* `16 + scene_len + index_len + blob_len == filesize`
* `index[i].offset + index[i].size == index[i+1].offset` for all `i < N-1`, **including i=0**
* `index[N-1].offset + size == blob_len`
* `pad == 0`, always
* **`<2H3L>` must be explicit.** Prefix-less `2H3L` raises on Python 3.14 / LP64 because
  native mode aligns `L` to 8 bytes. This cost real time.

### 3.2 Image index

* Image ids in the scene graph are **3 ASCII digits, 1-based**. Lowest addressable is
  `"002"`; `image_id(999)` would be 4 digits and is rejected.
* **Entry 0 is a real image** — a 126×238 `f5652345` pair thumbnail, outside the id space
  because the ids skip it. **23 of 25** faces have one; the two exceptions are mine
  (`crazy.hwt` at offset 0, `jetbrains.hwt` as `(0,0)`).
* **The builder must still satisfy the `i=0` chain case** with no thumbnail to write.
  `(0,0)` is the only pair that names no span and keeps the chain. Writing the corpus's
  offset `8` with size `0` satisfies neither.
* Entry 0 sits at **offset 8** in all 23 vendor faces. Mine writes 0. Consistent with
  "skip the 8-byte per-image header of the entry that overlaps itself" — **[U]**, two faces
  of evidence, no vendor face at offset 0.

### 3.3 Image blob

```
u32 magic  0x88882345 normal | 0xf5652345 horizontal-pair variant
u16 width
u16 height
pixels...  BGRA, RLE
```

* Escape: `89 67 45 23` + `B G R A` + `u32 LE count` → emit `count` pixels.
* **The encoder emits an escape for runs ≥ 2, not ≥ 3** — required for byte-exactness.
* **Runs merge across row boundaries.** Per-scanline grouping is a bug; it emitted a
  full-width run 368 times.
* `f5652345`: every stored element expands to **2 horizontal pixels**; data is `w/2 × h`.
  Proved numerically — the 376-pixel shortfall under ×2-on-escapes-only was exactly the
  single-pixel count.
* **Wire types are `0` and `2` only** — 25/25 faces, thousands of fields, zero exceptions.
  A claim from the 4-face era that *survived* the larger corpus.
* `MAX_IMAGE_PIXELS` cap = 1,048,576. Verified against real data: largest image in the
  corpus is 71,392 px (the panel), cap is 14× that.

### 3.4 Scene graph — the part that works

`T_TOP` = `f1` groups (repeated) + `f2` title + `f3` theme id. Group ids only `0..3`.
Group 0 and 1 always present; 2 and 3 optional and genuinely so.

`T_GROUP` scalars: `f1` id, `f2` (always 0), `f3` (conditional), `f4` (conditional).
`f1`/`f2` in **85/85** groups, `f4` in 48, `f3` in 24. Group message children: `f5`
237, `f8` 134, `f7` 38, `f9` 2.

Slot forms, payload field chosen by `f2`:

| `f2` | Payload | Meaning | Instances | Faces |
|---|---|---|---|---|
| 0 | `f3` | metric text box | 3 | 2 |
| 1 | `f4` | static image | 50 | 21 |
| 2 | `f5` | per-value glyph lookup | 163 | 24 |
| **5** | `f8` | **analogue clock hand** | **18** | **7** |
| **6** | `f9` | uncharacterised | **3** | **1** |

**Glyph tables are a per-value lookup, `table[value]`, 0-based.** This is what cracked the
format: field 59 has 3 glyphs, 60 has 10, 61 has 6, 62 has 10 — the tens digits are
restricted, which only makes sense for a 24-hour clock. Day-of-week (field 52) is
**1-based** (`1=MON`), proved because an 8-entry table with `FRI` at index 5 selects `SAT`
under the 0-based reading.

**Ascending field order in every message, 25/25.** An emitter may rely on it — and must
respect it when merging preserved fields (§4.1).

---

## 4. What is refuted, and what is still open

### 4.1 Corrections to the original handoff

| Previously recorded | Actual |
|---|---|
| Entry 0 "spans the header + scene graph + index" | **A real 126×238 thumbnail image.** `8 + 20692 = 20700` is not `bin_start` in any face (1920, 1122, 889, 656), and the derived `BELOVED` still carries IA19E's 20692 despite its own `bin_start` of 1122. |
| `[math]::Round` is round-half-up | It is **round-half-to-even**. |
| Index continuity breaks at entry 0 unless `(0,0)` is written | Confirmed, and the reason is stated: `(0,0)` is the only pair that names no span *and* keeps the chain. |

### 4.2 Claims I made that the 25-face corpus refuted

These are mine, from the 4-face era. Each looked solid and each was wrong.

| I claimed | Reality |
|---|---|
| "Background groups hold only form-1 slots" | **4 faces put a form-2 glyph slot directly in group 0** — a live data-driven element in the background layer. Inferred from 4 faces that all happened to use decoration. |
| "Slot form codes are 0, 1, 2, 3" | **5 and 6 exist.** Form 5 is an analogue clock hand. |
| "Widget type codes are 10, 11, 17, 21" | **18 codes**: also 1, 2, 8, 12, 15, 16, 18, 24, 25, 26, 28, 29, 30, 36. The documented four are just the four most common — which is exactly how 4 faces make them look like an enumeration. |
| "Fields 134–169 and 52–73 may be disjoint namespaces" | **One namespace.** `appeladlen`, `paper` and `superhb6` each use low *and* high ids in the same face. |
| "12 distinct data fields" | **22:** 50, 51, 52, 59–64, 70, 71, 86, 92, 135, 150, 153, 154, 164, 244–247. |
| "`T_GROUP.f6` never observed" | Observed, and it needed no special handling once unknowns are preserved. |
| "`T_WIDGET.f7` is always present and always empty" | That describes what 4 faces did, not a rule. **6 vendor faces write containers without it.** |

### 4.3 Still open, ordered by cost of getting wrong

| # | Unknown | What is known | What would resolve it |
|---|---|---|---|
| 1 | **Semantics of every field id above 64** | Structure only. 22 ids, all in the same position. **Still open**, and the firmware route is now closed (§4.8). The `f5` table supplies the *metric* vocabulary without touching field ids — a workaround, not an answer. | A field that is not the widget `f5` selector |
| 2 | **What the 18 widget type codes mean** | That they exist, and — measured — that they **do not select the metric**: 18 codes at one `f5` all rendered the same thing (§20.3). So they are layout or style hints, not data binding. | Two codes sharing one `f5` and rendering differently |
| 3 | **Form-5 hand angle mapping** | `f5 = 360` in both instances; the `f2` rect centre lands on the panel centre; the one cover shows two hands | **Now directly testable.** The panel takes arbitrary faces, so: build an analogue face, install it, read the hands at a known time. No Facemaker, no marketing render. |
| 4 | **Form 6** (3 instances, 1 face) | Payload shape `f1:len f2:len f3:var` | A second face, or a preview |
| 5 | **`T_GROUP.f9`'s `f11..f17` tail** | 7–8 zeroed parameters, looks like a keyframe block | Hardware, or more faces |
| 6 | **`T_NUMBER.f4`** (`0,0,0,2`) | Correlates with horizontal anchor (left/right), one data point | A fifth face with form 3 |
| 7 | ~~**Compositing**~~ **PARTLY CLOSED** | **Per-pixel alpha in the background is honoured** (§20.1). Still open: translucency on widget bodies and glyph layers, and layer order with two overlapping translucent layers. | A face with two overlapping translucent layers |
| 8 | **Whether `f1` (slot index) is load-bearing** | Every face numbers contiguously from 0 | A face with gaps |
| 9 | **Upload filename is random** | GadgetBridge's `getRandomName()` = `%09d_1.0.0`, so the gallery name comes from `description.xml` `<title>`, not the file | Confirmed on hardware |

### 4.4 Dead ends — do not repeat these

**LiteOS.** I suggested checking it and it is worth recording that it is a dead end, with
evidence rather than assumption. `gitee.com/LiteOS/LiteOS` @ `ec2f62b`, 248 MB, 32 board
targets (STM32, ESP32/8266, GD32, RISC-V, QEMU-virt, Raspberry Pi, RealView PBX-A9). The
README says *"for the IoT."* Results:

* `HWHD07` / `HWHD` — **0 files**
* `88882345`, `f5652345` — **0 files**
* `23456789` — 24 files, **all coincidental**: `a64l.c`, `langinfo.c`, `vfprintf.c`,
  `tzdst.c` digit tables and an ASCII chart in an STM32 LCD `font.h`
* `watchface`, `datafield`, `*.proto` — **0 / 0 / 0**
* Metric-ID table — **does not exist.** `heart_rate`, `HEARTRATE`, `SPO2`, `CALORIE`,
  `blood_pressure`, `METRIC_TYPE`: 0 files each. The single `STEP_COUNT` hit is
  `TAG_STEP_COUNTER` in a 10-file sensor-bus stub with no heart-rate counterpart.
* The 3 `complication` hits are `__cosl.c`, `tcp.c` and a SPIFFS doc — the English word.
* `components/gui` is **3 files**: `Makefile`, `Kconfig`, `gui.mk`. An empty stub.

**Conclusion worth keeping: every remaining unknown lives in Huawei's closed wearable
layer, not in the OS.** No amount of open-source archaeology will close them. Ranked
alternatives, **corrected by a web sweep on 2026-10-03** — see §4.5:

1. **Band 6 firmware** — still the top target (renderer + field-ID enum + schema), but
   **not** on a public CDN as I first claimed. Updates ship **only through the Huawei
   Health app** (`11.1.1.28` → `11.1.2.40`). Viable routes: capture the URL from the app,
   or pull the cached update off the phone.
2. **Huawei Theme Studio / Facemaker** — output is ground truth from a working encoder,
   and Facemaker in particular has a *method* attached (§4.5).
3. ~~The GadgetBridge clone~~ — **ruled out**, see §4.5. Cheap to check; wrong dictionary.

**Web search** for the field-ID vocabulary and for prior `.hwt` format documentation found
nothing. There is no public documentation of this format beyond the original community
`hwt_unpacker.py` line that confirmed the container header.

### 4.5 The web sweep — what it closed, and one lead

Nine queries on 2026-10-03 against the open questions. One useful result, two corrections
to my own advice, three confirmed dead ends.

**Correction 1 — firmware is not on a public CDN.** Band 6 updates ship **only through the
Huawei Health app** (`11.1.1.28` → `11.1.2.40`); there is no unauthenticated download
URL. I had asserted otherwise in §4.4 as the top recommendation. Routes that remain:
capture the URL from the app, or pull the cached update package off the phone.

**Correction 2 — GadgetBridge has the wrong dictionary, not the right one.** It does carry
Huawei numeric enumerations, and they are the wrong namespace:

```java
HuaweiDataSyncGoals.java:39     STEPS_GOAL = 900200006
HuaweiDictionarySyncBloodPressure.java:18   BLOOD_PRESSURE_CLASS = 10002
```

Those are **Health data-sync config IDs**, not watch-face field IDs (50–247). Two different
dictionaries. Ruled out in one grep — worth recording so nobody spends the afternoon.

**Correction 3 — `HWHD07` is undocumented.** Zero hits anywhere public. The screen-profile
string every face carries is not in any spec, forum or tool.

**Dead end — the field-ID mapping is not published.** No document, forum post, or tool
gives a meaning for any of 50/51/86/92/135/150/153/154/164/244–247. Two independent
searches (this one and LiteOS) have now ruled out every cheap source.

**Dead end — no open-source `.hwt` writer.** Only `azzhu/iconapk2hwt` (desktop themes, not
watches — noted in the original handoff) and Facemaker, a closed commercial tool.

### 4.6 The lead: form 5 is very likely Theme Studio's hand generator

A Watch 3 build tutorial walks through constructing an analogue hand in Theme Studio:
*"cut all along the body of the hand"*, width 11 → 10, length 19 → 18, *"Flat… triangle and
make it shorter"*, plus cutouts and shape merges.

That is a **parametric shape generator**: a bounding box plus numeric shape parameters.
Form 5's payload is exactly that shape — one needle image, a square `f2` RECT (the shape's
bounding box), then `f3`, `f4`, `f5=360`, `f6`.

**[I], not [P].** It reframes form 5 from "a mystery rotation" to "a stored hand shape plus
a rotation", and it gives §4.3 item 3 a **method** instead of a dead end: build the same
hand in Theme Studio, vary one parameter at a time, and read the mapping off the output.
Better still, that output is diffable against `hwt.emit` — see below.

### 4.7 The best new lead: Facemaker as a differential oracle

Facemaker (facemaker.pt, ~€20, closed source) exports `.hwt` and is reported to handle
Band 6-era faces, including conversion between Huawei, Garmin and Amazfit formats. That
makes it a **working black-box encoder for this exact hardware** — which is worth more than
any document, because it can be used differentially:

1. build one face in Facemaker;
2. run the output through `hwt.emit.parse_face`;
3. every field it emits that this schema does not model **is an answer** — a new form
   code, a new widget type, or a scalar whose meaning is now pinned by varying it.

That is the same technique that pinned the glyph-lookup rule in `SCENEGRAPH.md` §6.2:
stop inferring from bytes and get a controlled experiment. The one input it needs is a
licensed copy of a tool, not a firmware blob, a protocol dump, or a phone.

Context worth recording: Huawei removed most free faces from its store, sideloading now
goes through modded Huawei Health beta APKs, and Facemaker is the only tool anyone
references for producing `.hwt` directly. That is likely why 19 vendor faces turned up in
`watchfaces/` at all.

---

## 5. Things I got wrong

Kept in the spirit of the original handoff's *"Things I got wrong, kept for the record."*

### 5.1 The web form was the state, not the config — the worst bug in this project

`preview()` opened with `$("toml").value = toToml(cfg())`. That made the **textarea a
projection of the DOM form** — the exact inverse of the architecture — and it ran on the
render path for *everything*: startup, every debounced input, zoom, tick, example load,
session chip, upload, apply, reformat.

`cfg()` models **4 slots, no widgets, no day**. `crazy.toml` has **8 slots, 4 widgets, 1
day**. Proven end to end:

```
load crazy.toml  ->  234 lines, 8 slots, 4 widgets, 0 problems
220ms later      ->   52 lines, 4 slots, 0 widgets   <- previewed ok:true
build            ->  237 KB .hwt, widgets gone, persisted to disk
```

Loading an example and touching one slider silently deleted the widgets, and it stuck.
**Three claims of mine were false**: `PLAN.md` Phase 6, the server module docstring, and
the hint shown to the user. The narrow half was true — the client posts TOML text, never
a structured face — but the load-bearing half was not.

Compounding it: `fromToml()` used section-unaware regexes, and `colour`, `strength` and
`position` each appear in more than one table. The form displayed the **background colour
as the digit colour** and the **shadow strength as the vignette**, on every shipped
config. Rendered through the real server, authored vs. posted differed in **51.6% of
pixels** — and both previewed `ok:true`.

Fixed: `preview()` no longer writes the textarea; a section-aware patcher writes **one
key** and leaves everything else (verified: each edit keeps 4 widgets, 8 slots, 1 day, all
235 lines).

### 5.2 The auth gate crashed instead of answering

`secrets.compare_digest` raises `TypeError` on a non-ASCII `str`, and `parse_qs`
percent-decodes — so `?k=%ff` reached `_authorised`. A POST **dropped the connection with
no response**; a GET answered 500. The one thing on that path that must always answer was
the part that raised. Compared as bytes now.

Same class: `urlparse`/`parse_qs` sat *outside* the `try` in `do_POST` as well as
`do_GET`, so a malformed target line killed the connection.

### 5.3 Tracebacks to the client, in a module whose docstring argued against it

Every POST error returned a Python traceback carrying the repo path, Python version and
line numbers. `parse_qs` returning a list for `[1,2]` then hitting `request.get()` was
another. And a **chunked request body read zero bytes and answered 200** — a chunked POST
to `/api/config` reported success and *erased the saved config*.

### 5.4 Unbounded work from small inputs

* `width` and `height` are **u16 each**, so a 65535×65535 header asks for 4.3 billion
  pixels. Decoding the declared size is cheap (9M px = 5 ms) but every *downstream* Pillow
  operation is O(pixels) with a large constant — `Image.new`, `resize`, `tobytes`, JPEG
  encode. One oversized image costs seconds per request from a few hundred bytes of input.
  Now capped at 1 MiB-scale, ~14× the panel.
* `tracking` is added to every glyph's width, so one config value allocated without limit
  (`tracking=200000` at `size=200` ≈ 2 GB per digit via `Image.new`, which does not consult
  Pillow's own `MAX_IMAGE_PIXELS`). Now capped.

### 5.5 `try_parse` raised instead of returning `None`

Fixed this session, and worth understanding because it was invisible for a long time.

`try_parse` is **documented to return `None`** when a payload is not a valid message, and
the entire format rests on that — a wire-type-2 payload is a sub-message if it returns a
list and raw bytes otherwise. But `read_varint` *raises* on a truncated or over-long
varint and nothing caught it, so the exception propagated through `parse()` and made a
whole face unreadable instead of one bad field becoming opaque bytes.

I first misdiagnosed this as the printable-ASCII heuristic being wrong, and planned to
replace `is_printable` with round-trip validation. The heuristic was fine. **Four vendor
faces** (`appeladlen`, `clover`, `watchdin`, `turbocharged3`) were failing on it. My survey
tool read all four correctly only because it catches the error and falls back to raw bytes.

One existing test changed as a result, so it is stated explicitly: it asserted
`pb.parse(damaged)` raises for a face with one byte flipped in a nested slot. Under the
corrected contract that payload becomes opaque bytes and the top-level parse succeeds. The
property the test's docstring cares about — *"used to yield a model with y=34, and no error
anywhere"* — still holds, now enforced at the model layer with a **better** message:
`glyphs f2: f2 must be a sub-message, but its payload is b'...'`, naming the damaged
element, where before it came from a varint deep in the tree and identified nothing.

### 5.6 I reported the wrong headline number

I repeatedly quoted "8/25" as the state of the reverse-engineering. That is only the
scene-graph layer. Whole-file byte-exact rebuild is **2/25**, and the payload is **25/25**.
Quoting one number without saying which layer it measures is how I misled both of us —
including myself, long enough to believe the format was mostly unsolved when the container
and all 1,610 images had been solved from the start.

### 5.7 Three test gates that could not fail

Proven by mutation, not inspection. The upload-naming gate never sent a `name` (so it
passed against a server changed to `name = request.get("name")`); the token gate omitted
three GET routes and all six POST routes; the `SESSION_ID` gate asserted a status that was
already 404 regardless. All three now fail when their defence is removed.

### 5.8 Analysis-tool bugs, one of which faked a result

* **`survey.py` counted wire types across the whole message, not per field.** A top level
  with four groups reported `f1:len6 f2:len6 f3:len6`, which reads as six groups. I nearly
  went looking for a structural difference that was not there.
* **`scene_of()` returned already-parsed scene bytes and the caller passed them straight
  back into `container.parse()`.** It read the first 16 bytes of the *scene graph* as a
  header and reported *"header arithmetic wrong"* for all 23 files — **including
  `beloved-IA19E-FULL.hwt`, which I had already rebuilt byte-exactly.** The failure was in
  my tool, not in any face. Caught only because I knew that file was good. This is the
  original handoff's own lesson (*"check the arithmetic before trusting any parse"*)
  applied one session later, to a different parser.
* **A regex I wrote matched one character.** `readScalar` used a non-greedy value with an
  optional trailing-comment group, so `colour = "#ffffff"` returned `"`. Quoted and
  numeric values now parse separately.
* A double-escaped character class (`[\\s\\S]` in a regex *literal*) turned a whitespace
  class into a literal backslash.

### 5.9 The preservation work: two attempts, both reverted

Opaque preservation — store an unrecognised field as the exact bytes read, write it back
by concatenation. **Attempt 1** reached 21/25 parsing with 18/21 byte-identical, then broke
95 existing tests. Reverted: a half-wired path is worse than none, because it silently
changes behaviour in 95 places.

**Attempt 2** designed around both traps below, reached **25/25 parsing, 21/25
byte-identical**, and was reverted for a *third* trap that only appeared at the end:

> The fallback caught **every** `SceneGraphError`, so it could not tell "I do not model
> this shape" from "this value is invalid". A malformed image id (`"00X"`) raised inside
> `_read_image_id`, the slot fell through to an opaque blob, and the **corrupted** face
> re-emitted byte-identically instead of being refused.

That is strictly worse than not reading the face at all: the file installs and renders
wrong and nothing says so. It also breaks spec rule 5, which requires parser and emitter
to refuse the same ids *because* a parser that accepts what the emitter refuses yields a
model that will not re-emit.

**The lesson is the general one: I used exceptions for dispatch.** The fallback asked
"did validation fail?" when it needed to ask "do I model this shape?" Those are different
questions. See §6.1 for the correct shape and §6.2 for the design that follows from it.

A process failure compounded it: **no test asserted that corruption is still refused**,
which is why a change removing that property looked like progress. Fixed in §6.3.

---

## 6. The next work, in order

### 6.1 The three measured traps in opaque preservation

**Trap 3 is the one that matters, and it is a design error rather than a detail.** The
first two are mechanics; this one is why the obvious implementation is wrong.

**Trap 3 — the fallback must not be a blanket `except SceneGraphError`.** It cannot tell
an unknown shape from a corrupt value, so corruption gets absorbed. Measured: `"00X"`
accepted, corrupted face round-tripped. The distinction it needs:

| Condition | Meaning | Action |
|---|---|---|
| Form code or field set not modelled | **unknown shape** | preserve opaquely, never validate inside |
| Known field present, **invalid value** — bad id, bad quad, duplicate, two payloads | **corruption** | refuse |

Dispatch on **shape, before reading any value**, so exceptions leave the decision
altogether:

```
T_SLOT:
  read f2                                  # structural, cheap
  f2 not in {0,1,2,3}  ->  OpaqueSlot(raw)  # unknown shape; don't look inside
  else                 ->  parse strictly    # any error here IS corruption
```

Concretely: two exception types, `UnknownStructure` for "I don't model this" and the
existing `SceneGraphError` for "this is invalid" — catch only the first. Until that
distinction exists, **opaque preservation is a net loss on any damaged face**, and 25/25
parsing is not worth it. That is the trade: 21 of 25 was reachable and was still wrong.

The other two, from attempt 1, are mechanics. Both were designed around in attempt 2.

**Trap 1 — preserved fields must be merged in field order, not appended.**
`appeladlen` carries **both** `T_GROUP.f7` and `T_GROUP.f8` in the same group, so a
preserved `f7` appended after the known `f8` emits `f8` before `f7`. Readers are supposed
to accept either, but the corpus writes ascending order in **every** message across all 25
faces, and emitting descending order relies on leniency never verified here. Fix: a
**stable** sort by field number.

**Trap 2 — group 0 cannot be stored as "layers plus the rest".**
`14e2n` writes group 0 as `layer, glyphSlot, layer, …` with the glyph slot at **index 1**.
Modelling that as two collections and concatenating on the way out reorders it. The moment
this split was introduced, `14e2n`, `14it` and `zr_b6_free_3_en` all stopped re-emitting
byte-identically — 4 bytes short from the first interleaved slot. Fix: **one authoritative
ordered tuple**, with the two convenience views derived from it, so a hand-built group
needs neither set to be exact.

### 6.2 The design, in three tiers

Per-field preservation is enough when the message's skeleton is known and only some fields
are a mystery. It is **not** enough when the skeleton itself is unknown — there is then no
field number to attach bytes to.

**These tiers are necessary but not sufficient.** §6.1 trap 3 is what the tiers need that
this table does not say: the boundary between "preserve" and "refuse" has to be drawn on
*shape*, before any value is read. Without that the third tier silently absorbs
corruption, and no amount of care about tiers 1 and 2 helps.

| Tier | Applies to | Carried as |
|---|---|---|
| per-field | `T_GROUP.f7`/`f9`, `T_NUMBER.f7`, widget extras | `extra: tuple[(field_no, bytes)]` |
| whole message | slot forms 5/6, `T_NUMBER` missing `f1..f6`, widgets missing `f2`/`f7`/`f8`, text-box bodies with siblings | `OpaqueSlot(raw)` / `OpaqueWidget(raw)` |
| classifier | `protobuf.try_parse` mis-classifying a payload | **done** (§5.5) |

`protobuf.encode_node` / `decode_node` are committed and tested. The parser side is not.
Full detail in `docs/SCENEGRAPH.md` §16.

### 6.3 The safety net that was missing

`tests/test_corpus.py` states three properties together, because none is worth much alone:

| Property | Status |
|---|---|
| every face in the corpus parses | `xfail` — **8/25** |
| every face re-emits byte-identically | `xfail` — **8/25** |
| **a corrupted face is still refused** | **passes** |

The third is the one whose absence caused §5.9. It damages **200 positions in each of the
25 faces** by setting a varint's continuation bit with nothing following it — the damage
the original handoff warns about — and fails if any face parses *and* re-emits different
bytes, which is precisely the "absorbed the damage" case.

Two details worth copying:

* **The gap is `xfail(strict=False)`, not deleted and not red.** `pytest -rx` names exactly
  which faces remain, and the 16 `xpass` show the marks are honest rather than blanket. A
  deleted goal is invisible; a red suite is ignored.
* **The malformed-id probe was rewritten after it proved inert.** The first version walked
  the whole tree and returned the inner subtree instead of propagating up, so it silently
  tested nothing and failed at HEAD with *"no three-byte leaf found"*. It is now precise:
  corrupt one glyph-table entry in a real face, require refusal. **A probe that cannot fail
  is worse than no probe.**

Run the gate before and after any preservation work -- it is the only thing that
would have caught attempt 2:

```
pytest tests/test_corpus.py -q -rx      # 3 passed, 34 xfailed, 16 xpassed at HEAD
```

### 6.4 Then

1. **Implement shape-first dispatch** (§6.1 trap 3): `UnknownStructure` vs
   `SceneGraphError`, dispatch on form code and field presence rather than on whether
   validation raised. This is the only thing standing between 8/25 and 25/25.
2. **Make group 0's two views into one.** `layers` must become a *derived* property over a
   single authoritative sequence — attempt 2 showed that a second field, carried unchanged
   by `dataclasses.replace`, makes a rewrite evaporate silently.
3. **Template mode** stops refusing two thirds of real-world input — the actual product
   win from all of the above.
4. **Fix `repack` to preserve ZIP metadata** if reproducing a vendor file byte-for-byte
   matters. That is the whole of the 2/25 → 25/25 gap.
5. **Compositing.** Every glyph in the corpus is opaque-or-transparent, so blend modes are
   untested. Building an analogue face (form 5) would be the first real exercise.
6. **Hardware is the only route to §4.3 items 1, 2, 3 and 5.** Nothing else will close them.

### 6.5 Traps for whoever writes this next

* **Five faces fail `repack` with "missing required member"** — a real bug I have not
  diagnosed. It is not a schema issue; it survives all the parser work.
* **Python 3.14 / LP64:** always `struct.unpack('<2H3L', ...)`. The prefix-less form raises.
* **Do not weaken the strict parser to make faces load.** A lenient parser emits faces that
  install and render *wrong*. That is the failure class this project keeps paying for.
* **Round-trip early.** Every real bug above was caught by comparing bytes, not by reading
  code.
* **Verify from the artefact.** The two worst bugs shipped a build that reported success
  while using stale or reduced inputs.

---

# 7. HANDOFF — read this part first

Everything below is what the next person needs. The sections above are the record; this is
the job.

## 7.1 Run this first

```
python3 tools/corpus.py           # the numbers. Layer by layer — never quote one alone.
python3 tools/audit_bytes.py      # byte-level container + ZIP audit
pytest tests/ -q                  # 573 passed, 34 xfailed, 16 xpassed
```

Current state, measured:

| Layer | |
|---|---|
| container + header + index invariants | **25/25** |
| images decoded | **1610/1610** |
| `com.huawei.watchface` payload round-trips | **25/25** |
| scene graph parses | **8/25** |
| scene graph re-emits byte-identically | **8/25** |
| whole `.hwt` byte-identical | **2/25** on zlib-ng, **3/25** on reference zlib — §7.10, `SCENEGRAPH.md` §21 |

**Quote the layer.** Quoting "8/25" as the state of the reverse-engineering is wrong and I
did it repeatedly; the payload was 25/25 the whole time.

## 7.2 What is finished

* **The format.** Container, header, image index, the RLE codec including the pair variant,
  entry 0 as a real thumbnail, wire types, ascending field order. Reverse-engineered from 25
  vendor faces. Full spec in `docs/SCENEGRAPH.md` §1–3, verified §18.
* **A builder.** `cli.py build` turns a TOML config into a `.hwt`; `cli.py template` derives
  an editable config from an existing face. Byte-exact rebuild of the reference face.
* **Verified on hardware.** `crazy.hwt` and `jetbrains.hwt` install and run on a Band 6.
* **A web editor.** `web/server.py` — LAN, token, sessions, live preview. **Seen once, and
  it was bad**: the first screenshot showed a rail of overflowing alt text across the whole
  top of the page, caused by 42 orphaned sessions (9.9 MB) — every authenticated `GET`
  minted a session directory, and a config-less session has no thumbnail, so each chip
  rendered its own alt text instead. Fixed: `GET` no longer mints a session, config-less
  sessions are swept at startup, the rail caps at 10 chips, and a failed thumbnail renders
  blank. Global reads (`/api/fonts`, `/api/examples`, `/api/metrics`) take only the token
  check, since they need no session — separating those two was a correction to my own first
  fix, which emptied the font picker by 404-ing it.
* **The `f5` metric table**, read off the device (§7.4).
* **Hardware probes** as a repeatable script, not one-offs: `tools/make_probes.py`.

## 7.3 The three fixes a new person will otherwise re-break

1. **`WIDGET_MIN_WIDTH` is hardware-measured, not copied.** A Band 6 rendered a step count of
   **6774 as `677`**, so the firmware font is **20 px per digit**. Steps now needs a 100 px box.
   The firmware **does not clear the box before drawing**, so overlapping boxes show each
   other's stale digits — `crazy.toml` is laid out in two rows for this reason and has a test.
2. **`T_SLOT.f1` is a pure label.** Indices 5,3,1,0 all render. Do not reintroduce a
   "must be contiguous" rule.
3. **Per-pixel alpha is honoured** in the background image. Do not pre-flatten it.

## 7.4 The `f5` metric selector table **[P] unless marked**

`T_WIDGET.f5` alone selects the metric. **The type code does not participate.** From
`probe_selector` at a single type code, §20.6:

| `f5` | Metric | Confidence |
|---|---|---|
| 0 | **steps** | **[P]** — checked against the band; moved 9489 → 9490 → 9490 across probes |
| 1 | 321, meaning unknown | **[U]** |
| 2 | **heart rate**, bpm | **[P]** — checked; moved 78 → 88 between runs |
| 3 | **stress**, latest reading | **[P]** — checked |
| 4 | **temperature**, °C | **[P]** — read `--` until weather was pushed, then `-12` |
| 5 | `--` even with weather flowing, so **not** a weather field | **[U]** |
| 6 | **wind speed**, km/h | **[P]** — also `--` until weather was pushed |
| 7 | **empty box** — a third state, neither a value nor `--` | **[U]** |
| 8 | **empty box** | **[U]** |
| 9 | **battery %** | **[P]** — checked |

Six of ten are proof. **`--` means no data source, not an invalid selector** — proved by
watching rows 4 and 6 wake up when weather was pushed.

## 7.5 Do this next, in order

### 1. Fix the config coupling — small, and the reading already specifies it

`maker/config.py` treats `type_code` as **required** and **derives** the selector from it via
`WIDGET_SELECTORS[type_code]`. §7.4 proves that is backwards. Make `selector` the field a
config sets, make `type_code` optional, and update the error message. `crazy.toml` and
`band6-face.toml` are the fixtures. This is the single highest-value change available: it
lets a config say *heart rate* directly.

### 2. Build the six-metric face

One face, six widgets at the `[P]` selectors, laid out not to overlap. It is the first thing
this project produces that is **useful as a daily driver** rather than an instrument, and any
later reading can be compared against it as a baseline.

### 3. Finish the scene graph: 8/25 → 21/25

Reverted **three times**, always for breaking 40–95 existing tests. The design is written up
in `docs/SCENEGRAPH.md` §16 and the two measured traps are in §16.2. The blocker is **trap 3**
in §16.4:

> An opaque fallback that catches every `SceneGraphError` cannot tell *unknown* from
> *corrupt*, so it swallows corruption and re-emits a damaged face byte-identically.

The fix is **shape-first dispatch**: decide from the form code and the set of field numbers
present — never from whether validation raised. `emit.UnknownStructure` for "I do not model
this", `SceneGraphError` for "this is invalid", catch only the first. No `except` in the
decision.

A working draft reached **25/25 parsing, 20/25 byte-identical** with the corruption gate
green before it was reverted. `tests/test_corpus.py` is the gate; run it first.

### 4. Probes still worth building

* **`f5` = 1, 5, 7, 8** — one probe per selector.
* **Two overlapping translucent layers** — closes the rest of compositing (§7.6 item).
* **Analogue clock (slot form 5)** — install one, read the hands at a known time. The angle
  mapping has been [U] because the only reference was a marketing render; the panel removes
  that excuse.

## 7.6 Traps, each one paid for

* **Quote the layer, not one number.** §7.1.
* **Do not weaken the strict parser to make faces load.** A lenient parser emits faces that
  install and render *wrong*. That is the failure this project keeps paying for.
* **A face with a narrow widget box builds fine and is wrong only once the value grows.**
  Hence a rejection, not a warning.
* **`dataclasses.replace` carries every field through unchanged.** A second view of the same
  object can go stale silently — `BackgroundGroup.layers` vs `.ordered` did exactly that.
* **Do not chase the firmware.** It is encrypted, app-delivered only, and has no setter:
  `HuaweiActivityTrackProvider` exposes `getActivityTrack` and no send path. Data injection is
  impossible, so field-id semantics are closed unless a face on the wrist reveals them.
* **LiteOS is a dead end** — 248 MB, zero hits, `components/gui` is three files. §4.4.
* **A probe that cannot fail is worse than no probe.** My first malformed-id probe returned an
  inner subtree instead of propagating up and silently tested nothing.
* **Everything reusable is a file** in `tools/`. Do not go back to `python3 - <<'PY'`.

## 7.7 Three claims of mine that were wrong, for calibration

All three were confident, all three were refuted by data, and all three are the kind of
mistake worth recognising:

* **"The `(type, f5)` pair is the metric selector."** Read from four pairs in two faces. It is
  a **four-point correlation in a corpus where the two fields never varied independently** —
  agreement that looks exactly like causation. Refuted by holding one constant.
* **"The config is the only state."** True of the protocol, false of the implementation: the
  web form regenerated the TOML from the DOM on every render, so loading a config and touching
  one slider silently deleted every widget and persisted that.
* **"The whole-file gap is ZIP timestamps and toolchain flags."** Read off which faces matched
  without decomposing the fields. Every ZIP metadata field already matched; the cause was
  **zlib-ng**. §7.10. This is the **third** instance of one pattern — a correlation across
  cases where the fields never varied independently, read as causation — and the second and
  third were both found by the same corrective: hold one constant and vary the other.

## 7.8 Files worth reading, in order

1. `WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md` — this document. State, and what is wrong with it.
2. `docs/SCENEGRAPH.md` §19–20 — the hardware readings. The only evidence from a device.
3. `docs/SCENEGRAPH.md` §16 — the preservation design and three measured traps.
4. `tools/README.md` — what each script answers.
5. `PLAN.md` — phases 0–6, all complete.
6. `reference/docs/*.md` — the original handoff. Historical; stamped with what was refuted.

## 7.9 Hardware facts

* Band 6, 194×368, `<screen>` must be `HWHD07` = `368*194` (GadgetBridge
  `HuaweiWatchfaceManager.Resolution` holds a 23-entry screen table).
* Sideloading works via **GadgetBridge**, not the Themes platform. Installing a face **adds** it
  to the picker; it does not replace the active one. Switch with long-press → gear.
* GadgetBridge cannot download faces off the band and cannot inject health data.
* **No camera** was available, and none is needed — the oracle is a person reading the screen.
* `probe_*.hwt` are built by `tools/make_probes.py` into `output/`.

## 7.15 A gate that read as CLI/web and compared the library with itself **[P]**

`test_preview_and_build_agree_with_the_cli` was described as the most important test in the
project: "a browser that produces a different file from the command line for the same config
would be a second implementation drifting". It built its reference with
`maker.build.build_archive` and posted to `/api/build`.

**Both of those call `build_archive`.** It never touched `cli.py`. And `cli.py build` does
*not* call `build_archive` — it has its own path through `_load_face` followed by member
assembly. So the gate had a hole in the one place a hole mattered, and the name asserted a
guarantee the body did not deliver.

The two agree today (verified member by member: `com.huawei.watchface`, `description.xml` and
both preview JPEGs are byte-identical between `cli.py build` and the web route). Nothing would
have noticed if they stopped.

The test now runs `cli.py build` as a **subprocess** — importing `cmd_build` would test a
function, not what a user types — and compares every member rather than the two byte-stable
ones. **Proved it can fail**: with `description.xml` dropped from the CLI's member list, the
gate reports the member-list mismatch. A gate that cannot fail is worse than no gate, and this
one had been passing for the wrong reason.

`maker.build.build_archive`'s docstring claimed "`cli.py build` and `web/server.py` both call
this". It now says what is true, and records that consolidating the CLI onto the shared
function is the obvious follow-up — deliberately not done halfway, because it changes what
`cli.py build` prints and several tests assert on that.

### Two more, found the same way — by looking at output rather than at status codes

* **The build log printed a raw PIL repr with a memory address** where a weekday name belongs:
  `day <PIL.Image.Image image mode=RGBA size=90x36 at 0x7f2f...>`. `GlyphSet` is iterable and
  iterating it yields the *images*, so `zip(rendered, rendered.images)` paired each name with
  the next image. The address also made the log differ between two builds of one face, which
  quietly defeats diffing the log to see what changed. Now `day MON … day SUN`.
* **`FaceConfig.notes` was collected and never printed.** A note nobody reads is not a note.
  `cli.py build` now prints them.

## 7.14 `baseline.toml` — the first face meant to be worn **[P]**

Every other face here was an instrument: it existed to answer a question about the format.
This one is a daily driver, and it is the reference any future reading is compared against —
six widgets, one per metric the Band 6 was **measured** selecting, so a probe that disagrees
with it at the same moment has found something.

It uses the new metric-named config throughout (`selector = "heart_rate"`, no `type` key at
all), and it deliberately does **not** use `f5` = 1, 5, 7 or 8 — those are observed and not
understood, and a baseline that put an empty box on the wrist would be the wrong thing to
compare a reading against.

**What it took to get right, all of it found by looking rather than by building:**

| Found | Why it was wrong |
|---|---|
| Field 52 declared as a `[[slots]]` | The day group is `[day]` and holds **only** 52. Declared as a slot it lands in the *clock* group and draws out of the digit font — the preview showed a bare `4` where `THU` belonged. |
| The background rule cut through the date | Drawn at a hand-picked y=118; the date glyphs end at 135. Its position is now derived from the metric rows. |
| Labels did not line up with their boxes | There are two files holding one layout. Fixed by making the checker compare them, and it caught the next mismatch immediately. |
| Bottom third of the panel empty | Rows packed too high. Redistributed over the full panel. |
| `[digits].size = 56` made `THU 18` as loud as the clock | Every glyph on the panel comes from one face, so the size sets the whole hierarchy. Now 48. |

`tools/check_baseline.py` states the layout **independently** — it re-derives the expected
metrics and geometry rather than reading them from the config, so editing one file alone
cannot make it agree with itself. It checks four things, all measured on hardware and none
visible at build time: no two boxes overlap (the firmware does not clear them), every box is
at or above its metric's measured minimum, every label sits where its value will be drawn,
and nothing acquired one of the four forbidden names.

**570 passed, 34 xfailed, 16 xpassed.**

## 7.13 The widget config named a type code; the hardware says name the metric **[P]**

`maker/config.py` made `type` **required** and *derived* the selector from it. §7.4 refutes
that coupling: `f5` alone selects. The change:

* `selector` is now the field a config states, and accepts a metric **name** —
  `selector = "heart_rate"` — as well as a raw `f5` integer;
* `type` is optional. Omitted, it is filled in from the conventional pair, or defaulted to the
  corpus's most common code where the metric has no pair. Nothing about what a widget
  *displays* depends on it any more;
* a config naming only `type` still works, with a note. **This is a deprecation, not a
  break** — every existing config and every vendor template keeps loading, and nothing
  silently changes meaning;
* with neither key it is a **problem**, because defaulting would draw *some* metric when the
  author named none.

**Two things this immediately exposed:**

* **`WIDGET_MIN_WIDTH` was keyed by type code**, so it checked the wrong property. It is now
  `METRIC_MIN_WIDTH`, keyed by the metric — which means **stress and wind speed gained a
  minimum they never had**, since they have no conventional type code. The old table's four
  entries happened to agree with the new one's, which is why nothing caught it.
* **The width rule was being passed `table.get("type")`**, so a config written the new way —
  `selector` present, `type` absent — was checked against a missing type and **skipped
  entirely**. A 40 px step box would have built cleanly and then lost a digit on a wrist.

An unidentified selector is now a **note** rather than a problem, via a new
`FaceConfig.notes` channel. Refusing it would make `tools/make_probes.py` unbuildable — the
probes exist precisely to ask about `f5` = 1, 5, 7 and 8 — and refusing is the wrong *shape*
of answer: the selector is valid, only its meaning is unknown.

## 7.12 The preview was 194px in a 900px column, and 2x never worked **[P]**

Both found by looking at a screenshot, neither by a test.

**The preview did not use the space it had.** The stage is sized by the grid at roughly
900 px tall and the device is 368 px at 1×, so the face occupied about a fifth of the
column and the rest was empty. That is a *default*, not a bug: nothing ever asked the zoom
to notice. The zoom is now `fit` by default — the largest quarter-step that fits the stage,
which is **2.25×** on a 900 px stage, so the preview went from 194×368 to 437×828. A
`ResizeObserver` keeps it fitted, guarded by a size signature so a tick that does not change
the stage does not re-request an identical render and undo the raster cache.

**The 2× button has always failed.** `maker.preview.SCALES` is `(1, 3)` — not every integer
— and the buttons sent the chosen level straight through as the server's `scale`. Clicking
2× produced `PreviewError: scale 2 not supported; use one of [1, 3]`. Verified against the
running server. **No test drove the buttons**, which is why it survived: every web test
called the API directly with a scale that happened to work.

The client now snaps to the smallest supported scale at or above the display size, so 2× is
rendered at 3× and downscaled — sharp, where upscaling would blur. Displaying a pixel
preview *over* its native size is the one thing that makes a preview lie about geometry,
which is why the snap is upward and never downward.

**Also:** the raw config editor moved out of a collapsed `<details>` at the bottom of the
scrolling left column into the right column, which held two lines of text and several
hundred pixels of nothing. It is the only control that can express anything the form cannot,
so burying it made the tool's real interface the one you could not see.

One test correction worth recording: this suite's timing guard for `sharpen` passed five
times in isolation and failed inside the full suite, where other tests compete for the CPU
and the ~1.5× margin is not enough. It now takes the **minimum of three** runs, which
discards the interrupted ones. Two earlier absolute thresholds were worse: the first was
written from a cProfile figure of 1.92 s that was really 0.72 s, so it would have failed on
a fast machine and passed on a slow one — backwards.

## 7.11 The web preview was taking 11–16 seconds **[P]**

Found by looking at a screenshot, not by a test. The panel was showing its own **alt text**
where the face should be — an `<img>` with no `src` renders the alt text in its place — which
reads as a broken tool rather than a slow one. It was slow: **11,018 to 16,508 ms** per
preview, measured over HTTP, on every debounced keystroke.

Three separate causes, none of which was the one I would have guessed:

| Cause | Fix | Effect |
|---|---|---|
| `_do_preview` called `build_container`, which RLE-encodes every image in the table — then threw the bytes away, because a preview only needs the model and the images | call `build_face` | 1.82 s → 0.88 s |
| `background.to_raster()` re-ran a full-panel unsharp mask, shadow and vignette on **every** preview, none of which depend on the clock or on widget positions | memoise on a key of every input the pipeline reads | the other 0.88 s → ~20 ms |
| the client queued one request per debounce window and let them land out of order | `AbortController`; a superseded render is abandoned | one render in flight, not a dozen |

| | before | after |
|---|---|---|
| cold (photo background, sharpen, shadow, vignette) | 11,018–16,508 ms | **1,024 ms** |
| warm, clock changed | 11,000+ ms | **54–75 ms** |
| warm, background genuinely changed | 11,000+ ms | **895 ms** |

**The cache key is every input the pipeline reads**, and there is a test for each field,
because the interesting bug is the setting that is read by the pipeline and forgotten by the
key. One field is deliberately *absent* and that too is tested: `colon.copies` positions the
colon as slots, and `to_raster` returns before reading it unless `mode == "baked"`.

Two bugs the tests caught in my own new code, both of which would have shipped:

* `raster_key` called `.stat()` on `resolve_source()`, which returns **`None`** for a solid
  colour — the default. Every preview of a config with no photo raised.
* returning the cached raster instead of a copy, so a caller that bakes a colon into it
  would have written that colon into every later preview.

`sharpen` itself was also made faster — **bit-identical**, pinned against the original
algorithm rather than a golden file. The obvious rewrite used the builtin `sum()`, which for
floats uses Neumaier compensated summation and is therefore *not* the same value: it moved
**19 of 285,568 bytes by one unit**. `maker/background.py` says so, because "just vectorise
it" was never available for a function that has to match `hq.js` byte for byte.

Also fixed while looking at the screenshot: the font field had **no `value` attribute**, so it
rendered empty while `cfg()` silently supplied `DejaVu Sans`. The form was displaying a
different state from the thing it edits — §5.1's shape again, in a new place.

## 7.10 The whole-file 2/25 is a zlib substitution, not a ZIP field **[P]**

**Never quote 2/25 without this paragraph.** The number was misattributed once already.

§18.3 said the gap was "ZIP timestamps / Huawei toolchain flags". That was read off **which
faces matched**, never decomposed into the fields that differ — the §9.2 mistake, again.
Decomposed one field at a time (`tools/zip_diff.py`, `docs/SCENEGRAPH.md` §21):

* **Every ZIP metadata field we write already matches** on the `pack.js` family — both
  headers, the central directory, and every EOCD field except `cdoff`, which differs only
  because the compressed streams are shorter.
* **The sole difference is the deflate stream**, because this interpreter's `zlib` is
  **zlib-ng** (`1.3.1.zlib-ng`), which emits different bytes at the same level 9 as
  reference zlib: **212,495 vs 218,376** on the 500,482-byte member.
* **Reference zlib reproduces the original byte for byte.** Verified against
  `beloved-IA19E (FULL).hwt` via node's `deflateRawSync`.
* **Reference zlib is unreachable from Python here.** `/usr/lib/libz.so.1` is zlib-ng too;
  `python3-zlib-ng`, `isal`, `backports.zlib` all absent. Node links reference zlib.

| runtime | `pack.js` family | our own builds | total |
|---|---|---|---|
| zlib-ng | 0 | 2 | **2/25** |
| reference zlib | **3** | 0 | **3/25** |

`hwt.archive.zlib_is_reference()` makes the runtime askable. `hwt.archive.reference_deflate()`
shells out to node and **raises** `ReferenceZlibUnavailable` rather than falling back —
the first version returned the members unchanged and produced a 580,964-byte archive from
a 297,936-byte original. §21.5.

**Also new, and free:** the central directory's `version made by` splits the corpus into
**four packers**, three of them not a Huawei host. `0x000a` ×6, `0x0014` ×5 (the value our
writer emits), `0x003f` ×9, `0x032d` ×5 (host 3, Unix). Reproducing the other three would
mean reproducing placeholder NTFS timestamps and trailing data descriptors — **specified
now** (§21.1–21.2), and not worth doing.
