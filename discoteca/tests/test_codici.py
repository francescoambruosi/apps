from discoteca.fonti.codici import normalizza_barcode, varianti_barcode, ean_valido


def test_normalizza():
    assert normalizza_barcode(" 0 77774-6440 2 4\n") == "077774644024"


def test_varianti_upc_ean():
    assert varianti_barcode("077774644024") == ["077774644024", "0077774644024"]
    assert varianti_barcode("0077774644024") == ["0077774644024", "077774644024"]
    assert varianti_barcode("8012345678906") == ["8012345678906"]


def test_varianti_input_sporco_e_vuoto():
    assert varianti_barcode("0-77774 644024") == ["077774644024", "0077774644024"]
    assert varianti_barcode("  ") == []


def test_ean_valido():
    assert ean_valido("4006381333931") is True
    assert ean_valido("4006381333932") is False
    assert ean_valido("036000291452") is True   # UPC-A
    assert ean_valido("96385074") is True        # EAN-8
    assert ean_valido("123") is False
