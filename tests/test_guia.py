"""Guia passo a passo: o estado vem do projeto, do arquivo novo à lista de materiais."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from estrutcalc.cad.modelo import Desenho, Linha
from estrutcalc.ui.guia import CHAVES, PASSOS
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.painel_lancamento import EIXO
from tests.test_ui_lancamento import lancar_sala


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    j.dock_guia.show()
    return j


def test_flutua_liga_e_desliga(janela):
    assert janela.dock_guia.isFloating() and janela.dock_guia.isVisible()
    janela.acao_guia().trigger()
    assert not janela.dock_guia.isVisible()


def test_do_inicio_ao_resultado(janela, tmp_path):
    g, pan = janela.guia, janela.painel_lancamento

    def aberto():
        g.atualizar()
        return CHAVES[g.atual]
    assert aberto() == "arquivo" and not g.feitos
    janela.salvar_projeto(str(tmp_path / "a.ecalc"))
    assert aberto() == "base"
    d = Desenho()
    d.adicionar(Linha(camada="0", p1=(0, 0), p2=(5, 0)), empilhar=False)
    pan.definir_base(d)
    assert aberto() == "escala" and not g.caixa.isHidden()
    g.executar()
    assert pan.ferramenta == "Calibrar" and aberto() == "escala"          # abrir a ferramenta não é conferir
    pan.calibrar_base((0, 0), (5, 0), 5.0)
    assert aberto() == "eixos"
    g.executar()
    assert pan.ferramenta == EIXO
    lancar_sala(pan)
    assert aberto() == "pavimentos"
    g.caixa.click()
    assert CHAVES[g.atual] == "dados"
    g.caixa.click()
    assert CHAVES[g.atual] == "calcular" and "verificar" in g.feitos
    g.executar()
    assert aberto() == "memoria"
    assert janela.gerar_relatorio_lancamento(str(tmp_path / "m.pdf"))
    assert aberto() == "materiais"
    assert janela.exportar_materiais(str(tmp_path / "l.pdf"), "pdf")
    g.atualizar()
    assert g.feitos == set(CHAVES)
    pan.copiar_pavimento()                                                 # mudou o modelo: resultado e PDFs ficam velhos
    g.atualizar()
    assert not {"calcular", "memoria", "materiais"} & g.feitos
    pan.definir_base(Desenho.de_dict(d.para_dict()))
    g.atualizar()
    assert "escala" not in g.feitos
    janela.novo_projeto()
    assert not g.feitos and g.atual == 0


def test_todos_os_botoes_agem_sem_planta(janela, monkeypatch):
    chamados = []
    for nome in ("_dialogo_salvar", "_dialogo_memoria_lancamento"):
        monkeypatch.setattr(janela, nome, lambda n=nome: chamados.append(n))
    monkeypatch.setattr(janela, "_dialogo_materiais", lambda f: chamados.append(f))
    monkeypatch.setattr(janela.painel_lancamento, "dialogo_base", lambda: chamados.append("base"))
    monkeypatch.setattr(janela, "mostrar_erro", chamados.append)
    for i in range(len(PASSOS)):
        janela.guia.ir_para(i)
        janela.guia.executar()
    assert len(chamados) == 5 and janela.painel_lancamento.iniciado
