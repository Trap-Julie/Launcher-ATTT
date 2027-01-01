$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$compiler = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
foreach ($name in @("ATTT Modloader.exe","ATTT Map Planner.exe")) {
    $out = Join-Path $root $name
    & $compiler /nologo /target:winexe /reference:System.Windows.Forms.dll "/out:$out" (Join-Path $PSScriptRoot 'Start.cs')
    if ($LASTEXITCODE -ne 0) {throw 'Compilation impossible'}
}
