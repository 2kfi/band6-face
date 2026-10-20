Add-Type -AssemblyName System.Drawing
$PF = [System.Drawing.Imaging.PixelFormat]::Format32bppArgb
$OUT = 'C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\build'

function Get-RawPixels($bmp) {
  $r = New-Object System.Drawing.Rectangle 0, 0, $bmp.Width, $bmp.Height
  $lp = $bmp.LockBits($r, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, $PF)
  $st = $lp.Stride
  $bb = New-Object byte[] ($st * $bmp.Height)
  [System.Runtime.InteropServices.Marshal]::Copy($lp.Scan0, $bb, 0, $bb.Length)
  $bmp.UnlockBits($lp)
  return ,@($bb, $st)
}

# ---- digits 55x66 -> 44x52, white with clean alpha ----
$GW = 44; $GH = 52
$glyphDir = 'C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\out'
for ($d = 0; $d -le 9; $d++) {
  $src = New-Object System.Drawing.Bitmap("$glyphDir\A100_{0:D3}.png" -f (2 + $d))

  # 1) flatten onto black -> greyscale value == coverage
  $flat = New-Object System.Drawing.Bitmap -ArgumentList ([int]$src.Width), ([int]$src.Height), $PF
  $g = [System.Drawing.Graphics]::FromImage($flat)
  $g.Clear([System.Drawing.Color]::Black)
  $g.DrawImage($src, 0, 0, $src.Width, $src.Height)
  $g.Dispose(); $src.Dispose()

  # 2) resample coverage to target size
  $small = New-Object System.Drawing.Bitmap -ArgumentList ([int]$GW), ([int]$GH), $PF
  $g2 = [System.Drawing.Graphics]::FromImage($small)
  $g2.InterpolationMode = 'HighQualityBicubic'
  $g2.PixelOffsetMode = 'HighQuality'
  $g2.CompositingQuality = 'HighQuality'
  $g2.Clear([System.Drawing.Color]::Black)
  $g2.DrawImage($flat, 0, 0, $GW, $GH)
  $g2.Dispose(); $flat.Dispose()

  # 3) coverage -> alpha, RGB forced to pure white
  $px = Get-RawPixels $small
  $bb = $px[0]; $st = $px[1]
  $raw = New-Object byte[] ($GW * $GH * 4)
  for ($y = 0; $y -lt $GH; $y++) {
    for ($x = 0; $x -lt $GW; $x++) {
      $s = $y * $st + $x * 4
      $t = ($y * $GW + $x) * 4
      $a = $bb[$s]; if ($bb[$s+1] -gt $a) { $a = $bb[$s+1] }; if ($bb[$s+2] -gt $a) { $a = $bb[$s+2] }
      $raw[$t] = 255; $raw[$t+1] = 255; $raw[$t+2] = 255; $raw[$t+3] = $a
    }
  }
  [System.IO.File]::WriteAllBytes("$OUT\glyph_$d.rgba", $raw)
  $small.Dispose()
}
"wrote 10 glyph rasters at ${GW}x${GH} ($((Get-Item "$OUT\glyph_0.rgba").Length) bytes each)"
