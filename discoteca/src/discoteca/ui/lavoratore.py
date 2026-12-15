"""Esecuzione di funzioni lente in background, con risultati via segnali Qt.

I segnali vivono in un QObject creato nel thread dell'interfaccia: le emissioni dal
thread di lavoro arrivano in coda e gli slot girano nel thread principale.
L'avvio è rimandato al giro successivo del ciclo eventi: così il chiamante può collegare
gli slot dopo esegui() senza perdere emissioni troppo rapide.
"""
from __future__ import annotations

import inspect
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Signal

_vivi: set["Lavoro"] = set()
_in_attesa: list["_Esecutore"] = []
MINIMO_THREAD = 4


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
    pool = QThreadPool.globalInstance()
    if pool.maxThreadCount() < MINIMO_THREAD:
        # i lavori sono quasi tutti attese di rete: più thread dei core non pesano
        pool.setMaxThreadCount(MINIMO_THREAD)
    esecutore = _Esecutore(lavoro, funzione, args, kw)
    _in_attesa.append(esecutore)
    QTimer.singleShot(0, lambda: _avvia(esecutore))
    return lavoro


def _avvia(esecutore: "_Esecutore") -> None:
    if esecutore in _in_attesa:
        _in_attesa.remove(esecutore)
        QThreadPool.globalInstance().start(esecutore)


def attendi_tutti(ms: int = 5000) -> bool:
    """Avvia i lavori ancora in attesa e aspetta che finiscano tutti (es. alla chiusura)."""
    for esecutore in list(_in_attesa):
        _avvia(esecutore)
    return QThreadPool.globalInstance().waitForDone(ms)
