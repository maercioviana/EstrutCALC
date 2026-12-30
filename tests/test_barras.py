"""Edição de barras: avisos, janela, pranchas, memória, materiais e projeto."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import json
from dataclasses import replace

import ezdxf
import pytest

from estrutcalc.core import ferro as fe
from estrutcalc.core.ferro import Ferro
from estrutcalc.io.projeto import abrir
from estrutcalc.ui.janela import JanelaPrincipal
from estrutcalc.ui.janela_barras import JanelaBarras
from estrutcalc.ui.janela_fundacoes import TIPOS
from tests.test_ui_lancamento import lancar_sala


@pytest.fixture
def janela(qtbot):
    j = JanelaPrincipal(interativo=False)
    qtbot.addWidget(j)
    j.show()
    return j


def editar(janela, chave, muda):
    item = next(i for i in janela.itens_barras() if i.chave == chave)
    janela.definir_barras({**janela.barras, chave: fe.nova_edicao(item.calculados, muda(item.calculados))})
    return item


def menos_uma(fs):
    return [replace(fs[0], n=max(1, fs[0].n - 1)), *fs[1:]]


def textos_dxf(caminho):
    return " | ".join(e.dxf.text for e in ezdxf.readfile(caminho).modelspace().query("TEXT"))


def test_faltas_e_revisar():
    calc = [Ferro("N1", 10.0, 4, 3.0), Ferro("N2", 5.0, 20, 1.0)]
    assert fe.faltas(calc, calc) == []
    assert fe.faltas(calc, [Ferro("N1", 12.5, 3, 3.0), calc[1]]) == []                    # mais área com menos barras
    assert "ABAIXO DO CALCULADO em N1" in fe.faltas(calc, [Ferro("N1", 10.0, 3, 3.0), calc[1]])[0]
    assert "BARRA MAIS CURTA" in fe.faltas(calc, [Ferro("N1", 10.0, 4, 2.0), calc[1]])[0]
    assert fe.faltas(calc, [Ferro("N1", 10.0, 2, 3.0), Ferro("N1a", 10.0, 2, 3.0), calc[1]]) == []
    assert "N2" in fe.faltas(calc, calc[:1])[0]
    e = fe.ElementoDetalhado("V1", "viga", calc, 1, 1)
    ed = fe.nova_edicao(calc, calc[:1])
    assert not any("REVISAR" in a for a in fe.aplicar_edicao(e, ed).avisos)
    assert any("REVISAR" in a for a in fe.aplicar_edicao(replace(e, ferros=[calc[0]]), ed).avisos)
    assert not fe.desatualizada(calc, json.loads(json.dumps(ed)))


def test_janela_edita_avisa_e_restaura(qtbot, janela):
    janela.calcular_sapata_ui()
    d = JanelaBarras(janela.itens_barras(), janela.barras)
    qtbot.addWidget(d)
    assert d.edicoes == {} and "sem edição" in d.rotulo.text()
    n0 = d.item.calculados[0].n
    d.tabela.cellWidget(0, 2).setValue(n0 - 1)
    assert "ABAIXO DO CALCULADO" in d.rotulo.text() and "#c0392b" in d.rotulo.text() and "(editado)" in d.combo.currentText()
    d.tabela.cellWidget(0, 2).setValue(n0)
    assert d.edicoes == {}                                                               # voltou ao calculado: não há edição
    d.tabela.selectRow(0)
    d.duplicar()
    assert [f.pos for f in d.ferros()] == ["N1", "N1a", "N2"]
    d.adicionar()
    assert d.ferros()[-1].pos == "N3"
    d.remover()
    d.tabela.cellWidget(0, 0).setText("N2")
    d.accept()
    assert d.result() != JanelaBarras.Accepted and "sem repetir" in d.rotulo.text()
    d.restaurar()
    assert d.edicoes == {} and d.ferros() == d.item.calculados


@pytest.mark.parametrize("muda", [menos_uma, lambda fs: fs[1:], lambda fs: [*fs, *(Ferro(f"N{i}", 10.0, 2, 1.5, "extra") for i in range(20, 32))]])
def test_pranchas_de_todos_com_barras_editadas(janela, tmp_path, muda):
    janela.calcular_viga_atual()
    janela.calcular_pilar()
    janela.calcular_laje()
    janela.calcular_sapata_ui()
    for t in TIPOS:
        janela.calcular_fundacao(t)
    chaves = [i.chave for i in janela.itens_barras()]
    assert {"viga", "pilar", "laje", "sapata", *(f"fund/{t}" for t in TIPOS)} <= set(chaves)
    assert all(fe.faltas(i.calculados, i.calculados) == [] for i in janela.itens_barras())
    for chave in chaves:
        editar(janela, chave, muda)
    arq = str(tmp_path / "p.dxf")
    for tipo in ("viga", "pilar", "laje"):
        assert janela.exportar_prancha(tipo, arq, "dxf")
        assert "BARRAS EDITADAS" in textos_dxf(arq), tipo
    janela.exportar_prancha_sapata_dxf(arq)
    assert "BARRAS EDITADAS" in textos_dxf(arq)
    for t in TIPOS:
        assert janela.exportar_prancha_fundacao(t, arq, "dxf")
        assert "BARRAS EDITADAS" in textos_dxf(arq), t


def test_salva_abre_recalcula_e_novo(janela, tmp_path):
    janela.calcular_sapata_ui()
    editar(janela, "sapata", menos_uma)
    arq = str(tmp_path / "a.ecalc")
    janela.salvar_projeto(arq)
    salvo = janela.barras
    janela.novo_projeto()
    assert janela.barras == {}
    janela.abrir_projeto(arq)
    assert janela.barras == salvo == abrir(arq).barras
    janela.calcular_sapata_ui()
    avisos = " ".join(janela.elementos_calculados()[0].avisos)
    assert "ABAIXO DO CALCULADO" in avisos and "REVISAR" not in avisos
    s = janela.painel_fundacoes.ler()
    janela.painel_fundacoes.escrever(replace(s, nk=s.nk * 1.8))
    janela.calcular_sapata_ui()
    e = janela.elementos_calculados()[0]
    assert "REVISAR" in " ".join(e.avisos) and [f.n for f in e.ferros] == [f["n"] for f in salvo["sapata"]["ferros"]]
    dados = json.load(open(arq, encoding="utf-8"))
    dados["barras"]["sapata"]["ferros"][0]["n"] = 0
    json.dump(dados, open(arq, "w", encoding="utf-8"))
    janela.abrir_projeto(arq)                                                            # danificado: recusa e mantém o que estava aberto
    assert janela.barras == salvo


def test_lancamento_e_portico(janela, tmp_path):
    lancar_sala(janela.painel_lancamento)
    r = janela.calcular_lancamento()
    janela.calcular_portico()
    chaves = [i.chave for i in janela.itens_barras()]
    viga = next(e.nome for e in r.elementos if e.tipo == "viga")
    fund = next(c for c in chaves if c.startswith("lancamento/fundação "))
    port = next(c for c in chaves if c.startswith("portico/"))
    peso = sum(f.peso for e in janela.elementos_calculados() for f in e.ferros)
    for c in (f"lancamento/{viga}", fund, port):
        editar(janela, c, lambda fs: [replace(fs[0], n=fs[0].n + 2), *fs[1:]])
    editados = [e.nome for e in janela.elementos_calculados() if any("editadas" in a for a in e.avisos)]
    assert len(editados) == 3 and any("vigas" in n for n in editados)                    # a lista soma as vigas de cada pavimento num item
    assert sum(f.peso for e in janela.elementos_calculados() for f in e.ferros) > peso
    assert janela.gerar_relatorio_lancamento(str(tmp_path / "m.pdf"))
    assert janela.exportar_materiais(str(tmp_path / "l.xlsx"), "xlsx")
