# run_kernel_ti.ps1 — 2026-12-03: memory-kernel re-identification on the
# TI OPA161x plant (d5 pi-filter, symmetric R_off 124.75, .temp 45).
# R114 protocol on variant "ti":
#   records  tia..tif (BINs 37/37/17/11/5/27, seeds 311-316, static
#            cosim131lutTI only -> dpd_study) + tit two-tone 51/53 seed 317
#            (-3 dBFS, 125c3jw3 kernel stimulus, same as September recipe)
#   fit      volterra_id2 VREC=ti NUALL CUBIC RIDGE 1e8 -> cosimtic3j
#            inject_scan STATFIT=3 -> cosimtic3jw3
#   gate     131gkt (kernel+LUT both TI-identified), M 65536 code clipped to
#            8192 for comparability with 131gb/gt/gsct
# Records are TI-patched IN PLACE (same tag) so VREC=ti record discovery works.
# Usage: powershell -ExecutionPolicy Bypass -File utils\run_kernel_ti.ps1
param([switch]$SkipRecords)
$root = Split-Path $PSScriptRoot -Parent
$lt = 'C:\Users\ccros\Documents\LTspice'
$lts = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$pidlog = "$root\logs\r131_pids.txt"
$env:PYTHONPATH = "$root\analysis_archive"
$LUT = 'cosim131lutTI_inl.npy'

function Wait-Slot($n = 3) {
    while ((Get-Process | Where-Object { $_.Name -like 'LTspice*' }).Count -ge $n) { Start-Sleep 60 }
}
function Launch($tag) {
    Remove-Item "$lt\cosim${tag}_pavg.npy" -ErrorAction SilentlyContinue
    Wait-Slot
    $p = Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim$tag.cir") -WindowStyle Hidden -PassThru
    Add-Content $pidlog "$tag $($p.Id) $((Get-Date).ToString('s'))"
    "  [$tag] launched PID $($p.Id) $((Get-Date).ToString('HH:mm'))"
}
function Build-Stream($tag, $bin, $seed, $kernel, $M = 16384, $amp = "-1", $bin2 = 0) {
    $env:BIN = "$bin"; $env:DSEED = "$seed"; $env:M = "$M"; $env:AMPDB = $amp
    if ($bin2) { $env:BIN2 = "$bin2" }
    if ($kernel) {
        $env:KERNEL = $kernel
        python "$root\utils\dpd_volt.py" $LUT "cosim${tag}_code.npy" | Select-String 'saved' | ForEach-Object { "  [$tag] $($_.Line)" }
    } else {
        python "$root\utils\dpd_study.py" $LUT "cosim${tag}_code.npy" 2>$null | Select-String 'saved' | ForEach-Object { "  [$tag] $($_.Line)" }
    }
    $env:RG5 = '100'
    python "$root\utils\gen_cosim41.py" $tag | Out-Null
    python "$root\utils\patch_v80.py" $tag | Out-Null
    python "$root\utils\patch_temp.py" $tag 45 | Out-Null
    python "$root\utils\patch_passive.py" $tag $tag | Out-Null
    python "$root\utils\patch_p5.py" $tag $tag | Out-Null
    python "$root\utils\patch_drive.py" $tag | Out-Null
    $env:VTO = '1.0'
    python "$root\utils\patch_casmos.py" $tag | ForEach-Object { "  [$tag] $_" }
    python "$root\utils\patch_opa_ti.py" $tag | Out-Null
    # TI patch IN PLACE: <tag>t.cir -> <tag>.cir (keeps VREC record names clean)
    Move-Item "$lt\bfdac_cosim${tag}t.cir" "$lt\bfdac_cosim$tag.cir" -Force
    foreach ($k in @('BIN', 'DSEED', 'M', 'AMPDB', 'BIN2', 'KERNEL', 'RG5', 'VTO')) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
}

"===== KERNEL-TI: re-ID on the TI plant $((Get-Date).ToString('yyyy-MM-dd HH:mm')) driver PID $PID ====="
Add-Content $pidlog "kernel_ti_driver $PID $((Get-Date).ToString('s'))"

if (-not $SkipRecords) {
    "===== records tia..tif + tit ====="
    $bins = @(37, 37, 17, 11, 5, 27)
    for ($k = 0; $k -lt 6; $k++) {
        $tag = "ti$('abcdef'[$k])"
        Build-Stream $tag $bins[$k] (311 + $k) $null
        Launch $tag
    }
    Build-Stream "tit" 51 317 'cosim125c3jw3' 16384 "-3" 53
    Launch "tit"
    Wait-Slot 1
}

"===== record signatures ====="
foreach ($t in @('tia','tib','tic','tid','tie','tif')) {
    $b = @{ 'tia'=37; 'tib'=37; 'tic'=17; 'tid'=11; 'tie'=5; 'tif'=27 }[$t]
    $o = python "$root\utils\rtz_fft39.py" $t 16384 $b 2>&1
    $i = ($o | Select-String 'fund amp').LineNumber | Select-Object -Last 1
    if ($i) { $o | Select-Object -Skip ($i - 1) | Select-String 'HD' | Select-Object -First 2 | ForEach-Object { "    [$t] $($_.Line.Trim())" } }
    else { "    [$t] NO RESULT - abort"; $o | Select-Object -Last 3; exit 1 }
}
python "$root\utils\imd_read.py" tit 16384 51 53 2>&1 | Select-String 'analog' | Select-Object -First 4 | ForEach-Object { "    [tit] $($_.Line.Trim())" }

"===== FIT: volterra_id2 VREC=ti NUALL CUBIC RIDGE 1e8 ====="
$env:VREC = 'ti'; $env:NUALL = '1'; $env:CUBIC = '1'; $env:RIDGE = '1e8'
python "$root\utils\volterra_id2.py" 2>$null | Select-String 'records|hold|dyn-action|saved' | ForEach-Object { "  [fit] $($_.Line)" }
Remove-Item Env:VREC, Env:NUALL, Env:CUBIC, Env:RIDGE
$env:STATFIT = '3'
python "$root\utils\inject_scan.py" $LUT cosimtic3j 2>&1 | Select-Object -Last 12 | ForEach-Object { "  [inject] $_" }
Remove-Item Env:STATFIT
if (-not (Test-Path "$lt\cosimtic3jw3_Q.npy")) { "  kernel build FAILED - abort"; exit 1 }

"===== verification gate 131gkt (TI LUT + TI kernel) ====="
$env:BIN = '11'; $env:DSEED = '222'; $env:M = '65536'; $env:AMPDB = '-1'
$env:DCOFF = '0.5'; $env:MIDCODE = '32.5'; $env:KERNEL = 'cosimtic3jw3'
python "$root\utils\dpd_volt.py" $LUT cosim131gk_code.npy | Select-String 'saved' | ForEach-Object { "  [131gk] $($_.Line)" }
$env:RG5 = '100'
python "$root\utils\gen_cosim41.py" 131gk | Out-Null
python "$root\utils\patch_v80.py" 131gk | Out-Null
python "$root\utils\patch_temp.py" 131gk 45 | Out-Null
python "$root\utils\patch_passive.py" 131gk 131gk | Out-Null
python "$root\utils\patch_p5.py" 131gk 131gk | Out-Null
python "$root\utils\patch_drive.py" 131gk | Out-Null
$env:VTO = '1.0'
python "$root\utils\patch_casmos.py" 131gk | ForEach-Object { "  [131gk] $_" }
python "$root\utils\patch_opa_ti.py" 131gk | Out-Null
foreach ($k in @('BIN','DSEED','M','AMPDB','DCOFF','MIDCODE','KERNEL','RG5','VTO')) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
python -c "import re; LT=r'$lt'; s=open(LT+r'\bfdac_cosim131gkt.cir').read(); s=re.sub(r'^\.tran (\S+) \S+ 0', lambda m: '.tran '+m.group(1)+' %.6fu 0' % (8192*162.7604e-9*1e6), s, count=1, flags=re.M); open(LT+r'\bfdac_cosim131gkt.cir','w').write(s)"
Copy-Item "$lt\cosim131gk_code.npy" "$lt\cosim131gkt_code.npy" -Force
Launch "131gkt"
Wait-Slot 1
"===== readout: 131gkt (LUT+kernel both TI) vs 131gsct HD2 -107.7 (LUT only) ====="
$o = python "$root\utils\rtz_fft39.py" 131gkt 8192 1.375 2>&1
$i = ($o | Select-String 'ANALOG').LineNumber | Select-Object -Last 1
if ($i) { $o | Select-Object -Skip ($i - 1) } else { $o | Select-Object -Last 5 }
"DONE $((Get-Date).ToString('HH:mm'))"
