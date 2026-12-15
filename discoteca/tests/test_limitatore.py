from conftest import Orologio
from discoteca.fonti.limitatore import Limitatore


def test_finestra_al_minuto():
    o = Orologio()
    lim = Limitatore(60, orologio=o, dormi=o.dormi)
    for _ in range(60):
        lim.attendi()
        o.t += 0.5
    assert o.dormite == []
    lim.attendi()  # 61ª chiamata a t=+30 s: attende fino a +60 s dalla prima
    assert o.dormite == [30.0]


def test_intervallo_minimo():
    o = Orologio()
    lim = Limitatore(60, intervallo_minimo=1.0, orologio=o, dormi=o.dormi)
    lim.attendi()
    o.t += 0.3
    lim.attendi()
    assert o.dormite == [0.7]


def test_thread_contemporanei_rispettano_la_distanza():
    # Import, invio della coda e ricerca usano lo stesso client da thread diversi.
    import threading
    import time
    lim = Limitatore(60, intervallo_minimo=0.2)
    via = threading.Barrier(4)
    istanti = []

    def chiama():
        via.wait()
        lim.attendi()
        istanti.append(time.monotonic())

    thread = [threading.Thread(target=chiama) for _ in range(4)]
    for t in thread:
        t.start()
    for t in thread:
        t.join(10)
    istanti.sort()
    distanze = [b - a for a, b in zip(istanti, istanti[1:])]
    assert min(distanze) >= 0.19, distanze
