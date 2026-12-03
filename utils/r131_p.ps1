# R131 (2026-11-30): noise + THD characterisation of FF -> cascode -> I/V across 20 Hz-20 kHz on the
# CURRENT hardware (Si1553CDL_N cascode/MR/pad MOSFETs via patch_casmos.py), gate-126 recipe otherwise
# (variant 125 LUT + cosim125c3jw3 kernel, DCOFF 0.5, MIDCODE 32.5, RG5 100, 45 C).
# Stage N: run 1 = static .noise spectra at NSEL 16/32/48/64 (gen_noise100).
# Stage A: run 2 screen = 16k THD gates at 1.125 / 4.875 / 10.125 / 19.875 kHz, -1 dBFS,
#          plus a Si1555DL_N control at 1.125 kHz (must reproduce 126s: HD2 -128.5 / HD3 -134.6).
# Stage B: TI OPA161x + d5 anchor at 19.5 kHz (8k) + Vth corners 0.6 / 1.5 V at 1.125 / 10.125 kHz.
#          Tiers 3-4 (level, IMD, rail tones, 94 / 23 Hz) held until the TI I/V verdict.
# Only processes launched here are waited on; their PIDs are appended to logs\r131_pids.txt.
# Usage: powershell -ExecutionPolicy Bypass -File utils\r131_p.ps1 [-Stage N|A|B] [-ReadOnly] [-Slots 2] [-After pid,pid]
param([string]$Stage = 'A', [switch]$ReadOnly, [int]$Slots = 2, [string]$After = '')
$root = Split-Path $PSScriptRoot -Parent
$lt = 'C:\Users\ccros\Documents\LTspice'
$lts = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$pidlog = "$root\logs\r131_pids.txt"
$V = '125'; $KERNEL = "cosim${V}c3jw3"; $LUT = "cosim${V}lut_inl.npy"
$script:mine = @()
$env:PYTHONPATH = "$root/analysis_archive"   # dpd_volt deps (ns_ef3_gen) moved there in 748b0ca

function Wait-Mine($n) {
    while (@($script:mine | Where-Object { -not $_.HasExited }).Count -ge $n) { Start-Sleep 20 }
}
function Launch($tag) {
    Wait-Mine $Slots
    Remove-Item "$lt\cosim${tag}_pavg.npy" -ErrorAction SilentlyContinue
    $p = Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim$tag.cir") -WindowStyle Hidden -PassThru
    $script:mine += $p
    Add-Content $pidlog "$tag $($p.Id) $((Get-Date).ToString('s'))"
    "  [$tag] launched PID $($p.Id) $((Get-Date).ToString('HH:mm'))"
}
function Build-Stream($tag, $bin, $M, $amp, $cas = 'Si1553CDL_N', $extra = @{}) {
    $env:BIN = "$bin"; $env:DSEED = '218'; $env:M = "$M"; $env:AMPDB = $amp; $env:KERNEL = $KERNEL
    $env:DCOFF = '0.5'; $env:MIDCODE = '32.5'
    foreach ($k in $extra.Keys) { Set-Item "Env:$k" $extra[$k] }
    python "$root\utils\dpd_volt.py" $LUT "cosim${tag}_code.npy" | Select-String 'saved' | ForEach-Object { "  [$tag] $($_.Line)" }
    $env:RG5 = '100'
    python "$root\utils\gen_cosim41.py" $tag | Out-Null
    python "$root\utils\patch_v80.py" $tag | Out-Null
    python "$root\utils\patch_temp.py" $tag 45 | Out-Null
    python "$root\utils\patch_passive.py" $tag $tag | Out-Null
    python "$root\utils\patch_p5.py" $tag $tag | Out-Null
    python "$root\utils\patch_drive.py" $tag | Out-Null
    if ($cas -eq 'Si1553CDL_N') { python "$root\utils\patch_casmos.py" $tag | ForEach-Object { "  [$tag] $_" } }
    foreach ($k in @('BIN', 'DSEED', 'M', 'AMPDB', 'KERNEL', 'RG5', 'DCOFF', 'MIDCODE') + @($extra.Keys)) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue }
}
function Noise-Env($nsel) {
    $env:CASMOS = 'Si1553CDL_N'; $env:PADMOS = '1'; $env:RG5 = '100'; $env:MIS = '0.001'
    $env:DUTY = '0.75'; $env:EROFF = '10e-9'; $env:NSEL = "$nsel"; $env:TAG = "n131_s$nsel"
}
function Clear-NoiseEnv { foreach ($k in 'CASMOS', 'PADMOS', 'RG5', 'MIS', 'DUTY', 'EROFF', 'NSEL', 'TAG') { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } }
function Read-Gate($tag, $M, $bin) {
    $o = python "$root\utils\rtz_fft39.py" $tag $M $bin 2>&1
    $i = ($o | Select-String 'fund amp').LineNumber | Select-Object -Last 1
    if ($i) { $o | Select-Object -Skip ($i - 1) | ForEach-Object { "    [$tag] $_" } }
    else { "    [$tag] NO RESULT"; $o | Select-Object -Last 5 }
}

$nsel = @(16, 32, 48, 64)
$gates = [ordered]@{ '131c' = @(3, 'Si1555DL_N'); '131a' = @(3, 'Si1553CDL_N'); '131b' = @(13, 'Si1553CDL_N');
                     '131d' = @(27, 'Si1553CDL_N'); '131e' = @(53, 'Si1553CDL_N') }

if ($Stage -eq 'N') {
    if (-not $ReadOnly) {
        "===== R131 stage N (run 1 noise) $((Get-Date).ToString('HH:mm')) ====="
        foreach ($s in $nsel) { Noise-Env $s; python "$root\utils\gen_noise100.py" | ForEach-Object { "  [n131_s$s] $_" }; Clear-NoiseEnv; Launch "n131_s$s" }
        Wait-Mine 1
    }
    "===== RESULTS run 1: static .noise (Si1553CDL_N, PADMOS 1, MIS 0.1 %, DUTY 0.75, EROFF 10 nV) ====="
    foreach ($s in $nsel) { Noise-Env $s; python "$root\utils\gen_noise100.py" parse 2>&1 | Select-Object -Last 6 | ForEach-Object { "  [NSEL $s] $_" }; Clear-NoiseEnv }
    "DONE $((Get-Date).ToString('HH:mm'))"
}
if ($Stage -eq 'A') {
    if (-not $ReadOnly) {
        "===== R131 stage A (behavioral THD screen) $((Get-Date).ToString('HH:mm')) ====="
        foreach ($g in $gates.Keys) { Build-Stream $g $gates[$g][0] 16384 '-1' $gates[$g][1]; Launch $g }
        Wait-Mine 1
    }
    "===== RESULTS run 2 screen: M 16384, -1 dBFS (bin = 375 Hz) ====="
    foreach ($g in $gates.Keys) { Read-Gate $g 16384 $gates[$g][0] }
    "DONE $((Get-Date).ToString('HH:mm'))"
}
if ($Stage -eq 'B') {
    foreach ($w in ($After -split ',' | Where-Object { $_ })) { while (Get-Process -Id ([int]$w) -ErrorAction SilentlyContinue) { Start-Sleep 30 } }
    "===== R131 stage B $((Get-Date).ToString('HH:mm')) ====="
    $jobs = @(
        @('131w', 26, 8192, '-1', @{}, 'ti'),                           # TI anchor 19.5 kHz, 8k (bin 750 Hz)
        @('131v6a', 3, 16384, '-1', @{ VTO = '0.6'; SAVEBIAS = '1' }, ''),
        @('131v6d', 27, 16384, '-1', @{ VTO = '0.6'; SAVEBIAS = '1' }, ''),
        @('131v15a', 3, 16384, '-1', @{ VTO = '1.5'; SAVEBIAS = '1' }, ''),
        @('131v15d', 27, 16384, '-1', @{ VTO = '1.5'; SAVEBIAS = '1' }, '')
    )
    # HELD (tiers 3-4, pending I/V verdict): @('131p2', 3, 16384, '-20', @{}, ''), @('131p6', 3, 16384, '-60', @{}, ''), @('131p0', 3, 16384, '-200', @{}, ''),
    # HELD (tiers 3-4, pending I/V verdict): @('131q2', 27, 16384, '-20', @{}, ''), @('131q6', 27, 16384, '-60', @{}, ''), @('131q0', 27, 16384, '-200', @{}, ''),
    # HELD (tiers 3-4, pending I/V verdict): @('131i', 202, 65536, '-1', @{ BIN2 = '213' }, ''),            # IMD 18937.5 + 19968.75 Hz, -7 dBFS each
    # HELD (tiers 3-4, pending I/V verdict): @('131r0', 16, 65536, '-1', @{}, ''),                           # rail-injection reference, 1.5 kHz
    # HELD (tiers 3-4, pending I/V verdict): @('131rv', 16, 65536, '-1', @{}, 'vref'), @('131re', 16, 65536, '-1', @{}, 've1'),
    # HELD (tiers 3-4, pending I/V verdict): @('131rf', 16, 65536, '-1', @{}, 'v33ff'), @('131rn', 16, 65536, '-1', @{}, 'vee15'),
    # HELD (tiers 3-4, pending I/V verdict): @('131f', 1, 65536, '-1', @{}, ''),                             # 93.75 Hz
    # HELD (tiers 3-4, pending I/V verdict): @('131z', 1, 262144, '-1', @{}, '')                             # 23.4375 Hz
    foreach ($j in $jobs) {
        $tag = $j[0]
        Build-Stream $tag $j[1] $j[2] $j[3] 'Si1553CDL_N' $j[4]
        if ($j[5] -eq 'ti') { python "$root\utils\patch_opa_d5.py" $tag | ForEach-Object { "  [$tag] $_" } }
        elseif ($j[5]) { $env:RAIL = $j[5]; python "$root\utils\patch_rail.py" $tag | ForEach-Object { "  [$tag] $_" }; Remove-Item Env:RAIL }
        Launch $tag
    }
    Wait-Mine 1
    "DONE $((Get-Date).ToString('HH:mm'))"
}
