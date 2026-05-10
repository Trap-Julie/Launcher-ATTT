@echo off
setlocal

cd /d "%~dp0"

set "LOCAL_PYTHON=%~dp0runtime\python\python.exe"
set "BOOTSTRAP=%~dp0bootstrap_python.ps1"
set "LAUNCHER=%~dp0launcher.py"

if not exist "%LAUNCHER%" (
    echo launcher.py est introuvable dans ce dossier.
    pause
    exit /b 1
)

if not exist "%LOCAL_PYTHON%" (
    echo Python portable introuvable. Preparation du runtime local...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%BOOTSTRAP%"
    if errorlevel 1 (
        echo.
        echo Impossible de preparer Python portable automatiquement.
        echo Verifiez votre connexion internet, puis relancez ce fichier.
        echo Vous pouvez aussi installer Python depuis https://www.python.org/downloads/windows/
        pause
        exit /b 1
    )
)

"%LOCAL_PYTHON%" "%LAUNCHER%"
if errorlevel 1 (
    echo.
    echo Le launcher s'est termine avec une erreur.
    pause
)

endlocal
