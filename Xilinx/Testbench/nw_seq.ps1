$dir = "C:\Users\ccros\src\BFDAC\Xilinx\Testbench"
Set-Location $dir
powershell -NoProfile -ExecutionPolicy Bypass -File run_noise_waterfall.ps1 | Out-Null
foreach ($f in Get-ChildItem nw_*.txt) { Move-Item $f.FullName ($f.Name -replace '^nw_','nw_tone_') -Force }
"=== tone done, files renamed $(Get-Date) ===" | Out-File nw_seq.log -Append
powershell -NoProfile -ExecutionPolicy Bypass -File run_noise_waterfall.ps1 -Silence | Out-Null
foreach ($f in Get-ChildItem nw_*.txt) { Move-Item $f.FullName ($f.Name -replace '^nw_','nw_sil_') -Force }
"=== silence done, files renamed $(Get-Date) ===" | Out-File nw_seq.log -Append
