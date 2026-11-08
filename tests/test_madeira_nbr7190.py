import math

import pytest
from estrutcalc.design.madeira_nbr7190 import (ED_1997, ED_2022, KM, SecaoRet, cisalhamento, compressao, flecha,
                                               flexao, flexo_tracao, resistencias_de_calculo, tracao)
from estrutcalc.materials.madeira import CLASSES, kmod

C30 = CLASSES["C30 (dicotiledônea)"]
SEC = SecaoRet(b=0.10, h=0.20)
MPA = 1e6


def test_kmod_longa_duracao_umidade_1_confirmado_2022():
    assert kmod("longa duração", "1") == pytest.approx(0.70)
    assert kmod("permanente", "3") == pytest.approx(0.6 * 0.8)
    with pytest.raises(ValueError):
        kmod("eterna", "1")


def test_classe_c30():
    assert (C30.fc0k, C30.fv0k, C30.ec0m) == (30 * MPA, 5 * MPA, 14500 * MPA)
    assert C30.ft0k == C30.fc0k      # padrão conservador


def test_resistencias_de_calculo():
    r = resistencias_de_calculo(C30, 0.70)
    assert r["fc0d"] == pytest.approx(0.7 * 30 * MPA / 1.4) and r["fc0d"] == pytest.approx(15 * MPA)
    assert r["ft0d"] == pytest.approx(0.7 * 30 * MPA / 1.8)
    assert r["fv0d"] == pytest.approx(0.7 * 5 * MPA / 1.8)
    assert r["fmd"] == r["fc0d"]                   # 2022: flexão = compressão paralela
    assert r["ec0ef"] == pytest.approx(0.7 * 14500 * MPA)


def test_secao():
    assert SEC.area == pytest.approx(0.02) and SEC.Wx == pytest.approx(0.1 * 0.04 / 6)
    assert SEC.Wy == pytest.approx(0.2 * 0.01 / 6) and SEC.ix == pytest.approx(0.2 / math.sqrt(12))
    with pytest.raises(ValueError):
        SecaoRet(0, 0.2)


def test_flexao_simples_e_obliqua_com_km_07():
    fmd = 15 * MPA
    r = flexao(5e3, 0.0, SEC, fmd)
    assert r["util"] == pytest.approx(7.5 * MPA / fmd)          # σ = 5000/6,667e-4 = 7,5 MPa
    assert KM == 0.7
    o = flexao(3e3, 0.5e3, SEC, fmd)
    sx, sy = 3e3 / SEC.Wx, 0.5e3 / SEC.Wy
    assert o["util"] == pytest.approx(max(sx / fmd + 0.7 * sy / fmd, 0.7 * sx / fmd + sy / fmd))
    assert o["item"] == ED_2022 or ED_2022 in o["item"]


def test_cisalhamento_retangular():
    r = cisalhamento(10e3, SEC, 0.7 * 5 * MPA / 1.8)
    assert r["tau"] == pytest.approx(1.5 * 10e3 / 0.02) and r["util"] == pytest.approx(0.75 * MPA / (0.7 * 5 * MPA / 1.8))
    assert ED_1997 in r["item"]


def test_tracao():
    r = tracao(100e3, SEC, 0.7 * 30 * MPA / 1.8)
    assert r["util"] == pytest.approx(5 * MPA / (0.7 * 30 * MPA / 1.8))


def test_compressao_curta_sem_excentricidade():
    p = resistencias_de_calculo(C30, 0.70)
    r = compressao(120e3, 0.0, 0.0, 1.0, 1.0, SEC, p["fc0d"], p["ec0ef"])
    assert r["classe"] == "curta" and r["lambda_max"] == pytest.approx(1.0 / (0.1 / math.sqrt(12)))
    assert r["util"] == pytest.approx(6 * MPA / p["fc0d"])


def test_compressao_medianamente_esbelta_a_mao():
    p = resistencias_de_calculo(C30, 0.70)
    nd, L0 = 50e3, 2.0
    r = compressao(nd, 0.0, 0.0, L0, L0, SEC, p["fc0d"], p["ec0ef"])
    assert r["classe"] == "medianamente esbelta"
    iy = 0.2 * 0.1**3 / 12
    fe = math.pi**2 * p["ec0ef"] * iy / L0**2
    ed = (L0 / 300) * fe / (fe - nd)
    wy = 0.2 * 0.1**2 / 6
    esperado = (nd / 0.02 + nd * ed / wy) / p["fc0d"]
    assert r["util"] == pytest.approx(esperado, rel=1e-9)
    assert ED_1997 in r["item"]


def test_compressao_esbelta_fora_do_escopo_e_carga_critica():
    p = resistencias_de_calculo(C30, 0.70)
    r = compressao(10e3, 0.0, 0.0, 3.5, 3.5, SEC, p["fc0d"], p["ec0ef"])     # λ = 121 > 80
    assert r["classe"] == "esbelta" and r["fora_escopo"]
    c = compressao(900e3, 0.0, 0.0, 2.0, 2.0, SEC, p["fc0d"], p["ec0ef"])    # Nd > FE
    assert c["util"] == math.inf
    assert compressao(10e3, 0, 0, 20.0, 20.0, SEC, p["fc0d"], p["ec0ef"])["lambda_max"] > 140


def test_flexo_compressao_curta():
    p = resistencias_de_calculo(C30, 0.70)
    r = compressao(60e3, 4e3, 0.0, 1.0, 1.0, SEC, p["fc0d"], p["ec0ef"])
    esperado = (60e3 / 0.02 + 4e3 / SEC.Wx) / p["fc0d"]
    assert r["util"] == pytest.approx(esperado)


def test_flexo_tracao():
    p = resistencias_de_calculo(C30, 0.70)
    r = flexo_tracao(50e3, 3e3, 0.0, SEC, p["ft0d"], p["fmd"])
    assert r["util"] == pytest.approx((50e3 / 0.02) / p["ft0d"] + (3e3 / SEC.Wx) / p["fmd"])


def test_flecha():
    r = flecha(2e3, 4.0, 0.7 * 14500 * MPA, SEC.Ix)
    esperado = 5 * 2e3 * 4.0**4 / (384 * 0.7 * 14500 * MPA * SEC.Ix)
    assert r["delta"] == pytest.approx(esperado) and r["limite"] == pytest.approx(4.0 / 200)
