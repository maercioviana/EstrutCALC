import pytest
from estrutcalc.core.caixas import Caixa, caixa_de_elemento, caixas_de_grupos, classificar, elemento_de_caixa
from estrutcalc.bridge.ingetrazo import GrupoIngeTrazo
from estrutcalc.core.cena3d import Elemento3D


@pytest.mark.parametrize("nome,layer,esperado", [
    ("Pilar P1", "", "pilar"), ("qualquer", "COLUNAS", "pilar"), ("V1", "Viga", "viga"),
    ("Laje 1", "", "laje"), ("piso sala", "", "laje"), ("Parede externa", "", "parede"),
    ("alvenaria 2", "", "parede"), ("MURO", "", "parede"), ("Pílar com acento", "", "pilar"),
    ("PILAR", "Parede", "parede"),          # a camada tem precedência sobre o nome
    ("Engenheiro", "", None), ("", "Layer 0", None)])
def test_classificacao_por_camada_e_nome(nome, layer, esperado):
    assert classificar(nome, layer) == esperado


def grupo(nome, layer, p_min, p_max):
    (x0, y0, z0), (x1, y1, z1) = p_min, p_max
    return GrupoIngeTrazo(nome, layer, (x0, y0, z0), (x1, y1, z1), 8)


def test_pilar_viga_laje_parede_a_partir_das_caixas():
    caixas, avisos = caixas_de_grupos([
        grupo("P1", "Pilares", (-0.125, -0.2, 0), (0.125, 0.2, 3.0)),
        grupo("V1", "Vigas", (0, -0.1, 2.6), (4.0, 0.1, 3.0)),
        grupo("V2", "Vigas", (0, 0, 2.6), (0.2, 5.0, 3.0)),
        grupo("L1", "Lajes", (0, 0, 2.88), (4, 5, 3.0)),
        grupo("W1", "Paredes", (0, 0, 3.0), (3.0, 0.14, 5.6)),
        grupo("Humano", "", (0, 0, 0), (0.7, 0.2, 1.7))])
    por = {c.nome: c for c in caixas}
    assert por["P1"].categoria == "pilar" and por["V1"].categoria == "viga" and por["V2"].categoria == "viga"
    assert por["L1"].categoria == "laje" and por["W1"].categoria == "parede"
    assert "Humano" not in por and any("Humano" in a for a in avisos)
    # eixos: viga V1 em X, V2 em Y
    assert por["V1"].eixo == "x" and por["V2"].eixo == "y"


def test_avisos_de_geometria_incoerente():
    caixas, avisos = caixas_de_grupos([
        grupo("Pilar baixo", "", (0, 0, 0), (1.0, 1.0, 0.3)),                 # mais largo que alto
        grupo("Viga em pé", "", (0, 0, 0), (0.2, 0.2, 3.0)),                  # eixo vertical
        grupo("Laje grossa", "", (0, 0, 0), (0.3, 0.3, 1.0))])               # não é placa
    assert caixas == [] and len(avisos) == 3


def test_caixa_para_elemento_e_de_volta():
    c = Caixa("V1", "viga", (0, -0.1, 2.6), (4.0, 0.1, 3.0))
    e = elemento_de_caixa(c)
    assert e.categoria == "viga" and e.p0 == pytest.approx((0, 0, 2.8)) and e.p1 == pytest.approx((4, 0, 2.8))
    assert e.perfil == ("ret", pytest.approx(0.2), pytest.approx(0.4))
    c2 = caixa_de_elemento(e)
    assert c2.min == pytest.approx(c.min) and c2.max == pytest.approx(c.max)
    p = elemento_de_caixa(Caixa("P1", "pilar", (-0.125, -0.2, 0), (0.125, 0.2, 3.0)))
    assert p.p0 == pytest.approx((0, 0, 0)) and p.p1 == pytest.approx((0, 0, 3.0)) and p.perfil == ("ret", pytest.approx(0.25), pytest.approx(0.4))
    caixa_de_elemento(Elemento3D("x", "laje", (2, 2.5, 0), (2, 2.5, 0.12), ("ret", 4.0, 5.0)))


def test_dimensoes_da_caixa():
    c = Caixa("L", "laje", (0, 0, 2.88), (4, 5, 3.0))
    assert c.dx == pytest.approx(4) and c.dy == pytest.approx(5) and c.dz == pytest.approx(0.12)
    assert c.centro == pytest.approx((2, 2.5, 2.94))
