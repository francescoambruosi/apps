"""Esecuzione di funzioni lente in background, con risultati via segnali Qt.

I segnali vivono in un QObject creato nel thread dell'interfaccia: le emissioni dal
thread di lavoro arrivano in coda e gli slot girano nel thread principale.
"""
from __future__ import annotations

import inspect
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

_vivi: set["Lavoro"] = set()


class Lavoro(QObject):
    finito = Signal(object)
    fallito = Signal(str)
    avanzamento = Signal(object)


class _Esecutore(QRunnable):
    def __init__(self, lavoro: Lavoro, funzione: Callable, args, kw):
        super().__init__()
        self.lavoro, self.funzione, self.args, self.kw = lavoro, funzione, args, kw

    def run(self) -> None:
        try:
            risultato = self.funzione(*self.args, **self.kw)
        except Exception as e:  # noqa: BLE001 — ogni errore va mostrato all'utente
            self.lavoro.fallito.emit(str(e) or e.__class__.__name__)
        else:
            self.lavoro.finito.emit(risultato)


def _accetta_avanzamento(funzione: Callable) -> bool:
    try:
        return "avanzamento" in inspect.signature(funzione).parameters
    except (TypeError, ValueError):
        return False


def esegui(funzione: Callable, *args, **kw) -> Lavoro:
    lavoro = Lavoro()
    _vivi.add(lavoro)
    lavoro.finito.connect(lambda _: _vivi.discard(lavoro))
    lavoro.fallito.connect(lambda _: _vivi.discard(lavoro))
    if _accetta_avanzamento(funzione) and "avanzamento" not in kw:
        kw["avanzamento"] = lavoro.avanzamento.emit
    QThreadPool.globalInstance().start(_Esecutore(lavoro, funzione, args, kw))
    return lavoro


def attendi_tutti(ms: int = 5000) -> bool:
    return QThreadPool.globalInstance().waitForDone(ms)
