import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.calculo_aco import calcular_barra_aco
from estrutcalc.core.selecao_perfil import barra_com_perfil, sugerir_perfil
from estrutcalc.design.perfil_i import PerfilI
from estrutcalc.materials.perfis_w import AVISO_CATALOGO, PERFIS, buscar, por_massa


def test_catalogo_coerente():
    nomes = [p.nome for p in PERFIS]
    assert len(nomes) == len(set(nomes)) >= 30
    for p in PERFIS:
        assert p.nome.startswith(f"W {int(p.nome.split()[1])} x") and abs(p.d - int(p.nome.split()[1])) / int(p.nome.split()[1]) < 0.15
        perfil = PerfilI(p.d / 1e3, p.bf / 1e3, p.tf / 1e3, p.tw / 1e3)               # dimensões válidas
        massa_geom = perfil.area * 7850
        assert 0.85 * p.massa <= massa_geom <= 1.0 * p.massa + 0.5, p.nome            # sem raios de concordância: um pouco abaixo da tabela


def test_buscar_e_ordem_por_massa():
    assert buscar("W 310 x 38,7").d == 310
    with pytest.raises(ValueError, match="não consta"):
        buscar("W 999 x 1")
    ms = [p.massa for p in por_massa()]
    assert ms == sorted(ms) and "memória" in AVISO_CATALOGO


def test_sugerir_perfil_mais_leve_que_atende():
    b = BarraAco(mx_sd=120e3, vsd=90e3, lb=3.0)
    perfil, r = sugerir_perfil(b)
    assert r.ok and perfil.massa == pytest.approx(min(p.massa for p in PERFIS if calcular_barra_aco(barra_com_perfil(b, p)).ok))
    mais_leves = [p for p in por_massa() if p.massa < perfil.massa]
    assert all(not calcular_barra_aco(barra_com_perfil(b, p)).ok for p in mais_leves)


def test_perfil_maior_para_esforco_maior():
    p1, _ = sugerir_perfil(BarraAco(mx_sd=60e3, vsd=50e3, lb=2.0))
    p2, _ = sugerir_perfil(BarraAco(mx_sd=250e3, vsd=150e3, lb=2.0))
    assert p2.massa > p1.massa


def test_nenhum_perfil_atende():
    with pytest.raises(ValueError, match="Nenhum perfil"):
        sugerir_perfil(BarraAco(mx_sd=5000e3, vsd=2000e3))


def test_painel_aplica_catalogo_e_sugere(qtbot):
    from estrutcalc.ui.painel_aco import PainelAco
    pan = PainelAco()
    qtbot.addWidget(pan)
    pan.combo_catalogo.setCurrentText("W 310 x 38,7")
    b = pan.ler()
    assert (b.d, b.bf, b.tf, b.tw) == pytest.approx((0.310, 0.165, 0.0097, 0.0058)) and b.laminado
    chamadas = []
    pan.calcular_pedido.connect(lambda: chamadas.append(1))
    pan.campo_mx.setValue(120.0)
    pan.campo_vsd.setValue(90.0)
    pan.sugerir_perfil_leve()
    assert chamadas and "mais leve" in pan.rotulo_catalogo.text() and "memória" in pan.rotulo_catalogo.text()
    pan.campo_mx.setValue(90000.0)
    pan.sugerir_perfil_leve()
    assert "Nenhum perfil" in pan.rotulo_catalogo.text()
