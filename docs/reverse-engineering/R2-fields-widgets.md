# R2 — Data fields & widgets, measured across the whole corpus

**Assignment:** reverse-engineering R2. **Method:** raw protobuf re-scan of every
`watchfaces/*.hwt` (25 faces) **independent of `hwt.emit`**, plus cross-checks with
`hwt.emit.parse_face`, `hwt.tools.*`, and the repo docs. No pip; pure-stdlib Python.
Repo untouched; scratch in `/tmp/opencode/R2`.

**Corpus (exactly 25 `*.hwt`; one extra non-`.hwt` `ia19e-623876-e4fe678a13` in the same
dir is not counted):** 14e2n, 14it, appeladlen, beloved-IA19E, beloved-IA19E (FULL),
beloved-IA19E - Copy, casioband6, clover, crazy, floweyundertale, harry, ia19e-623876,
jetbrains, lemon_sport_ar, lucky_cat, paper, pixelated, prk5_odo, something, superhb6,
turbocharged3, watchdin, xiaomi_band_7_pro (for band 6), yellowanalog, zr_b6_free_3_en.
The four-face "sample" faces named in `hwt` (IA19E/BLACKRED/BELOVED/BIGCLOCK) are **not**
all in `watchfaces/`; in particular **BLACKRED is absent**, so `hwt.model`'s
BLACKRED-derived claims could not be re-verified on this corpus.

**Baseline scene-graph facts measured on 25/25:** `T_TOP` = repeated `f1` T_GROUP + `f2`
title + `f3` theme id; groups 0&1 always, 2 in 16/25, 3 in 19/25; 85 groups total;
T_GROUP.f2 always 0; T_GROUP.f3 present on 24 groups always 0; T_GROUP.f4; T_SLOT form
codes {0,1,2,3,5,6,7,10}; slot index `f1` contiguous; negatives arrive as u64-wrapped
10-byte varints; image ids 3-digit 1-based `"002".."NNN"`; `T_GROUP.f7` ×38 in 8 faces;
`T_GROUP.f9` ×2 in group 0; no group `f6`. `hwt.emit.parse_face` in **this checkout
accepts 19/25** (see discrepancy D-18).

Provenance tags: **[P]** proven on real bytes/hardware here, **[I]** inferred,
**[U]** unknown; matching `hwt.model` `[P]/[I]/[U]` style.

---

## 0. Headline numbers (measured, this corpus)

| metric | value |
|---|---|
| faces | 25 |
| data-field occurrences | **241** |
| distinct data-field ids | **32** (list below) |
| data-field sources | T_GLYPHS.f3 = **191**, T_TEXTBOX.f3 = **45**, form-10 f3 = **5** |
| (there is **no** T_NUMBER data field) | T_NUMBER = 28, none carries a field id |
| total T_SLOTs (raw, incl. nested) | **402** = 237 group + 155 widget-child + 10 inside T_GROUP.f7 |
| slot forms | 0:45, 1:98, 2:191, 3:28, 5:19, 6:8, 7:8, 10:5 |
| metric-selector f5 occurrences | **78** (T_TEXTBOX.f5 45 + T_NUMBER.f5 28 + form-10 f5 5) |
| distinct selectors | **17** = {0,1,2,4,5,6,7,9,15,17,20,21,26,51,142,146,234}; **max observed = 234** |
| real T_WIDGETs (field-8, inner f8 type) | **98**, **18 type codes** |
| **non-widget field-8** messages | **36** (shape f1,f2=1,f3,f4,f5; no type, no f6/f7) |
| T_WIDGET total at field 8 | **134** |
| T_WIDGET.f3 | **never on a real widget**; only on the 36 non-widgets (see D-1) |
| T_WIDGET.f4 | **absent on real widgets; wire-0 varint 0..9 on 36 non-widgets** |
| T_WIDGET.f5 | quad box `{x,y,w,h}`, wire-2, on 40/98 real widgets (never a varint selector) |
| T_WIDGET.f7 | 67/98; 58 empty + 9 image-id strings; absent 31 |
| hwt-known field ids | FIELD_NAMES **16**, FIELD_TABLE_LENGTHS **12** |
| never-named observed ids | **18** |

---

## 1. Data-field vocabulary (task 1)

### 1.1 What counts as a "data field id" (sources measured)

A data field id is a varint naming which live value a slot shows. Sources found on raw
bytes (nothing rejected; recursive walk):

1. **T_TEXTBOX.f3** (slot form 0) — 45 occurrences.
2. **T_GLYPHS.f3** (slot form 2) — 191 occurrences (each with a repeated image table).
3. **form-10 `T_TEXTBOX_WIDE` f3** (slot form 10, payload `f11`, params f3..f7 + optional
   extra f8 quad) — 5 occurrences; f3 = data-field analog. **[I]** that it *is* a data
   field (hwt `ExtendedTextBoxSlot` [I]; never hardware-proven).
4. **Widget children** — slots inside `T_WIDGET.f6` contribute any of the above.
5. **Group-2 textboxes** — form-0/form-1/form-2 slots in T_GROUP f1=2. In form-0 group-2
   textboxes the field ids measured are 164, 135 (appeladlen, paper). Group-2 form-2
   field ids: 52,70,71,51,164,135,92,164.
6. **T_GROUP.f7 nested** — `T_GROUP.f7` widget-descriptor **can itself carry T_SLOTs**
   (clover; shape is *not* always `{f1,f3,f4,f5}`; see D-15). Nested slots contribute
   fields 53,132,146,134,135 + selectors.
7. **Non-widget field-8** — the 36 field-8 non-widgets carry **no data field id**.
8. **T_NUMBER.f5** (task lists it; see §2): **T_NUMBER has no data field id at all.**
   Its body = repeated digit font f1 + repeated aux f2 + f3 POINT + f4 anchor + **f5
   metric selector** + optional aux f6 + optional f7/f8 pair. `f5` here is **not** a data
   field id; it is a metric selector. No T_NUMBER names which value to show; the metric
   comes from `f5` selector (+ enclosing widget), the rendering from the digit font. [P]
   (hwt `NumberSlot`; SCENEGRAPH 9.2; REVERSED 8.3 "This is the same mechanism that lets
   T_NUMBER omit a data field entirely".) **Doc discrepancy D-13.**

### 1.2 The 32 distinct ids — full table (n = occurrences; 241 total)

"co-occurring f5" = metric-selector `f5` on the *same slot* (form-0 / form-10 only;
**form-2 has no own selector**; sibling-selector info for in-widget form-2 in §1.4).
"recorded len" = `hwt.model.FIELD_TABLE_LENGTHS`; "observed" = measured glyph-table
lengths over every occurrence (`len:count`); **only form-2 slots have tables**.

| field | n | forms | sources | co-occurring f5 | containers | groups | faces | known name | recorded len | observed table lens |
|---|---|---|---|---|---|---|---|---|---|---|
| 50 | 6 | 2:6 | T_GLYPHS.f3=6 | — | group-f5=6 | 1=6 | 6 | UNKNOWN | — | 3:6 |
| 51 | 7 | 2:7 | T_GLYPHS.f3=7 | — | group-f5=7 | 2=7 | 6 | UNKNOWN | — | 13:7 |
| 52 | 15 | 2:15 | T_GLYPHS.f3=15 | — | group-f5=14,widget=1 | 2=14,3=1 | 15 | **day of week (1=MON..7=SUN)** [P] | 8 | 8:15 |
| 53 | 7 | 2:7 | T_GLYPHS.f3=7 | — | widget=6,group-f7+nested=1 | 3=7 | 7 | **weather condition** [I] (0..10, idx0="?") | 11 | 11:7 |
| 54 | 7 | 2:7 | T_GLYPHS.f3=7 | — | widget=7 | 3=7 | 7 | **unknown [U]** (hwt FIELD_UNKNOWN_54) | 11 | 11:7 |
| 59 | 20 | 2:20 | T_GLYPHS.f3=20 | — | group-f5=20 | 1=20 | 20 | **hours tens** 0..2 [P] | 3 | 3:20 |
| 60 | 21 | 2:21 | T_GLYPHS.f3=21 | — | group-f5=21 | 1=21 | 21 | **hours ones** 0..9 [P] | 10 | 10:21 |
| 61 | 21 | 2:21 | T_GLYPHS.f3=21 | — | group-f5=21 | 1=21 | 21 | **minutes tens** 0..5 [P] | 6 | 6:21 |
| 62 | 20 | 2:20 | T_GLYPHS.f3=20 | — | group-f5=20 | 1=20 | 20 | **minutes ones** 0..9 [P] | 10 | 10:20 |
| 63 | 8 | 2:8 | T_GLYPHS.f3=8 | — | group-f5=8 | 1=8 | 8 | **seconds tens** 0..5 [P] | 6 | 6:8 |
| 64 | 11 | 2:11 | T_GLYPHS.f3=11 | — | group-f5=11 | 1=11 | 10 | **seconds ones** 0..9 [P] | 10 | 10:11 |
| 70 | 13 | 2:13 | T_GLYPHS.f3=13 | — | group-f5=13 | 1=1,2=12 | 13 | **day-of-month tens** 0..3 [P] | 4 | 4:13 |
| 71 | 13 | 2:13 | T_GLYPHS.f3=13 | — | group-f5=13 | 1=1,2=12 | 13 | **day-of-month ones** 0..9 [P] | 10 | 10:13 |
| 72 | 8 | 2:8 | T_GLYPHS.f3=8 | — | widget=8 | 3=8 | 8 | UNKNOWN | — | 2:8 |
| 73 | 5 | 2:5 | T_GLYPHS.f3=5 | — | widget=5 | 3=5 | 5 | **temperature unit 0=degC,1=degF** [P] | 2 | 2:5 |
| 86 | 4 | 2:4 | T_GLYPHS.f3=4 | — | group-f5=4 | 0=4 | 4 | UNKNOWN | — | 4:1,5:3 |
| 92 | 1 | 2:1 | T_GLYPHS.f3=1 | — | group-f5=1 | 2=1 | 1 | UNKNOWN | — | 13:1 |
| 127 | 1 | 0:1 | T_TEXTBOX.f3=1 | 15:1 | widget=1 | 3=1 | 1 | UNKNOWN | — | n/a |
| 132 | 1 | 10:1 | form10.f3=1 | 7:1 | group-f7+nested=1 | 3=1 | 1 | UNKNOWN | — | n/a |
| 134 | 17 | 0:15,10:2 | T_TEXTBOX.f3=15,form10.f3=2 | 0:2,2:2,4:2,5:1,6:1,9:3,15:1,17:1,142:2,146:2 | widget=16,group-f7+nested=1 | 3=17 | 9 | **opaque [U]** (hwt FIELD_OPAQUE_134) | — | n/a |
| 135 | 2 | 0:2 | T_TEXTBOX.f3=2 | 0:1,51:1 | group-f5=1,group-f7+nested=1 | 2=1,3=1 | 2 | UNKNOWN | — | n/a |
| 144 | 1 | 0:1 | T_TEXTBOX.f3=1 | 146:1 | widget=1 | 3=1 | 1 | UNKNOWN | — | n/a |
| 146 | 9 | 0:7,10:2 | T_TEXTBOX.f3=7,form10.f3=2 | 0:2,1:1,2:2,5:1,26:1,146:2 | widget=8,group-f7+nested=1 | 3=9 | 3 | UNKNOWN | — | n/a |
| 148 | 4 | 0:4 | T_TEXTBOX.f3=4 | 0:1,1:1,2:1,26:1 | widget=4 | 3=4 | 2 | UNKNOWN | — | n/a |
| 149 | 2 | 0:2 | T_TEXTBOX.f3=2 | 2:1,234:1 | widget=2 | 3=2 | 2 | **opaque [U]** (hwt FIELD_OPAQUE_149) | — | n/a |
| 163 | 8 | 0:8 | T_TEXTBOX.f3=8 | 0:2,1:1,2:2,9:2,17:1 | widget=8 | 3=8 | 2 | UNKNOWN | — | n/a |
| 164 | 4 | 0:4 | T_TEXTBOX.f3=4 | 4:2,17:2 | widget=2,group-f5=2 | 2=2,3=2 | 3 | UNKNOWN | — | n/a |
| 165 | 1 | 0:1 | T_TEXTBOX.f3=1 | 2:1 | widget=1 | 3=1 | 1 | UNKNOWN | — | n/a |
| 244 | 1 | 2:1 | T_GLYPHS.f3=1 | — | group-f5=1 | 1=1 | 1 | UNKNOWN | — | 6:1 |
| 245 | 1 | 2:1 | T_GLYPHS.f3=1 | — | group-f5=1 | 1=1 | 1 | UNKNOWN | — | 10:1 |
| 246 | 1 | 2:1 | T_GLYPHS.f3=1 | — | group-f5=1 | 1=1 | 1 | UNKNOWN | — | 6:1 |
| 247 | 1 | 2:1 | T_GLYPHS.f3=1 | — | group-f5=1 | 1=1 | 1 | UNKNOWN | — | 10:1 |

(Per-face lists for every id are in scratch `field_table.json`.)

### 1.3 `hwt.model.FIELD_NAMES` (16) vs corpus — **never-named ids**

- `FIELD_NAMES` keys: 52,53,54,59,60,61,62,63,64,70,71,73,134,138,149,169. **16.**
- `FIELD_TABLE_LENGTHS` keys: 52,53,54,59,60,61,62,63,64,70,71,73. **12.** (no entry for
  opaque/unknown ids; doc says "not enforced".)
- Observed **∩** named = **14**: 52,53,54,59,60,61,62,63,64,70,71,73,134,149.
- Named **∩** not observed in this 25-face corpus = **138, 169** (both `opaque [U]`,
  both BLACKRED refs; **BLACKRED not in corpus**). Also **134/138/149/169**: hwt calls
  them opaque "never named with a human-readable label", but `FIELD_NAMES` **does** carry
  the string `"opaque [U]"` (REVERSED 4.3 calls it a tested invariant; the key is named
  `FIELD_OPAQUE_134` etc., not a semantic name). Semantic name = **UNKNOWN**.
- **Never-named ids (observed, not in `FIELD_NAMES`): 18** —
  **50, 51, 72, 86, 92, 127, 132, 135, 144, 146, 148, 163, 164, 165, 244, 245, 246, 247.**
- Known-named ids in this corpus are **all form-2** and **table lengths match
  `FIELD_TABLE_LENGTHS` exactly** on every occurrence (52→8,53→11,54→11,59→3,60→10,61→6,
  62→10,63→6,64→10,70→4,71→10,73→2). **[P]**
- Unknown ids' observed glyph-table lengths (form-2): 50→3, 51→13, 72→2, 86→4-or-5,
  92→13, 244→6, 245→10, 246→6, 247→10; unknown ids 127,132,134,135,144,146,148,149,163,
  164,165 are **not** form-2 (no table); 134/132 form-10 + form-0; 135/164 form-0.
- Docs say "**22 distinct** field ids"; measured **32**. Doc lists (SCENEGRAPH 15.5 /
  REVERSED 4.3) omit 72,127,132,144,146,148,163,165,53,73,54,134,138,149,169 variants —
  see D-12.

### 1.4 Co-occurring selectors

- Form-2 slots have **no `f5`**; inside widgets their *sibling* metric selector is in a
  form-0/form-3/form-10 sibling. Measured in-widget sibling `f5`:
  - **53**: sibling f5=4 (4) + f5=20/21 (zr_b6 two widgets), widget type 21.
  - **54**: inside **widget type 17** (battery-style container); sibling f5=9 (2), f5=5
    (1 clover+form-10); otherwise no selector sibling; type-17.
  - **72**: inside **widget type 18**; no selector anywhere (form-2 only child).
  - **73**: sibling f5=4 (5) (+f5=20/21 in zr_b6), widget type 21.
  - **52**: inside widget type 2; **50/51/86/244-247**: not in widgets.
- Form-0/form-10 co-occurring f5 per id: see table §1.2. Selectors are `f5` on the same
  slot. **Containers:** form-0/form-3/form-10 metric slots live almost always in **group 3
  inside widgets**; group-2 form-0 in appeladlen/paper; clover nested in T_GROUP.f7.

### 1.5 Group-2 (`T_GROUP f1=2`) census

53 slots in 16 faces. Forms: **form-2 = 46, form-1 = 4, form-0 = 3.** Field ids:
**52:14, 70:12, 71:12, 51:7, 164:2, 135:1, 92:1.** The 3 group-2 **textboxes** (form-0):
appeladlen field-164 sel=17; appeladlen field-135 sel=51; paper field-164 sel=17.
(Classic `IA19E`-style group-2 = 52 + 70 + 71 day slots; hwt `DayGroup`.) hwt's
"BLACKRED group-2 opaque 138/149/169" **not observable** (no BLACKRED; in-corpus 149 is
inside widgets). **[P] measured; semantics UNKNOWN.**

---

## 2. Metric selector `f5` census (task 2)

### 2.1 Where `f5` (the selector) lives — a **naming discrepancy** (D-2)

Measured raw, "metric selector f5" is **not** one field number in one message. In-corpus
it occurs at:

- **T_TEXTBOX.f5** (form-0 slot) — 45/45 present. **[P]**
- **T_NUMBER.f5** (form-3 slot) — 28/28 present. **[P]**
- **form-10 T_TEXTBOX_WIDE f5** (`f11`, params[2]) — 5/5; **[I]** it is a selector
  (hwt `ExtendedTextBoxSlot` [I]; never hardware-proven; REVERSED 7.1's f5 table omits
  form-10).
- **NOT T_WIDGET.f5.** On a real `T_WIDGET`, field 5 is a **4-varint `T_RECT`
  container box `{x,y,w,h}`, wire-2**, present on 40/98, never a varint. The metric
  selector inside a widget is on its **form-0/form-3/form-10 child slots** (and the
  conventional pair uses it). **See D-2** — `hwt.model` header says
  `T_WIDGET.f5 / T_NUMBER.f5 / T_TEXTBOX.f5`, `REVERSED_ENGINEERED` §6.4 says
  "T_WIDGET.f5 **is** the metric selector [P]", `SCENEGRAPH` §9.3 says T_WIDGET.f5 is
  the box, §20.6 says selector; **corpus bytes say box; selector is on children.**
- **T_GROUP.f7.f5** is a **widget type code**, not a selector. (measured; SCENEGRAPH 15.2)
- **Slot-form-5/7 hand `f4`/`f5`** (angle range e.g. 0/360, -90/90, -11/-220, form-7
  trailing params) are **not** selectors. (measured; hwt `HandSlot` unnamed.)
- **Non-widget field-8 f5** is a `{x,y,w,h}` quad. Not a selector.

### 2.2 Value → count table (all sources; n=78)

`n` = occurrences; "widget" = inside `T_WIDGET.f6` child; "group" = group slot / nested
in `T_GROUP.f7`; sources split. "bound field ids" = data field on same slot (`—` = no
field id; form-2 sibling not counted here).

| f5 | n | sources | widget | group | bound field ids | faces (n) | status |
|---|---|---|---|---|---|---|---|
| **0** | 13 | T_TEXTBOX 8 + T_NUMBER 5 | 12 | 1 | 134:2,146:2,148:1,163:2,135:1,—(form3):5 | 13 | **steps [P]** |
| **1** | 5 | T_TEXTBOX 3 + T_NUMBER 2 | 5 | 0 | 148:1,146:1,163:1,—:2 | 5 | **[U]** (unknown; band renders `--`-independent value `321`; REVERSED covers `525/1000`, not proven) |
| **2** | 14 | T_TEXTBOX 8 + T_NUMBER 5 + form10 1 | 13 | 1 | 134:2,146:2,148:1,149:1,163:2,165:1,—:5 | 13 | **heart rate [P]** |
| **3** | **0** | — | 0 | 0 | — | 0 | **stress [P known] but NOT observed in corpus** (hardware-proven; 0 vendor faces; REVERSED 7.1) |
| **4** | 10 | T_TEXTBOX 4 + T_NUMBER 6 | 10 | 0 | 134:2,164:2,—:6 | 10 | **temperature / weather [P]; f4=weather family, may render condition icon + temp [I correction]** |
| **5** | 2 | form-10 2 | 2 | 0 | 146:1,134:1 | 2 | **[U]** (form-10 only; REVERSED says n=0 + band draws `--`; not a weather field; **see D-16**) |
| **6** | 1 | form-10 1 | 1 | 0 | 134:1 | 1 | **wind speed [P known] but NOT observed here; observed only inside form-10 [I]** |
| **7** | 1 | form-10 1 | 1 | 0 | 132:1 | 1 | **[U]** (form-10 only; band renders empty box; REVERSED n=0; **D-16**) |
| **8** | **0** | — | 0 | 0 | — | 0 | **[U] known name-less; band renders empty box; not observed** |
| **9** | 11 | T_TEXTBOX 5 + T_NUMBER 6 | 11 | 0 | 134:3,163:2,—:6 | 11 | **battery % [P]** |
| **15** | 2 | T_TEXTBOX 2 | 2 | 0 | 127:1,134:1 | 2 | **[U]** |
| **17** | 4 | T_TEXTBOX 4 | 2 | 2 | 164:2,163:1,134:1 +group… | 4 | **[U]** (widget-child 2 + group-2 2; REVERSED counts widget-only=2; group-2 slots field 164/135) |
| **20** | 1 | T_NUMBER 1 | 1 | 0 | — | 1 | **[U]** (zr_b6; two same-box widgets differing only f5=20 vs 21; REVERSED "indistinguishable") |
| **21** | 1 | T_NUMBER 1 | 1 | 0 | — | 1 | **[U]** (zr_b6; cf. 20) |
| **26** | 4 | T_TEXTBOX 2 + T_NUMBER 2 | 4 | 0 | 146:1,148:1,—:2 | 4 | **[U]** |
| **51** | 1 | T_TEXTBOX 1 | 0 | 1 | 135:1 | 1 | **[U]** (appeladlen **group-2** form-0; field 135; **not in REVERSED table; see D-16**) |
| **142** | 2 | T_TEXTBOX 2 | 1 | 1 | 134:2 | 2 | **sleep [P from vendor cover]** (superhb6 form-0 + clover nested; hwt.model does **not** name it; `tools/cover_probe.py` maps 142; REVERSED §7.2; hardware-inaccessible; **D-7**) |
| **146** | 5 | T_TEXTBOX 5 | 5 | 0 | 144:1,134:2,146:2 | 5 | **[U]** (fixed decimal `0.59`; "0.xx" shape; distance candidate **not established**; REVERSED §7.4) |
| **234** | 1 | T_TEXTBOX 1 | 1 | 0 | 149:1 | 1 | **[U]** |

### 2.3 Reconciliation with the stated knowns + unknowns

Known set to reconcile: **f5=0 steps, 2 HR, 3 stress, 4 temp/weather, 6 wind, 9 battery,
142 sleep**; unknowns **1,5,7,8,15,17,20,21,26,146,234**.

| value | stated | **measured on this corpus** |
|---|---|---|
| 0 steps | known | **[P]** observed n=13 |
| 2 HR | known | **[P]** observed n=14 |
| 3 stress | known | **[P] known but 0 occurrences** in corpus (hardware-proven; no vendor face) |
| 4 temp/weather | known | **[P]** observed n=10; correction: **weather family**, may render condition icon + temperature (REVERSED 7.4; hwt names it METRIC_TEMPERATURE=4; `METRIC_WIND_SPEED`=6 separate) |
| 6 wind | known | **[P] known but 0 plain occurrences**; observed once **inside form-10** [I]; unit km/h **[U]** |
| 9 battery | known | **[P]** observed n=11 |
| 142 sleep | known | **[P-from-cover]** observed n=2; **not in hwt.model.METRIC_NAMES**; `tools/cover_probe.py` has it |
| 1 | unknown | **[U]** observed n=5 |
| 5 | unknown | **[U]** observed n=2 (**form-10 only**; contradicts REVERSED n=0) |
| 7 | unknown | **[U]** observed n=1 (**form-10 only**; contradicts REVERSED n=0; band=empty box) |
| 8 | unknown | **[U]** **not observed** (band=empty box) |
| 15 | unknown | **[U]** observed n=2 |
| 17 | unknown | **[U]** observed n=4 |
| 20 | unknown | **[U]** observed n=1 |
| 21 | unknown | **[U]** observed n=1 |
| 26 | unknown | **[U]** observed n=4 |
| 146 | unknown | **[U]** observed n=5 |
| 234 | unknown | **[U]** observed n=1 |
| **(extra)** | — | **51 observed n=1** (appeladlen group-2; not in either list) |
| **max observed** | — | **234** |

**Known named set in `hwt.model`** = `METRIC_NAMES`: 0 steps, 2 heart_rate, 3 stress,
4 temperature, 6 wind_speed, 9 battery — **six [P]** only; `METRIC_BY_NAME`. (Typo in
code: `METRICS_NEIVING_DATA_SOURCE` = {4,6} "no data source → `--`".) `hwt.model` does
**not** name 142 sleep. Nothing in `hwt` names 1/5/7/8/15/17/20/21/26/51/146/234.
**Proven/INFERRED/UNKNOWN:** 0/2/3/4/6/9 [P]; 142 [P-cover]; 4→weather [I-correction];
6-unit km/h [U]; 5→"live metric" inside form-10 [I]; 7→form-10 [I]; 146→fractional
[U-shape]; 15/17/20/21/26/51/234 [U]; 8/3-not-observed [U]; 1 [U].

### 2.4 Conventional `(f8 type, f5)` pairs — **correlation, not mechanism**

Measured pairs (n), all in corpus. Conventional 4 [I→refuted mechanism] vs measured:

| pair | conventional (hwt `WIDGET_SELECTORS`) | measured |
|---|---|---|
| f8=10 → f5=0 steps | yes | **n=12; only selector on f8=10 is 0** |
| f8=11 → f5=2 HR | yes | **n=13; only 2** |
| f8=17 → f5=9 battery | yes | **n=11 + f8=17 f5=5 (n=2, clover/turbocharged form-10)** |
| f8=21 → f5=4 weather | yes | **n=10 + f8=21 f5=6/20/21 (n=1 each)** |
| f8=12 → f5=1 | — | n=5 (type-12 conventional f5=1!) |
| f8=15 → f5=15 | — | n=2 |
| f8=16 → f5=26 | — | n=4 |
| f8=24 → f5=146 | — | n=5 |
| f8=25 → f5=142 | — | n=1 (+f8=25 no-selector siblings) |
| f8=1 → f5=17 | — | n=2 |
| f8=8 → f5=234 | — | n=1 |

Full **13-pair** conventional table in repo = REVERSED §7.3; my corpus measurement has
**15 pairs** (adds f8=17 f5=5; f8=21 f5=20/21 already counted; splits). **Mechanism
refuted** [P]: hwt `WIDGET_SELECTORS` "convention, not mechanism"; SCENEGRAPH §20.6
probe (18 types @f5=0 → same metric; one type, f5=0..9 → ten metrics); `WIDGET_TYPES_BY_SELECTOR`
"used only to fill f8... never to decide what a widget displays"; `WIDGET_TYPE_DEFAULT=10`.
**`f8` is a layout hint; `f5` selects.** `WIDGET_SELECTORS` conventional pairs preserved
"because a builder still has to write something in f8".

---

## 3. `T_WIDGET.f8` type codes (task 3)

**18 type codes, 98 real widgets.** Slot forms inside children measured:
{0:40,1:44,2:27,3:28,5:1,6:5,7:7,10:3} (widget children; **f8=2 has a form-5 hand
child**, turbocharged3); form-5 mostly in groups, form-7 in widgets + nested in clover
`T_GROUP.f7`. Corpus totals incl. nested: {0:45,1:98,2:191,3:28,5:19,6:8,7:8,10:5}. "bound field ids" = data field ids on
children. `f8` counts per type:

| f8 | n | child forms (n) | n-children dist | bound field ids | child selectors | f5 box | f7 | faces |
|---|---|---|---|---|---|---|---|---|
| 1 | 3 | 0:2,1:1 | 1 | 134:1,163:1 | 17:2 | 0 | 3✓'' | appeladlen,lemon_sport,turbocharged3 |
| 2 | 2 | 2:1,5:1 | 1 | 52:1 | — | 0 | 2✓'' | lucky_cat,turbocharged3 |
| 8 | 1 | 0:1 | 1 | 149:1 | 234:1 | 0 | 1✓'' | appeladlen |
| 10 | 13 | 0:7,1:4,3:5,6:1,7:1 | 1,2,3 | 134:2,146:2,148:1,163:2 | 0:12 | 3 | 11 (10''+004) | 12 |
| 11 | 13 | 0:8,1:5,3:5,7:1 | 1,2,3 | 134:2,146:1,148:1,149:1,163:2,165:1 | 2:13 | 5 | 9✓'' | 13 |
| 12 | 5 | 0:3,1:2,3:2,7:1 | 1,2,3 | 146:1,148:1,163:1 | 1:5 | 2 | 3✓'' | 5 |
| 15 | 2 | 0:2 | 1 | 127:1,134:1 | 15:2 | 0 | 2✓'' | appeladlen,watchdin |
| 16 | 5 | 0:2,1:4,3:2,7:1 | 1,2,3 | 146:1,148:1 | 26:4 | 3 | 2✓'' | 5 |
| 17 | 17 | 0:5,1:9,2:7,3:6,6:4,7:1,10:2 | 1,2,3,5 | 54:7,134:4,146:1,163:2 | 9:11,5:2 | 4 | 16 (12''+4 ids) | 17 |
| 18 | 8 | 2:8 | 1 | 72:8 | — | 5 | 5 (4''+005) | 8 |
| 21 | 12 | 0:4,1:4,2:11,3:8,7:1,10:1 | 1,2,3,4,7 | 53:6,73:5,134:3,164:2 | 4:10,6:1,20:1,21:1 | 6 | 8 (7''+026) | 11 |
| 24 | 5 | 0:5,1:2 | 1,2 | 134:2,144:1,146:2 | 146:5 | 0 | 5 (3''+057,042) | 5 |
| 25 | 3 | 0:1,1:3,7:1 | 0,1,4 | 134:1 | 142:1 | 3 | **0 (all absent)** | 3 |
| 26 | 2 | 1:1 | 0,1 | — | — | 2 | **0** | superhb6,zr_b6 |
| 28 | 2 | 1:2 | 1 | — | — | 2 | **0** | 14e2n,14it |
| 29 | 1 | 1:1 | 1 | — | — | 1 | **0** | zr_b6 |
| 30 | 1 | 1:1 | 1 | — | — | 1 | **0** | zr_b6 |
| 36 | 3 | 1:5 | 1,2 | — | — | 3 | **0** | 14e2n,14it,zr_b6 |

(Repo `SCENEGRAPH` §15.4 lists the same 18 with counts on 25 faces: 1:3,2:2,8:1,10:13,
11:13,12:5,15:2,16:5,17:17,18:8,21:12,24:5,25:3,26:2,28:2,29:1,30:1,36:3 — **matches
measured exactly.**) `f8=25` has a widget with **0 children AND no f7** (14e2n); hwt
comment says "f6 list of zero"; **measured no f6** (D-14). **f8=1 `f2`…** note
**T_WIDGET.f2 measured 0 on 98 real widgets; f2=1 only on non-widgets** (D-3).

### 3.1 `T_WIDGET.f3` — `WidgetParams` (task 3): **measured truth vs doc**

hwt `WidgetParams`/`GlyphWidget.f3_params`/`TextBoxWidget.f3_params` + docstring +
`SCENEGRAPH` §3.4 + `tools/widget_fields.py` claim: repeated varint; packed in 18/19;
bare in 1 (floweyundertale); lengths 0/1/2; "two varints in all 19"; "other 109";
`f1`∈{10,11,27…}, `f2`∈{52,70…}; `[U]`. **Raw measurement on 98 real widgets + 36
field-8 non-widgets contradicts this.** Breakdown:

- **Real `T_WIDGET`: f3 count = 0.** No real widget carries field 3. [P measured]
- **36 field-8 NON-widget** messages (f2=1, no inner f8 type, no f6/f7, shape exactly
  `(f1,f2,f3,f4,f5)`): these carry the f3s. f3 wire-2 packed **length-1** payload
  `0x00..0x09` (value = a small int; **not** a 2-varint WidgetParams): 35 packed +
  **floweyundertale 1 message with THREE bare f3 varints (2,0,1)**. Packed-1-byte value
  histogram: 0×7,1×5,2×4,3×3,4×3,5×3,6×3,7×3,8×3,9×1,(none)×1. **lengths={1}+bare×3;
  ranges 0..9.** [P measured]
- hwt.emit *would* read f3-as-repeated-varint on field-8 messages and then **reject**
  these messages on `f4`; hwt can't read 8 faces anyway. hwt's own
  `tools/widget_fields.py` **inflates 19** by matching slot-payload `field 8` (form-5
  hand payload `f3` pivot `08051033` etc.) + non-widgets as "T_WIDGET.f3" (its `walk`
  checks `node.field==8` on *any* message). [P measured; doc/tool discrepancy **D-1**]
- `SCENEGRAPH` §3.4 says f3 "Never observed"; `REVERSED` §4.1.1 says T_WIDGET has no f3;
  `hwt.model` says observed. **Corpus bytes: not on real widgets.**

### 3.2 `f4`, `f5`, `f7` presence (task 3)

- **T_WIDGET.f4:** docs say "never observed". **Measured: real widgets f4 = 0; 36
  non-widgets carry `f4` wire-0 varint 0..9.** Note wire type **0**, not wire-2 as
  `SCENEGRAPH` §3.4's table says. [D-4]
- **T_WIDGET.f5:** quad `T_RECT` `{x,y,w,h}` wire-2 on **40/98**; absent 58. (non-widgets
  also have a quad f5.) hwt `GlyphWidget.box`; `TextBoxWidget` has none; docs §9.3 says
  all-IA19E vs BLACKRED; measured 40/98 incl. vendor. **not a selector** (D-2). Signed:
  e.g. `(-22,0,216,230)` (u64-wrapped negative in raw). **[U] what it's for**; "copy
  verbatim". 
- **T_WIDGET.f7:** present **67/98**; **58 empty `""`** + **9 non-empty image-id
  strings** (`004,005,023,026,029,038,042,057,065`); absent 31. (f8=25/f8=26+ all absent;
  note appeladlen f8=1s have `''`.) hwt `reserved_f7`, `GROUP…`, `TextBoxWidget.reserved_f7`;
  docs "always empty / absent in 6 vendor faces"; **measured: empty + image-id + absent**.
  [D-5] carries no information per hwt; still round-tripped. **T_GROUP.f7 is a different
  field** (widget descriptor; §3.3).
- **T_WIDGET.f2:** always 0 on real widgets; 1 on non-widgets. [U] docs "always 0". D-3.
- **T_WIDGET.f1:** container index contiguous from 0; incl. appeladlen/flowey non-widgets
  continuing numbering; fallback = position. [P]
- **T_WIDGET.f8 (type):** present 98; `f8=25` once **absent any type? no—f8=25 type
  present**; **floweyundertale has an extra field-8 NON-widget without type** (D-…).
  hwt.emit **requires f8 type** → can't read floweyundertale. **[P measured.]**
- **n children:** 0 (f8=25/26),1,2,3,4,5,7; **f8=17** up to 5; **one form-5 hand child
  inside f8=2** (turbocharged3). hwt reads 0-child containers [P].
- **T_WIDGET.f3-f8 other extras:** none; `w_extra=[]`.

### 3.3 Relation `f8 <-> metric / field` — **none (measured + refuted)**

- `f8` type **does not select** metric [P refutation]; `f5` selector alone [P]. Conventional
  pairs (§2.4) = authoring convention; not enforced. 
- `f8` type does not select data field either: same type binds many fields (e.g. f8=10 →
  134/146/148/163; f8=17 → 54/134/146/163; f8=21 → 53/73/134/164; f8=11 → …/149/165).
- Opaque field **134**: shared across many types/selectors [I] hwt says generic
  "complication value, meaning chosen by widget type"; competing reading not excluded;
  **meaning UNKNOWN**. measured co-occurring selectors on field-134:
  0,2,4,5,6,9,15,17,142,146.
- Reconcile task's "**inferred 10=steps, 11=HR, 17=battery, 21=weather vs corpus**":
  *corpus conventional pairs match exactly* (f8=10↔f5=0 steps, 11↔2 HR, 17↔9 battery,
  21↔4 weather; n=12/13/11/10 + deviations f8=17+5, f8=21+6/20/21) **but semantics are
  inferred `[I]`, and mechanism is refuted `[P]`.** hwt names `WIDGET_TYPE_STEPS=10,
  WIDGET_TYPE_HEART_RATE=11, WIDGET_TYPE_BATTERY=17, WIDGET_TYPE_WEATHER=21` **[I]**;
  `WIDGET_TYPE_WEATHER` "a family, not one metric"; **only 4 of 18 named; other 14 `[U]`.**
  hwt `WIDGET_TYPE_DEFAULT=10`. 

### 3.4 `T_GROUP.f7` (not f8; included for completeness)

38 in group-3 in 8 faces; `f5` ∈ {10,11,12,15,16,17,18,21,25,26,28,29,30,33,34,36,...}
measured (e.g. appeladlen 11,16,29,21,16,26,33,18,28,29; clover 21,25,26,30,29,28,18,36,
15 + nested form-10…); **f5 here = widget type code vocabulary, not selector**; shape
normally `{f1,f3'',f4'',f5}`, but **clover nests T_SLOTs at inner `f2`** (+form-10 with
extra inner f8 quad; D-15). `T_GROUP.f9`: 2 in group-0. [mostly U; hwt preserves bytes.]

### 3.5 `T_NUMBER` raw (28) — relevant to f8 & fields

10-entry digit font; aux f2 repeated 0/1/2 (25/2/1; empties; ids 012,022,023x2,049,092);
optional aux f6 (25; 18 empty + 7 ids 026,036,037,043,052,058,092; 3 absent); f4 anchor
**{1:14, 0:5, 2:9}** measured (hwt says 0/2 [I] one observation; **D-13**); f5 selector
{0:5,1:2,2:5,4:6,9:6,20:1,21:1,26:2}; optional **f7=0 + f8** pair (22; f8 0x21/13; f7
always 0; 6 absent); no data field; no f-field-8 beyond trailing. Position = **f3** (not
f2). (hwt `NumberSlot`.)

---

## 4. Glyph-table correlation for **unknown** field ids (task 4)

Only fields **not** in `hwt.model.FIELD_NAMES`, restricted to **form-2** slots that have
image tables. (Unknown ids 127,132,134,135,144,146,148,149,163,164,165 are form-0/form-10
**textboxes — no glyph tables**; see §1.) Image ids = 1-based 3-digit; sizes = w×h px;
**no OCR available** (this model has no image input); "readable clues" = pixel-level
structure read from decoded RGBA + ASCII renderings (scratch `glyphs_pixels.txt`,
`glyphs_ascii.txt`, PNGs under `glyphs/`). Counts = glyph references. **Semantics stay
UNKNOWN.**

| field | n slots | table len | image ids (examples) | sizes (w×h) | counts | readable clues / structure | status |
|---|---|---|---|---|---|---|---|
| **50** | 6 (group-1) | **3** every | 14e2n 113-115; 14it 098-100; flowey 058-060; pixelated 062-064; prk5 033-035; turbocharged3 006-008 | 37×16;30×14;42×21;76×48/49;24×19;52×46;… | 18 refs, 18 distinct imgs | 3-value; v2 often **empty/edge tick**; art varies per face; **no cross-face shared image**; not digits. Which value drives it [U] | **[U]** |
| **51** | 7 (group-2) | **13** every | flowey 025,025,026-036; lucky_cat 021-029,021,030-032; paper 024-035,024; pixelated 027…/039…; prk5 004-015,004; superhb6 061,061,062-072 | 25×16;34×24;64×14;115×48;75×49;101×21;42×20;… | 91 refs, 54 distinct | len=13; **duplicate filler at value 0** (+dup v1, or v9, or v12); glyphs are **letters/word images**, not digits (readable text in art, **no OCR**); value9→value0 dup in some, value1→value0 in others; which value [U] | **[U]** (len-13 suggests 12+filler; **not** proven months) |
| **72** | 8 (widget type **18**) | **2** | 14e2n 068,069; 14it 053,054; appeladlen 015,016; clover…; flowey…; paper…; pixelated…; zr_b6… | 23×17;25×27;30×24;30×27;16×16;23×25;29×47;36×49;42×38 | 16 refs, 16 distinct | **binary 0/1**; value0 **blank transparent**; value1 **filled blob/glyph** (appeladlen 016 padlock-ish; 14e2n 069 filled; …); no sibling selector; which value [U] | **[U]** binary state |
| **86** | 4 (**group-0**) | **4 or 5** | 14e2n 003-007; 14it 003,004,004,005,006; pixelated 002,003,…; something 012-015 | **full-panel 194×368** (14e2n also 194×366) | 19 refs, 10 distinct | **full-screen background image table** in background group; **duplicate entries** (14it dup 004; pixelated alternating); len 4 vs 5; which value picks which background [U] | **[U]** |
| **92** | 1 (group-2) | **13** | watchdin 033-044,033 | 33×34 | 13 refs, 12 distinct; **value0==value12 (033)** | len-13; decorative framed digit-like glyphs; not plain digits; value0/12 dup; which value [U] | **[U]** |
| **244** | 1 (**paper**, group-1) | **6** | 053-058 | 10×13 | 6 | **digit font 0-5** (tens-style); readable digits 0,1,2,3,4,5; len=6=domain; pairs with 245? | **[U] semantic; structure = digit set 0-5** |
| **245** | 1 (**paper**, group-1) | **10** | 053-062 | 10×13 | 10 | **digit font 0-9**; readable; len=10; same font as 244 | **[U] semantic; digit set 0-9** |
| **246** | 1 (**paper**, group-1) | **6** | 063-068 | 12×15 | 6 | **digit font 0-5** (different size/style from 244); readable; len=6 | **[U] semantic; digit set 0-5** |
| **247** | 1 (**paper**, group-1) | **10** | 063-072 | 12×15 | 10 | **digit font 0-9**; readable; len=10; same font as 246 | **[U] semantic; digit set 0-9** |

**Cross-field observations:** table length = value domain in every case (confirmed unknown
+ known); len-13 pairs appear at 51 & 92; len-6/10 0-5/0-9 digit pairs at 244/245 &
246/247 (paper); len-4/5 at 86; len-2 binary at 72; len-3 at 50. **No unknown field's
glyphs match `hwt`-named fonts** (59-64 digit fonts, 70/71 date fonts, 52 weekday, 73
degC/degF, 53 weather, 54 blank+opaque) via pixel structure inspection; **no OCR was
used and no hardware render exists for these fields → meaning UNKNOWN.** The repo itself
records these ids as "**recorded, not interpreted**" (SCENEGRAPH 15.5) / "**never named**"
(REVERSED 4.3). PNGs + grids extracted to `/tmp/opencode/R2/glyphs/` for inspection.

---

## 5. Slot forms reference (measured; for completeness)

| form `f2` | payload | n | nature |
|---|---|---|---|
| 0 | `f3` T_TEXTBOX | 45 | firmware-rendered metric box; f1 box,f2 colour,f3 field,f4 flag∈{0,1,2},f5 selector |
| 1 | `f4` T_IMG | 98 | static image; no binding |
| 2 | `f5` T_GLYPHS | 191 | one image from per-value table; no own selector |
| 3 | `f6` T_NUMBER | 28 | digit font; no data field; selector f5 |
| 5 | `f8` | 19 | analog hand; params 3; not selector |
| 6 | `f9` | 8 | quad image + param; [U] |
| 7 | `f10` | 8 | hand wide; params 5; [U] |
| 10 | `f11` | 5 | extended text box; f3 field-analog,f4,f5,f6,f7 (+optional f8 quad); [I] |

---

## 6. Honest status

**[P] measured on these 25 faces** (raw bytes, independently cross-checked; no hardware
here): 32 ids/241 occ; 191+45+5 sources; no T_NUMBER field; table-length=domain incl.
unknowns; known ids' lengths match `FIELD_TABLE_LENGTHS`; group-2 census; selector set
17 + max 234 + counts; stress=3 & wind=6 absent; form-10=5; 18 widget types + counts;
98 real + 36 non-widget field-8; f3/f4/f5/f7 presence; f2=0; f8=25 shapes; no
f8↔metric mechanism; conventional pairs; `T_GROUP.f7`=38/8; `f9`=2; etc.

**[P] from repo (hardware/cover evidence, not re-measured here):** selector knowns
0/2/3/4/6/9 [P], 142 sleep [P-cover]; day-of-week 1-based; 59-64 tens/ones; 70/71;
73 degC/degF; 52/53/54 semantics; hwt model claims marked [P] in its source.

**[I] inferred (not proven):** 53 weather-condition glyphs; 54 unknown; form-10 is
form-0+2 params & f3=field,f5=selector; f8=10/11/17/21 inferred meanings & f8=21 family;
134 generic-complication reading; T_NUMBER.f4 anchor; hand angles; 146-fraction→distance;
form-10 f5 in census; f4=weather correction.

**[U] unknown:** every semantic of unknown ids 50,51,72,86,92,127,132,135,144,146,148,
163,164,165,244-247; selectors 1,5,7,8,15,17,20,21,26,51,146,234 (+known-3-not-observed
etc.); all 14 non-conventional f8 meanings; `T_WIDGET.f3`-would-be-WidgetParams on real
widgets (none); T_GROUP.f3/f2/f4, T_WIDGET.f2/f7/f5-purpose, form-5/6/7/10 params;
134/138/149/169 opaque; T_NUMBER aux/trailing/f4; T_TEXTBOX.f4; rest.

---

## 7. Doc discrepancies (docs/hwt vs measured corpus)

- **D-1 `T_WIDGET.f3` WidgetParams.** `hwt.model.WidgetParams`, `GlyphWidget.f3_params`,
  `SCENEGRAPH` §3.4, `hwt.emit` reader, `tools/widget_fields.py`, `REVERSED` say f3
  repeated-varint packed(18/19)+bare(1), len 0/1/2, `{f1,f2}`, `[U]`. **Measured: no f3
  on any real T_WIDGET; f3 only on 36 non-widget field-8s; packed len-1 0x00-0x09 + 3
  bare; len not 0/1/2; no `{f1,f2}` WidgetParams; `(7,52)→08 07 10 34` coincidence
  (`08 07 10 34` is also `{f1:7,f2:52}`) cannot occur as widget f3.** `tools/widget_fields.py`
  counts 19 by matching slot-payload field-8. `SCENEGRAPH` §3.4 "never observed" +
  `REVERSED` §4.1.1 "no f3" match measurement; `hwt.model` does not.
- **D-2 `T_WIDGET.f5` selector vs box.** `hwt.model` header "Metric selectors —
  T_WIDGET.f5/T_NUMBER.f5/T_TEXTBOX.f5"; `REVERSED` §6.4 "T_WIDGET.f5 **is** metric
  selector [P]"; `SCENEGRAPH` §9.3 (box) vs §20.6 (selector). **Measured raw: T_WIDGET.f5
  = wire-2 quad box; selector on child T_TEXTBOX/T_NUMBER/form-10.** `hwt.emit` reads f8
  f5 as quad. `SCENEGRAPH` §9.2 `(f8.f8,f5)`-pair selector **refuted by own §20.6**;
  `hwt` refutes too. (Underlying hardware probe in §20.6 likely means child f5; doc
  naming conflates.) Also §9.2 "f5 not data-field id" partly vs measured `f5=51` field
  135 etc. **net: f5 = metric selector; on which message differs.**
- **D-3 `T_WIDGET.f2`.** docs/hwt "always 0 [U]". **Measured f2=0 on 98 real; f2=1 on
  36 non-widgets.**
- **D-4 `T_WIDGET.f4`.** docs/hwt `SCENEGRAPH` §3.4 "never observed", `hwt.emit` rejects
  f8 f4. **Measured wire-0 varint 0..9 on 36 non-widgets.** (wire **0**, not §3.4 wire-2.)
- **D-5 `T_WIDGET.f7`.** docs/hwt "present-and-empty always / absent in 6 vendor"; §15.2
  string-empty. **Measured 67/98; 58 empty + 9 image-id strings.**
- **D-6 `T_WIDGET.f8` required.** hwt.emit **requires** inner f8 type. **Measured
  floweyundertale has a field-8 non-widget with no type**; also **f8=25 with no f6**.
- **D-7 sleep `f5=142`.** `hwt.model.METRIC_NAMES` has only 6; 142 **not** named;
  `REVERSED`/`cover_probe` **[P-cover] sleep**; `SCENEGRAPH`/hwt hardware list omits it.
  **measured n=2 (superhb6+clover-nested).** `METRIC_*` docs' "f5 vocabulary exactly
  four pairs / six of ten" stale vs 18 types + 15 pairs + 17 selectors.
- **D-8 stress=3 / wind=6.** known [P] hardware, **0 vendor occurrences**; my census
  shows 3 absent; 6 appears once inside form-10 [I]. `METRICS_NEIVING_DATA_SOURCE={4,6}`
  **[typo `NEIVING`]**.
- **D-9 `WIDGET_SELECTORS`.** conventional 4; **measured deviations** f8=17+5, f8=21+6/20/21,
  +8 non-conventional pairs; mechanism refuted; `REVERSED` §7.3 13→measured 15.
- **D-10 `T_TEXTBOX.f4` flag.** hwt "constant 1 in all seven" [U]; **measured {1:29,0:11,2:3}.**
- **D-11 `T_TEXTBOX` colour / form.** hwt says BLACKRED-only form-0; **45 occurrences
  across 9 faces incl. group-2 + nested; colour 10 quads incl. `(168,238,11,255)`.**
- **D-12 data-field count.** docs "**22 distinct**"; hwt `FIELD_NAMES`=16; **measured 32.**
  Docs' lists omit 72,127,132,144,146,148,163,165 + 53/73/54/134/138/149/169 inclusion
  varies. **one namespace** [P] confirmed (low+high ids same face).
- **D-13 `T_NUMBER`.** task lists "T_NUMBER.f5" as data-field source; **no data field
  exists**. hwt `NumberSlot.anchor` "0/2 [I] one observation"; **measured f4 ∈ {0:5,1:14,2:9}.**
  hwt counts (4-face/25) vs measured 28 raw incl. nested. `aux`/`trailing` numbers match.
- **D-14 `f8=25`.** hwt comment "carries an f6 list of zero"; **measured no f6** (and no
  f7) on 14e2n f8=25. hwt accepts 0-child.
- **D-15 `T_GROUP.f7`.** `SCENEGRAPH` 15.2 + `GROUP_EXTRA_KNOWN` say `{f1,f3'',f4'',f5}`;
  **measured clover f7 carries nested T_SLOTs (incl. form-10 + inner f8 quad) at inner
  f2.** `hwt` preserves raw bytes; counts 38/8 match.
- **D-16 selector census scope.** `REVERSED` §7.1 (widget-only, form-0/form-3): f5=5,6,7
  **n=0**, no **51**; **measured incl. form-10 + group-2 + nested: f5=5 n=2,6 n=1,7 n=1,
  51 n=1**; `REVERSED` f5=142 n=1→measured **n=2**; f5=17 widget-2→measured 4 total.
  Counts differ because scope differs (my §2.2 is full-corpus).
- **D-17 group-2.** hwt `DayGroup` + `FIELD_OPAQUE_138/149/169` BLACKRED; **measured
  group-2 form-0 only 3; field-149 inside appeladlen/paper widgets; no 138/169.**
- **D-18 `hwt.emit` strictness.** hwt.model gate is "all four sample faces byte-for-byte"
  + strict `SceneGraphError`; `REVERSED` §15.7 says `parse_face` "**8 of 25**";
  `SCENEGRAPH` §15.7/§16 say 8/25 then "fixed"; `tools/cover_probe.py` says "strict
  parser only reads 8 of 25" + walks raw; **this checkout `parse_face` accepts 19/25**
  (measured); rejects on **f8-f4 non-widgets ×8 faces** + **floweyundertale f8-f3-twice**;
  `T_GROUP` extra `f7`/`f9` preserved raw. Round-trip `to_bytes==scene_raw` true for all
  19 accepted. **My numbers come from an independent raw walker, not from `hwt.emit`.**
- **D-19 naming.** `METRICS_NEIVING_DATA_SOURCE` typo; `WIDGET_TYPE_*` [I]; opaque
  ids named `"opaque [U]"` not semantic. hwt `METRIC_TEMPERATURE=4` vs docs "temp/weather";
  **f4 weather-family correction** REVERSED 7.4. hwt says nothing in f8 vs metric; docs
  §9.1 partly stale.
- **D-20 "all 18" + f3/f4/f5/f7.** task says measure f4/f5/f7 presence on T_WIDGET;
  `SCENEGRAPH` §3.4 table predates 25-face findings; measured numbers in §3.2.

---

## 8. Reproduction (no pip; pure stdlib; repo read-only)

```
sys.path.insert(0, ".../workdir")
from hwt import archive, container, protobuf as pb, emit
arc=archive.read(path); cont=container.parse(arc.get("com.huawei.watchface"))
nodes=pb.parse(cont.scene_raw); face=emit.from_bytes(cont.scene_raw)  # 19/25 in this checkout
```
Independent raw scanner + census + glyph extraction in `/tmp/opencode/R2/`
(`scan.py`,`census.py`,`extract_glyphs.py`; outputs `scan.json`,`census.json`,
`field_table.json`,`widget_table.json`,`glyphs/`). Cross-checks: independent second
walker (32 ids/241 occ), `hwt.tools.widget_fields`, `hwt.tools.survey`. Repo unmodified.
