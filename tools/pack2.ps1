Add-Type -AssemblyName System.Drawing
$PF = [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
$build = "C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\build"
$srcDir = "C:\Users\Home\Documents\lost+found\ia19e-623876-e4fe678a13"
$stage = "$build\stage"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
New-Item -ItemType Directory -Path "$stage\preview" -Force | Out-Null

Copy-Item "$build\com.huawei.watchface" "$stage\com.huawei.watchface"
# description.xml: prefer the extracted original, fall back to the preserved copy in tools\
$desc = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) 'description.xml'
if (Test-Path "$srcDir\description.xml") { Copy-Item "$srcDir\description.xml" "$stage\description.xml" }
elseif (Test-Path $desc) { Copy-Item $desc "$stage\description.xml" }
else { throw "description.xml not found (looked in $srcDir and $desc)" }

$comp = New-Object System.Drawing.Bitmap("$build\final_composite.png")
"composite source: $($comp.Width) x $($comp.Height)"

function Save-Scaled([int]$w, [int]$h, [string]$out, [int]$q) {
  $bmp = New-Object System.Drawing.Bitmap -ArgumentList ([int]$w), ([int]$h), $PF
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.InterpolationMode = 'HighQualityBicubic'
  $g.PixelOffsetMode = 'HighQuality'
  $g.CompositingQuality = 'HighQuality'
  $g.DrawImage($comp, 0, 0, $w, $h)
  $g.Dispose()
  $enc = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
  $ep = New-Object System.Drawing.Imaging.EncoderParameters 1
  $ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), ([long]$q)
  $bmp.Save($out, $enc, $ep)
  $bmp.Dispose()
  "  wrote $out ($w x $h)"
}
Save-Scaled 506 960 "$stage\preview\cover.jpg" 90
Save-Scaled 206 390 "$stage\preview\icon_small.jpg" 90
$comp.Dispose()
