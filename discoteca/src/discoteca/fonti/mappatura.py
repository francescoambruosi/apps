"""Conversione delle risposte API (JSON) nei modelli. Solo funzioni pure."""
from __future__ import annotations

import json
import re

from discoteca.modelli import (
    ArtistaRif, CampiCollezione, CopiaDati, EtichettaRif, Formato, Identificativo,
    Immagine, ReleaseDati, Traccia,
)

_SUFFISSO_NUMERICO = re.compile(r"\s+\(\d+\)$")


def pulisci_nome_artista(nome: str) -> str:
    """Toglie il suffisso di disambiguazione Discogs finale: 'Mina (3)' → 'Mina'."""
    return _SUFFISSO_NUMERICO.sub("", nome.strip())


def _intero(v) -> int | None:
    try:
        n = int(v)
    except (TypeError, ValueError):
        return None
    return n or None


def _artisti(lista: list[dict] | None) -> list[ArtistaRif]:
    out = []
    for a in lista or []:
        nome = (a.get("anv") or "").strip() or a.get("name", "")
        out.append(ArtistaRif(
            nome=pulisci_nome_artista(nome),
            discogs_id=_intero(a.get("id")),
            ruolo=a.get("role") or "",
            join=a.get("join") or "",
        ))
    return out


def _etichette(lista: list[dict] | None) -> list[EtichettaRif]:
    return [EtichettaRif(nome=pulisci_nome_artista(e.get("name", "")),
                         discogs_id=_intero(e.get("id")),
                         catno=e.get("catno") or "")
            for e in lista or []]


def _formati(lista: list[dict] | None) -> list[Formato]:
    return [Formato(nome=f.get("name", ""),
                    quantita=_intero(f.get("qty")) or 1,
                    descrizioni=list(f.get("descriptions") or []),
                    testo=f.get("text") or "")
            for f in lista or []]


def campi_da_json(json_campi: dict) -> CampiCollezione:
    per_nome = {c.get("name"): c.get("id") for c in json_campi.get("fields", [])}
    return CampiCollezione(
        supporto=per_nome.get("Media Condition"),
        copertina=per_nome.get("Sleeve Condition"),
        note=per_nome.get("Notes"),
    )


def release_da_discogs(j: dict) -> ReleaseDati:
    return ReleaseDati(
        titolo=j.get("title", ""),
        artisti=_artisti(j.get("artists")),
        anno=_intero(j.get("year")),
        paese=j.get("country") or None,
        note=j.get("notes") or None,
        etichette=_etichette(j.get("labels")),
        formati=_formati(j.get("formats")),
        identificativi=[Identificativo(tipo=i.get("type", ""), valore=i.get("value", ""),
                                       descrizione=i.get("description") or "")
                        for i in j.get("identifiers") or []],
        tracce=[Traccia(posizione=t.get("position") or "", titolo=t.get("title", ""),
                        durata=t.get("duration") or "", tipo=t.get("type_") or "track")
                for t in j.get("tracklist") or []],
        generi=list(j.get("genres") or []),
        stili=list(j.get("styles") or []),
        immagini=[Immagine(tipo=i.get("type", ""), url=i.get("uri") or "",
                           larghezza=_intero(i.get("width")) or 0,
                           altezza=_intero(i.get("height")) or 0)
                  for i in j.get("images") or []],
        fonte="discogs",
        json_fonte=json.dumps(j, ensure_ascii=False),
        discogs_id=_intero(j.get("id")),
        discogs_master_id=_intero(j.get("master_id")),
    )


def copia_da_voce_collezione(voce: dict, campi: CampiCollezione) -> CopiaDati:
    valori = {n.get("field_id"): n.get("value") for n in voce.get("notes") or []}

    def campo(fid):
        v = valori.get(fid) if fid is not None else None
        return v or None

    return CopiaDati(
        release_discogs_id=_intero(voce.get("id")),
        discogs_instance_id=_intero(voce.get("instance_id")),
        discogs_folder_id=_intero(voce.get("folder_id")),
        stato_supporto=campo(campi.supporto),
        stato_copertina=campo(campi.copertina),
        note=campo(campi.note),
        valutazione=_intero(voce.get("rating")),
        aggiunto_il=voce.get("date_added") or "",
    )


# --- MusicBrainz -----------------------------------------------------------

FORMATI_MB = {
    "CD": "CD", "Cassette": "Cassette",
    '12" Vinyl': "Vinyl", '10" Vinyl': "Vinyl", '7" Vinyl': "Vinyl", "Vinyl": "Vinyl",
}


def release_da_musicbrainz(j: dict) -> ReleaseDati:
    data = j.get("date") or ""
    artisti = [ArtistaRif(nome=a.get("name") or a.get("artist", {}).get("name", ""),
                          join=(a.get("joinphrase") or "").strip())
               for a in j.get("artist-credit") or []]
    etichette = [EtichettaRif(nome=(li.get("label") or {}).get("name", ""),
                              catno=li.get("catalog-number") or "")
                 for li in j.get("label-info") or []]
    formati = [Formato(nome=FORMATI_MB.get(m.get("format") or "", m.get("format") or ""))
               for m in j.get("media") or [] if m.get("format")]
    identificativi = [Identificativo("Barcode", j["barcode"])] if j.get("barcode") else []
    return ReleaseDati(
        titolo=j.get("title", ""),
        artisti=artisti,
        anno=_intero(data[:4]),
        paese=j.get("country") or None,
        etichette=etichette,
        formati=formati,
        identificativi=identificativi,
        fonte="musicbrainz",
        json_fonte=json.dumps(j, ensure_ascii=False),
        mbid=j.get("id"),
    )


def release_provvisoria(basic_information: dict) -> ReleaseDati:
    """Release minima dall'elenco della collezione, in attesa del dettaglio.

    json_fonte resta None: è il segnale che il dettaglio va ancora scaricato.
    """
    b = basic_information
    return ReleaseDati(
        titolo=b.get("title", ""),
        artisti=_artisti(b.get("artists")),
        anno=_intero(b.get("year")),
        etichette=_etichette(b.get("labels")),
        formati=_formati(b.get("formats")),
        generi=list(b.get("genres") or []),
        stili=list(b.get("styles") or []),
        fonte="discogs",
        json_fonte=None,
        discogs_id=_intero(b.get("id")),
        discogs_master_id=_intero(b.get("master_id")),
    )
