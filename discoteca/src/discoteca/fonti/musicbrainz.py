"""Client MusicBrainz (ricerca per codice a barre) e URL Cover Art Archive."""
from __future__ import annotations

import logging
import time

import requests

from discoteca.fonti.discogs import USER_AGENT
from discoteca.fonti.limitatore import Limitatore

BASE = "https://musicbrainz.org/ws/2"
TENTATIVI = 3
ATTESA_RIPROVA = 2  # secondi

log = logging.getLogger(__name__)


class ClientMusicBrainz:
    def __init__(self, sessione=None, limitatore=None, dormi=time.sleep):
        self.sessione = sessione or requests.Session()
        self.limitatore = limitatore or Limitatore(60, intervallo_minimo=1.0)
        self.dormi = dormi
        self.ultimo_avviso: str | None = None

    def _get(self, percorso: str, params: dict) -> dict | None:
        """GET con nuovi tentativi su 503/5xx; None se il servizio non risponde."""
        self.ultimo_avviso = None
        for tentativo in range(TENTATIVI):
            self.limitatore.attendi()
            try:
                r = self.sessione.request("GET", BASE + percorso, params=params,
                                          headers={"User-Agent": USER_AGENT}, timeout=20)
            except requests.RequestException as e:
                self.ultimo_avviso = f"MusicBrainz non raggiungibile: {e}"
            else:
                if r.status_code < 400:
                    return r.json()
                self.ultimo_avviso = f"MusicBrainz ha risposto {r.status_code}"
                if r.status_code < 500 and r.status_code != 429:
                    break
            if tentativo < TENTATIVI - 1:
                self.dormi(ATTESA_RIPROVA * (tentativo + 1))
        log.warning(self.ultimo_avviso)
        return None

    def cerca_barcode(self, codice: str) -> list[dict]:
        j = self._get("/release/", {"query": f"barcode:{codice}", "fmt": "json"})
        return (j or {}).get("releases", [])

    def url_copertina(self, mbid: str) -> str:
        return f"https://coverartarchive.org/release/{mbid}/front-500"
