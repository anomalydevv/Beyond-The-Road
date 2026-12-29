@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "BOOT=python"
python -c "import sys; assert (3,10) <= sys.version_info[:2] <= (3,14) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 set "BOOT=py -3"
%BOOT% -c "import sys; assert (3,10) <= sys.version_info[:2] <= (3,14) and sys.maxsize>2**32" >nul 2>&1
if errorlevel 1 goto :missing
set "RUNTIME=%LOCALAPPDATA%\Dustbound\py-env"
if not exist "%RUNTIME%\Scripts\python.exe" (
    echo Dustbound icin yerel Python ortami hazirlaniyor...
    %BOOT% -m venv "%RUNTIME%"
    if errorlevel 1 goto :error
)
"%RUNTIME%\Scripts\python.exe" -c "import importlib.metadata as m; assert m.version('raylib')=='6.2.0.0'; import pyray" >nul 2>&1
if errorlevel 1 (
    "%RUNTIME%\Scripts\python.exe" -m pip install --disable-pip-version-check --no-index --find-links wheels -r requirements.txt
    if errorlevel 1 goto :error
)
if /i "%~1"=="--test" (
    "%RUNTIME%\Scripts\python.exe" -m tools.acceptance
    if errorlevel 1 exit /b 1
    exit /b 0
)
set "MODE="
if /i "%~1"=="--offline" set "MODE=--offline"
"%RUNTIME%\Scripts\python.exe" main.py %MODE%
if errorlevel 1 goto :error
exit /b 0
:missing
echo Windows icin 64 bit Python 3.10 - 3.14 gerekli.
:error
echo Oyun baslatilamadi. Yukaridaki mesaji kontrol et.
if /i not "%~1"=="--test" pause
exit /b 1