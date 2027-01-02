@echo off
setlocal
cd /d "%~dp0prototyp" || exit /b 1
if exist ".venv\Scripts\python.exe" goto install
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 (
    python -m venv .venv || goto failed
    goto install
)
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if errorlevel 1 (
    echo Zainstaluj Python 3.11 lub nowszy z https://www.python.org/downloads/
    echo Udostepnij python w PATH i otworz ponownie instalacja.bat.
    goto failed
)
py -3 -m venv .venv || goto failed
:install
".venv\Scripts\python.exe" -m pip install -e . || goto failed
echo Gotowe. Otworz uruchom.bat.
if /i not "%~1"=="--no-pause" pause
exit /b 0
:failed
echo Instalacja nie powiodla sie. Sprawdz komunikaty powyzej.
if /i not "%~1"=="--no-pause" pause
exit /b 1
