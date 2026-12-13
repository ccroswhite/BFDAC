# run_133t_chunks.ps1 — run bfdac_cosim133t00..15 through LTspice, max 2
# concurrent instances (CPU contention guard per user ruling).
# Each chunk = 8192 pace periods (~1.333 ms); raw lands beside the deck.
$lt   = 'C:\Users\ccros\Documents\LTspice'
$lts  = 'C:\Program Files\ADI\LTspice\LTspice.exe'
$log  = "$lt\run_133t_chunks.log"
$MAXP = 2

"start $(Get-Date -Format o)" | Out-File $log
for ($i = 0; $i -lt 16; $i++) {
    $t = '133t{0:d2}' -f $i
    while ((Get-Process | Where-Object { $_.Name -like 'LTspice*' }).Count -ge $MAXP) { Start-Sleep 30 }
    if (Test-Path "$lt\bfdac_cosim$t.raw") { "skip $t (raw exists)" | Out-File $log -Append; continue }
    Start-Process $lts -ArgumentList @('-b', "$lt\bfdac_cosim$t.cir") -WindowStyle Hidden
    "launch $t $(Get-Date -Format o)" | Out-File $log -Append
    Start-Sleep 10
}
while ((Get-Process | Where-Object { $_.Name -like 'LTspice*' }).Count -gt 0) { Start-Sleep 30 }
"all done $(Get-Date -Format o)" | Out-File $log -Append
