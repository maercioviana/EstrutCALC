import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import pytest
from estrutcalc.bridge.ingetrazo import ClienteIngeTrazo
from estrutcalc.ui.janela import JanelaPrincipal
from tests.test_ui_ingetrazo import servidor_com


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def caixa_json(nome, layer, mn, mx):
    (x0, y0, z0), (x1, y1, z1) = mn, mx
    return [nome, layer, [[x0, y0, z0], [x1, y1, z1]]]


GRUPOS = [caixa_json(f"Pilar {i}", "Pilares", (x - .125, y - .125, 0), (x + .125, y + .125, 2.6))
          for i, (x, y) in enumerate(((0, 0), (4, 0), (4, 5), (0, 5)), 1)] + [
    caixa_json("Viga S", "Vigas", (0, -.1, 2.6), (4, .1, 3.0)), caixa_json("Viga N", "Vigas", (0, 4.9, 2.6), (4, 5.1, 3.0)),
    caixa_json("Viga O", "Vigas", (-.1, 0, 2.6), (.1, 5, 3.0)), caixa_json("Viga L", "Vigas", (3.9, 0, 2.6), (4.1, 5, 3.0)),
    caixa_json("Laje 1", "Lajes", (0, 0, 2.88), (4, 5, 3.0)), caixa_json("Engenheiro", "", (0, 0, 0), (.7, .2, 1.7))]


def com_modelo(janela, tmp_path):
    s = servidor_com(tmp_path, grupos_do_modelo=GRUPOS)
    janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
    janela.ler_do_ingetrazo()
    return s


def test_painel_tem_os_controles_da_descida(janela):
    p = janela.painel_3d
    for nome in ("campo_gamma_c", "campo_gamma_alv", "campo_g_adic", "campo_q_laje", "campo_tol", "combo_viga_cargas",
                 "combo_pilar_cargas", "calcular_cargas_pedido", "enviar_viga_pedido", "enviar_pilar_pedido"):
        assert hasattr(p, nome)


def test_ler_do_ingetrazo_classifica_e_avisa_do_que_ignorou(janela, tmp_path):
    s = com_modelo(janela, tmp_path)
    try:
        cats = sorted(e.categoria for e in janela.cena)
        assert cats == ["laje", "pilar"] * 0 + sorted(["pilar"] * 4 + ["viga"] * 4 + ["laje"])
        assert "Engenheiro" in janela.painel_resultados.toPlainText()          # aviso do grupo ignorado
    finally:
        s.fechar()


def test_calcular_descida_mostra_tabelas_e_equilibrio(janela, tmp_path):
    s = com_modelo(janela, tmp_path)
    try:
        janela.calcular_descida_cargas()
        r = janela.resultado_cargas
        assert len(r.pilares) == 4 and len(r.vigas) == 4 and len(r.lajes) == 1
        assert r.total_descido_g == pytest.approx(r.total_aplicado_g)
        texto = janela.painel_resultados.toPlainText()
        assert "Laje 1" in texto and "Pilar 1" in texto and "Viga S" in texto and "equilíbrio" in texto.lower()
        p3 = janela.painel_3d
        assert p3.combo_viga_cargas.count() == 4 and p3.combo_pilar_cargas.count() == 4
    finally:
        s.fechar()


def test_parametros_do_painel_chegam_ao_calculo(janela, tmp_path):
    s = com_modelo(janela, tmp_path)
    try:
        janela.painel_3d.campo_q_laje.setValue(5.0)
        janela.calcular_descida_cargas()
        assert janela.resultado_cargas.total_aplicado_q == pytest.approx(5.0 * 20)
    finally:
        s.fechar()


def test_enviar_viga_ao_modulo_de_viga(janela, tmp_path):
    s = com_modelo(janela, tmp_path)
    try:
        janela.calcular_descida_cargas()
        janela.enviar_viga_ao_modulo("Viga S")
        v = next(v for v in janela.resultado_cargas.vigas if v.nome == "Viga S")
        assert janela.campo_vaos.text() == "4"
        assert janela.campo_g.value() == pytest.approx(v.g_linear, abs=0.01)
        assert janela.campo_q.value() == pytest.approx(v.q_linear, abs=0.01)
        assert janela.campo_b.value() == pytest.approx(20.0) and janela.campo_h.value() == pytest.approx(40.0)
        assert janela.projeto.cargas_g == pytest.approx(v.g_linear * 1e3, rel=0.01)
        assert janela.pilha_desfazer.canUndo()
    finally:
        s.fechar()


def test_enviar_pilar_ao_modulo_de_pilar(janela, tmp_path):
    s = com_modelo(janela, tmp_path)
    try:
        janela.calcular_descida_cargas()
        janela.enviar_pilar_ao_modulo("Pilar 1")
        p = next(p for p in janela.resultado_cargas.pilares if p.nome == "Pilar 1")
        pp = janela.painel_pilar
        assert pp.campo_nk.value() == pytest.approx(p.ng + p.nq, abs=0.1)
        assert pp.campo_b.value() == pytest.approx(25.0) and pp.campo_h.value() == pytest.approx(25.0)
        assert pp.campo_le_h.value() == pytest.approx(2.6)
    finally:
        s.fechar()


def test_descida_sem_elementos_estruturais_avisa(janela):
    janela.cena = []
    janela.calcular_descida_cargas()
    assert "não tem pilares" in janela.painel_resultados.toPlainText()
    assert janela.resultado_cargas is None


def test_descida_do_portico_do_proprio_projeto(janela):
    janela.montar_cena_3d()
    janela.calcular_descida_cargas()
    r = janela.resultado_cargas
    assert r is not None and len(r.pilares) == 9 and len(r.vigas) == 6
    assert r.total_descido_g == pytest.approx(r.total_aplicado_g, rel=1e-9)


def test_enviar_inexistente_nao_quebra(janela):
    janela.enviar_viga_ao_modulo("nao existe")
    janela.enviar_pilar_ao_modulo("nao existe")
    assert janela.isVisible()
