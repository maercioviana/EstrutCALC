"""Pilar girado, seta de edição, vistas e correções autorizadas."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import math

import pytest
from matplotlib.figure import Figure
from PySide6.QtCore import QPoint, Qt

from estrutcalc.cad import ponte
from estrutcalc.core import correcoes as cr
from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv
from estrutcalc.core import vistas as vs
from estrutcalc.ui.dialogos_lancamento import DialogoCorrecoes, DialogoElemento
from estrutcalc.ui.janela import JanelaPrincipal
from tests.test_ui_lancamento import lancar_sala


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.resize(1280, 800)
    j.show()
    return j


@pytest.fixture
def pan(janela):
    lancar_sala(janela.painel_lancamento)
    return janela.painel_lancamento


# ---------------------------------------------------------------- giro
def test_giro_geometria():
    p = pv.PilarP("P1", 1, 2, 0.20, 0.40)
    pv.definir_giro(p, 90)
    assert (p.bx, p.by, p.ang) == (0.40, 0.20, 0)
    pv.definir_giro(p, 210)
    assert p.ang == pytest.approx(30)
    x0, y0, x1, y1 = pv.limites_pilar(p)
    assert x1 - x0 == pytest.approx(0.4 * math.cos(math.pi / 6) + 0.2 * 0.5)
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == pytest.approx((1, 2))
    fora = (1 + 0.17, 2 - 0.09)                              # dentro da caixa sem giro, fora do pilar girado
    assert pv.distancia_pilar(p, *fora) > 0 and pv.distancia_pilar(p, 1, 2) == 0


def test_giro_vai_e_volta_pelo_desenho():
    ed = pv.Edificio()
    ed.pilares.append(pv.PilarP("P1", 1, 2, 0.20, 0.40, ang=30))
    volta, _ = ponte.desenho_para_pavimento(ponte.pavimento_para_desenho(ed))
    a, b = pv.cantos_pilar(ed.pilares[0]), pv.cantos_pilar(volta.pilares[0])
    assert {(round(x, 3), round(y, 3)) for x, y in a} == {(round(x, 3), round(y, 3)) for x, y in b}


def test_giro_nao_muda_cargas_e_fundacao_acompanha(janela, pan):
    antes = janela.calcular_lancamento()
    nk = [f.nk for f in antes.fundacoes] if hasattr(antes.fundacoes[0], "nk") else (antes.total_g, antes.total_q)
    pan.campo_ang.setValue(30)
    pan.selecao = [p.nome for p in pan.modelo.pavimentos[0].pilares]
    pan.aplicar_secoes()
    assert all(p.ang == 30 for p in pan.modelo.pavimentos[0].pilares)
    r = janela.calcular_lancamento()
    assert ([f.nk for f in r.fundacoes] if hasattr(r.fundacoes[0], "nk") else (r.total_g, r.total_q)) == pytest.approx(nk)
    assert {f.ang for f in r.fundacoes if "isolada" in f.tipo} <= {30}
    copia = me.de_dict(me.para_dict(pan.modelo))
    assert copia.pavimentos[0].pilares[0].ang == 30


def test_lanca_pilar_ja_girado(janela):
    pan = janela.painel_lancamento
    pan.comecar_do_zero()
    pan.campo_ang.setValue(45)
    pan.mover_cursor(1, 1)
    pan.clicar(1, 1)
    pan.clicar(3, 1)                                         # vários seguidos, sem voltar à barra
    assert [p.ang for p in pan.modelo.pavimentos[0].pilares] == [45, 45]


# ---------------------------------------------------------------- seta
@pytest.mark.parametrize("ferramenta", ["Pilar", "Viga", "Laje", "Apagar", "Corte"])
def test_esc_devolve_a_seta(pan, ferramenta):
    pan.definir_ferramenta(ferramenta)
    assert pan.tela.cursor().shape() == Qt.CrossCursor
    pan.tecla("esc")
    assert pan.ferramenta == "Selecionar" and pan.tela.cursor().shape() == Qt.ArrowCursor
    pan.clicar(0, 0)
    assert len(pan.selecao) == 1


def test_duplo_clique_edita(qtbot, pan, monkeypatch):
    pan.interativo = True
    pan.tecla("esc")
    abertos = []

    def exec_(d):
        abertos.append(d.windowTitle())
        d.campos["bx"][0].setValue(25)
        d.campos["ang"][0].setValue(15)
        return DialogoElemento.Accepted
    monkeypatch.setattr(DialogoElemento, "exec", exec_)
    alvo = pan.modelo.pavimentos[0].pilares[0]
    ponto = pan.tela.mapFromScene(alvo.x, alvo.y)
    qtbot.mouseDClick(pan.tela.viewport(), Qt.LeftButton, pos=QPoint(ponto))
    p = pan.modelo.pavimentos[0].pilares[0]
    assert abertos == [f"Editar {alvo.nome}"] and (p.bx, p.ang) == (0.25, 15)
    pan.desfazer()
    p = pan.modelo.pavimentos[0].pilares[0]
    assert (p.bx, p.ang) == (0.20, 0)


def test_dialogo_aceito_sem_mexer_nao_muda_nada(pan):
    pav = pan.modelo.pavimentos[0]
    antes = me.para_dict(pan.modelo)
    for e in (pav.pilares[0], pav.vigas[0], pav.lajes[0]):
        pan.editar_elemento(e.nome, DialogoElemento(e).valores())
    assert me.para_dict(pan.modelo) == antes


# ---------------------------------------------------------------- vistas
def test_vistas_desenham_todas(pan):
    pan.modelo.pavimentos[0].pilares[0].ang = 30
    me.copiar_pavimento(pan.modelo, 0)
    for vista in vs.VISTAS:
        fig = Figure()
        vs.desenhar(fig, pan.modelo, vista, ((-1, 1.5), (5, 1.5)))
        assert fig.axes, vista
    fig = Figure()
    vs.desenhar(fig, me.Modelo(), vs.VISTA_3D)              # modelo vazio não quebra


def test_corte_so_pega_o_que_atravessa(pan):
    assert vs.cortados(pan.modelo, (-1, 1.5), (5, 1.5))
    assert not vs.cortados(pan.modelo, (-1, 8), (5, 8))


def test_corte_pela_planta_abre_a_vista_e_salva(janela, pan, tmp_path):
    janela.definir_corte()
    pan.clicar(-1, 1.5)
    pan.clicar(5, 1.5)
    v = janela.painel_vistas
    assert janela.abas.currentWidget() is v and v.combo.currentText() == vs.CORTE and pan.ferramenta == "Selecionar"
    a, b = v.corte
    v.inverter_corte()
    assert v.corte == (b, a)
    for ext in ("png", "pdf"):
        v.fig.savefig(tmp_path / f"v.{ext}")
        assert (tmp_path / f"v.{ext}").stat().st_size > 2000
    janela.novo_projeto()
    assert v.corte is None


# ---------------------------------------------------------------- correções
def test_correcoes_so_as_marcadas_e_desfaz(janela, pan):
    pav = pan.modelo.pavimentos[0]
    pav.vigas.pop()
    me.copiar_pavimento(pan.modelo, 0)
    nome = pan.modelo.pavimentos[0].pilares[0].nome
    baixo = pan.modelo.pavimentos[0]
    baixo.vigas = [v for v in baixo.vigas if nome not in (v.p1, v.p2)]
    baixo.lajes, baixo.pilares = [], baixo.pilares[1:]
    propostas = cr.propor(pan.modelo)
    d = DialogoCorrecoes(propostas, ["problema sem correção"])
    assert len(propostas) >= 2 and d.marcadas() == [] and not d.botao_aplicar.isEnabled()
    d.lista.item(0).setCheckState(Qt.Checked)
    assert d.marcadas() == propostas[:1] and d.botao_aplicar.isEnabled()
    antes = me.para_dict(pan.modelo)
    pan.aplicar_correcoes(d.marcadas())
    assert nome in [p.nome for p in pan.modelo.pavimentos[0].pilares]
    assert len(cr.propor(pan.modelo)) == len(propostas) - 1
    pan.desfazer()
    assert me.para_dict(pan.modelo) == antes
    d.marcar_todas()
    pan.aplicar_correcoes(d.marcadas())
    assert cr.propor(pan.modelo) == []


def test_correcao_alinha_ao_eixo(pan):
    pav = pan.modelo.pavimentos[0]
    me.definir_eixos(pan.modelo, [4.05], [3])
    propostas = cr.propor(pan.modelo)
    assert len(propostas) == 1 and "Alinhar" in propostas[0].correcao
    pan.aplicar_correcoes(propostas)
    assert sorted({p.x for p in pan.modelo.pavimentos[0].pilares}) == [0, 4.05]
    assert len(pav.vigas) == 4
