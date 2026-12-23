#!/bin/bash
# Costruisce Discoteca.app su questo Mac, con lo stesso procedimento usato su GitHub:
# test, costruzione con PyInstaller, verifica del pacchetto. Serve Python 3.12+ da python.org.
#
# Sorgenti, ambiente Python e costruzione stanno sul disco interno, in
# ~/Library/Caches/Discoteca-costruzione: così il progetto può stare anche su un disco esterno
# (exFAT, dove macOS aggiunge file nascosti "._" che rompono il pacchetto) o essere copiato
# altrove senza portarsi dietro un ambiente che non funziona più.
# Il risultato è Discoteca-macOS.zip, nella cartella discoteca del progetto.
cd "$(dirname "$0")/.." || exit 1
PROGETTO="$(pwd)"
LAVORO="$HOME/Library/Caches/Discoteca-costruzione"
AMBIENTE="$LAVORO/ambiente"
SORGENTE="$LAVORO/sorgente"
set -e
PASSO="avvio"
# Se un passo fallisce, lo script lo dice e aspetta: la finestra non si chiude in silenzio.
trap 'echo; echo "*** Costruzione interrotta al passo: $PASSO"; echo "Copia le righe qui sopra e mandale a chi ti assiste."; read -r -p "Premi Invio per chiudere." || true' ERR

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python non trovato. Installalo da https://www.python.org/downloads/"
    read -r -p "Premi Invio per chiudere." || true
    exit 1
fi
mkdir -p "$LAVORO"

PASSO="1/4"
echo "1/4 Copio il progetto sul disco interno e preparo l'ambiente di costruzione..."
# --- copia sorgenti
# Copia pulita del progetto: senza i file nascosti "._" e ".DS_Store" di macOS, senza cartelle
# generate (build, dist, ambienti, cache) e senza file personali (CSV, documenti, ZIP).
python3 - "$PROGETTO" "$SORGENTE" <<'COPIA'
import shutil
import sys
from pathlib import Path

progetto, sorgente = Path(sys.argv[1]), Path(sys.argv[2])
ESCLUSI = {".git", ".DS_Store", "build", "dist", ".pytest_cache", "__pycache__"}
SUFFISSI = (".zip", ".csv", ".docx", ".xlsx", ".egg-info", ".spec")


def ignora(_cartella, nomi):
    return {n for n in nomi
            if n in ESCLUSI or n.startswith(("._", ".venv")) or n.endswith(SUFFISSI)}


if sorgente.exists():
    shutil.rmtree(sorgente)
shutil.copytree(progetto, sorgente, ignore=ignora)
COPIA
# --- fine copia sorgenti
# --- controllo ambiente
# Un ambiente creato in un'altra cartella (o rimasto a metà) non si ripara: si ricrea da capo.
if [ -d "$AMBIENTE" ]; then
    PREFISSO="$("$AMBIENTE/bin/python" -c 'import sys; print(sys.prefix)' 2>/dev/null || true)"
    if [ "$PREFISSO" != "$AMBIENTE" ]; then
        echo "    L'ambiente esistente non è utilizzabile: lo ricreo."
        rm -rf "$AMBIENTE"
    fi
fi
# --- fine controllo ambiente
if [ ! -d "$AMBIENTE" ]; then
    python3 -m venv "$AMBIENTE"
fi
"$AMBIENTE/bin/python" -m pip install --upgrade pip >/dev/null
"$AMBIENTE/bin/python" -m pip install "$SORGENTE[dev]" "pyinstaller==6.22.3"

PASSO="2/4"
echo "2/4 Eseguo i test su questo Mac..."
(cd "$SORGENTE" && QT_QPA_PLATFORM=offscreen "$AMBIENTE/bin/python" -m pytest -q -p no:cacheprovider)

PASSO="3/4"
echo "3/4 Costruisco Discoteca.app..."
"$AMBIENTE/bin/python" -m PyInstaller --noconfirm --clean --name Discoteca --windowed \
    --collect-data discoteca --osx-bundle-identifier org.discoteca.app \
    --workpath "$LAVORO/build" --distpath "$LAVORO/dist" --specpath "$LAVORO" \
    "$SORGENTE/packaging/discoteca_avvio.py"

PASSO="4/4"
echo "4/4 Verifico il pacchetto..."
PROVA="$(mktemp -d)"
DISCOTECA_DATI="$PROVA" "$LAVORO/dist/Discoteca.app/Contents/MacOS/Discoteca" --verifica
test -f "$PROVA/discoteca.sqlite"
rm -rf "$PROVA"
rm -f "$PROGETTO/Discoteca-macOS.zip"
ditto -c -k --keepParent "$LAVORO/dist/Discoteca.app" "$PROGETTO/Discoteca-macOS.zip"

echo
echo "Fatto."
echo "- Programma pronto: $LAVORO/dist/Discoteca.app"
echo "- Copia compressa:  $PROGETTO/Discoteca-macOS.zip"
echo "Chiudi Discoteca se è aperta, poi trascina Discoteca.app (nella finestra che si apre)"
echo "nella cartella Applicazioni e scegli Sostituisci."
open -R "$LAVORO/dist/Discoteca.app" || true
read -r -p "Premi Invio per chiudere." || true
