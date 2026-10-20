param([int]$TY = 290, [double]$SHADOW = 0.62, [int]$SHADOW_Y0 = 168)
# Applies the shadow gradient + baked colon to the already-resampled 194x368 photo.
Add-Type -AssemblyName System.Drawing
$PF = [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
$OUT = 'C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\build'
$PW = 194; $PH = 368

$raw = [System.IO.File]::ReadAllBytes("$OUT\photo194.rgba")
if ($raw.Length -ne $PW * $PH * 4) { throw "photo194.rgba size $($raw.Length)" }
$bytes = [byte[]]$raw.Clone()

# shadow band (smoothstep), applied per-pixel on the resampled data
$y0 = [double]$SHADOW_Y0; $y1 = [double]$PH
for ($y = 0; $y -lt $PH; $y++) {
  if ($y -lt $y0) { continue }
  $t = [math]::Min(1.0, ($y - $y0) / ($y1 - $y0)); $sm = $t * $t * (3 - 2 * $t)
  $f = 1.0 - ($SHADOW * $sm)
  for ($x = 0; $x -lt $PW; $x++) {
    $i = ($y * $PW + $x) * 4
    $bytes[$i]   = [byte][math]::Max(0, [math]::Min(255, [math]::Round($bytes[$i]   * $f)))
    $bytes[$i+1] = [byte][math]::Max(0, [math]::Min(255, [math]::Round($bytes[$i+1] * $f)))
    $bytes[$i+2] = [byte][math]::Max(0, [math]::Min(255, [math]::Round($bytes[$i+2] * $f)))
  }
}

# build a bitmap from the RGBA bytes to draw the colon (BGRA byte order)
$bmp = New-Object System.Drawing.Bitmap -ArgumentList ([int]$PW), ([int]$PH), $PF
$rect = New-Object System.Drawing.Rectangle 0, 0, $PW, $PH
$lp = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadWrite, $PF)
$st = $lp.Stride
$bb = New-Object byte[] ($st * $PH)
for ($y = 0; $y -lt $PH; $y++) {
  for ($x = 0; $x -lt $PW; $x++) {
    $s = ($y * $PW + $x) * 4; $t = $y * $st + $x * 4
    $bb[$t] = $bytes[$s+2]; $bb[$t+1] = $bytes[$s+1]; $bb[$t+2] = $bytes[$s]; $bb[$t+3] = 255
  }
}
[System.Runtime.InteropServices.Marshal]::Copy($bb, 0, $lp.Scan0, $bb.Length)
$bmp.UnlockBits($lp)

# baked colon, centred in the gap between digit 2 and digit 3
$DOTX = 92; $DOTW = 6; $DOTH = 6
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$w = New-Object System.Drawing.SolidBrush -ArgumentList ([System.Drawing.Color]::White)
$g.FillEllipse($w, $DOTX, $TY + 12, $DOTW, $DOTH)
$g.FillEllipse($w, $DOTX, $TY + 31, $DOTW, $DOTH)
$g.Dispose(); $w.Dispose()

# back to raw RGBA
$lp2 = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, $PF)
$bb2 = New-Object byte[] ($st * $PH)
[System.Runtime.InteropServices.Marshal]::Copy($lp2.Scan0, $bb2, 0, $bb2.Length)
$bmp.UnlockBits($lp2)
$outBytes = New-Object byte[] ($PW * $PH * 4)
for ($y = 0; $y -lt $PH; $y++) {
  for ($x = 0; $x -lt $PW; $x++) {
    $s = $y * $st + $x * 4; $t = ($y * $PW + $x) * 4
    $outBytes[$t] = $bb2[$s+2]; $outBytes[$t+1] = $bb2[$s+1]; $outBytes[$t+2] = $bb2[$s]; $outBytes[$t+3] = 255
  }
}
[System.IO.File]::WriteAllBytes("$OUT\bg.rgba", $outBytes)
$bmp.Save("$OUT\bg_preview.png", [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
"wrote bg.rgba + bg_preview.png (colon y=$TY, shadow=$SHADOW from y=$SHADOW_Y0)"
