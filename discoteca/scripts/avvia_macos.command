#!/bin/bash
# Discoteca: avvio con doppio clic su macOS.
# Alla prima esecuzione crea l'ambiente .venv e installa il programma (serve Internet).
cd "$(dirname "$0")/.." || exit 1

if [ ! -x ".venv/bin/python" ]; then
    echo "Prima installazione di Discoteca: qualche minuto di pazienza..."
    if ! command -v python3 >/dev/null 2>&1; then
        echo "Python non trovato. Installalo da https://www.python.org/downloads/"
        read -r -p "Premi Invio per chiudere."
        exit 1
    fi
    python3 -m venv .venv || exit 1
    .venv/bin/python -m pip install --upgrade pip
    if ! .venv/bin/python -m pip install -e .; then
        echo "Installazione non riuscita: controlla la connessione e riprova."
        rm -rf .venv
        read -r -p "Premi Invio per chiudere."
        exit 1
    fi
    if ! .venv/bin/python -m discoteca --verifica; then
        echo "Verifica non riuscita: vedi il messaggio qui sopra."
        read -r -p "Premi Invio per chiudere."
        exit 1
    fi
fi

exec .venv/bin/python -m discoteca
