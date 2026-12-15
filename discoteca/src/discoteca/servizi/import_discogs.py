"""Import della collezione Discogs: iniziale e "controlla novità" (stessa funzione).

Fase elenco: scorre la collezione e crea le copie mancanti (release provvisorie).
Fase dettagli: scarica il dettaglio di ogni release provvisoria e la copertina.
Ripristinabile: lo stato sta nel database (release con json_fonte NULL).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from discoteca.db.repository import (
    copia_per_instance, inserisci_copia, release_per_discogs_id, release_senza_dettaglio,
    salva_release,
)
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.fonti.mappatura import (
    campi_da_json, copia_da_voce_collezione, release_da_discogs, release_provvisoria,
)
from discoteca.servizi.copertine import riduci_copertina, salva_copertina


@dataclass
class Avanzamento:
    fase: str  # "elenco" | "dettagli"
    fatti: int
    totale: int


@dataclass
class EsitoImport:
    copie_nuove: int = 0
    dettagli_scaricati: int = 0
    errori: list[str] = field(default_factory=list)
    interrotto: bool = False


def importa_collezione(conn, client, cartella_dati: Path,
                       avanzamento: Callable[[Avanzamento], None] = lambda a: None,
                       fermati: Callable[[], bool] = lambda: False,
                       riduttore=riduci_copertina) -> EsitoImport:
    esito = EsitoImport()
    try:
        campi = campi_da_json(client.campi_collezione())
    except ErroreDiscogs as e:
        esito.errori.append(f"campi della collezione: {e}")
        esito.interrotto = True
        return esito

    # Fase elenco: una transazione per pagina.
    pagina, pagine = 1, 1
    while pagina <= pagine:
        if fermati():
            esito.interrotto = True
            return esito
        try:
            dati = client.pagina_collezione(pagina)
        except ErroreDiscogs as e:
            # Le pagine già lette sono salvate: la prossima esecuzione riprende da capo
            # senza duplicare (le copie già presenti vengono saltate).
            esito.errori.append(f"pagina {pagina} della collezione: {e}")
            esito.interrotto = True
            return esito
        pagine = dati.get("pagination", {}).get("pages", 1)
        with conn:
            for voce in dati.get("releases", []):
                if copia_per_instance(conn, voce["instance_id"]) is not None:
                    continue
                rid = release_per_discogs_id(conn, voce["id"])
                if rid is None:
                    rid = salva_release(conn, release_provvisoria(voce["basic_information"]))
                inserisci_copia(conn, rid, copia_da_voce_collezione(voce, campi), "sincronizzato")
                esito.copie_nuove += 1
        avanzamento(Avanzamento("elenco", pagina, pagine))
        pagina += 1

    # Fase dettagli: una transazione per release.
    da_fare = release_senza_dettaglio(conn)
    for i, discogs_id in enumerate(da_fare, start=1):
        if fermati():
            esito.interrotto = True
            return esito
        try:
            r = release_da_discogs(client.release(discogs_id))
        except ErroreDiscogs as e:
            esito.errori.append(f"release {discogs_id}: {e}")
            continue
        with conn:
            rid = salva_release(conn, r)
        esito.dettagli_scaricati += 1
        immagine = next((im for im in r.immagini if im.tipo == "primary"),
                        r.immagini[0] if r.immagini else None)
        if immagine and immagine.url:
            try:
                with conn:
                    salva_copertina(conn, rid, client.scarica(immagine.url), cartella_dati,
                                    riduttore=riduttore)
            except (ErroreDiscogs, ValueError, OSError) as e:
                esito.errori.append(f"immagine della release {discogs_id}: {e}")
        avanzamento(Avanzamento("dettagli", i, len(da_fare)))
    return esito
