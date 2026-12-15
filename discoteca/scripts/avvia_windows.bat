@echo off
rem Discoteca: avvio con doppio clic su Windows.
rem Alla prima esecuzione crea l'ambiente .venv e installa il programma (serve Internet).
setlocal
cd /d "%~dp0.."

if exist ".venv\Scripts\python.exe" goto avvia

echo Prima installazione di Discoteca: qualche minuto di pazienza...
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 -m venv .venv
) else (
    python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Python non trovato. Installalo da https://www.python.org/downloads/
    echo e spunta "Add python.exe to PATH" durante l'installazione.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
    echo.
    echo Installazione non riuscita: controlla la connessione e riprova.
    rmdir /s /q .venv
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m discoteca --verifica
if errorlevel 1 (
    echo.
    echo Verifica non riuscita: vedi il messaggio qui sopra.
    pause
    exit /b 1
)

:avvia
start "" ".venv\Scripts\pythonw.exe" -m discoteca
