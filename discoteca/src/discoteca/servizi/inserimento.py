"""Inserimento di un nuovo disco: ricerca dei candidati, confronto, salvataggio."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from discoteca.db.repository import copie_per_barcode, inserisci_copia, salva_release
from discoteca.fonti.codici import normalizza_barcode, varianti_barcode
from discoteca.fonti.discogs import ErroreDiscogs
from discoteca.fonti.mappatura import release_da_discogs, release_da_musicbrainz
from discoteca.modelli import CopiaDati, ReleaseDati
from discoteca.servizi.coda_invio import accoda
from discoteca.servizi.copertine import riduci_copertina, salva_copertina

log = logging.getLogger(__name__)


@dataclass
class Candidato:
    fonte: str          # "discogs" | "musicbrainz"
    id_fonte: str       # release_id Discogs (come testo) oppure mbid
    titolo: str
    artisti_testo: str
    anno: int | None
    paese: str | None
    formato: str
    etichetta: str
    catno: str
    url_copertina: str | None
    dati_fonte: dict = field(default_factory=dict, repr=False)


@dataclass
class EsitoRicerca:
    candidati: list[Candidato]
    copie_esistenti: list[int]
    avvisi: list[str] = field(default_factory=list)


def _anno(v) -> int | None:
    try:
        return int(str(v)[:4]) or None
    except (TypeError, ValueError):
        return None


def _da_risultato_discogs(r: dict) -> Candidato:
    artisti, _, titolo = (r.get("title") or "").partition(" - ")
    if not titolo:  # titolo senza separatore
        artisti, titolo = "", artisti
    etichette = r.get("label") or []
    return Candidato(
        fonte="discogs", id_fonte=str(r.get("id")), titolo=titolo.strip(),
        artisti_testo=artisti.strip(), anno=_anno(r.get("year")), paese=r.get("country") or None,
        formato=", ".join(r.get("format") or []), etichetta=etichette[0] if etichette else "",
        catno=r.get("catno") or "", url_copertina=r.get("cover_image") or None, dati_fonte=r,
    )


def _da_musicbrainz(j: dict, mb) -> Candidato:
    r = release_da_musicbrainz(j)
    return Candidato(
        fonte="musicbrainz", id_fonte=r.mbid or "", titolo=r.titolo, artisti_testo=r.artisti_testo,
        anno=r.anno, paese=r.paese, formato=", ".join(f.nome for f in r.formati),
        etichetta=r.etichette[0].nome if r.etichette else "",
        catno=r.etichette[0].catno if r.etichette else "",
        url_copertina=mb.url_copertina(r.mbid) if r.mbid else None, dati_fonte=j,
    )


def cerca_candidati(conn, discogs, mb, codice: str | None = None, catno: str | None = None,
                    testo: str | None = None) -> EsitoRicerca:
    """Discogs per codice (ogni variante, fino al primo risultato), poi per catno/testo,
    infine MusicBrainz per codice."""
    esito = EsitoRicerca(candidati=[], copie_esistenti=copie_per_barcode(conn, codice) if codice else [])
    risultati: list[dict] = []
    try:
        if codice:
            for v in varianti_barcode(codice):
                risultati = discogs.cerca(barcode=v)
                if risultati:
                    break
        if not risultati and (catno or testo):
            risultati = discogs.cerca(catno=catno, testo=testo)
    except ErroreDiscogs as e:
        esito.avvisi.append(f"Discogs non disponibile: {e}")
    esito.candidati = [_da_risultato_discogs(r) for r in risultati]
    if not esito.candidati and codice:
        esito.candidati = [_da_musicbrainz(j, mb) for j in mb.cerca_barcode(normalizza_barcode(codice))]
        if getattr(mb, "ultimo_avviso", None):
            esito.avvisi.append(mb.ultimo_avviso)
    return esito


def dettaglio_candidato(discogs, mb, c: Candidato) -> ReleaseDati:
    if c.fonte == "discogs":
        return release_da_discogs(discogs.release(int(c.id_fonte)))
    return release_da_musicbrainz(c.dati_fonte)


def _compatta(s: str) -> str:
    return "".join(ch for ch in s.upper() if ch not in " -")


def compatibile(r: ReleaseDati, matrice: str = "", paese: str = "") -> bool:
    """Vero se l'edizione è compatibile con quanto letto sul disco. Campi vuoti: ignorati."""
    if matrice.strip():
        cercata = _compatta(matrice)
        matrici = [_compatta(i.valore) for i in r.identificativi if i.tipo == "Matrix / Runout"]
        if not any(cercata in m for m in matrici):
            return False
    if paese.strip() and (r.paese or "").casefold() != paese.strip().casefold():
        return False
    return True


def salva_nuovo_disco(conn, r: ReleaseDati, copia: CopiaDati, locali: dict,
                      copertina: bytes | None, cartella_dati: Path,
                      riduttore=riduci_copertina) -> int:
    """Salva release e copia e accoda l'invio (se su Discogs) in un'unica transazione.

    La copertina si salva dopo, a parte: un'immagine illeggibile non deve far perdere il disco.
    """
    with conn:
        rid = salva_release(conn, r)
        stato = "da_inviare" if r.discogs_id else "non_su_discogs"
        cid = inserisci_copia(conn, rid, copia, stato, locali)
        if r.discogs_id:
            accoda(conn, cid, "aggiungi")
    if copertina:
        try:
            with conn:
                salva_copertina(conn, rid, copertina, cartella_dati, riduttore=riduttore)
        except (ValueError, OSError) as e:
            log.warning("copertina non salvata per la release %s: %s", rid, e)
    return cid
