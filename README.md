# lost+found

HUAWEI Band 6 `.hwt` watch-face reverse-engineering. Panel: **194×368 AMOLED, LiteOS**.
Format: ZIP → `com.huawei.watchface` (16-byte header + protobuf scene graph + image index +
RLE image blob). The image codec and container are **proved byte-exact**; sideloading
**verified on hardware** via GadgetBridge.

## What is what

| Path | What it is |
|---|---|
| `app/` | **faceforge** — the current app. Node 26, zero-dependency `.hwt` reverse-engineering workbench + template rebuilder, CLI + web UI. See `app/README.md`. |
| `python/` | **faceforge (Python)** — standard-library port of `app/` with the same wire-level guarantees, CLI + web UI + Playwright e2e. See `python/README.md`. |
| `docs/REVERSED_ENGINEERED.md` | **Start here.** The complete format record: bytes, schema, hardware readings, what was refuted, what is open. |
| `docs/SCENEGRAPH.md` | Field-by-field scene-graph spec, verification tags [P]/[I]/[U]. |
| `docs/WHAT_HAVE_I_DONE_REVERSE_ENGINERING.md` | The reverse-engineering narrative; §4.4 documents the debunked LiteOS lead. |
| `docs/PLAN-python-port.md` | Historical plan of the removed Python port. |
| `how_to_redo_it_you_next_AI.md` | Handoff for the original PowerShell/Node build pipeline. |
| `how_did_i_do_it.md` / `did_use.md` | How the first face was cracked, and the full tool inventory. |
| `tools/` | Self-contained original Node/PowerShell pipeline that built `beloved-IA19E-FULL.hwt`. |
| `app/test/fixtures/` | The 4 reference `.hwt` samples used for byte-identity tests. |
| `watchfaces/` | The 25-face corpus; every byte-identity claim is against these. (git-ignored) |
| `LiteOS/` | Vendored OS source, 248 MB, **debunked** as a lead — kept only as an exhibit. Updated only where the docs say so; never re-derive the format. |

## The Python app

The earlier Python rewrite (`workdir/`, package `band6-face`, `hwt/` + `maker/` + web UI, separate git repo) was **removed**, and its source is not recoverable. Its reverse-engineering record was preserved under `docs/`, and its 4 reference samples under `app/test/fixtures/`.

`python/` is a new port of the current `app/`, restricted to what the format record actually proves: the same wire-level CLI, web workbench and byte-identity gates, standard library only. Its `author` command now rebuilds a face from nothing — a JSON spec plus PNGs, no source `.hwt` — and `examples/make_clock.py` generates a complete working face from code.

## Reverse engineering

Format claims are tagged **[P]** proved / **[I]** inferred / **[U]** unknown in `docs/`. Byte-identity is *measured*, not assumed. Run `node app/bin/faceforge.mjs survey watchfaces` to re-measure across the corpus.
