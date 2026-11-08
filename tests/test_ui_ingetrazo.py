import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json

import pytest
from PySide6.QtGui import QColor, QPixmap
from estrutcalc.bridge.ingetrazo import ClienteIngeTrazo
from estrutcalc.ui.janela import JanelaPrincipal
from tests.test_bridge_ingetrazo import ServidorFalso


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def servidor_com(tmp_path, grupos_do_modelo=None, erro_python=None):
    png = tmp_path / "viewport.png"
    pix = QPixmap(64, 48)
    pix.fill(QColor("#336699"))
    pix.save(str(png))

    def resposta(req):
        t = req["tool"]
        if t == "query_model":
            return {"ok": True, "result": {"groups": 1, "group_names": ["Engenheiro"], "faces": 0}}
        if t == "run_python":
            if erro_python:
                return {"ok": True, "result": {"stdout": "", "stderr": "Traceback", "error": erro_python, "changed": False}}
            if "ECALC_JSON" in req["args"]["code"]:
                dados = grupos_do_modelo or []
                return {"ok": True, "result": {"stdout": "ECALC_JSON=" + json.dumps(dados) + "\n", "stderr": "",
                                               "error": None, "changed": False}}
            return {"ok": True, "result": {"stdout": "elementos enviados\n", "stderr": "", "error": None, "changed": True}}
        if t == "screenshot":
            return {"ok": True, "result": {"path": str(png), "width": 64, "height": 48}}
        if t in ("undo", "redo"):
            return {"ok": True, "result": {"ok": True}}
        return {"ok": False, "error": "ValueError: tool"}

    return ServidorFalso(resposta)


def test_botoes_do_ingetrazo_existem(janela):
    p = janela.painel_3d
    for nome in ("enviar_ingetrazo_pedido", "ler_ingetrazo_pedido", "capturar_ingetrazo_pedido",
                 "desfazer_ingetrazo_pedido", "testar_ingetrazo_pedido"):
        assert hasattr(p, nome)


def test_testar_conexao(janela, tmp_path):
    s = servidor_com(tmp_path)
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.testar_ingetrazo()
        assert "Engenheiro" in janela.painel_resultados.toPlainText() or "conectado" in janela.statusBar().currentMessage()
    finally:
        s.fechar()


def test_enviar_cena_manda_o_codigo_com_os_elementos(janela, tmp_path):
    s = servidor_com(tmp_path)
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.montar_cena_3d()
        janela.enviar_ao_ingetrazo()
        req = s.requisicoes[-1]
        assert req["tool"] == "run_python" and "EstrutCALC - " in req["args"]["code"]
        assert req["args"]["code"].count("'P") >= 9      # nomes dos pilares do pórtico padrão
        assert "enviado" in janela.statusBar().currentMessage().lower()
    finally:
        s.fechar()


def test_enviar_cena_vazia_avisa_sem_chamar_a_ponte(janela, tmp_path):
    s = servidor_com(tmp_path)
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.enviar_ao_ingetrazo()
        assert s.requisicoes == [] and "vazia" in janela.painel_resultados.toPlainText()
    finally:
        s.fechar()


def test_erro_do_python_do_ingetrazo_e_mostrado(janela, tmp_path):
    s = servidor_com(tmp_path, erro_python="NameError: x")
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.montar_cena_3d()
        janela.enviar_ao_ingetrazo()
        assert "NameError" in janela.painel_resultados.toPlainText()
    finally:
        s.fechar()


def test_ler_modelo_vira_cena_sem_os_grupos_do_proprio_estrutcalc(janela, tmp_path):
    grupos = [["Pilar A", "", [[0, 0, 0], [0.3, 0, 0], [0.3, 0.3, 3.0]]],
              ["EstrutCALC - P1-1", "", [[0, 0, 0], [1, 1, 1]]]]
    s = servidor_com(tmp_path, grupos_do_modelo=grupos)
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.ler_do_ingetrazo()
        assert [e.nome for e in janela.cena] == ["Pilar A"]
        e = janela.cena[0]
        assert e.p0 == pytest.approx((0.15, 0.15, 0.0)) and e.p1 == pytest.approx((0.15, 0.15, 3.0))
    finally:
        s.fechar()


def test_capturar_e_desfazer(janela, tmp_path):
    s = servidor_com(tmp_path)
    try:
        janela.cliente_ingetrazo = ClienteIngeTrazo(porta=s.porta)
        janela.capturar_ingetrazo()
        assert janela.painel_3d.rotulo_imagem.pixmap() is not None and not janela.painel_3d.rotulo_imagem.pixmap().isNull()
        janela.desfazer_ingetrazo()
        assert s.requisicoes[-1]["tool"] == "undo"
    finally:
        s.fechar()


def test_ponte_desligada_mostra_orientacao_sem_fechar(janela):
    janela.cliente_ingetrazo = ClienteIngeTrazo(porta=1, timeout_conexao=0.5)
    janela.montar_cena_3d()
    janela.enviar_ao_ingetrazo()
    assert janela.isVisible() and "ligue a ponte" in janela.painel_resultados.toPlainText()
