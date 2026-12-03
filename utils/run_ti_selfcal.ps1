# run_ti_selfcal.ps1 — 2026-12-03 DPD split-plant / TI self-cal continuation.
# Waits for the 4 TI-plant LUT chops (54lut{,2,3,4}_t45p131t) to finish,
# builds cosim131lutTI_inl.npy, regenerates the 131g gate stream with it,
# patches the TI OPA161x model in, runs the gate, scores it.
# The comparison: 131gt = behavioral-LUT on TI plant (HD2 -94.0, stale cal)
#              vs 131gsct = TI-LUT on TI plant (fresh on-board cal).
# Usage: powershell -ExecutionPolicy Bypass -File utils\run_ti_selfcal.ps1
$root = Split-Path $PSScriptRoot -Parent
$lt = 'C:\Users\ccros\Documents\LTspice'
$lts = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$pidlog = "$root\logs\r131_pids.txt"
$env:PYTHONPATH = "$root\analysis_archive"
$chops = @('54lut_t45p131t', '54lut2_t45p131t', '54lut3_t45p131t', '54lut4_t45p131t')

"===== TI self-cal driver $((Get-Date).ToString('yyyy-MM-dd HH:mm')) PID $PID ====="
Add-Content $pidlog "ti_selfcal_driver $PID $((Get-Date).ToString('s'))"

"  waiting for chops..."
foreach ($t in $chops) {
    while (-not (Select-String -Path "$lt\bfdac_cosim$t.log" -Pattern 'Total elapsed' -Quiet)) { Start-Sleep 60 }
    "  [$t] done $((Get-Date).ToString('HH:mm'))"
}

"===== build cosim131lutTI_inl.npy ====="
foreach ($t in $chops) {
    python "$root\utils\rtz_inl_full.py" "cosim$t" | Select-Object -First 2 | ForEach-Object { "  [$t] $_" }
}
python -c "import numpy as np; LT=r'$lt'; A=np.array([np.load(LT+rf'\cosim{s}_inl.npy') for s in ('54lut_t45p131t','54lut2_t45p131t','54lut3_t45p131t','54lut4_t45p131t')]); m=A.mean(0); np.save(LT+r'\cosim131lutTI_inl.npy', m); o=np.load(LT+r'\cosim131lut_inl.npy'); x=np.arange(1,65)-32.5; print('  [131lutTI] per-chop rms dev %.2f ppm, max|INL| %.2f ppm; vs behavioral 131lut: rms diff %.2f ppm, bow a2 %.5f vs %.5f ppm/cell^2' % (np.sqrt(((A-m)**2).mean()), np.abs(m).max(), np.std(m-o), np.polyfit(x,m,4)[2], np.polyfit(x,o,4)[2]))"
if (-not (Test-Path "$lt\cosim131lutTI_inl.npy")) { "  LUT build FAILED - abort"; exit 1 }

"===== gate stream 131gsc with TI-identified LUT ====="
$env:BIN = '11'; $env:DSEED = '222'; $env:M = '65536'; $env:AMPDB = '-1'; $env:KERNEL = 'cosim125c3jw3'
$env:DCOFF = '0.5'; $env:MIDCODE = '32.5'
python "$root\utils\dpd_volt.py" cosim131lutTI_inl.npy cosim131gsc_code.npy | Select-String 'saved' | ForEach-Object { "  [131gsc] $($_.Line)" }
$env:RG5 = '100'
python "$root\utils\gen_cosim41.py" 131gsc | Out-Null
python "$root\utils\patch_v80.py" 131gsc | Out-Null
python "$root\utils\patch_temp.py" 131gsc 45 | Out-Null
python "$root\utils\patch_passive.py" 131gsc 131gsc | Out-Null
python "$root\utils\patch_p5.py" 131gsc 131gsc | Out-Null
python "$root\utils\patch_drive.py" 131gsc | Out-Null
$env:VTO = '1.0'
python "$root\utils\patch_casmos.py" 131gsc | ForEach-Object { "  [131gsc] $_" }
foreach ($k in @('BIN', 'DSEED', 'M', 'AMPDB', 'KERNEL', 'RG5', 'DCOFF', 'MIDCODE', 'VTO')) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
python "$root\utils\patch_opa_ti.py" 131gsc
# clip to M 8192 for comparability with 131gb / 131gt / mc baselines
python -c "import re; LT=r'$lt'; s=open(LT+r'\bfdac_cosim131gsct.cir').read(); s=re.sub(r'^\.tran (\S+) \S+ 0', lambda m: '.tran '+m.group(1)+' %.6fu 0' % (8192*162.7604e-9*1e6), s, count=1, flags=re.M); open(LT+r'\bfdac_cosim131gsct.cir','w').write(s)"
Copy-Item "$lt\cosim131gsc_code.npy" "$lt\cosim131gsct_code.npy" -Force

"  [131gsct] launching $((Get-Date).ToString('HH:mm'))"
$p = Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim131gsct.cir") -WindowStyle Hidden -PassThru
Add-Content $pidlog "131gsct $($p.Id) $((Get-Date).ToString('s'))"
$p.WaitForExit()
"===== readout: 131gsct (TI self-cal) vs 131gt -94.0 stale-cal HD2 ====="
$o = python "$root\utils\rtz_fft39.py" 131gsct 8192 1.375 2>&1
$i = ($o | Select-String 'ANALOG').LineNumber | Select-Object -Last 1
if ($i) { $o | Select-Object -Skip ($i - 1) } else { $o | Select-Object -Last 5 }
"DONE $((Get-Date).ToString('HH:mm'))"
