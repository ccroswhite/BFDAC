# Detached LTspice cosim runner.
# Usage: .\run_cosim.ps1 [-Cir <deckname>]
#   Launches LTspice -b on C:\Users\ccros\Documents\LTspice\<deckname>.cir,
#   logs the launch to C:\Users\ccros\Documents\LTspice\run_<deckname>.log,
#   and returns immediately. LTspice's own .log/.raw land next to the .cir.
param(
    [string]$Cir = "bfdac_cosimopa125c"
)
$lt = "C:\Users\ccros\Documents\LTspice"
$log = "$lt\run_$Cir.log"
"=== $Cir launch $(Get-Date) ===" | Out-File $log
$p = Start-Process -FilePath 'C:\Program Files\ADI\LTspice\LTspice.exe' `
     -ArgumentList '-b', "$lt\$Cir.cir" -WindowStyle Hidden -PassThru
"PID $($p.Id) started" | Out-File $log -Append
