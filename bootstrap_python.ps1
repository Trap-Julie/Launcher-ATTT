param(
    [string]$Version = "3.12.10"
)

$ErrorActionPreference = "Stop"

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RuntimeDir = Join-Path $ProjectDir "runtime"
$PythonDir = Join-Path $RuntimeDir "python"
$PythonExe = Join-Path $PythonDir "python.exe"
$DownloadDir = Join-Path $RuntimeDir "downloads"

function Test-LauncherPython {
    param([string]$Executable)

    if (-not (Test-Path $Executable)) {
        return $false
    }

    try {
        & $Executable -c "import tkinter" 1> $null 2> $null
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

if (Test-LauncherPython $PythonExe) {
    Write-Host "Python portable avec Tkinter deja present: $PythonExe"
    exit 0
}

if (Test-Path $PythonDir) {
    Write-Host "Runtime Python incomplet detecte. Remplacement..."
    Remove-Item $PythonDir -Recurse -Force
}

$machineArch = $env:PROCESSOR_ARCHITEW6432
if ([string]::IsNullOrWhiteSpace($machineArch)) {
    $machineArch = $env:PROCESSOR_ARCHITECTURE
}

switch -Regex ($machineArch) {
    "ARM64" { $packageArch = "arm64"; break }
    "AMD64|IA64" { $packageArch = "amd64"; break }
    default { $packageArch = "win32" }
}

$PackageName = "python-$Version-$packageArch.zip"
$Url = "https://www.python.org/ftp/python/$Version/$PackageName"
$ZipPath = Join-Path $DownloadDir $PackageName

Write-Host "Telechargement de Python portable complet $Version ($packageArch)..."
Write-Host $Url

New-Item -ItemType Directory -Force -Path $DownloadDir | Out-Null
New-Item -ItemType Directory -Force -Path $PythonDir | Out-Null

[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $Url -OutFile $ZipPath -UseBasicParsing

Write-Host "Extraction..."
Expand-Archive -Path $ZipPath -DestinationPath $PythonDir -Force

if (-not (Test-Path $PythonExe)) {
    throw "python.exe introuvable apres extraction dans $PythonDir"
}

if (-not (Test-LauncherPython $PythonExe)) {
    throw "Le Python portable installe ne contient pas Tkinter."
}

Remove-Item $ZipPath -Force
Write-Host "Python portable avec Tkinter pret: $PythonExe"
