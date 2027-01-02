@echo off
setlocal
cd /d "%~dp0prototyp" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Najpierw otworz instalacja.bat.
    pause
    exit /b 1
)
echo EnergyGraph - http://127.0.0.1:8000/ - zatrzymanie Ctrl+C
if /i not "%~1"=="--no-browser" start "" /b ".venv\Scripts\python.exe" -c "import time,webbrowser; time.sleep(3); webbrowser.open('http://127.0.0.1:8000/')"
".venv\Scripts\python.exe" -m energy_graph.web
if errorlevel 1 (
    echo Sprawdz, czy port 8000 jest wolny i czy instalacja zakonczyla sie poprawnie.
    pause
    exit /b 1
)
