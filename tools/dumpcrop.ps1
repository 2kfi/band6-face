param([int]$CX = 128, [int]$CY = 179, [int]$CH = 700)
Add-Type -AssemblyName System.Drawing
$OUT = 'C:\Users\Home\AppData\Local\Temp\opencode\hwt_work\build'
$photo = 'C:\Users\Home\Documents\lost+found\825310061_1641846220656499_2813443240569314452_n.jpg'
$PF = [System.Drawing.Imaging.PixelFormat]::Format32bppArgb

$src = New-Object System.Drawing.Bitmap($photo)
$CW = [int]($CH * 194 / 368)
"source ${($src.Width)}x${($src.Height)}  ->  crop region ${CW}x${CH} at ($CX,$CY)"

$bmp = New-Object System.Drawing.Bitmap -ArgumentList ([int]$CW), ([int]$CH), $PF
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.InterpolationMode = 'HighQualityBicubic'
$g.PixelOffsetMode = 'HighQuality'; $g.CompositingQuality = 'HighQuality'
$sr = New-Object System.Drawing.Rectangle -ArgumentList ([int]$CX), ([int]$CY), ([int]$CW), ([int]$CH)
$dr = New-Object System.Drawing.Rectangle -ArgumentList 0, 0, ([int]$CW), ([int]$CH)
$g.DrawImage($src, $dr, $sr, [System.Drawing.GraphicsUnit]::Pixel)
$g.Dispose()

$rect = New-Object System.Drawing.Rectangle 0, 0, $CW, $CH
$lp = $bmp.LockBits($rect, [System.Drawing.Imaging.ImageLockMode]::ReadOnly, $PF)
$st = $lp.Stride
$bb = New-Object byte[] ($st * $CH)
[System.Runtime.InteropServices.Marshal]::Copy($lp.Scan0, $bb, 0, $bb.Length)
$bmp.UnlockBits($lp)

# write 16-bit-per-channel raw so Node has headroom for the resample
$raw = New-Object byte[] ($CW * $CH * 6)
for ($y = 0; $y -lt $CH; $y++) {
  for ($x = 0; $x -lt $CW; $x++) {
    $s = $y * $st + $x * 4; $t = ($y * $CW + $x) * 6
    $raw[$t]   = $bb[$s+2]; $raw[$t+1] = $bb[$s+2]          # R (16-bit, duplicated)
    $raw[$t+2] = $bb[$s+1]; $raw[$t+3] = $bb[$s+1]          # G
    $raw[$t+4] = $bb[$s];   $raw[$t+5] = $bb[$s]            # B
  }
}
[System.IO.File]::WriteAllBytes("$OUT\crop16.raw", $raw)
$bmp.Dispose(); $src.Dispose()
"wrote crop16.raw ($($raw.Length) bytes) = ${CW}x${CH} x 3ch x 16bit"
