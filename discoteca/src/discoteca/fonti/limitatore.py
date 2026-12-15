"""Limitatore di frequenza: finestra scorrevole di 60 s più distanza minima tra chiamate."""
from __future__ import annotations

import time
from collections import deque


class Limitatore:
    def __init__(self, al_minuto: int, intervallo_minimo: float = 0.0,
                 orologio=time.monotonic, dormi=time.sleep):
        self.al_minuto = al_minuto
        self.intervallo_minimo = intervallo_minimo
        self.orologio = orologio
        self.dormi = dormi
        self._istanti: deque[float] = deque()

    def attendi(self) -> None:
        """Blocca finché la prossima chiamata è consentita, poi la registra."""
        ora = self.orologio()
        attesa = 0.0
        if self._istanti and self.intervallo_minimo:
            attesa = max(attesa, self._istanti[-1] + self.intervallo_minimo - ora)
        while self._istanti and self._istanti[0] <= ora - 60:
            self._istanti.popleft()
        if len(self._istanti) >= self.al_minuto:
            attesa = max(attesa, self._istanti[0] + 60 - ora)
        if attesa > 0:
            self.dormi(attesa)
            ora = self.orologio()
        self._istanti.append(ora)
        while len(self._istanti) > self.al_minuto:
            self._istanti.popleft()
