# lost+found

HUAWEI Band 6 `.hwt` watch-face reverse-engineering. Panel: **194×368 AMOLED, LiteOS**.
Format: ZIP → `com.huawei.watchface` (16-byte header + protobuf scene graph + image index +
RLE image blob). The image codec and container are **proved byte-exact**; sideloading
**verified on hardware** via GadgetBridge.

## What is what

| Path | What it is |
|---|---|
| `REVERSED_ENGINEERED.md` → in `workdir/` | **Start here.** The complete format record: bytes, schema, hardware readings, what was refuted, what is open. |
| `how_to_redo_it_you_next_AI.md` | Handoff for the original PowerShell/Node build pipeline. |
| `how_did_i_do_it.md` / `did_use.md` | How the first face was cracked, and the full tool inventory. |
| `tools/` | Self-contained Node/PowerShell pipeline that built `beloved-IA19E-FULL.hwt`. |
| `workdir/` | The Python rewrite (`hwt/` format library + `maker/` + web UI), **separate git repo**. 573 passing tests; byte-identity gates run every invocation. |
| `workdir/watchfaces/` (repo-relative) | The 25-face corpus; every byte-identity claim is against these. |
| `LiteOS/` | Vendored OS source, 248 MB, **debunked** as a lead — kept only as an exhibit. Updated only where the docs say so; never re-derive the format. |
