<#
  build_all.ps1 - one-command rebuild of the Band 6 watch face.

  Two modes:
    FULL        (default)   needs the source photo -> dumpcrop -> hq resample -> shadow+colon -> build -> pack
    -LayoutOnly            reuses the preserved photo194.rgba -> shadow+colon -> build -> pack

  -LayoutOnly is what you want when changing crop-independent things: time position, shadow
  strength, colon, glyph size. It needs no photo and no source .hwt.

  EXAMPLES
    # reproduce the shipped file exactly
    .\build_all.ps1 -OutName "beloved-IA19E (FULL).hwt"

    # change the crop (full mode)
    .\build_all.ps1 -CropX 110 -CropY 130 -CropH 760 -OutName "wider.hwt"

    # just move the time down, no photo needed
    .\build_all.ps1 -LayoutOnly -TimeY 305 -OutName "lower.hwt"

    # crisper, lighter shadow
    .\build_all.ps1 -LayoutOnly -Sharpen 0.8 -Shadow 0.45 -OutName "crisp.hwt"
#>
param(
  [string]$SourceHwt = "C:\Users\Home\Documents\lost+found\ia19e-623876-e4fe678a13.hwt",
  [string]$Photo     = "C:\Users\Home\Documents\lost+found\825310061_1641846220656499_2813443240569314452_n.jpg",
  [switch]$LayoutOnly,

  [int]$CropX = 128, [int]$CropY = 110, [int]$CropH = 700,
  [int]$TimeY = 290,
  [double]$Sharpen = 0.55, [double]$Shadow = 0.62, [int]$ShadowY0 = 168,

  [string]$OutName = "beloved-IA19E (FULL).hwt",
  [string]$DestDir = "C:\Users\Home\Documents\lost+found"
)

$ErrorActionPreference = "Stop"
$tools = Split-Path -Parent $MyInvocation.MyCommand.Path
$build = "C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\build"
function Step($n, $m) { Write-Host ""; Write-Host "=== [$n] $m ===" -ForegroundColor Cyan }
function Need($f) { if (-not (Test-Path $f)) { throw "MISSING: $f" } }

New-Item -ItemType Directory -Path $build -Force | Out-Null

# ---- step 1: pristine com.huawei.watchface ----
Step 1 "pristine com.huawei.watchface"
if (Test-Path $SourceHwt) {
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  $z = [System.IO.Compression.ZipFile]::OpenRead($SourceHwt)
  $e = $z.Entries | Where-Object { $_.FullName -eq 'com.huawei.watchface' }
  if (-not $e) { $z.Dispose(); throw "no com.huawei.watchface in $SourceHwt" }
  $os = [System.IO.File]::Create("$build\orig_com.huawei.watchface")
  $es = $e.Open(); $es.CopyTo($os); $es.Dispose(); $os.Dispose(); $z.Dispose()
  "  extracted from $SourceHwt"
} elseif (Test-Path "$tools\orig_com.huawei.watchface") {
  Copy-Item "$tools\orig_com.huawei.watchface" "$build\orig_com.huawei.watchface" -Force
  "  source .hwt not found - using preserved $tools\orig_com.huawei.watchface"
} else { throw "no source .hwt and no preserved copy in tools\" }
Need "$build\orig_com.huawei.watchface"

# ---- step 2: digit glyphs ----
Step 2 "digit glyphs 55x66 -> 44x52 (alpha-only resample)"
if (Test-Path "$build\glyph_9.rgba") { "  already present - reusing" }
else { & powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\glyphs.ps1"; if ($LASTEXITCODE -ne 0) { throw "glyphs.ps1 failed" } }
if (-not (Test-Path "$build\glyph_9.rgba") -and -not (Test-Path "$tools\glyph_9.rgba")) { throw "glyphs missing" }

# ---- step 3/4: photo resample (full mode only) ----
if ($LayoutOnly) {
  Step 3 "LAYOUT-ONLY: reuse preserved photo194.rgba (no crop change possible)"
  if (Test-Path "$tools\photo194.rgba") { Copy-Item "$tools\photo194.rgba" "$build\photo194.rgba" -Force }
  else { throw "LayoutOnly needs $tools\photo194.rgba" }
} else {
  Need $Photo
  Step 3 "dump crop region as 16-bit raw (crop $CropX,$CropY ${CropH}px)"
  & powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\dumpcrop.ps1" -CX $CropX -CY $CropY -CH $CropH
  if ($LASTEXITCODE -ne 0) { throw "dumpcrop.ps1 failed" }
  Step 4 "HQ resample -> 194x368 (exact area average + unsharp $Sharpen)"
  $env:SHARP = "$Sharpen"
  node "$tools\hq.js"
  if ($LASTEXITCODE -ne 0) { throw "hq.js failed" }
}

# ---- step 5: shadow + colon ----
Step 5 "shadow gradient + baked colon (colon y=$TimeY, shadow $Shadow from y=$ShadowY0)"
Remove-Item "$build\bg.rgba" -Force -ErrorAction SilentlyContinue
& powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\post.ps1" -TY $TimeY -SHADOW $Shadow -SHADOW_Y0 $ShadowY0
if ($LASTEXITCODE -ne 0) { throw "post.ps1 failed" }
Need "$build\bg.rgba"   # guard: a stale bg.rgba once caused a silently-wrong build

# ---- step 6: scene-graph surgery + reassembly ----
Step 6 "scene-graph surgery + image append + reassembly (time y=$TimeY)"
$env:TIME_Y = "$TimeY"
$env:ORIG_WF = "$build\orig_com.huawei.watchface"
node "$tools\build.js"
if ($LASTEXITCODE -ne 0) { throw "build.js failed" }

# ---- step 7: verify ----
Step 7 "verify the BUILT file + render final_composite.png / final_3x.png"
node "$tools\verify.js"
if ($LASTEXITCODE -ne 0) { throw "verify.js failed" }

# ---- step 8/9: previews + zip ----
Step 8 "regenerate cover.jpg (506x960) and icon_small.jpg (206x390)"
& powershell -NoProfile -ExecutionPolicy Bypass -File "$tools\pack2.ps1"
if ($LASTEXITCODE -ne 0) { throw "pack2.ps1 failed" }

Step 9 "write the .hwt zip"
node "$tools\pack.js"
if ($LASTEXITCODE -ne 0) { throw "pack.js failed" }

# ---- step 10: deliver + integrity ----
Step 10 "deliver + zip integrity check"
$dest = Join-Path $DestDir $OutName
Copy-Item "$build\beloved.hwt" $dest -Force
$zip = "$build\verify.zip"; Copy-Item $dest $zip -Force
$chk = "$build\zipcheck"; if (Test-Path $chk) { Remove-Item -Recurse -Force $chk }
Expand-Archive -Path $zip -DestinationPath $chk -Force
$ok = (Get-FileHash "$chk\com.huawei.watchface" -Algorithm SHA256).Hash -eq `
      (Get-FileHash "$build\com.huawei.watchface" -Algorithm SHA256).Hash
Remove-Item $zip -Force
""
"  delivered : $dest"
"  size      : $([math]::Round((Get-Item $dest).Length/1KB,1)) KB"
"  zip check : $(if ($ok) { 'OK - watchface hash matches' } else { 'FAILED' })"
"  preview   : $build\final_3x.png"
if (-not $ok) { throw "zip integrity check failed" }
