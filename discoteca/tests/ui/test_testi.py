from discoteca.ui.testi import (
    FORMATI_FILTRO, SCALA_COPERTINA, SCALA_SUPPORTO, etichetta_formato, etichetta_stato,
)


def test_testi():
    assert etichetta_formato("Cassette") == "Cassetta"
    assert etichetta_formato("Vinyl") == "Vinile"
    assert etichetta_formato("Box Set") == "Box Set"
    assert etichetta_stato("errore") == "Errore invio"
    assert etichetta_stato("sincronizzato") == "Su Discogs"
    assert len(SCALA_SUPPORTO) == 8 and SCALA_SUPPORTO[0] == "Mint (M)"
    assert len(SCALA_COPERTINA) == 10 and SCALA_COPERTINA[:2] == ["Generic", "No Cover"]
    assert FORMATI_FILTRO == ["Vinyl", "CD", "Cassette"]
