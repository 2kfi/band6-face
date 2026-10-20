# how_did_i_do_it.md

The reverse-engineering narrative: what I tried, what failed, and why each failure was
informative. Companion to `did_use.md` (the inventory).

Companion artefacts: `did_use.md` (inventory) · scratch scripts in
`%LOCALAPPDATA%\Temp\opencode\hwt_work\`

---

## Phase 1 — The container (easy)

`.hwt` opened as a ZIP straight away: `com.huawei.watchface`, `description.xml`, `preview/`.

Then `com.huawei.watchface` **refused to open as a ZIP** — "End of Central Directory record
could not be found". First real signal: it's a custom binary, not a renamed archive.

The first 16 bytes were `02 00 88 04 e8 02 00 00 b4 bf 02 00 00 00 00 00`. Reading those as
four u32s gave nonsense for the first field but two values that *meant* something:

- `744`
- `180148`

And `182068 - 180148 = 1920`. With 16 bytes of header already accounted for, that left
`1920 - 16 = 1904` for the middle. A protobuf walk from offset 16 terminated at 1178 — and
`1176 + 744 = 1920` exactly. So the header was `magic | 744 | 180148 | 0`, the scene graph
was 1160 bytes, the middle chunk was 744 bytes, and the tail was 180148. The arithmetic
closed on the first attempt.

**Lesson:** when sizes add up to the file size, you've found the layout. Check the
arithmetic before trusting any parse.

---

## Phase 2 — The image index, and a self-inflicted wound

The 744-byte middle region dumped as a clean list of `(u32 offset, u32 size)` pairs. The
first pair was `(8, 20692)` and each subsequent offset equalled the previous
`offset + size` — 93 entries, chaining perfectly, the last ending at exactly 180148.

I then wasted a cycle **misreading the u32 alignment by 2 bytes**, which turned a perfect
table into garbage and briefly convinced me the table was meaningless. I'd started reading at
1178 instead of 1176.

That mistake was actually useful later: it forced me to dump the region as a flat u32 list
rather than parse it structurally, and that's what made the pattern visible.

---

## Phase 3 — Where the time actually went: image framing

This was ~60% of the effort and mostly failure. Each hypothesis had a clean prediction and a
clean disproof, and each disproof narrowed the space.

**Hypothesis A — images are rows: `magic + u16 width + u16 height + pixels`.**
Prediction: decode should consume exact byte ranges. Result: **0 of 7752 markers decoded.**
Disproof.

**Hypothesis B — the RLE escape is `magic + BGRA + count`** (from the community extractor's
source). Prediction: pixels should decode. Result: still 0 images, because I was still using
the wrong *header*.

**Hypothesis C — the 93 table entries delimit images.** Result: 70 of 93 failed with
"trunc escape". The table is an *index*; payloads run to `off[i+1] - 4`, not `off[i] + size[i]`.

**Hypothesis D — `magic + u32(0) + N` is an image frame.** This looked very promising: 3527
occurrences, and a few chained perfectly. Result: **3386 of 3527 broke.**
The realisation: `89 67 45 23 00 00 00 00 NN 00 00 00` is just a *transparent RLE run* — the
`00000000` is the run colour and `NN` is the run length. I was pattern-matching on the
marker and mistaking payload for structure. That was the most instructive failure of the
session: **a magic number means nothing without knowing which contexts it's meaningful in.**

**Then the pivot.** Rather than keep guessing, I read the `hwt_unpacker.py` source. It
contained the line that settled everything:

```python
header, xmllen, indexlen, binlen, blank = struct.unpack("2H3L", tempdata)
```

`2H3L` = two u16s then three u32s. Values: `1160, 744, 180148` — **exactly what I'd already
measured independently.** The confirmation that my container was right, plus the per-image
header `u32 magic + u16 width + u16 height`.

Result: **91 of 93 images decoded.** A contact sheet revealed the full asset library — digit
sets in five colours, MON–SUN, weather icons, `%`/`°C`, and two full-screen bitmaps.

Note: the blog post containing that snippet is OCR-garbled (`modle = struct.unpack("2H3L",
modle)` isn't valid Python). The per-image header was recoverable only by reading the byte
order directly, not from the prose.

---

## Phase 4 — The pair format, proved numerically

Two images refused to decode: #0 (126×238) and #92 (194×368 — *exactly the Band 6 panel*).
Both used magic `0xf5652345` instead of `0x88882345`, and both decoded to **precisely half**
their declared `w × h`. Suspiciously exact.

Testing interpretations:

| Interpretation | #0 decoded | #92 decoded | Target |
|---|---|---|---|
| as-is | 14994 | 35696 | 29988 / 71392 |
| ×2 on escape counts only | 27118 | 71016 | 29988 / 71392 |
| ×2 on escapes **and** singles | **29988 ✓** | **71392 ✓** | exact |

The middle row is the interesting one: it was 376 pixels short on #92. Working backwards,
`3A + S = 931` units and `sum(counts) + S = 35696` gave **S = 376** — the shortfall *was*
precisely the single-pixel count. That arithmetic proved singles double too, and both images
then hit their targets to the pixel.

**Conclusion:** `f5652345` images store each element as a horizontal pair, so the data is
`w/2 × h`. Only two images used it, both full-frame bitmaps.

**Lesson:** when output is *almost* right, the residual is a measurement, not a nuisance.
376 was the clue.

---

## Phase 5 — Proving the write path (the most important step)

Reading a format is half the job. To *write* one, I needed certainty.

I wrote a round-trip test: decode all 93 images, re-encode them, and assert **byte-identical**
output. First run: 70 mismatches, every one *larger* in the original than in my encoding.

Two bugs, both found by comparing bytes rather than by inspection:

1. **Runs must merge across row boundaries.** I was grouping runs per-scanline, so a
   full-width run got emitted 368 times instead of once. Re-encoded #92 was 8112 bytes vs
   3732.
2. **The escape threshold is 2, not 3.** The original uses an escape for any run of 2+,
   even though a run of 2 is *larger* as an escape (12 bytes) than as two literals (8). It
   optimises for encoder simplicity, not byte count.

After both: **0 mismatches, all 93 byte-identical.**

This is the single most valuable artefact in the whole session. It means any file I generate
is structurally indistinguishable from one Huawei's own toolchain produced — which is what
made the risk of hand-authoring a scene graph acceptable at all.

**Lesson:** never trust a decoder you haven't made round-trip. A decoder that *looks* right
will happily agree with your wrong assumptions.

---

## Phase 6 — The scene graph, and the glyph-count insight

The scene graph was 1160 bytes of protobuf with four groups. Getting the coordinates was
straightforward; understanding *what the elements meant* was not.

The breakthrough came from counting glyphs:

| Field | Glyph count | Obvious reading | Correct reading |
|---|---|---|---|
| 59 | 3 | 3 digits? | digits **0,1,2** → hours **tens** |
| 60 | 10 | 10 digits | hours **ones** |
| 61 | 6 | 6 digits? | digits **0–5** → minutes **tens** |
| 62 | 10 | 10 digits | minutes **ones** |

`3 / 10 / 6 / 10` only makes sense if the *tens* digit is restricted — and `0–2` is exactly
a 24-hour clock's hours-tens range, while `0–5` is minutes-tens. One observation turned
mystery into a specification.

The same count logic confirmed the day-of-week slot: 7 entries → the 7 MON–SUN images.

**Lesson:** in a format you've never seen, find the field whose *values* are constrained by
the domain. The constraint carries the meaning.

I also added a protobuf round-trip assertion (re-serialise the untouched tree, compare to the
original 1160 bytes) before making any edit. That caught a serializer that didn't recurse
into submessages and had silently shrunk the scene graph from 1160 bytes to 37.

---

## Phase 7 — Composition and image quality

With the format solved, the rest was design.

**Composition.** Rendered mockups rather than guessing coordinates — the first attempt put her
face exactly where the time digits were. Generated four reframes side by side and picked
empirically. Later, an honest visual review of the cover surfaced that the crown of her head
was clipped and the bottom third was dead space; the fix was a *wider* crop, which is
counterintuitive when you're trying to feature someone's face.

**Quality.** Established the ceiling honestly: **194×368 is the physical pixel count**, so
the stored image is already 1:1 with the glass and no higher resolution exists. The real
headroom was resampling, so I replaced GDI+'s 8-bit bicubic with a Float64 exact
area-average resample plus an unsharp mask applied *during* the downscale.

I also flagged that the source JPEG (92.7 KB for 757×1334) is the remaining bottleneck —
compression artefacts are baked in and no filter recovers them.

---

## Things I got wrong, kept for the record

- Misread the header as four u32s; it's `2H3L`
- Misaligned the index read by 2 bytes and briefly concluded the table was garbage
- Spent several cycles on image-framing hypotheses (A–D above) that were all wrong
- Mistook transparent RLE runs for image frames
- Protobuf serializer didn't recurse — caught only by the round-trip assert
- PowerShell silently clobbered `$OUT` with a local `$out`, so one build shipped a stale
  background while reporting success
- `verify.js` sliced nested submessages from the file buffer instead of the local one, so it
  reported an empty scene graph

The last two are the most dangerous class of error: **a build that reports success while
using stale inputs.** The fix was to make verification read the *built artefact* and
re-derive everything from it, rather than trusting in-memory state.

---

## If I were starting over

1. **Search for prior art in the first 20 minutes, not the fortieth.** I independently
   derived the entire container layout, then found a 40-line Python script that stated it.
   The derivation was satisfying; it was also unnecessary. The format was already solved
   publicly.
2. **Round-trip early.** One assertion would have caught the serializer bug, the row-grouping
   bug, and the escape-threshold bug immediately instead of via byte comparison later.
3. **Don't trust a magic number.** `0x23456789` appears 7752 times. Chasing all of them
   without first fixing the header cost more time than reading the source would have.
4. **Verify from the artefact, not from memory.** Every check that mattered read the actual
   output file.
