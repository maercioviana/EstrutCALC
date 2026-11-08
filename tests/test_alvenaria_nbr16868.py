import math

import pytest
from estrutcalc.design.alvenaria_nbr16868 import (ED_CONF, ED_MEM, cisalhamento, compressao_simples, fd_de_fk,
                                                  flexo_compressao_armada, fk_de_fpk, fpk_de_fbk, hef_efetivo,
                                                  nao_armada_tensoes, redutor)

MPA = 1e6
FYD = 500 * MPA / 1.15


def test_fpk_da_tabela_de_blocos_de_concreto():
    assert fpk_de_fbk(4) == pytest.approx(3.2) and fpk_de_fbk(16) == pytest.approx(10.4)
    assert fpk_de_fbk(8) == pytest.approx(6.0) and fpk_de_fbk(12) == pytest.approx(8.4)
    assert fpk_de_fbk(6) == pytest.approx(4.6)       # interpolação linear
    with pytest.raises(ValueError):
        fpk_de_fbk(20)


def test_fk_e_fd():
    assert fk_de_fpk(6.0) == pytest.approx(4.2)
    assert fk_de_fpk(6.0, material="tijolo") == pytest.approx(3.6)
    assert fk_de_fpk(6.0, argamassamento="parcial") == pytest.approx(4.2 * 0.8)
    assert fd_de_fk(4.2) == pytest.approx(2.1)      # γm = 2,0


def test_hef_e_redutor():
    assert hef_efetivo(2.6, "travado") == 2.6 and hef_efetivo(2.6, "livre") == 5.2
    assert redutor(0.0) == 1.0
    assert redutor(20.0) == pytest.approx(1 - 0.5**3)
    assert redutor(24.0) == pytest.approx(1 - 0.6**3)
    with pytest.raises(ValueError):
        hef_efetivo(2.6, "solto")


def test_compressao_simples():
    r = compressao_simples(300e3, 2.0, 0.14, 2.6, "travado", 2.1 * MPA)
    lam = 2.6 / 0.14
    assert r["lambda"] == pytest.approx(lam) and r["R"] == pytest.approx(1 - (lam / 40) ** 3)
    assert r["N_rd"] == pytest.approx(2.1 * MPA * 2.0 * 0.14 * r["R"])
    assert r["util"] == pytest.approx(300e3 / r["N_rd"]) and not r["fora_escopo"]
    assert ED_MEM in r["item"]


def test_compressao_esbelta_fora_do_limite():
    r = compressao_simples(100e3, 2.0, 0.14, 3.6, "livre", 2.1 * MPA)       # λ = 51
    assert r["fora_escopo"] and r["lambda"] > 24


def test_flexo_compressao_dominio_3_4_equilibrio():
    L, t, d, fd, nd, md = 4.0, 0.14, 3.6, 2.1 * MPA, 200e3, 400e3
    r = flexo_compressao_armada(nd, md, L, t, d, fd, FYD)
    assert r["ok"] and r["dominio"] == "3/4" and r["x"] / d > 0.23
    rc = 0.8 * r["x"] * t * fd
    assert rc - nd == pytest.approx(r["as_nec"] * r["sigma_s"], rel=1e-9)               # forças
    assert nd * (md / nd + d - L / 2) == pytest.approx(rc * (d - 0.4 * r["x"]), rel=1e-9)  # momentos
    assert r["sigma_s"] == pytest.approx(FYD)                                           # εs > εyd
    assert ED_CONF in r["item"]


def test_flexo_compressao_dominio_2_flexao_pura():
    r = flexo_compressao_armada(0.0, 100e3, 4.0, 0.14, 3.6, 2.1 * MPA, FYD)
    assert r["ok"] and r["dominio"] == "2" and r["x"] / 3.6 < 0.2308
    assert r["as_nec"] * FYD == pytest.approx(0.8 * r["x"] * 0.14 * 2.1 * MPA, rel=1e-9)


def test_flexo_compressao_secao_insuficiente_e_entradas():
    r = flexo_compressao_armada(200e3, 5000e3, 4.0, 0.14, 3.6, 2.1 * MPA, FYD)
    assert not r["ok"] and "insuficiente" in r["mensagem"]
    with pytest.raises(ValueError):
        flexo_compressao_armada(-1.0, 0.0, 4.0, 0.14, 3.6, 2.1 * MPA, FYD)
    with pytest.raises(ValueError):
        flexo_compressao_armada(1.0, 0.0, 4.0, 0.14, 4.5, 2.1 * MPA, FYD)    # d > L


def test_nao_armada_tensoes_e_tracao():
    ok = nao_armada_tensoes(300e3, 10e3, 2.0, 0.14, 2.1 * MPA)
    assert ok["sigma_max"] == pytest.approx(300e3 / 0.28 + 10e3 / (0.14 * 4 / 6)) and not ok["tracao"]
    assert ok["util"] == pytest.approx(ok["sigma_max"] / (2.1 * MPA))
    assert nao_armada_tensoes(300e3, 200e3, 2.0, 0.14, 2.1 * MPA)["tracao"]


def test_cisalhamento():
    r = cisalhamento(30e3, 2.0, 0.14, 0.5 * MPA, 0.15 * MPA, 1.4 * MPA)
    assert r["fvk"] == pytest.approx(0.40 * MPA)
    assert r["V_rd"] == pytest.approx(0.40 * MPA / 2.0 * 0.14 * 2.0)
    assert r["util"] == pytest.approx(30e3 / r["V_rd"])
    assert cisalhamento(1.0, 2.0, 0.14, 10 * MPA, 0.15 * MPA, 1.4 * MPA)["fvk"] == pytest.approx(1.4 * MPA)  # limite
