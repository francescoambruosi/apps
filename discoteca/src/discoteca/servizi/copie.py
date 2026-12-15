"""Modifica, eliminazione (cestino) e cambio di edizione di una copia."""
from __future__ import annotations

from discoteca.db.repository import adesso, aggiorna_copia, leggi_copia, salva_release
from discoteca.modelli import ReleaseDati
from discoteca.servizi.coda_invio import accoda

CAMPI_CONDIVISI = {"stato_supporto", "stato_copertina", "note", "valutazione", "discogs_folder_id"}


def _discogs_id_release(conn, release_id: int) -> int | None:
    return conn.execute("select discogs_id from release where id=?", (release_id,)).fetchone()[0]


def modifica_copia(conn, copia_id: int, campi: dict) -> None:
    """Salva i campi; se cambia un campo condiviso con Discogs, accoda l'aggiornamento."""
    prima = leggi_copia(conn, copia_id)
    cambiati = {k for k, v in campi.items() if k in CAMPI_CONDIVISI and prima[k] != v}
    with conn:
        aggiorna_copia(conn, copia_id, campi)
        if cambiati and prima["discogs_instance_id"] is not None:
            dati = {}
            if "discogs_folder_id" in cambiati:
                dati["cartella_precedente"] = prima["discogs_folder_id"]
            accoda(conn, copia_id, "aggiorna_campi", dati)
            aggiorna_copia(conn, copia_id, {"stato_discogs": "da_inviare"})


def elimina_copia(conn, copia_id: int, anche_discogs: bool) -> None:
    """Sposta la copia nel cestino; con anche_discogs accoda la rimozione dalla collezione."""
    copia = leggi_copia(conn, copia_id)
    with conn:
        aggiorna_copia(conn, copia_id, {"eliminato_il": adesso()})
        if anche_discogs and copia["discogs_instance_id"] is not None:
            accoda(conn, copia_id, "rimuovi")
            aggiorna_copia(conn, copia_id, {"stato_discogs": "da_rimuovere"})


def ripristina_copia(conn, copia_id: int) -> None:
    """Toglie la copia dal cestino. Non la riaggiunge a Discogs da sola."""
    with conn:
        aggiorna_copia(conn, copia_id, {"eliminato_il": None})


def cambia_edizione(conn, copia_id: int, nuova: ReleaseDati) -> None:
    """Ricollega la copia a un'altra edizione e accoda quanto serve su Discogs."""
    copia = leggi_copia(conn, copia_id)
    vecchio_id = _discogs_id_release(conn, copia["release_id"])
    aveva_istanza = copia["discogs_instance_id"] is not None
    with conn:
        nuovo_rid = salva_release(conn, nuova)
        aggiorna_copia(conn, copia_id, {"release_id": nuovo_rid})
        if aveva_istanza and nuova.discogs_id:
            accoda(conn, copia_id, "cambia_edizione",
                   {"vecchio_release_discogs_id": vecchio_id, "vecchia_cartella": copia["discogs_folder_id"]})
            stato = "da_inviare"
        elif aveva_istanza:
            accoda(conn, copia_id, "rimuovi", {"release_discogs_id": vecchio_id})
            stato = "da_rimuovere"
        elif nuova.discogs_id:
            accoda(conn, copia_id, "aggiungi")
            stato = "da_inviare"
        else:
            stato = "non_su_discogs"
        aggiorna_copia(conn, copia_id, {"stato_discogs": stato})
