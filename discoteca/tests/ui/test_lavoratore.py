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


def test_collegare_dopo_esegui_non_perde_il_risultato(qapp):
    # Il lavoro finisce prima che il chiamante colleghi lo slot: il risultato deve arrivare lo stesso.
    import time
    l = esegui(lambda: "presto")
    time.sleep(0.2)
    assert aspetta(l, "finito") == ["presto"]


def test_attendi_tutti_avvia_anche_i_lavori_in_attesa(qapp):
    fatto = []
    esegui(lambda: fatto.append(1))
    assert attendi_tutti(3000) is True
    assert fatto == [1]


def test_almeno_quattro_thread(qapp):
    # Import e invio della coda occupano un thread a lungo: la ricerca non deve restare in fila.
    from PySide6.QtCore import QThreadPool
    QThreadPool.globalInstance().setMaxThreadCount(1)
    esegui(lambda: None)
    assert QThreadPool.globalInstance().maxThreadCount() >= 4
    attendi_tutti(3000)
