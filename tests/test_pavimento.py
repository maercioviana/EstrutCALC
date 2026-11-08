import pytest
from estrutcalc.core import pavimento as pv


def grade():
    return pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=3)


def test_grade_gera_elementos_esperados():
    ed = grade()
    assert len(ed.pilares) == 9 and len(ed.vigas) == 12 and len(ed.lajes) == 4
    p = {x.nome: x for x in ed.pilares}
    assert (p["P1"].x, p["P1"].y) == (0.0, 0.0) and (p["P9"].x, p["P9"].y) == (9.0, 7.0) and p["P5"].x == 5.0 and p["P5"].y == 4.0
    areas = sorted((l_.x1 - l_.x0) * (l_.y1 - l_.y0) for l_ in ed.lajes)
    assert areas == pytest.approx([12.0, 15.0, 16.0, 20.0])
    for v in ed.vigas:
        assert pv.eixo_viga(ed, v) in ("x", "y")
    pv.validar(ed)


def test_grade_invalida():
    with pytest.raises(ValueError):
        pv.gerar_grade([], [4.0])
    with pytest.raises(ValueError):
        pv.gerar_grade([5.0, -1.0], [4.0])


def test_alvenaria_no_perimetro():
    ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], alvenaria_perimetro=True)
    com = {v.nome for v in ed.vigas if v.alvenaria}
    assert len(com) == 8 and len([c for c in pv.caixas_pavimento(ed) if c.categoria == "parede"]) == 8


def test_serializacao_ida_e_volta():
    ed = grade()
    ed.pilares[2].divisa = "x1"
    ed2 = pv.de_dict(pv.para_dict(ed))
    assert ed2 == ed and ed2.pilares[2].divisa == "x1"


def test_validar_erros():
    with pytest.raises(ValueError, match="não tem pilares"):
        pv.validar(pv.Edificio())
    ed = grade()
    ed.vigas.append(pv.VigaP("V1", "P1", "P2"))
    with pytest.raises(ValueError, match="repetidos"):
        pv.validar(ed)
    ed = grade()
    ed.pilares.append(pv.PilarP("P20", 1.0, 1.0))
    ed.vigas.append(pv.VigaP("V99", "P1", "P20"))
    with pytest.raises(ValueError, match="nem a y"):
        pv.validar(ed)
    ed = grade()
    ed.vigas[0].h = 3.0
    with pytest.raises(ValueError, match="alta demais"):
        pv.validar(ed)


def test_edicao_estilo_mouse():
    ed = pv.Edificio()
    a = pv.adicionar_pilar(ed, 0, 0)
    b = pv.adicionar_pilar(ed, 5, 0)
    c = pv.adicionar_pilar(ed, 5, 4)
    d = pv.adicionar_pilar(ed, 0, 4)
    for x, y in ((a, b), (b, c), (c, d), (d, a)):
        pv.adicionar_viga(ed, x.nome, y.nome)
    pv.adicionar_laje(ed, 5, 4, 0, 0)
    pv.validar(ed)
    assert len(ed.pilares) == 4 and len(ed.vigas) == 4 and ed.lajes[0].x0 == 0 and ed.lajes[0].x1 == 5
    with pytest.raises(ValueError, match="Já existe"):
        pv.adicionar_pilar(ed, 0.01, 0.0)
    with pytest.raises(ValueError, match="Já existe a viga"):
        pv.adicionar_viga(ed, "P1", "P2")
    with pytest.raises(ValueError, match="nem a y"):
        pv.adicionar_viga(ed, "P1", "P3")
    with pytest.raises(ValueError):
        pv.adicionar_laje(ed, 0, 0, 0.2, 0.2)
    assert pv.remover(ed, "P1") == "pilar" and len(ed.vigas) == 2 and pv.remover(ed, "L1") == "laje"
    with pytest.raises(ValueError, match="não existe"):
        pv.remover(ed, "X")


def test_mesmo_modelo_por_gerador_e_por_desenho():
    g = pv.gerar_grade([5.0], [4.0])
    d = pv.Edificio()
    for x, y in ((0, 0), (5, 0), (0, 4), (5, 4)):
        pv.adicionar_pilar(d, x, y)
    for p1, p2 in (("P1", "P2"), ("P3", "P4"), ("P1", "P3"), ("P2", "P4")):
        pv.adicionar_viga(d, p1, p2)
    pv.adicionar_laje(d, 0, 0, 5, 4)
    assert {(p.x, p.y) for p in g.pilares} == {(p.x, p.y) for p in d.pilares}
    assert len(g.vigas) == len(d.vigas) and (g.lajes[0].x0, g.lajes[0].x1, g.lajes[0].y1) == (d.lajes[0].x0, d.lajes[0].x1, d.lajes[0].y1)


def test_elemento_mais_proximo():
    ed = grade()
    assert pv.elemento_mais_proximo(ed, 0.05, 0.05) == ("pilar", "P1")
    assert pv.elemento_mais_proximo(ed, 2.5, 0.1)[0] == "viga"
    assert pv.elemento_mais_proximo(ed, 2.5, 2.0) == ("laje", "L1")
    assert pv.elemento_mais_proximo(ed, 50, 50) is None


def test_caixas_pavimento():
    ed = grade()
    cs = pv.caixas_pavimento(ed)
    assert sum(c.categoria == "pilar" for c in cs) == 9 and sum(c.categoria == "viga" for c in cs) == 12
    pil = next(c for c in cs if c.nome == "P1")
    assert pil.max[2] == pytest.approx(3.0 - 0.05) and pil.min[2] == 0.0
    viga = next(c for c in cs if c.nome == "V1")
    assert viga.max[2] == pytest.approx(3.0) and viga.min[2] == pytest.approx(2.5) and viga.eixo == "x"
