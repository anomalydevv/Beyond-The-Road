@echo off
setlocal
cd /d "%~dp0"

set "APP=main.py"
set "PY="

rem --- Python yorumlayicisini otomatik bul (py3 / py / python / python3 / py3) ---
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
if not defined PY py -c "import sys" >nul 2>&1 && set "PY=py"
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY python3 -c "import sys" >nul 2>&1 && set "PY=python3"
if not defined PY py3 -c "import sys" >nul 2>&1 && set "PY=py3"

if not defined PY (
    echo [hata] Python bulunamadi. https://www.python.org/downloads/ adresinden kurun.
    if "%~1"=="" pause
    exit /b 1
)

echo [bilgi] Python: %PY%

rem --- Gerekli kutuphaneleri otomatik kur (raylib) ---
%PY% -c "import raylib" >nul 2>&1
if errorlevel 1 (
    echo [bilgi] raylib kuruluyor...
    %PY% -m pip install --user --disable-pip-version-check --quiet raylib
    if errorlevel 1 (
        echo [bilgi] alternatif kurulum deneniyor...
        %PY% -m pip install --user --disable-pip-version-check --break-system-packages --quiet raylib
    )
)

rem requirements.txt varsa onu da uygula
if exist "requirements.txt" (
    %PY% -m pip install --user --disable-pip-version-check --quiet -r requirements.txt >nul 2>&1
)

%PY% -c "import raylib" >nul 2>&1
if errorlevel 1 (
    echo [hata] raylib kurulamadi. Elle deneyin: %PY% -m pip install --user raylib
    if "%~1"=="" pause
    exit /b 1
)

rem --- Oyunu baslat (argumanlar aynen iletilir) ---
%PY% "%APP%" %*
set "CODE=%errorlevel%"

if "%~1"=="" pause
exit /b %CODE%
