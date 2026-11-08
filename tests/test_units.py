from estrutcalc.core.units import kN, to_kN, cm, to_cm, MPa, to_MPa


def test_conversoes_basicas():
    assert kN(1) == 1000
    assert cm(100) == 1.0
    assert MPa(30) == 30e6


def test_ida_e_volta():
    assert to_kN(kN(2.5)) == 2.5
    assert to_cm(cm(12)) == 12
    assert to_MPa(MPa(25)) == 25
