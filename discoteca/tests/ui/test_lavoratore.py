import threading

from PySide6.QtCore import QEventLoop, QTimer

from discoteca.ui.lavoratore import attendi_tutti, esegui


def aspetta(lavoro, segnale, ms=3000):
    risultati = []
    loop = QEventLoop()
    getattr(lavoro, segnale).connect(lambda v: (risultati.append(v), loop.quit()))
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    return risultati


def test_finito(qapp):
    l = esegui(lambda: 41 + 1)
    assert aspetta(l, "finito") == [42]


def test_fallito(qapp):
    def rotta():
        raise ValueError("no")
    assert aspetta(esegui(rotta), "fallito") == ["no"]


def test_avanzamento_e_thread(qapp):
    principale = threading.get_ident()
    visti = {}

    def lavoro(n, avanzamento):
        visti["lavoro"] = threading.get_ident()
        for i in range(n):
            avanzamento(i)
        return "ok"

    l = esegui(lavoro, 3)
    passi = []
    l.avanzamento.connect(passi.append)
    l.finito.connect(lambda _: visti.setdefault("slot", threading.get_ident()))
    assert aspetta(l, "finito") == ["ok"]
    qapp.processEvents()
    assert passi == [0, 1, 2]
    assert visti["lavoro"] != principale
    assert visti["slot"] == principale


def test_attendi_tutti(qapp):
    esegui(lambda: None)
    assert attendi_tutti(3000) is True
