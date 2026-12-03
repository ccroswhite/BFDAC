# R131b (2026-12-01): re-identify the static predistortion LUT on the CURRENT
# behavioral plant (125 plant + Si1553CDL_N cascode/MR/pad MOSFETs, Vto 1.0),
# then run the D1 gate (-1 dBFS 1.125 kHz, M 65536) with it.
#   A  4 independent LUT chops 54lut{,2,3,4}_t45p131 (seeds 44..47), same recipe
#      as the 125lut (reorder_lut from 54lut_t45p107 + patch_drive) + patch_casmos
#      -> rtz_inl_full -> 4-chop mean cosim131lut_inl.npy
#   B  gate 131g = gate 126/130 stream (BIN 11, DSEED 222, DCOFF 0.5, MIDCODE 32.5,
#      kernel 125c3jw3) with cosim131lut_inl.npy on the Si1553CDL plant -> rtz_fft39
#      (126 on the old plant: HD2 -128.3 HD3 -135.1 HD4 -131.7 HD5 -133.8 HD6 -128.2 HD7 -140.7 HD8 -152.4)
# PID safety: waits only on its own Process objects; every PID -> logs\r131_pids.txt.
# Usage: powershell -ExecutionPolicy Bypass -File utils\r131b_p.ps1
param([int[]]$Attach = @())   # -Attach pid,...: chops already running under these own PIDs; verify and wait
$root = Split-Path $PSScriptRoot -Parent
$lt = 'C:\Users\ccros\Documents\LTspice'
$lts = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$pidlog = "$root\logs\r131_pids.txt"
$env:PYTHONPATH = "$root/analysis_archive"
$KERNEL = 'cosim125c3jw3'
$chops = @('', '2', '3', '4')

function Launch($tag) {
    Remove-Item "$lt\cosim${tag}_pavg.npy" -ErrorAction SilentlyContinue
    $p = Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim$tag.cir") -WindowStyle Hidden -PassThru
    Add-Content $pidlog "$tag $($p.Id) $((Get-Date).ToString('s'))"
    Write-Host "  [$tag] launched PID $($p.Id) $((Get-Date).ToString('HH:mm'))"
    return $p
}

"===== R131b $((Get-Date).ToString('yyyy-MM-dd HH:mm')) driver PID $PID ====="
Add-Content $pidlog "r131b_driver $PID $((Get-Date).ToString('s'))"

"===== A: 4 LUT chops on the Si1553CDL plant ====="
$procs = @()
if ($Attach.Count) {
    foreach ($id in $Attach) {
        $c = (Get-CimInstance Win32_Process -Filter "ProcessId=$id").CommandLine
        if ($c -and $c -match '54lut\d*_t45p131\.cir') { $procs += Get-Process -Id $id; "  attached own PID $id" }
        else { "  PID $id not an R131b chop (or finished) - not waited on" }
    }
} else {
foreach ($n in $chops) {
    $t = "54lut${n}_t45p131"
    python "$root\utils\reorder_lut.py" 54lut_t45p107 $t
    python "$root\utils\patch_drive.py" $t | Out-Null
    $env:VTO = '1.0'
    python "$root\utils\patch_casmos.py" $t | ForEach-Object { "  [$t] $_" }
    Remove-Item Env:VTO
    if (-not (Select-String -Path "$lt\bfdac_cosim$t.cir" -Pattern 'Si1553CDL_N' -Quiet)) { "  [$t] patch_casmos FAILED - abort"; exit 1 }
    $procs += Launch $t
}
}
foreach ($p in $procs) { $p.WaitForExit() }
"  chops done $((Get-Date).ToString('HH:mm'))"
foreach ($n in $chops) {
    python "$root\utils\rtz_inl_full.py" "cosim54lut${n}_t45p131" | Select-Object -First 2 | ForEach-Object { "  [lut$n] $_" }
}
python -c "import numpy as np; LT=r'$lt'; S=('','2','3','4'); A=np.array([np.load(LT+r'\cosim54lut%s_t45p131_inl.npy' % s) for s in S]); m=A.mean(0); np.save(LT+r'\cosim131lut_inl.npy', m); o=np.load(LT+r'\cosim125lut_inl.npy'); x=np.arange(1,65)-32.5; print('  [131lut] per-chop rms dev %.2f ppm, max|INL| %.2f ppm; vs old 125lut: rms diff %.2f ppm, bow a2 %.5f vs %.5f ppm/cell^2' % (np.sqrt(((A-m)**2).mean()), np.abs(m).max(), np.std(m-o), np.polyfit(x,m,4)[2], np.polyfit(x,o,4)[2]))"
if (-not (Test-Path "$lt\cosim131lut_inl.npy")) { "  LUT build FAILED - abort"; exit 1 }

"===== B: gate 131g (D1, -1 dBFS 1.125 kHz, M 65536) with cosim131lut ====="
$tag = '131g'
$env:BIN = '11'; $env:DSEED = '222'; $env:M = '65536'; $env:AMPDB = '-1'; $env:KERNEL = $KERNEL
$env:DCOFF = '0.5'; $env:MIDCODE = '32.5'
python "$root\utils\dpd_volt.py" cosim131lut_inl.npy "cosim${tag}_code.npy" | Select-String 'saved' | ForEach-Object { "  [$tag] $($_.Line)" }
$env:RG5 = '100'
python "$root\utils\gen_cosim41.py" $tag | Out-Null
python "$root\utils\patch_v80.py" $tag | Out-Null
python "$root\utils\patch_temp.py" $tag 45 | Out-Null
python "$root\utils\patch_passive.py" $tag $tag | Out-Null
python "$root\utils\patch_p5.py" $tag $tag | Out-Null
python "$root\utils\patch_drive.py" $tag | Out-Null
$env:VTO = '1.0'
python "$root\utils\patch_casmos.py" $tag | ForEach-Object { "  [$tag] $_" }
foreach ($k in @('BIN', 'DSEED', 'M', 'AMPDB', 'KERNEL', 'RG5', 'DCOFF', 'MIDCODE', 'VTO')) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
$g = Launch $tag
$g.WaitForExit()
"===== B readout: gate 131g (126 old plant: HD2 -128.3 HD3 -135.1 HD4 -131.7 HD5 -133.8 HD6 -128.2 HD7 -140.7 HD8 -152.4) ====="
$o = python "$root\utils\rtz_fft39.py" $tag 65536 11 2>&1
$i = ($o | Select-String 'IDEAL').LineNumber
$o | Select-Object -Skip ($i - 1)
"DONE $((Get-Date).ToString('HH:mm'))"
