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
