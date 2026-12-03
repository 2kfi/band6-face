# R1 — Scene-graph re-emit gap: measurement and closure

**Scope:** read-only on `/home/arkan/projects/lost+found`; all scratch work in `/tmp/opencode/R1`.
**Library measured:** `/home/arkan/projects/lost+found/workdir/hwt` (pure Python, no Pillow).
**Corpus:** `/home/arkan/projects/lost+found/watchfaces/*.hwt` (25 files).
**Environment:** Python 3.14.10, Node v26.13.1. No packages installed.
**Date:** 2026-12-03.

Read-only was verified: `git status --porcelain` in `workdir` is empty after all work. The
only modified copy of `hwt` is `/tmp/opencode/R1/hwt`; the resulting unified diff is
`/tmp/opencode/R1/r1.patch`.

---

## 1. Method

For each `.hwt`:

1. read the ZIP member `com.huawei.watchface`;
2. `hwt.container.parse(...)` and take `cont.scene_raw` (the exact `xmllen` payload);
3. `face = hwt.emit.parse_face(scene_raw)`;
4. `out = hwt.emit.to_bytes(face)`;
5. success is exactly `out == scene_raw` (byte identity, no tolerance).

Reproduce:

```bash
cd /tmp/opencode/R1
python3 measure.py                    # baseline, imports workdir/hwt
python3 measure.py /tmp/opencode/R1   # patched scratch copy
```

`measure.py`, `probe.py`, `census.py`, `summary.py`, `table.py` are the measurement
scripts; all are in `/tmp/opencode/R1`.

---

## 2. Baseline re-measurement on this corpus

**Result: 17/25 byte-identical scene re-emits (68%).**
All 8 failures are exceptions raised during `parse_face`; there is **no** case of a face
parsing and then silently emitting different bytes. `parse_face` alone therefore also
succeeds on 17/25.

| # | face | scene B | baseline result |
|---|---|---:|---|
| 1 | `14e2n-683347-11c4ea6242.hwt` | 1763 | OK |
| 2 | `14it-683347-24c441290e.hwt` | 1915 | OK |
| 3 | `appeladlen_2.1.2-115170-dec4be3997.hwt` | 1205 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 4 | `beloved-IA19E (FULL).hwt` | 274 | OK |
| 5 | `beloved-IA19E - Copy.hwt` | 274 | OK |
| 6 | `beloved-IA19E.hwt` | 274 | OK |
| 7 | `casioband6-623876-bd043f142b.hwt` | 898 | OK |
| 8 | `clover_1_2.1.1-623876-bd52004a69.hwt` | 1489 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 9 | `crazy.hwt` | 784 | OK |
| 10 | `floweyundertale1.1-766397-ab4b87472b.hwt` | 825 | FAIL — `SceneGraphError: f8: f3 appears twice` |
| 11 | `harry_2.1.1032-701231-d1569d72bd.hwt` | 687 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 12 | `ia19e-623876-e4fe678a13.hwt` | 1160 | OK |
| 13 | `jetbrains.hwt` | 276 | OK |
| 14 | `lemon_sport_ar_2.1.1-623876-5fea075df3.hwt` | 594 | OK |
| 15 | `lucky_cat_2.1.2-550510-f751ce2022.hwt` | 619 | OK |
| 16 | `paper_2.1.1-623876-b4c35f96a6.hwt` | 1496 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 17 | `pixelated-669847-c1ab812b8c.hwt` | 936 | OK |
| 18 | `prk5_odo_2.1.1-623876-10f574dcf8.hwt` | 954 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 19 | `something-674904-b754d919b8.hwt` | 285 | OK |
| 20 | `superhb6_band6_2_1_0-681997-0b4d938178.hwt` | 1435 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 21 | `turbocharged3-653785-17ff913440.hwt` | 565 | OK |
| 22 | `watchdin_2.1.1-115170-5bcd9d64b4.hwt` | 910 | FAIL — `SceneGraphError: f8: unexpected field f4 (wire 0)` |
| 23 | `xiaomi_band_7_pro-669847-9f7619bd4a(for_band_6).hwt` | 552 | OK |
| 24 | `yellowanalog-683347-be05d63f11.hwt` | 182 | OK |
| 25 | `zr_b6_free_3_en-623876-109722bc04.hwt` | 1410 | OK |

Failing faces: **8** — `appeladlen`, `clover`, `floweyundertale`, `harry`, `paper`,
`prk5_odo`, `superhb6`, `watchdin`.

Note: all eight failing faces are also the only faces that carry **group-level `f7`**;
two of them (`harry`, `paper`) are the only faces carrying **group-level `f9`**. So the
existing `GROUP_EXTRA_KNOWN` preservation path is completely unexercised by the 17
passing faces, and the earlier "17/25" number says nothing about it.

---

## 3. Exact failure structure

### 3.0 One-line failure table

| face | exact baseline exception | root construct | what remains after the `f4`/`f3` fix |
|---|---|---|---|
| `appeladlen` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 10 descriptor widgets | nothing |
| `clover` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 9 descriptor widgets | nothing |
| `floweyundertale` | `SceneGraphError: f8: f3 appears twice` | 1 descriptor widget, `f3` bare ×3 | nothing |
| `harry` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 3 descriptor widgets; 1 group `f9` | nothing |
| `paper` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 1 descriptor widget; 1 group `f9` | nothing |
| `prk5_odo` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 2 descriptor widgets | nothing |
| `superhb6` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 1 descriptor widget | `f8 25: form-0 body is not the first child`, then byte diff @31 (`f5` dropped) |
| `watchdin` | `SceneGraphError: f8: unexpected field f4 (wire 0)` | 9 descriptor widgets | nothing |

### 3.1 The common shape: a descriptor-referencing widget (`T_WIDGET` with `f4`, no `f8`)

Seven faces fail on `f8: unexpected field f4 (wire 0)`; `floweyundertale` fails earlier on
its repeated `f3`. These are the same container family. Measured across the corpus:

```
f1 varint (index) | f2 varint = 1 | f3 packed run of one varint | f4 varint | f5 quad
```

- **36 containers in 8 faces** have this shape.
- `f2` is `1` in **36/36** (all other widget shapes use `0`).
- `f3` is **packed** (wire 2) in 35 containers and **bare repeated** (wire 0, three
  occurrences) in the one `floweyundertale` container. Every run has exactly one value.
- `f4` is a varint in `0..9`, present **36/36**.
- `f5` is present **36/36**.
- **No `f6` children, no `f7`, and no `f8` type code** in any of the 36.
- `f3[0] == f4` in every one of the 36 (35 packed, and flowey's `f3 = (2,0,1)` with
  `f4 = 2`).

Per-face census:

| face | descriptor containers | `f2` | `f3` | `f4` | `f5` | group `f7` | group `f9` |
|---|---:|---|---|---|---:|---:|---:|
| `appeladlen` | 10 | 1 (×10) | packed `(0)..(9)` | `0..9` | 10/10 | 10 | 0 |
| `clover` | 9 | 1 (×9) | packed `(1),(0),(2)..(8)` | `1,0,2..8` | 9/9 | 9 | 0 |
| `floweyundertale` | 1 | 1 | **bare `2,0,1`** | `2` | 1/1 | 3 | 0 |
| `harry` | 3 | 1 (×3) | packed `(0),(1),(2)` | `0,1,2` | 3/3 | 3 | 1 |
| `paper` | 1 | 1 | packed `(0)` | `0` | 1/1 | 1 | 1 |
| `prk5_odo` | 2 | 1 (×2) | packed `(0),(1)` | `0,1` | 2/2 | 2 | 0 |
| `superhb6` | 1 | 1 | packed `(0)` | `0` | 1/1 | 1 | 0 |
| `watchdin` | 9 | 1 (×9) | packed `(0)..(8)` | `0..8` | 9/9 | 9 | 0 |
| **total** | **36** | **36×1** | **35 packed + 3 bare** | **0..9** | **36/36** | **38** | **2** |

Sample bytes, outer group field 8 (`0x42`) + length + widget body:

```text
appeladlen descriptor (f1=8, f2=1, f3=(0), f4=0, f5=(144,248,40,40)):
42 15 08 08 10 01 1a 01 00 20 00 2a 0a 08 90 01 10 f8 01 18 28 20 28
       ^f1   ^f2   ^f3 packed   ^f4   ^f5 quad

floweyundertale descriptor (f1=0, f2=1, f3=2,0,1 bare, f4=2, f5=(27,210,137,144)):
42 19 08 00 10 01 18 02 18 00 18 01 20 02 2a 0b 08 1b 10 d2 01 18 89 01 20 90 01
       ^f1   ^f2   ^f3 ×3 bare         ^f4   ^f5 quad
```

The parser's current `_parse_widget` has no `f4` branch, and requires `f8`. `f3` is read
once and a second occurrence raises `f8: f3 appears twice`; that is exactly what flowey
hits first because its three bare `f3` fields precede `f4`.

The 36 `f4` values form a 1:1 range `0..N` per face and each one equals the `f1` of a
descriptor in that face's group-level `f7` list (e.g. `appeladlen`: ten `f7` descriptors
`f1=0..9` and ten widgets `f4=0..9`). That is a correlation, not a proof of reference.

### 3.2 Hidden second-order blockers in `superhb6`

After the descriptor/`f3` fixes, six of the eight faces pass immediately. `superhb6`
reveals two further shapes that the original error hid:

1. **The form-0 text-box body is not always the first child.**
   `superhb6 / group 3 / f8 f1=1`, type `f8=25`, has four `f6` children in order
   `[form 1, form 1, form 1, form 0]`; the current parser raises
   `f8 25: the form-0 body is not the first child`.
   The second one, `f1=2`, type `f8=11`, has `[form 1, form 0]`.
2. **A text-box container can carry `f5`.** Both of those `superhb6` containers have an
   `f5` box as well as a form-0 child. The model says `TextBoxWidget` has no `f5` at all,
   and the emitter deliberately drops it. After allowing the body anywhere, the re-emit
   was still wrong: `1435 -> 1412` bytes, first difference at byte 31, because `f5` was
   omitted.

Exact field sequence of the first one:

```text
f1=1 (index), f2=0, f5=box(1,301,126,60),
f6=form1(image "008"), f6=form1(image "009"), f6=form1(image "010"),
f6=form0(box(11,325,100,24), colour(0,0,0,255), data=134, flag=0, selector=142),
f8=25
```

Raw bytes (outer `42 73`):

```text
42 73 08 01 10 00 2a 09 08 01 10 ad 02 18 7e 20 3c
32 12 08 00 10 01 22 0c 0a 03 30 30 38 12 05 08 02 10 ad 02
32 12 08 01 10 01 22 0c 0a 03 30 30 39 12 05 08 51 10 b7 02
32 12 08 02 10 01 22 0c 0a 03 30 31 30 12 05 08 0b 10 b2 02
32 24 08 03 10 00 1a 1e 0a 09 08 0b 10 c5 02 18 64 20 18
      12 09 08 00 10 00 18 00 20 ff 01 18 86 01 20 00 28 8e 01
40 19
```

Census of all form-0 containers (`f6` child with form 0) in the corpus: **40**.
Of those, 38 have the body first and **2** (`superhb6` only) have it later; **2**
(`superhb6` only) carry `f5`; the other 38 do not.

### 3.3 What is *not* a blocker: group `f6`, group `f7`/`f9`, slot forms

Measured directly from the raw tree, over all 25 faces:

| construct | occurrences | status in the current emitter |
|---|---:|---|
| `T_GROUP.f6` | **0** | refused (`group: f6 has never been observed...`); never reached |
| `T_GROUP.f7` | **38** in 8 faces, all group 3 | preserved via `GROUP_EXTRA_KNOWN`; byte-exact once reached |
| `T_GROUP.f9` | **2** (`harry`, `paper`, both group 0) | preserved via `GROUP_EXTRA_KNOWN`; byte-exact once reached |
| slot forms 0,1,2,3,5,6,7,10 | 392 slots | every payload shape matches `SLOT_FORM_PAYLOAD` exactly |

Group field census (85 groups total: 25×g0, 25×g1, 16×g2, 19×g3):

| field | wire | count | note |
|---|---:|---:|---|
| `f1` group id | 0 | 85 | |
| `f2` reserved | 0 | 85 | |
| `f3` | 0 | 24 | optional |
| `f4` image ref | 2 | 48 | optional/present-empty |
| `f5` slot | 2 | 237 | g0 41, g1 143, g2 53 |
| `f6` | – | **0** | **not present in this corpus** |
| `f7` descriptor | 2 | 38 | all g3 |
| `f8` widget | 2 | 134 | all g3 |
| `f9` multi-image | 2 | 2 | g0 |

Slot payload census:

| form | payload field | count | allowed body |
|---|---:|---:|---|
| 0 | `f3` | 43 | `TextBoxSlot` |
| 1 | `f4` | 94 | `StaticImageSlot` |
| 2 | `f5` | 190 | `GlyphSlot` |
| 3 | `f6` | 28 | `NumberSlot` |
| 5 | `f8` | 19 | `HandSlot` |
| 6 | `f9` | 8 | `QuadImageSlot` |
| 7 | `f10` | 7 | `HandSlot` |
| 10 | `f11` | 3 | `ExtendedTextBoxSlot` |

Every slot has exactly one payload field and the field number matches the form. There is
no form-modelling gap for **re-emission**; the form docs are semantically stale (e.g. form
0 is described as "BLACKRED only, 7 slots" but occurs 43 times, form 3 as "IA19E only, 4
slots" but occurs 28 times).

Group `f7` is not uniform: 32/38 are the simple `{f1, f3, f4, f5}` shape documented in
§15.2; 4 carry one `f2` sub-message and 2 carry three `f2` sub-messages; `f3`/`f4` are
non-empty image ids in several faces (`harry f3="002"`, `flowey`/`superhb6`). Preservation
is storage of raw encoded bytes, so this does not affect round-trip, but the documented
shape is incomplete. Sample simple `f7`:

```text
3a 08 08 00 1a 00 22 00 28 0b    # {f1:0, f3:"", f4:"", f5:11}
```

Sample `harry` `f9` in group 0:

```text
4a 56 08 00 10 0b 1a 3a ...      # {f1:0, f2:11, f3:{11 image ids}, ...}
```

---

## 4. Minimal concrete extensions (implemented)

Four changes are sufficient. They are all in `hwt/model.py` and `hwt/emit.py`; no
`protobuf.py` or container change was needed.

### 4.1 `DescriptorWidget` — the `f4` container shape

New model class (36 instances):

```python
@dataclass(frozen=True, kw_only=True)
class DescriptorWidget:
    descriptor: int                  # f4, opaque 0..N
    box: Rect | None = None          # f5
    f3_params: WidgetParams | None = None
    f3_packed: bool = True
    index: int | None = None
    reserved_f2: int = 1
```

Emitter writes ascending `f1, f2, f3, f4, f5` and stops. Parser constructs it only when
`f8` is absent and `f4` is present and there are no children and no `f7`; combinations
that are unobserved (`f4` with `f8`, `f4` with children) still raise.

### 4.2 Preserve the `f3` wire spelling

`f3` is a repeated varint that may be packed or bare. Carry one bit on the widget:

```python
f3_packed: bool = True
```

Parser concatenates repeated occurrences and records `node.wire != WIRE_VARINT`; emitter
writes either one packed blob or one varint per value. Mixing packed and bare in one
container is refused (unobserved).

### 4.3 `TextBoxWidget.f5` is optional, not forbidden

The shape discriminator is the presence of a form-0 child, not the absence of `f5`.
`TextBoxWidget` gains `box: Rect | None = None`; emitter writes it only when present.
BLACKRED's four containers (`box=None`) are unchanged.

### 4.4 Text-box body position is data, not a rule

`TextBoxWidget` gains `leading: tuple[Slot, ...] = ()`; `children` becomes
`(*leading, body, *siblings)`. The parser records the body's actual position instead of
requiring index 0. Existing `body`/`siblings` API is preserved.

### 4.5 Preserve-unknown alternative (considered, not implemented)

The generic strategy already exists for groups (`extra: tuple[(field_no, bytes)]` plus
`_merge_extra` ascending sort) and could be lifted to widgets:

- add a per-field `extra` list to `GlyphWidget` / `TextBoxWidget`, and
- add an `OpaqueWidget(raw: bytes)` fallback for whole shapes that have no `f8`.

This is more robust for unseen extensions but loses typed access (`descriptor`, `box`),
needs the same ordering care as `_merge_extra` (ascending field number, stable within a
number), and still needs a widget-shape discriminator. The typed four changes above are
smaller, keep the builder API meaningful, and were measured to close the corpus. The
generic path is the right next step if more vendor shapes appear.

---

## 5. Measured result of the patch

Scratch copy: `/tmp/opencode/R1/hwt`. Patch: `/tmp/opencode/R1/r1.patch`
(115 added lines, 27 removed across two files).

Progression, measured on the same 25 files:

| stage | change | exact | first remaining blocker |
|---|---|---:|---|
| 0 | baseline | **17/25** | 7 × `f8: unexpected field f4`; 1 × `f8: f3 appears twice` |
| A | `DescriptorWidget` + repeated/bare `f3` | **24/25** | `superhb6`: `f8 25: the form-0 body is not the first child` |
| B | allow text-box body anywhere | **24/25** | `superhb6`: bytes differ, `1435 -> 1412`, first diff @31 (`f5` dropped) |
| C | optional `TextBoxWidget.f5` | **25/25** | — |

Final measured result:

```text
25/25 byte-identical scene re-emit
```

All eight previously failing faces now reproduce their `scene_raw` exactly, including
`appeladlen` 1205 B, `clover` 1489 B, `floweyundertale` 825 B, `harry` 687 B, `paper`
1496 B, `prk5_odo` 954 B, `superhb6` 1435 B, `watchdin` 910 B.

Additional symmetric check (all 25 faces): `parse(to_bytes(face))` re-emits the same
bytes again, `Face.slots()` / `Face.data_widgets()` run without error.

### Integration caveat

The patch is scoped to `hwt.emit` / `hwt.model`, per the assignment. Three existing
non-emitter call sites in `workdir` assume every widget is either `GlyphWidget` or
`TextBoxWidget` and would need a one-line `DescriptorWidget` branch if this patch were
merged:

- `cli.py:430` (`hasattr(widget, "children")` then `widget.body`)
- `maker/preview.py:_children_of`
- `maker/template.py:_referenced_ids`

They do not affect scene-graph byte identity and were not modified. `pytest` is not
installed in this environment and no packages were installed, so the repo's pytest suite
was not run; the corpus round-trip above is the direct gate.

---

## 6. Construct classification

"PROVEN" here means **byte-exact over this 25-face corpus**, not that the semantics are
known. The project's own evidence vocabulary is used: [P] proven, [I] inferred, [U]
unknown.

| construct | evidence | classification |
|---|---|---|
| container split / scene extraction | 25/25 parse | **[P]** |
| descriptor widget field layout `f1,f2,f3,f4,f5` and order | 36/36 re-emit | **[P]** |
| descriptor `f2 = 1` | 36/36 | **[P]** observed; meaning **[U]** |
| descriptor `f3` packed single value | 35/35 packed | **[P]** observed; meaning **[U]** |
| descriptor `f3` bare repeated in flowey | 3 occurrences, 1 container | **[P]** observed; meaning **[U]** |
| descriptor `f4` varint `0..N` | 36/36 | **[P]** present and exact; meaning **[U]** |
| `f4` refers to group `f7` descriptor `f1` | 1:1 range in all 8 faces | **[I]** |
| `f4 == f3[0]` | 36/36 | **[I]** relationship, not mechanism |
| descriptor has no `f6/f7/f8` | 36/36 | **[P]** |
| descriptor `f5` is `{x,y,w,h}` | 36/36, all quads | **[I]** meaning (shape by analogy) |
| text-box `f5` optional | 2 `superhb6` instances | **[P]** observed; meaning **[U]** |
| text-box body may be at any child position | 2 `superhb6` instances | **[P]** observed |
| group `f7` raw preservation | 38/38 | **[P]** for re-emit; inner semantics **[U]** |
| group `f9` raw preservation | 2/2 | **[P]** for re-emit; inner semantics **[U]** |
| group `f6` | **0/25** | **[U]** / absent; code refusal harmless here |
| slot forms 0,1,2,3,5,6,7,10 payload mapping | 392/392 | **[P]** for re-emit |
| trailing hand/quad/text-box parameter meanings | model docs | **[I]/[U]**; arity only is proven |
| ascending field order within messages | 25/25 re-emit | **[P]** |
| per-face group order | 25/25 re-emit | **[P]** |

---

## 7. Doc vs code vs measurement discrepancies

1. **`docs/SCENEGRAPH.md` §3.4 table (lines 214-215)** says `T_WIDGET.f3` and
   `T_WIDGET.f4` are "Never observed". Measured: `f3` in **38 containers / 8 faces**
   (wire 0 and wire 2), `f4` in **36 containers / 8 faces** (wire 0). This is the main
   doc gap and the cause of the 8 failures.

2. **`docs/SCENEGRAPH.md` top table (line 17), §3.2 (line 175), §13 #8 (line 1040)**
   say `T_GROUP.f6` is "observed" in the 25-face corpus. Measured: **0 occurrences** in
   all 85 groups. `hwt/emit.py` (lines 13-14 and `_parse_group`) says it is never
   observed, which matches the bytes. The assignment's stated `T_GROUP.f6` blocker does
   not exist on this corpus.

3. **`hwt/emit.py` `_widget_nodes` comment** says "19 of 128 containers carry f3" and
   "always packed; the one bare instance is normalised". Measured: **38 of 134**
   containers carry `f3`; **35 packed occurrences + 3 bare occurrences in 1 container**
   (`floweyundertale`). Normalising the bare run is byte-lossy and is exactly why flowey
   failed.

4. **`hwt/model.py` `WidgetParams` doc** says observed lengths are **0, 1 and 2**.
   Measured: all 38 `f3` runs have **length 1** (35 packed + 3 bare).

5. **`hwt/model.py` `TextBoxWidget` doc and `hwt/emit.py` comment** say a text-box
   container has **no `f5` "at all in either direction"**. Measured: `superhb6` has
   **2** text-box containers carrying `f5`; BLACKRED's four still have none.

6. **`hwt/emit.py` `_parse_widget`** asserts "the form-0 body is not the first child" is
   an error. Measured: `superhb6` containers `f1=1` and `f1=2` are `[1,1,1,0]` and
   `[1,0]`; body-last is real.

7. **`docs/SCENEGRAPH.md` §15.1 (line ~1122)** says "f1 and f2 in 77/77 groups, f4 in 46".
   Measured: **85 groups** (25+25+16+19), `f4` in **48**. `f3` in 24 matches. Group-id
   presence (0/1 in 25, 2 in 16, 3 in 19) matches.

8. **`docs/SCENEGRAPH.md` §15.2** describes `f7` as `{f1, f3:"", f4:"", f5}`. Measured:
   32/38 are that simple shape; 4 carry one `f2` and 2 carry three `f2`; `f3`/`f4` are
   non-empty image ids in `harry`, `floweyundertale` and `superhb6`. Byte preservation
   makes this harmless for round-trip but the schema description is incomplete.

9. **`docs/SCENEGRAPH.md` §15.1 (line ~1119)** says all 25 scene graphs re-serialise
   byte-identically. That is true for the schema-agnostic **wire walk**
   (`pb.parse` then `pb.serialize`); it was **not** true for the strict model
   (`emit.parse_face` then `emit.to_bytes`) — that was 17/25. The two layers must not be
   conflated.

10. **Form-count docs are 4-face-era**: §5/§10 say form 0 = "7, all BLACKRED" and form
    3 = "4, all IA19E"; measured corpus-wide counts are **43** and **28** respectively.
    No effect on re-emit; only the prose is stale.

11. **`hwt/model.py` `GROUP_EXTRA_KNOWN` doc** says `f7` is "38 instances in 8 faces" and
    `f9` "2 instances". Both measured values match. `T_GROUP.f6` is not in the set, and
    measurement says that is correct for this corpus.

---

## 8. Honest limitations / risks

- **Semantics remain unknown** for `f4`, the descriptor's `f2=1`, the relationship
  `f3[0] == f4`, group `f7`'s inner fields, and group `f9`. The patch reproduces bytes
  and names nothing it cannot support.
- **`f3` mixed encodings** (packed and bare in one container) are refused rather than
  modelled; none occur. Two packed `f3` fields in one container would also re-emit as one
  packed blob, so that unobserved shape is not byte-proven.
- **`f4` with children or `f8`** is refused; none occur. If a vendor face combines a
  descriptor reference with a child list, the patch will not round-trip it.
- **TextBoxWidget `f3` wire spelling** is not carried (only `GlyphWidget` and
  `DescriptorWidget` have `f3_packed`). No text-box container in the corpus has `f3`, so
  this is unexercised.
- **Preservation validates only the 40 group-extra fields present** (38 `f7`, 2 `f9`).
  Ordering inside a preserved field is byte-stored, so damage inside one is undetectable
  — the same caveat as `docs/SCENEGRAPH.md` §16.3a.
- **Pytest suite not run**: `pytest` is absent from all available interpreters and pip
  installs were prohibited. The direct corpus gate is 25/25; the three call-site branches
  listed in §5 are a known merge follow-up.
- **No Node/zlib path was needed**: the gap is entirely protobuf scene-graph modelling.
  The reference codec was not invoked.

---

## 9. Artifacts

| path | contents |
|---|---|
| `/tmp/opencode/R1/hwt/` | patched scratch copy (only modified tree) |
| `/tmp/opencode/R1/r1.patch` | unified diff against `workdir/hwt` |
| `/tmp/opencode/R1/measure.py` | per-face round-trip harness |
| `/tmp/opencode/R1/probe.py` | raw-tree census of groups/widgets/slots |
| `/tmp/opencode/R1/census.py` | widget/text-box census |
| `/tmp/opencode/R1/summary.py` | failure-structure summary with sample bytes |
| `/tmp/opencode/R1/table.py` | baseline Markdown table |

Final numbers: **17/25 before, 25/25 after**, 8 failing faces, 36 descriptor containers,
38 `f3` runs, 40 form-0 containers, 38 group `f7`, 2 group `f9`, 0 group `f6`.
