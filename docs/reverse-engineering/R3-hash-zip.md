# R3 — `hashCode`, `ability.xml`, ZIP whole-file identity, and index entry-0

Reverse-engineering assignment R3. **Read-only repo**; all scratch in `/tmp/opencode/R3`, output here.
**No pip.** Pure Python-3.14 stdlib + **Node v26.13.1** reference zlib.

**Corpus.** The 25 `.hwt` in `/home/arkan/projects/lost+found/watchfaces/*.hwt`. (`workdir/crazy.hwt`
is byte-identical to `watchfaces/crazy.hwt`, sha256 `5ef3ad9f…ee7`; `workdir` also has
`band6-face.hwt`, `reference/samples/*`, and `app` test fixtures, **not** counted — the
recorded 25-face number is the `watchfaces/` directory.) 39 `.hwt` exist repo-wide; only
this one carries `hashCode` (see §1.1).

**Method.** Nothing below is taken on trust from the repo's own docs. Every claim was
re-measured with independent scratch tools written for this assignment in `/tmp/opencode/R3`
(`zwalk.py` raw-ZIP walker that surfaces every header field; `refzip.py` hand-rolled
reference writer; `img.py` independent re-implementation of the `f5652345`/`88882345`
RLE codec; `pb.py` minimal protobuf wire parser; `zng.py` ctypes shim to the system
**zlib-ng 2.3.3**). Results were cross-checked against the repo's own read-only tools
(`hwt.archive`, `hwt.container`, `hwt.image`, `hwt.protobuf`, `hwt.emit`, `tools/zip_diff.py`,
`tools/zip_audit.py`, `app/src/zip.mjs`, `app/src/hash.mjs`, `reference/node/pack.js`) with
`PYTHONDONTWRITEBYTECODE=1`. **The repo was not modified.**

Confidence tags: **[P]** proven (measured reproducible here), **[U]** unknown.

**Environment (measured, not assumed).**
- Python `3.14.10`, `zlib.ZLIB_VERSION = zlib.ZLIB_RUNTIME_VERSION = 1.3.2`, **reference
  zlib, not zlib-ng** (`hwt.archive.zlib_is_reference() == True`; no `'ng'` in version).
  `python3-zlib-ng`, `isal`, `backports.zlib` not installed; no pip.
- `/usr/lib/libz.so.1.3.2` = reference zlib 1.3.2.
- **System zlib-ng 2.3.3** present at `/usr/lib/libz-ng.so.2` (native `zng_*` API; no
  compat `deflateInit2_`), reachable via ctypes. `/var/lib/pacman/local/zlib-ng-2.3.3-1`.
- **Node v26.13.1**, `process.versions.zlib = 1.3.2`, **reference zlib 1.3.2**.
- Python-zlib output **== Node-zlib output byte-for-byte** (checked per member and whole
  file). Python-zlib output **== `hwt.archive` + `reference_deflate`** output.
  **== `app/src/zip.mjs` `write()`** output.
- The repo's recorded docs (`REVERSED_ENGINEERED.md`, `docs/SCENEGRAPH.md`,
  `workdir/hwt/archive.py`, `workdir/tests/test_zip_layer.py`) were written on a machine
  where **Python linked zlib-ng 1.3.1** and **Node 22 linked reference zlib
  `1.3.1-e00f703`**. That matters for §3 (see "recorded 2/25 vs 3/25").

---

## 1. `hashCode`

### 1.1 Which faces carry it **[P]**

Member census across all 25 faces (my raw walk; `zipfile` agrees):

| Member | Faces |
|---|---|
| `com.huawei.watchface`, `description.xml` | **25 / 25** |
| `preview/cover.jpg`, `preview/icon_small.jpg` | **21 / 25** |
| `preview/` (empty directory entry) | **19 / 25** |
| **`hashCode`** | **1 / 25** — `floweyundertale1.1-766397-ab4b87472b.hwt` |
| **`ability.xml`** | **1 / 25** — same face |

**Only `floweyundertale1.1-766397-ab4b87472b.hwt` carries `hashCode`.** It is optional.
No face carries `hashCode` without `ability.xml`. `preview/cover.jpg`+`preview/icon_small.jpg`
absent in 4 faces; `preview/` directory entry absent in 6. `hashCode` is the only member
in `floweyundertale`'s packing whose name is not one of the standard five. Repo-wide scan
(`grep -rl hashCode **.hwt`, `find -name hashCode`): exactly this one file.

### 1.2 Confirmed format **[P]**

- Member `hashCode`, **259 bytes**, UTF-8/ASCII text, **no trailing newline, no whitespace**.
- **4 comma-separated parts**, each **exactly 64 `[0-9A-F]` hex chars**, **UPPERCASE**
  (no lowercase), length `4·64 + 3 = 259`. Regex `^[0-9A-F]{64}(,[0-9A-F]{64}){3}$`.
  Regex used by repo `app/src/hash.mjs parse()` is `^[0-9A-F]{64}$`.
- The member is **last** in `floweyundertale`'s member order:
  `ability.xml, com.huawei.watchface, description.xml, hashCode, preview/, preview/cover.jpg, preview/icon_small.jpg`.

### 1.3 digests 0–2 verified **[P]**

Recomputed SHA-256 (uppercase hex) over raw member bytes; **cross-checked with system
`sha256sum`**:

```
d0 = SHA256(description.xml)        == part[0]   2FF71B77082923BAD7B6D0FC095A036B30241A7CA27F0C278198A1B9E86A808F
d1 = SHA256(com.huawei.watchface)   == part[1]   AC3AB7EF7DE8DFEBFBCCB2A46D6B630D2B100DC1F12498193AF0DEFAE638CBDF
d2 = SHA256(ability.xml)            == part[2]   C8C6AE82FDE63256EC161BE707CE0D9C801C0BA57DF3C1081C619FABE7BE7B16
d3                                   == part[3]   0E0B408C4FA09BA786E0530DAAEBDB7D972C42EFB8710CDB9377B859B9468444   (UNKNOWN)
```

d0 hashes the **uncompressed** `description.xml` member; d1 the **uncompressed**
`com.huawei.watchface` member; d2 the **uncompressed** `ability.xml` member. **Not** the
compressed streams. (Compare `preview/*` are **not** in any digest.) `com.huawei.watchface`
raw size = 266 333; `description.xml` = 469; `ability.xml` = 902.

Consequence: **any edit to `com.huawei.watchface` (scene graph or any image) invalidates
d1; editing `description.xml` invalidates d0; editing `ability.xml` invalidates d2.**
Carrying `hashCode` through a rebuild unchanged leaves it stale. The repo implements
recompute-and-warn: `workdir/cli.py repack` recomputes the 3 known digests, keeps d3
verbatim, prints `hashCode: digest[3] not reproducible`, carries unknown members, re-zips
with `hwt.archive`. `app/src/hash.mjs recompute()` recomputes d0..d2, preserves d3,
`status()` reports `match:[b,b,b]`. `app` `Face.hashCode` = `hash.status(members)`.

### 1.4 digest 3 — exhaustive re-test **[P unknown / [U]]**

**No construction reproduces `d3`.** Target `d3 = 0E0B408C4FA09BA786E0530DAAEBDB7D972C42EFB8710CDB9377B859B9468444`.
My independent sweep generated **1 645 distinct SHA-256 candidates** (+ 630 in an extended
raw/compressed sweep); **zero hits**, case-insensitive. Prior repo finding agrees
("every in-archive construction excluded … store-side key", `[U] digest 3`).

Tested (each wrapped in `SHA256(...)`, uppercase compare + lowercase fallback; `d3` itself
and `sha256(d3)` also checked). All "concat" sets tested **both orders / all permutations**:

**(a) sha256 of every member** — for each of the 7 members: raw uncompressed bytes;
**compressed** stream bytes; name bytes; `name + data`; `data + name`. Incl. `preview/`
(empty), `hashCode` itself, `com.huawei.watchface`, `description.xml`, `ability.xml`,
`preview/cover.jpg`, `preview/icon_small.jpg`. Excl. `hashCode` variant tested. **No hit.**

**(b) pairwise & triple concatenations, both orders** — every 2- and 3-subset, all
permutations, over: raw member bytes; raw member bytes excl. `hashCode`; **compressed**
member bytes; **member-name** strings; name-strings excl. `hashCode`; explicit known-3
`{description.xml, com.huawei.watchface, ability.xml}` raw; known-2 raw; **mixed
raw+compressed** pairs; hex-digest strings (see d). Pairs + triples total in sweep. **No hit.**

**(c) raw 32-byte digests concat** — `bytes.fromhex(...)`; every 2/3/4-subset permutation
of `{d0,d1,d2,d3}`; `{d0,d1,d2}`; recomputed raw-32 of known-3 sources in all orders;
`d0‖d1‖d2`, `d1‖d0‖d2`, …; incl. `d3` raw. (d3 is 32 bytes; `sha256(d3_raw)`≠d3.) **No hit.**

**(d) rejoined hex** — d0..d3 and d0..d2 joined with separators `'' , : ; | space \t \n \r\n
\0`, lower/upper; JSON array compact+spaced; with/without quotes; `d0‖d1‖d2‖''`;
`sha256(joined)`. **No hit.** (Joined strings can't equal a 64-char d3; only
`sha256(joined)` could.) **No hit.**

**(e) sha256 of full ZIP without `hashCode`** — several reconstructions, order preserved,
unknown members carried, no added `preview/`: original-order minus `hashCode` member with
**original compressed streams preserved**; byte-level splice rebuild; **reference writer
(Python zlib 1.3.2)**; **reference writer (Node v26 zlib 1.3.2)**; also sanity
`sha256(original full zip)`, `sha256(original with hashCode emptied)`. **No hit.**
(Self-reference makes `sha256(full zip *including* hashCode)==d3` impossible in practice.)

**(f) member-name lists** — central order; sorted; ±`hashCode`; separators `'' , \n space \0
; |`; trailing sep; `name:size`; `name=size`. **No hit.**

**(g) title / strings** — `<title>`, `<title-cn>`, `<author>`, `<designer>`, `<screen>`,
`<version>`, `<font>`, `<font-cn>`, `<briefinfo>` from `description.xml` (stripped + raw);
`title`="FloweyUndertale"; whole `description.xml` stripped; `screen`="HWHD07"; member
names `hashCode`, `com.huawei.watchface`, `description.xml`, `ability.xml`; **every
printable ASCII run (≥3) in `com.huawei.watchface`** + concatenated; every XML inner
string; strings from `ability.xml`. **No hit.**

**(h) empty** — `sha256("")`, `sha256(empty member)`, `sha256(empty)`… **No hit.** (d3 ≠
`SHA256("") = E3B0C44298FC1C149AFBF4C8996FB92427AE41E4649B934CA495991B7852B855`.)

**Conclusion: `hashCode` digest 3 is PROVEN to be a 64-char uppercase-hex SHA-256-shaped
token but its preimage/construction is UNKNOWN `[U]`.** Everything constructible from
inside the archive (every member, every name, all pairwise/triple concatenations both
orders, raw digests, rejoined hex, full-zip-minus-`hashCode`, member-name lists,
title/strings, empty) is **excluded**. Best reading (consistent with repo): a **store-side
key**, or a hash over a record not in the archive (e.g. a server-side signature / theme
submission id). Builders must **preserve d3 verbatim** and never invent it; note the repo's
own `cli.py repack` regex-free carry-through and `hash.mjs recompute(members, digest3)`
requiring d3 to be passed in.

---

## 2. `ability.xml`

### 2.1 Raw dump **[P]**

Only `floweyundertale1.1-…hwt`. 902 bytes. (Not part of hashCode d0..d2 except as d2.)

```xml
<?xml version="1.0" encoding="UTF-8"?>
        <attribute>
            <dataType>00000000000000000010000001000100,00001000000000000000000000000000,0000000000000000000000</dataType>
            <valueType>00000000000000000000000000000000,00000000000011000000011110100000,11100000000000000000000000000000,00000000000000000000000000000000,…(15 more 32-bit groups, all 0)…,0000</valueType>
            <xmlType>00001100000000000000000000000000,00</xmlType>
        </attribute>
```

`<valueType>` group 0 = `00000000000000000000000000000000`, group 1 =
`00000000000011000000011110100000`, group 2 = `11100000000000000000000000000000`, groups
3–17 all-zero 32-bit, final group `0000`. (19 groups total.)

### 2.2 Confirmed structure **[P structure]**

One `<attribute>` element; three children; **comma-separated 32-bit bitmask groups;
MSB-first within each group; only `0`/`1`; every non-final group exactly 32 chars; final
group 1..32 chars.** Bit index `i` = `group*32 + position_in_group`, **position 0 = MSB** of
each group (position 0 = first char). Total length is independent per tag:

| Tag | #groups | group lens | total bits | set bit indices (MSB-first) | set bits (LSB-first in group) |
|---|---|---|---|---|---|
| `dataType` | 3 | 32,32,**22** | **86** | **18, 25, 29, 36** | 2, 6, 13, 59 |
| `valueType` | 19 | 18×32 + **4** | **580** | **44, 45, 53, 54, 55, 56, 58, 64, 65, 66** | 37, 39, 40, 41, 42, 50, 51, 93, 94, 95 |
| `xmlType` | 2 | 32,**2** | **34** | **4, 5** | 26, 27 |

(LSB-first column shown only to document the tested alternative order; see §2.3.)
Exactly matches repo `SCENEGRAPH §17.2`. `dataType` is 86 bits (not 32×3); `valueType`
580; `xmlType` 34. No whitespace inside groups; trailing/leading space only outside tag text.

### 2.3 Mapping to field ids, both bit orders **[P refuted]**

`ability.xml` declares **which data types / value types the face uses**, in a capability
vocabulary **not** identical to scene-graph payload field ids.

This face's actual payload field ids **[P, measured]**: **{50, 51, 59, 60, 61, 62, 64, 70,
71}** (f3 inside slot payloads; my protobuf walk + repo `SCENEGRAPH §17.2`; repo's strict
`hwt.emit.from_bytes` itself rejects `floweyundertale` ("f8: f3 appears twice"), `app`
works on raw nodes). (`hwt.model` separately names ids 52,53,54,59–64,70,71,73,134,138,
149,169; `app` FIELD_NAMES adds 52,53,54,73,86,92,134–247. **This face uses no `63`**
(`seconds_tens`).)

`valueType` set `{44,45,53,54,55,56,58,64,65,66}` vs field ids:

| bit order | intersection | ids covered | extra bits |
|---|---|---|---|
| **MSB-first** | **{64}** | 1 / 9 (`seconds_ones`) | 44,45,53,54,55,56,58,65,66 |
| **LSB-first within group** | **{50, 51}** | 2 / 9 (`50`,`51` unknown `[U]`, not even rendered here) | 37,39,40,41,42,93,94,95 |

Also tested reverse-bit-in-group, reverse-byte-in-group, reverse-whole-group, global
reverse → **no consistent mapping**. `valueType`∩`hwt.model` field-name table (MSB-first)
= `{53,54,64}`; the **actual** ids used are not covered. `dataType` `{18,25,29,36}` and
`xmlType` `{4,5}` map to nothing in the field-id space at all. **No bit order yields a
field-id mapping.** (Repo measured same: MSB-first overlap 1 (64); byte-reversed 2 (50,51);
"different vocabulary — most likely theme-store capability declaration including
capabilities beyond what the scene graph binds".)

### 2.4 PROVEN vs UNKNOWN

**[P] PROVEN structure:** `<attribute>` + `dataType`/`valueType`/`xmlType`; comma-separated
32-bit MSB-first bitmasks; bit counts 86 / 580 / 34; only-`01`; short final group; set-bit
lists above; member `ability.xml` optional, only in `floweyundertale`; `ability.xml` hash
= `hashCode` d2; `hwt` ignores it for rendering; `cli.py repack` now carries it; recompute
d2 if you emit it.

**[U] UNKNOWN meaning:** which data-type ids bits 18/25/29/36 are; which value-type ids
44,45,53,54,55,56,58,64,65,66 are; `xmlType` bits 4,5; whether the vocabulary is Huawei's
theme-store "capability declaration"; **no field-id mapping in either bit order.** Only
one face in 25 carries it → cannot cross-validate. (Matches `SCENEGRAPH §17.2`, `[U]`.)

---

## 3. ZIP whole-file identity

### 3.1 The reference writer **[P]**

Hand-rolled, order-preserving ZIP; verified to produce **byte-identical output to
`hwt.archive.write(members, compressed=hwt.archive.reference_deflate(members))`, to
`reference/node/pack.js` shape, and to `app/src/zip.mjs write()`.** Settings (matches
`workdir/hwt/archive.py`, `pack.js`, `app`; recorded originals):

- member order **preserved**; **all members carried**, incl. unknown `ability.xml`,
  `hashCode`, `preview/`, anything else; **nothing dropped**; **no added `preview/`
  directory**; no comments; no extra fields; UTF-8 names (ASCII here); no leading/trailing
  junk.
- **deflate level 9, raw** (`windowBits=-15`, `memLevel=8`, `strategy=0`, no zlib wrapper);
  every member deflated (incl. empty `preview/`; originals store **only** the empty
  `preview/` dir, my writer doesn't); **flag bits = 0** (no data descriptor; sizes known up
  front); method 8.
- **fixed DOS time 2024-01-01 00:00:00** (`time=0`, `date=((2024-1980)<<9)|(1<<5)|1`);
  pack.js-family + my own built faces use exactly this.
- local header: sig `0x04034B50`, version-needed **20**, crc32, csize, usize, name, extra=0.
- central: sig `0x02014B50`, **version-made-by 20** (`0x0014`, host 0), need 20, flags 0,
  method 8, time/date, crc32, csize, usize, name, extra 0, comment 0, disk 0, int-attr 0,
  **ext-attr 0**, correct local offset.
- EOCD `0x06054B50`, disk 0, cd-disk 0, counts, cd-size, **cd-off**, comment-len 0.

**Per-member recompression** = recompress raw member bytes at level 9 raw → compare to the
original compressed stream.

### 3.2 Deflate: reference zlib vs zlib-ng vs Node **[P]**

- **reference zlib 1.3.2** (Python 3.14 **and** Node v26, byte-identical).
- **system zlib-ng 2.3.3** via ctypes `zng_deflateInit2(level9, method8, windowBits-15,
  memLevel8, strategy0)`. zlib-ng emits **different, usually smaller** valid DEFLATE at
  the same level (repo recorded zlib-ng 1.3.1 `212 495` vs reference `218 376` on the
  500 482-byte `com.huawei.watchface` of beloved-IA19E; **here zlib-ng 2.3.3 vs reference
  1.3.2 on same member — see counts**). Both decompress to identical bytes; **only the
  bytes differ**. Nothing in ZIP records which impl; byte-identity is **not** a portable
  guarantee — **[P] the cause is the deflate stream, not any ZIP field** (repo §21.3).
- **Node app reference writer** `app/src/zip.mjs` uses `zlib.deflateRawSync(level9)` =
  reference zlib 1.3.2 on Node v26; reproduces my output. **Node 22 recorded** zlib
  `1.3.1-e00f703`; **Node 26 = zlib 1.3.2.**

### 3.3 Measured counts on THIS machine **[P]**

Re-zip each of 25 faces with §3.1 writer; **compare whole-file bytes**:

| deflate impl | whole-file byte-identical |
|---|---|
| my writer + **reference zlib 1.3.2 (Python)** | **0 / 25** |
| my writer + **reference zlib 1.3.2 (Node v26)** | **0 / 25** |
| **Node app `zip.mjs` + reference zlib 1.3.2** | **0 / 25** |
| **`hwt.archive` + `reference_deflate` (Node)** on this machine | **0 / 25** |
| my writer + **zlib-ng 2.3.3** | **2 / 25** — `crazy.hwt`, `jetbrains.hwt` |
| **`hwt.archive.write` + python zlib (reference 1.3.2)** | **0 / 25** |

(Python==Node==app per-member and whole-file; zlib-ng separate. Repo `zip_diff.py
--deflate` on this machine independently reproduces identical per-member counts.)

**Per-member compressed-stream identity** (original stream == recompress raw at level 9):
- reference zlib 1.3.2 (Python==Node): **33 / 113 members** across corpus;
- zlib-ng 2.3.3: **21 / 113**;
- per family (reference): `0x0014` 2/20, `0x032d` 22/27, `0x003f` **0/41**, `0x000a` 9/25;
- (`preview/` empty stored never matches my always-deflate; flag-8 local-zeroed fields
  differ — see §3.4; `COMPRESSED-STREAM differs` independently. No *file* member is stored.)

**Payload inside is still perfect.** This is **ZIP-wrapper** identity only. Separately
**[P]**: `com.huawei.watchface` re-serializes byte-identically **25/25** (scene graph
pure byte round-trip; repo `hwt.container.serialize`, §4; `SCENEGRAPH §18.1`), inner
RLE images **1610/1610** (1568 normal + 42 pair) re-encode byte-identically, every member
inflates to exactly `usize`, CRC32 valid. So "payload 25/25, wrapper ≤ 3/25" is the
accurate split. Repo recorded `com.huawei.watchface` **25/25**, whole-file **not**.

### 3.4 Packer families **[P]** (recorded §21 vs measured — measured wins)

Central `version made by` splits 25 faces into **four packers**, no face mixed:

| `made by` | host | ver | faces | measured other fields |
|---|---|---|---|---|
| **`0x000a`** | 0 MS-DOS | 10 | **6** | need **10**; extra 0; flags {0}; stored **`preview/`** **5/6**; no stored *file*; no descriptors |
| **`0x0014`** | 0 MS-DOS | 20 | **5** | need 20; extra 0; flags {0}; no stored; **no `preview/`**; no descriptors; **fixed DOS 2024-01-01**; **`pack.js` + my own** (`beloved-IA19E`,`beloved-IA19E (FULL)`,`beloved-IA19E - Copy`,`crazy`,`jetbrains`) |
| **`0x003f`** | 0 MS-DOS | 63 | **9** | need 20; **central extra len 36** (**NTFS `0x000a`**); flags {0}; stored `preview/` **9/9**; `preview/` **9/9**; no descriptors |
| **`0x032d`** | **3 Unix** | 813 | **5** | need 10(`preview/`)/20; extra 0; **flags {0,8}** (`preview/` stored flag0; rest **flag 8 data-descriptor**); stored `preview/` **5/5**; `preview/` **5/5**; **`ability.xml`+`hashCode` only here (`floweyundertale`)** |


Per-member `version needed` **10 or 20** (need-10 = stored `preview/` + 0x000a family).
Flags **0 or 8**. Method **8** + **stored method 0**; the **only stored member in the
whole corpus is the empty `preview/` directory** (19 total; none in `0x0014`). `preview/` dir entry **19/25**. `preview/` (empty
directory) is always **stored**; no file member is ever stored; deflated members in 0x32d additionally carry data
descriptors. **`preview/` + `preview/cover.jpg` + `preview/icon_small.jpg`**: cover+icon
**21/25**.
(Repo recorded split `6/9/5/5`; repo `test_zip_layer.py` docstring says `6/9/5/3` —
**measured = 6/9/5/5**; repo `SCENEGRAPH §18.3`'s older "11/9/5" + `(8,0)/(8,8)` grouping
is **superseded**, its own §21.) **No** comments, **no** trailing junk, **no** prefix
junk, disk-start 0, int-attr 0, name match local==central, UTF-8=ASCII.

**External attributes vary** per packer (measured): `0x81b60020`,`0x41ed0010`,`0x1a40000`,
`0`,`0x20`,`0x2030`,`0x2020`,`0x2010`,`0x30`,`0x81a40020`. **My writer emits 0.**

**Timestamps vary** (fixed per packer, not reproducible): 55 distinct DOS times; 0x000a/
0x003f/0x32d real mtimes; only 0x0014 fixed 2024-01-01; my writer fixed 2024-01-01. **No
`version made by` reproduction** in my writer (always 0x0014).

**NTFS extra `0x000a` `[P structure]`.** `0x003f` family only. **central-directory only**;
**41 central entries, 0 local**; size **36** total (`id 000a`, `size 0020`, 32-byte payload
= reserved `00000000` + tag `0100` + size `0018` + **three 64-bit FILETIMEs**
mtime/atime/ctime). **41 distinct payloads.** *(Repo recorded "high dword of all three
FILETIMEs constant `0x01d86855`, only low dword varies" + its `zip_audit` reads it at the
wrong offset (`base=+4`, finds 18 distinct). **My strict parse finds the three FILETIMEs
at payload+8; high dword dominated by `0x01d86855` but NOT constant** — mtime-hi
`0x1d76a07…0x1d8f5ef`, atime-hi/ctime-hi `0x1d76127…0x1d8f5ef`. **[measured contradicts
recorded constant]**. Regardless: **placeholder-style, not worth reproducing.**)* My writer
drops it. **[U]** exact meaning of `0x01d86855`; repo: "not reproducible … nothing a
builder needs".

**Data descriptors `[P]`.** 0x032d family, 22 members: local header **flags bit 3**, local
crc/csize/usize = **0**; trailing **16-byte** descriptor `sig 0x08074B50` + crc + csize +
usize (central holds real values). My writer emits flags-0 + real local values, **no
descriptor**.

**EOCD `[P]`.** no comment; `cd_off` always differs once streams shorten; `cd_size` differs
for 0x003f (extra dropped); counts exact; **`preview/` directory counted**; no ZIP64.
**Local vs central:** name match; extra len 0 local; descriptor zeroing (above); my writer
symmetric.

### 3.5 Aggregate field diffs, my writer vs original (reference-zlib run) **[P]**

Across 25 faces / 113 members (counts = #members differing; repo `zip_diff.py` independently
matches). Any whole-file identity fails if **any** differs; **no original carries extra
fields my writer would need to match except 0x003f**; **nothing else is ever added.**

`local.csize` ~100 · `central.made_by` 93 · `central.mtime` 93 · `central.mdate` 93 ·
`central.ext_attr` 93 · `local.mtime` 93 · `local.mdate` 93 · `local_off` 88 (follows stream
sizes) · **`COMPRESSED-STREAM differs` 80** · `central.csize` 78 · `central.elen/extra` 41
(0x003f NTFS) · `central/local.need` 30 · `EOCD.cd_off` 25 · `central/local.flags` 22 +
`local.crc/usize` 22 + `data-descriptor` 22 (0x32d) · `central/local.method` 19 +
csize (stored `preview/`) · `EOCD.cd_size` 9 (0x003f).
**Zero diffs in:** `local.sig`, `central.sig`, name bytes, `nlen`, `name match`,
`crc`(central), `usize`, `disk`, `int_attr`, `comment`, `EOCD` counts, order,
**and `crc` is always correct**, **`usize` always correct**. **CRC always reproducible;
member bytes always recoverable; order always preserved.**

### 3.6 Reconciling **recorded 2/25 vs 3/25** **[P]**

Repo records **`2/25` whole-file byte-identical on zlib-ng, `3/25` on reference zlib**
(`REVERSED_ENGINEERED §10`, `§10.1`, `SCENEGRAPH §21.3`, `§21.4`, `WHAT_HAVE_I_DONE…§7.10`;
`hwt/archive.py` docstring; `tests/test_zip_layer.py`). They are **not contradictory**;
they are two runs under two deflate implementations:

- The ZIP **metadata is always correct**; **only the compressed stream differs.** There is
  **one cause**: which **deflate** produced original stream vs your runtime. **Not a ZIP
  field** (repo §18.3's "timestamps + Huawei flags" was a correlation, revoked §21).
- **`pack.js` family** (`0x0014`, **3 vendor** `beloved-IA19E*`, recorded `PACKJS`):
  originals deflated with **reference zlib 1.3.1 (Node 22)** + fixed DOS + my metadata.
  Under reference zlib they re-zip **byte-identical**. Recorded **+3** → **3/25** on
  reference; **0** of these under zlib-ng.
- **Own builds** (`crazy`,`jetbrains`, recorded "mine"): originals deflated with
  **zlib-ng** + same metadata. Under zlib-ng they re-zip **byte-identical**. Recorded
  **+2** → **2/25** on zlib-ng; **0** of these under reference.
- `| {pack.js 3 under reference} + {own 2 under zlib-ng} |`, **disjoint**: recorded
  **reference→3/25** (3+0), **zlib-ng→2/25** (0+2). (Repo's older `§18.3`/`§9.2` claim
  "2/25 vendor vs mine" and `SCENEGRAPH §18.4` family table are **superseded**.)
- **Other 20 vendor faces** (`0x000a`,`0x003f`,`0x32d`, +`0x0014` own): not counted in
  either; they differ in **ZIP fields** (made_by, NTFS extra, descriptors, stored
  `preview/`, need, times, ext-attrs) **and** deflate; recorded "not worth reproducing".

**On THIS machine it's cleaner AND different:**
- Python **== Node v26**, **reference zlib 1.3.2** (recorded ran on **zlib-ng 1.3.1
  Python** + **Node 22 reference 1.3.1**). `zlib_is_reference()==True`.
- **reference zlib 1.3.2 → 0/25**, my writer == `hwt.archive` == app. **Why not recorded
  3/25?** pack.js originals were deflated by reference **zlib 1.3.1**; **zlib 1.3.2 emits
  different deflate bytes**; measured `com.huawei.watchface` beloved `218 376` (orig,
  1.3.1) → `213 097` (mine, 1.3.2); `description.xml` `670→660`. Only my own
  crazy/jetbrains + any 1.3.2-built face would re-match. (Can't run 1.3.1 here; recorded
  1.3.1 reproduction + my 1.3.2 measurement together ⇒ version-sensitive. **Not a ZIP
  bug.**)
- **system zlib-ng 2.3.3 → 2/25** (`crazy`,`jetbrains`, built here with zlib-ng).
  Recorded zlib-ng **1.3.1→2/25**; **zlib-ng output is version-sensitive too.**
- **`hwt.archive.reference_deflate()`** shells to **Node**; recorded `ReferenceZlibUnavailable`
  on no-Node / never silently falls back (repo §21.5 bug). **Repo's own note that "reference
  zlib is not reachable from Python; Python here links zlib-ng" is STALE on this machine.**
- **Node app writer** = reference zlib 1.3.2 → 0/25; output byte-identical to my writer.
- **Reconciliation:** `2/25` vs `3/25` = **which-2-own vs which-3-packjs** × **zlib-ng vs
  reference**; on THIS machine reference-1.3.2 = 0/25 + zlib-ng-2.3.3 = 2/25; invariant =
  **metadata perfect + reproduce original deflate = byte-identity**; **payload always
  25/25**. Quoting the number without naming zlib impl + zlib version + which family is
  meaningless.

### 3.7 Recorded vs measured discrepancies (honest)

- recorded "Python here links zlib-ng" → **this machine Python links reference zlib 1.3.2**;
  recorded reference = Node22 1.3.1 → **Node v26 = reference zlib 1.3.2**; **system
  zlib-ng 2.3.3 also installed.**
- recorded 2/25 + 3/25 → **this machine: 0/25 reference-1.3.2, 2/25 zlib-ng-2.3.3.**
- recorded family split `6/9/5/5` vs `test_zip_layer` docstring `6/9/5/3` → **6/9/5/5**.
- recorded NTFS "high dword constant 0x01d86855" → **dominated by, not constant**; repo
  `zip_audit.py` reads it at wrong offset. **structure/41-distinct confirmed.**
- recorded `preview/` presence etc. confirmed.

---

## 4. Index entry-0 **[P]**

Container `com.huawei.watchface`: `u16 magic=2 | u16 xmllen | u32 indexlen | u32 binlen |
u32 pad=0`, then protobuf scene graph `xmllen`, then image index `indexlen` (=8·N), then
blob `binlen`. **Offsets are blob-relative.** `16+xmllen+indexlen+binlen == len`.
(NB repo `hwt/container.py` module-docstring history says entry-0 "spans header + scene +
index" then **corrects** it; measured = real image.)

**Index entry-0 = the first 8-byte `(offset,size)` pair.** Measured across **25/25**:

| metric | measured |
|---|---|
| **size** (`size` field) | **126×238 pair-image byte count; ~16 232 … 60 752**; most common **20 692** (×4). `(entry0_offset+size)` == entry-1 offset. **`size=0` in 1** (`jetbrains`). `size_min=0,max=60752`. |
| **magic** | **`0xF5652345` (`f5652345`, pair)** on disk `45 23 65 f5`. **24/25**; **not `0x88882345`**; **1** has no image (`jetbrains` size-0). (Only 2 image magics exist anywhere: `0x88882345` normal + `0xF5652345` pair; **1 610 images total**; entry-0 always **pair**.) |
| **w/h** | **126 × 238** `u16 u16`; 24/24 real; **N/A** for `jetbrains`. |
| **offset** | **`8` in 23/25**; **`0` in `crazy`**; **`0` in `jetbrains`**. Offset 8 + size → entry-1 offset. There are **8 bytes before the image in blob** (`blob[0:8]`, e.g. `55555555 01000001`); repo `[U]` "offset 8 = skip 8-byte per-image header of self-overlapping entry"; **`crazy` proves not**; `crazy`(0) vs `jetbrains`(0,0) `[U]`. |
| **re-encode identity** | **24/24 real entry-0 images decode → re-encode BYTE-IDENTICAL** with my independent codec (repo `hwt.image`, `app` same). **`min_run` inferred: 2 for 8 faces, 4 for 16 faces** (escape threshold; `MIN_RUN_CANDIDATES=(2,3,4)`; **not stored**; not part of entry-0 metadata). `jetbrains`: no bytes. |
| **addressability** | **NOT addressable from the scene graph.** hwt `Entry.is_header_span=True` for entry-0 ⇒ `is_image=False`; `images()` returns `None` at index 0. Scene-graph image ids are **1-based, exactly 3 ASCII digits, zero-padded, `FIRST_IMAGE_ID=2`**: `image_index("002")→1`, `image_index("001")→ValueError`, `"000"→ValueError`, `"1"/"01"/"0001"/""→ValueError`. **No face contains `"001"`/`"000"`; scene-graph min id = `"002"`.** Entry-0 (= image id **`"001"`** conceptually, blob index 0) **skipped on purpose.** Reach it via `hwt.Container.thumbnail()` / `app container` + `decodeEntry`, **not** by referencing an id. Preview JPEGs `preview/*` in the ZIP are **separate**, unrelated. |

**Structure invariants `[P]`, 25/25 zero exceptions** (repo `SCENEGRAPH §18.1` + re-measured):
`magic==2`; `pad==0`; `16+xmllen+indexlen+binlen==len`; `indexlen%8==0`;
**index contiguous `offset[i]+size[i]==offset[i+1]`, INCLUDING i=0**; last ends at
`binlen`; **entry-0 chains to entry-1**; N **7 … 126** entries. (**hwt's `is_image`
reports entry-0 as non-addressable but `thumbnail()` decodes it**; contradictory hwt
docstrings noted.)

### crazy / jetbrains exceptions **[P]**

Both **project-built** (`made_by=0x0014`, fixed DOS, my reference writer), **not vendor**,
but **consistent with all invariants**:

- **`crazy.hwt`** (also `workdir/crazy.hwt`, identical): entry-0 `(offset=0, size=60752)`
  instead of `(8, …)`. Real **126×238 `0xF5652345`** thumbnail (`min_run=2`), **decodes +
  re-encodes byte-identical**, **chains to entry-1** (entry-1 offset = 60752), no `"001"`.
  Vendor faces never use offset 0. hwt records `(0,60752,is_header_span=True)`.
  **[U]** significance of offset-0-vs-8. (Repo says `crazy.hwt`, mine.)
- **`jetbrains.hwt`**: entry-0 `(offset=0, size=0)`. **No thumbnail; no span; no image.**
  Chain intact (entry-1 offset = 0 = entry-0 offset+size); `hwt.thumbnail()`→`None`;
  `is_image=False`. This is exactly the **`(0,0)` no-span form**. (Repo says mine.)

### `(0,0)` builder case **[P]**

A builder with **no thumbnail** must still emit a valid entry-0 and satisfy **i=0** chain.
**Only `(offset=0,size=0)`** both names no span **and** keeps `offset[0]+size[0]==offset[1]`:

- emit `(0,0)`, put image 1 at blob offset **0**, `offset[1]=0`. ✓ (verified synthetic +
  real `jetbrains` + `hwt.Container.parse` + `serialize()` byte-roundtrip).
- **do NOT** write `(8,0)` ("corpus offset 8, size 0"): then `0+…` chain check
  `8 == offset[1]` fails. repo `SCENEGRAPH §1`: `(8,0)` satisfies **neither** (`ends at
  byte 8` while image 1 at byte 0). ✗ (verified).
- A real thumbnail case puts image at blob offset **8** (or 0 for `crazy`) with matching
  `offset[1]`. Builder **may** omit `preview/` ZIP dir; entry-0 is independent of ZIP
  previews. hwt `append_image` appends; **hwt `hwt.builder.build_watchface` preserves
  existing entry-0** and appends new images after it; repo notes a builder **must still
  satisfy i=0** even with no thumbnail.

---

## 5. Cross-checks against the repo's own implementation **[P]**

- `workdir/hwt/archive.py`: `MEMBER_NAMES`, `DOS_TIME=0`,`DOS_DATE`, `_deflate` raw-9,
  `crc32`, `write`/`write_file`, `read`, `zlib_is_reference`, `reference_deflate` (Node;
  `ReferenceZlibUnavailable`, **no silent fallback**), fixed 2024-01-01, version 20,
  carry-through unknowns; recorded `zlib_is_reference()==True` here.
- `workdir/hwt/container.py`: `HEADER<2H3L`, `MAGIC=2`, `_INDEX_ENTRY<2L`, `Entry`
  `is_header_span`, `is_image`, `is_header_span=True`@i0, `thumbnail`, `image_id` /
  `image_index`, `IMAGE_ID_DIGITS=3`, `FIRST_IMAGE_ID=2`, `serialize`, `append_image`,
  `images`, u32-range check, `parse`, `bin_start`.
- `workdir/hwt/image.py` + `app/src/image.mjs`: `MAGIC_NORMAL=0x88882345`,
  `MAGIC_PAIR=0xF5652345`, `ESCAPE_MARKER 89 67 45 23`, `ESCAPE_PIXEL 0x23456789`,
  BGRA→RGBA, `min_run`, `MIN_RUN_CANDIDATES`, `MAX_IMAGE_PIXELS`, pair. My codec
  byte-matches.
- `workdir/cli.py repack`: carries unknown members, no added `preview/`, `.archive-dirs`,
  `hashCode` recompute-3 + keep-d3 + warn, `reference`… `archive.write`.
- `app/src/zip.mjs`, `reference/node/pack.js`, `app/src/hash.mjs`, `app/src/container.mjs`,
  `app/src/scene.mjs` confirmed; `app` raw-node parser handles all 25.
- Repo `tools/zip_audit.py`, `tools/zip_diff.py`, `tests/test_zip_layer.py` re-run on
  this machine; numbers match my independent measurement (modulo recorded-stale items in
  §3.7).

---

## 6. Source-of-truth files

- `/home/arkan/projects/lost+found/watchfaces/*.hwt` (25).
- `workdir/hwt/{archive,container,image,protobuf,emit,model,builder}.py`, `workdir/cli.py`.
- `workdir/reference/node/pack.js`, `workdir/reference/samples/*`.
- `app/src/{zip,hash,container,image,scene,protobuf}.mjs`.
- `workdir/docs/SCENEGRAPH.md` (§1,§3.2,§12,§15.6,§17,§18,§21), `workdir/REVERSED_ENGINEERED.md`
  (§8,§10), `workdir/WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md`, `workdir/PLAN.md`.
- scratch tools + raw JSON: `/tmp/opencode/R3/` (`zwalk.py`,`refzip.py`,`img.py`,`pb.py`,
  `zng.py`,`analyze_hashcode.py`,`analyze_ability.py`,`analyze_zip.py`,`analyze_entry0.py`,
  `hashcode_out.json`,`zip_out.json`,`entry0_out.json`).

---

## 7. Confidence summary

**[P] PROVEN here:** `hashCode` carrier count=1; 4×uppercase-hex-SHA256 format; d0/d1/d2;
**d3 [U]** after 1 645+630-candidate exhaustive sweep; `ability.xml` structure + bit
lists (86/580/34, MSB-first); **field-id mapping refuted both orders**; meaning **[U]**;
reference-writer reproduction; python==node zlib-1.3.2; **0/25 reference-1.3.2**, **2/25
zlib-ng-2.3.3**, recorded **2/25 zlib-ng-1.3.1 / 3/25 reference-1.3.1** reconciled;
four packers 6/9/5/5; NTFS `0x000a` structure; descriptors; metadata exact;
**payload 25/25 + RLE 1610/1610**; entry-0 real 126×238 `0xF5652345` 24/24 + re-encode
24/24; offset 8 (23)/0(2); size0 `jetbrains`; `crazy`; non-addressable; `(0,0)`; chains
25/25.

**[U] UNKNOWN:** `hashCode` **d3** preimage; `ability.xml` **meaning** + no field-id map;
why offset-8 (`crazy`/`jetbrains` refute); `0x01d86855` intent; per-packer original
deflate reproducibility beyond named families; whether byte-identity matters to hardware
(hwt re-emits payload byte-exact; **wrapper needn't match**; repo ships non-matching
builds that install).
