# Detached ~20 kHz (-1 dBFS) capture: tb_nw_20k (K_CYC=213/512 -> 19968.75 Hz),
# N_CAP=8192 pace words (SHORT). Writes n20k_*.txt in this dir for
# demout_to_pwl.py -pref n20k_ -> pwl131h / cosim131h_code.npy.
$env:PATH = "C:\AMDDesignTools\2026.1\Vivado\bin;" + $env:PATH
$dir = "C:\Users\ccros\src\BFDAC\Xilinx\Testbench"
$rtl = Split-Path $dir -Parent
$tb  = "tb_nw_20k"
$log = "$dir\${tb}.log"
Set-Location $dir

function Invoke-Stage($name, $exe, $argList) {
    "=== $name start $(Get-Date) ===" | Out-File $log -Append
    $out = "$dir\${tb}_$name.out"
    $err = "$dir\${tb}_$name.err"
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
if ($rc -eq 0) { $rc = Invoke-Stage "xelab" "xelab.bat" @($tb, "glbl", "-L", "unisims_ver", "-s", "${tb}_snap") }
if ($rc -eq 0) {
    $rc = Invoke-Stage "xsim" "xsim.bat" @("${tb}_snap", '-runall', '-testplusarg', 'SHORT', '-testplusarg', '"DRIVE=0.891"')
}
"=== run end rc=$rc $(Get-Date) ===" | Out-File $log -Append
exit $rc
