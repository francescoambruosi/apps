#!/bin/bash
# Costruisce Discoteca.app su questo Mac, con lo stesso procedimento usato su GitHub:
# test, costruzione con PyInstaller, verifica del pacchetto. Serve Python 3.12+ da python.org.
# Il risultato è in dist/Discoteca.app (e Discoteca-macOS.zip) dentro la cartella discoteca.
cd "$(dirname "$0")/.." || exit 1
set -e
PASSO="avvio"
# Se un passo fallisce, lo script lo dice e aspetta: la finestra non si chiude in silenzio.
trap 'echo; echo "*** Costruzione interrotta al passo: $PASSO"; echo "Copia le righe qui sopra e mandale a chi ti assiste."; read -r -p "Premi Invio per chiudere."' ERR

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python non trovato. Installalo da https://www.python.org/downloads/"
    read -r -p "Premi Invio per chiudere."
    exit 1
fi

PASSO="1/4"
echo "1/4 Preparo un ambiente separato per la costruzione (.venv-costruzione)..."
python3 -m venv .venv-costruzione
.venv-costruzione/bin/python -m pip install --upgrade pip >/dev/null
.venv-costruzione/bin/python -m pip install ".[dev]" "pyinstaller==6.22.3"

PASSO="2/4"
echo "2/4 Eseguo i test su questo Mac..."
QT_QPA_PLATFORM=offscreen .venv-costruzione/bin/python -m pytest -q

PASSO="3/4"
echo "3/4 Costruisco Discoteca.app..."
.venv-costruzione/bin/pyinstaller --noconfirm --clean --name Discoteca --windowed \
    --collect-data discoteca --osx-bundle-identifier org.discoteca.app \
    packaging/discoteca_avvio.py

PASSO="4/4"
echo "4/4 Verifico il pacchetto..."
PROVA="$(mktemp -d)"
DISCOTECA_DATI="$PROVA" dist/Discoteca.app/Contents/MacOS/Discoteca --verifica
test -f "$PROVA/discoteca.sqlite"
rm -rf "$PROVA"
ditto -c -k --keepParent dist/Discoteca.app Discoteca-macOS.zip

echo
echo "Fatto: $(pwd)/dist/Discoteca.app"
echo "Trascinala nella cartella Applicazioni."
read -r -p "Premi Invio per chiudere."
