"""Client delle API Discogs (token personale)."""
from __future__ import annotations

import time

import requests

from discoteca.fonti.limitatore import Limitatore

BASE = "https://api.discogs.com"
USER_AGENT = "Discoteca/0.1 +locale"
TENTATIVI = 3
ATTESA_RIPROVA = 60  # secondi, dopo un 429 o un 5xx


class ErroreDiscogs(Exception):
    def __init__(self, status: int, messaggio: str):
        super().__init__(f"Discogs {status}: {messaggio}")
        self.status = status
        self.messaggio = messaggio


class ClientDiscogs:
    def __init__(self, token: str, utente: str, sessione=None, limitatore=None,
                 dormi=time.sleep):
        self.token = token
        self.utente = utente
        self.sessione = sessione or requests.Session()
        self.limitatore = limitatore or Limitatore(60)
        self.dormi = dormi
        self._esaurito = False

    # --- trasporto -------------------------------------------------------
    def _richiesta(self, metodo: str, percorso: str, params=None, json=None):
        intestazioni = {"Authorization": f"Discogs token={self.token}", "User-Agent": USER_AGENT}
        for tentativo in range(TENTATIVI):
            if self._esaurito:
                self.dormi(ATTESA_RIPROVA)
                self._esaurito = False
            self.limitatore.attendi()
            try:
                r = self.sessione.request(metodo, BASE + percorso, params=params, json=json,
                                          headers=intestazioni, timeout=20)
            except requests.RequestException as e:
                if tentativo == TENTATIVI - 1:
                    raise ErroreDiscogs(0, f"rete: {e}") from e
                self.dormi(ATTESA_RIPROVA)
                continue
            if r.headers.get("X-Discogs-Ratelimit-Remaining") == "0":
                self._esaurito = True
            if r.status_code == 429 or r.status_code >= 500:
                if tentativo == TENTATIVI - 1:
                    raise ErroreDiscogs(r.status_code, self._messaggio(r))
                self.dormi(ATTESA_RIPROVA)
                continue
            if r.status_code >= 400:
                raise ErroreDiscogs(r.status_code, self._messaggio(r))
            if r.status_code == 204 or not r.text:
                return None
            return r.json()
        raise AssertionError("non raggiungibile")

    @staticmethod
    def _messaggio(r) -> str:
        try:
            return r.json().get("message", "") or r.text
        except ValueError:
            return r.text

    def _collezione(self) -> str:
        return f"/users/{self.utente}/collection"

    # --- lettura ---------------------------------------------------------
    def identita(self) -> dict:
        return self._richiesta("GET", "/oauth/identity")

    def pagina_collezione(self, pagina: int, per_pagina: int = 100) -> dict:
        return self._richiesta("GET", f"{self._collezione()}/folders/0/releases",
                               params={"page": pagina, "per_page": per_pagina})

    def campi_collezione(self) -> dict:
        return self._richiesta("GET", f"{self._collezione()}/fields")

    def cartelle(self) -> dict:
        return self._richiesta("GET", f"{self._collezione()}/folders")

    def release(self, release_id: int) -> dict:
        return self._richiesta("GET", f"/releases/{release_id}")

    def cerca(self, barcode: str | None = None, catno: str | None = None,
              testo: str | None = None) -> list[dict]:
        params: dict = {"type": "release", "per_page": 50}
        if barcode:
            params["barcode"] = barcode
        if catno:
            params["catno"] = catno
        if testo:
            params["q"] = testo
        return (self._richiesta("GET", "/database/search", params=params) or {}).get("results", [])

    # --- scrittura nella collezione -----------------------------------------
    def _istanza(self, cartella_id: int, release_id: int, instance_id: int) -> str:
        return f"{self._collezione()}/folders/{cartella_id}/releases/{release_id}/instances/{instance_id}"

    def aggiungi_a_collezione(self, release_id: int, cartella_id: int) -> int:
        r = self._richiesta("POST", f"{self._collezione()}/folders/{cartella_id}/releases/{release_id}")
        return int(r["instance_id"])

    def imposta_campo(self, cartella_id: int, release_id: int, instance_id: int,
                      campo_id: int, valore: str) -> None:
        self._richiesta("POST", f"{self._istanza(cartella_id, release_id, instance_id)}/fields/{campo_id}",
                        json={"value": valore})

    def aggiorna_istanza(self, cartella_id: int, release_id: int, instance_id: int,
                         valutazione: int | None = None, nuova_cartella: int | None = None) -> None:
        corpo = {}
        if valutazione is not None:
            corpo["rating"] = valutazione
        if nuova_cartella is not None:
            corpo["folder_id"] = nuova_cartella
        if corpo:
            self._richiesta("POST", self._istanza(cartella_id, release_id, instance_id), json=corpo)

    def rimuovi_istanza(self, cartella_id: int, release_id: int, instance_id: int) -> None:
        self._richiesta("DELETE", self._istanza(cartella_id, release_id, instance_id))

    # --- immagini ----------------------------------------------------------
    def scarica(self, url: str) -> bytes:
        r = self.sessione.request("GET", url, headers={"User-Agent": USER_AGENT}, timeout=20)
        if r.status_code >= 400:
            raise ErroreDiscogs(r.status_code, f"immagine non scaricata: {url}")
        return r.content
