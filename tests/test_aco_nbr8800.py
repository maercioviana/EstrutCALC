import math

import pytest
from estrutcalc.design.aco_nbr8800 import (E_ACO, G_ACO, cb_momentos, chi, cortante, fator_q, interacao, momento_x,
                                           momento_y, resistencia_compressao, resistencia_tracao)
from estrutcalc.design.perfil_i import PerfilI
from estrutcalc.materials.aco_estrutural import A36, A572_50, AcoEstrutural

MM = 1e-3


def perfil(d=300, bf=150, tf=10, tw=6):
    return PerfilI(d * MM, bf * MM, tf * MM, tw * MM)


def test_chi_curva_unica():
    assert chi(0.0) == pytest.approx(1.0)
    assert chi(1.0) == pytest.approx(0.658)
    assert chi(1.5) == pytest.approx(0.658 ** 2.25)
    assert chi(2.0) == pytest.approx(0.877 / 4)
    assert chi(1.5) == pytest.approx(0.877 / 1.5**2, rel=2e-3)  # continuidade


def test_cb():
    assert cb_momentos(1.0, 1.0, 1.0, 1.0) == pytest.approx(1.0)
    assert cb_momentos(1.0, 0.75, 1.0, 0.75) == pytest.approx(12.5 / 11)       # carga uniforme biapoiada
    assert cb_momentos(10.0, 0.0, 0.0, 0.0) == 3.0      # limitado a 3,0


def test_modulos_do_aco():
    assert E_ACO == 200e9 and G_ACO == 77e9


def test_fator_q_mesa_compacta_e_esbelta():
    q = fator_q(perfil(tw=8), A36, laminado=False)   # h/tw = 35 ≤ 1,49·√(E/fy) = 42,1
    assert q["Qs"] == 1.0 and q["Qa"] == 1.0
    assert fator_q(perfil(), A36, laminado=False)["Qa"] < 1.0   # h/tw = 46,7 > 42,1: alma esbelta na compressão
    kc = 4 / math.sqrt(288 / 8)
    # b/t = 25: entre 0,64·√(E·kc/fy) = 14,8 e 1,17·√(E·kc/fy) = 27,0 -> faixa intermediária
    medio = fator_q(perfil(d=300, bf=300, tf=6, tw=8), A36, laminado=False)
    assert medio["Qs"] == pytest.approx(1.415 - 0.65 * 25 * math.sqrt(250e6 / (kc * 200e9)), rel=1e-9)
    # b/t = 33,3 > 27,0 -> mesa esbelta
    esbelto = fator_q(perfil(d=300, bf=400, tf=6, tw=8), A36, laminado=False)
    assert esbelto["Qs"] == pytest.approx(0.90 * 200e9 * kc / (250e6 * (200 / 6) ** 2), rel=1e-9)
    assert esbelto["Qs"] < medio["Qs"] < 1.0


def test_tracao_escoamento_e_ruptura():
    p = perfil()
    assert resistencia_tracao(p, A36)["N_rd"] == pytest.approx(4680e-6 * 250e6 / 1.10)
    r = resistencia_tracao(p, A36, area_furos=1500e-6)
    assert r["N_rd"] == pytest.approx((4680 - 1500) * 1e-6 * 400e6 / 1.35)
    assert r["governa"] == "ruptura da seção líquida"


def test_compressao_pilar_curto_e_longo():
    p = perfil(tw=8)
    curto = resistencia_compressao(p, A36, False, 0.1, 0.1, 0.1)
    assert curto["N_rd"] == pytest.approx(5240e-6 * 250e6 / 1.10, rel=1e-3)
    longo = resistencia_compressao(p, A36, False, 4.0, 4.0, 4.0)
    ney = math.pi**2 * 200e9 * p.Iy / 16.0
    assert longo["Ne"] <= ney * (1 + 1e-9)
    l0 = math.sqrt(5240e-6 * 250e6 / longo["Ne"])
    assert longo["lambda0"] == pytest.approx(l0)
    assert longo["N_rd"] == pytest.approx(chi(l0) * 5240e-6 * 250e6 / 1.10)
    assert longo["N_rd"] < curto["N_rd"]


def test_momento_x_viga_travada_compacta():
    r = momento_x(perfil(), A36, False, Lb=1.0, cb=1.0)
    assert r["M_rd"] == pytest.approx(552_600e-9 * 250e6 / 1.10, rel=1e-6)   # Zx·fy/γa1 = 125,6 kN·m
    assert r["governa"] == "plastificação"


def test_flt_continuidade_em_lp_e_lr_e_queda_com_lb():
    p = perfil()
    base = momento_x(p, A36, False, Lb=1.0, cb=1.0)
    lp, lr = base["Lp"], base["Lr"]
    assert 0 < lp < lr
    mp_ = momento_x(p, A36, False, Lb=lp * 0.9999, cb=1.0)["mn_flt"]
    mp2 = momento_x(p, A36, False, Lb=lp * 1.0001, cb=1.0)["mn_flt"]
    assert mp2 == pytest.approx(mp_, rel=2e-3)
    ma = momento_x(p, A36, False, Lb=lr * 0.9999, cb=1.0)["mn_flt"]
    mb = momento_x(p, A36, False, Lb=lr * 1.0001, cb=1.0)["mn_flt"]
    assert mb == pytest.approx(ma, rel=1e-2)    # Mcr(λr) ≈ Mr (a norma usa a constante aproximada 0,039)
    valores = [momento_x(p, A36, False, Lb=L, cb=1.0)["M_rd"] for L in (1.0, 2.0, 3.0, 5.0, 8.0)]
    assert all(a >= b for a, b in zip(valores, valores[1:]))


def test_cb_aumenta_a_resistencia_flt_ate_o_limite_mp():
    p = perfil()
    a = momento_x(p, A36, False, Lb=4.0, cb=1.0)["M_rd"]
    b = momento_x(p, A36, False, Lb=4.0, cb=1.136)["M_rd"]
    assert b > a
    assert momento_x(p, A36, False, Lb=4.0, cb=3.0)["M_rd"] <= 552_600e-9 * 250e6 / 1.10 + 1e-6


def test_alma_esbelta_fora_do_escopo():
    with pytest.raises(ValueError, match="alma esbelta"):
        momento_x(perfil(d=1000, tw=4), A36, False, Lb=1.0, cb=1.0)


def test_mesa_semicompacta_reduz_o_momento_plastico():
    comp = momento_x(perfil(bf=150, tf=10), A36, False, Lb=0.5, cb=1.0)
    semi = momento_x(perfil(bf=250, tf=10), A36, False, Lb=0.5, cb=1.0)   # b/t = 12,5 > λp = 10,75
    zx_comp, zx_semi = perfil(bf=150, tf=10).Zx, perfil(bf=250, tf=10).Zx
    assert semi["M_rd"] / zx_semi < comp["M_rd"] / zx_comp


def test_momento_y():
    p = perfil()
    r = momento_y(p, A36, False)
    assert r["M_rd"] == pytest.approx(min(p.Zy * 250e6, 1.5 * p.Wy * 250e6) / 1.10, rel=1e-6)


def test_cortante_plastico():
    p = perfil()
    assert cortante(p, A36)["V_rd"] == pytest.approx(0.60 * 300e-3 * 6e-3 * 250e6 / 1.10)
    # alma esbelta: resistência menor que a plástica
    p2 = perfil(d=1000, tw=4)
    assert cortante(p2, A36)["V_rd"] < 0.60 * p2.d * p2.tw * 250e6 / 1.10


def test_interacao_flexo_compressao():
    assert interacao(500, 1000, 30, 100, 0, 100) == pytest.approx(0.5 + 8 / 9 * 0.3)
    assert interacao(100, 1000, 30, 100, 0, 100) == pytest.approx(0.05 + 0.3)
    assert interacao(0, 1000, 0, 100, 0, 100) == 0.0


def test_acos_predefinidos():
    assert (A36.fy, A36.fu) == (250e6, 400e6)
    assert (A572_50.fy, A572_50.fu) == (345e6, 450e6)
    with pytest.raises(ValueError):
        AcoEstrutural("x", 0, 400)


# ---- cobertura dos ramos de perfil laminado e das proteções (revisão geral) ----
def test_fator_q_mesa_laminada_nas_tres_faixas():
    ef = math.sqrt(200e9 / 250e6)
    ok = fator_q(perfil(bf=300, tf=10, tw=8), A36, laminado=True)            # b/t = 15 ≤ 0,56·√(E/fy) = 15,84
    assert ok["Qs"] == 1.0
    medio = fator_q(perfil(bf=360, tf=10, tw=8), A36, laminado=True)          # b/t = 18: faixa intermediária
    assert medio["Qs"] == pytest.approx(1.415 - 0.74 * 18 * math.sqrt(250e6 / 200e9), rel=1e-9)
    esbelto = fator_q(perfil(bf=640, tf=10, tw=8), A36, laminado=True)        # b/t = 32 > 1,03·√(E/fy) = 29,1
    assert esbelto["Qs"] == pytest.approx(0.69 * 200e9 / (250e6 * 32**2), rel=1e-9)
    assert ef == pytest.approx(28.28, abs=0.01)


def test_flm_laminado_semicompacta_e_esbelta():
    fy, e = 250e6, 200e9
    sr = 0.3 * fy
    for bf, esbelta in ((250, False), (600, True)):
        p = perfil(bf=bf, tf=10, tw=8)
        lam = bf / 2 / 10
        mp = min(p.Zx * fy, 1.5 * p.Wx * fy)
        mr = (fy - sr) * p.Wx
        lp, lr = 0.38 * math.sqrt(e / fy), 0.83 * math.sqrt(e / (fy - sr))
        esperado = (min(0.69 * e * p.Wx / lam**2, mp) if esbelta else mp - (mp - mr) * (lam - lp) / (lr - lp))
        assert lam > (lr if esbelta else lp)
        assert momento_x(p, A36, True, Lb=0.3, cb=1.0)["mn_flm"] == pytest.approx(esperado, rel=1e-9)


def test_momento_y_laminado_intermediario_e_esbelto():
    fy, e = 250e6, 200e9
    sr = 0.3 * fy
    for bf, esbelta in ((250, False), (600, True)):
        p = perfil(bf=bf, tf=10, tw=8)
        lam = bf / 2 / 10
        mp = min(p.Zy * fy, 1.5 * p.Wy * fy)
        lp, lr = 0.38 * math.sqrt(e / fy), 0.83 * math.sqrt(e / (fy - sr))
        esperado = (min(0.69 * e * p.Wy / lam**2, mp) if esbelta
                    else mp - (mp - (fy - sr) * p.Wy) * (lam - lp) / (lr - lp))
        assert momento_y(p, A36, True)["Mn"] == pytest.approx(esperado, rel=1e-9)


def test_protecoes_de_entrada_do_aco():
    p = perfil(tw=8)
    with pytest.raises(ValueError):
        resistencia_tracao(p, A36, area_furos=1.0)                      # furos maiores que a seção
    with pytest.raises(ValueError):
        resistencia_compressao(p, A36, False, 0.0, 3.0, 3.0)
    with pytest.raises(ValueError):
        momento_x(p, A36, False, Lb=0.0, cb=1.0)
    assert interacao(10, 0, 1, 1, 0, 1) == math.inf
