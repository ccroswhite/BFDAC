# Detached noise-waterfall runner.
# Usage: .\run_noise_waterfall.ps1 [-Short] [-Silence]
#   Compiles tb_noise_waterfall once per invocation (all RTL except MIG),
#   then runs xsim with the requested plusargs. Captures land in the
#   Testbench dir as nw_*.txt; analysis: utils/noise_waterfall.py.
param(
    [switch]$Short,     # +SHORT: N_CAP=8192 smoke run
    [switch]$Silence    # +SILENCE: u=0 idle capture (TPDF dither stays live)
)
$env:PATH = "C:\AMDDesignTools\2026.1\Vivado\bin;" + $env:PATH
$dir = "C:\Users\ccros\src\BFDAC\Xilinx\Testbench"
$rtl = Split-Path $dir -Parent
$tb  = "tb_noise_waterfall"
$tag = "tone"
if ($Short)   { $tag = "short" }
if ($Silence) { $tag = "silence" }
$log = "$dir\${tb}_${tag}.log"
Set-Location $dir

function Invoke-Stage($name, $exe, $argList) {
    "=== $name start $(Get-Date) ===" | Out-File $log -Append
    $out = "$dir\${tb}_${tag}_$name.out"
    $err = "$dir\${tb}_${tag}_$name.err"
    $p = Start-Process -FilePath "C:\AMDDesignTools\2026.1\Vivado\bin\$exe" `
         -ArgumentList $argList -Wait -PassThru -NoNewWindow `
         -WorkingDirectory $dir -RedirectStandardOutput $out -RedirectStandardError $err
    Get-Content $out | Out-File $log -Append
    Get-Content $err | Out-File $log -Append
    "=== $name exit code $($p.ExitCode) $(Get-Date) ===" | Out-File $log -Append
    return $p.ExitCode
}

$sources = Get-ChildItem "$rtl\*.sv" |
    Where-Object Name -ne "dac_ddr4_if_mig.sv" |
    ForEach-Object { '"' + $_.FullName + '"' }
$glbl = "C:\AMDDesignTools\2026.1\Vivado\data\verilog\src\glbl.v"

$rc = Invoke-Stage "xvlog" "xvlog.bat" (@("-sv", "-i", "`"$rtl`"", "-d", "SIM") +
        $sources + @("`"$dir\$tb.sv`"", "`"$glbl`""))
if ($rc -eq 0) { $rc = Invoke-Stage "xelab" "xelab.bat" @($tb, "glbl", "-L", "unisims_ver", "-s", "${tb}_${tag}_snap") }
if ($rc -eq 0) {
    $a = @("${tb}_${tag}_snap", '-runall')
    if ($Short)   { $a += @('-testplusarg', 'SHORT') }
    if ($Silence) { $a += @('-testplusarg', 'SILENCE') }
    $rc = Invoke-Stage "xsim" "xsim.bat" $a
}
"=== run end rc=$rc $(Get-Date) ===" | Out-File $log -Append
exit $rc
