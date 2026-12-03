# run_mc131g.ps1 — 2026-12-02 analog Monte-Carlo THD campaign.
# 12 combined-mismatch draws of the re-identified-LUT tone gate (131g stream,
# clipped to M 8192 ~= 1.33 ms) + one same-length nominal baseline 131gb.
# Each run ~= 2.6 h; 3 concurrent -> ~11 h total.
# The sel*/nsch PWL vectors are shared from pwl131g (DPD identified on the
# NOMINAL plant) so every mc run measures calibration-tracking error +
# mismatch folding = the realistic split-plant condition.
# Usage: powershell -ExecutionPolicy Bypass -File utils\run_mc131g.ps1 [-ReadOnly]
param([switch]$ReadOnly)
$root = Split-Path $PSScriptRoot -Parent
$lt = 'C:\Users\ccros\Documents\LTspice'
$lts = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$M = 8192; $BIN = 1.375
$tags = @('131gb') + @(1..12 | ForEach-Object { '131gmc{0:d2}' -f $_ })

function Wait-Slot($n = 3) {
    while ((Get-Process | Where-Object { $_.Name -like 'LTspice*' }).Count -ge $n) { Start-Sleep 60 }
}
if (-not $ReadOnly) {
    "===== MC131g: nominal + 12 MC draws (M $M, BIN $BIN) $((Get-Date).ToString('yyyy-MM-dd HH:mm')) ====="
    foreach ($t in $tags) {
        Remove-Item "$lt\cosim${t}_pavg.npy" -ErrorAction SilentlyContinue
        Wait-Slot
        Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim$t.cir") -WindowStyle Hidden
        "  [$t] launched $((Get-Date).ToString('HH:mm'))"
    }
    Wait-Slot 1
    "===== all runs complete $((Get-Date).ToString('HH:mm')) ====="
}
"===== RESULTS (M $M, BIN $BIN) ====="
foreach ($t in $tags) {
    $o = python "$root\utils\rtz_fft39.py" $t $M $BIN 2>&1
    $i = ($o | Select-String 'ANALOG diffout').LineNumber | Select-Object -Last 1
    if ($i) { $o | Select-Object -Skip ($i - 1) | Select-String 'HD|fund|floor' | ForEach-Object { "    [$t] $($_.Line.Trim())" } }
    else { "    [$t] NO RESULT"; $o | Select-Object -Last 3 }
}
"DONE $((Get-Date).ToString('HH:mm'))"
