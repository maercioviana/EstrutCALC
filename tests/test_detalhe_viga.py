import math

import ezdxf
import pytest
from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
from estrutcalc.core.detalhe_viga import detalhar_viga, detalhar_viga_resultado, montar_prancha_viga
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def viga(**kw):
    base = dict(nome="V1", b=0.20, h=0.50, d=0.455, cobrimento=0.03, L=5.0, apoios_x=[0.0, 5.0], as_pos=6e-4, as_neg=0.0,
                asw_s=3e-4, fck_MPa=25.0)
    base.update(kw)
    return detalhar_viga(**base)


def desc(e, trecho):
    return [f for f in e.ferros if trecho in f.descricao]


def area(f):
    return f.n * math.pi * (f.bitola_mm / 1000) ** 2 / 4


def test_as_adotada_cobre_calculada():
    e = viga(as_pos=9.5e-4, as_neg=5e-4, apoios_x=[0.0, 3.0, 6.0], L=6.0)
    assert area(desc(e, "positiva")[0]) >= 9.5e-4
    assert sum(area(f) for f in desc(e, "negativa")) / len(desc(e, "negativa")) > 0
    n_apoio = {round(f.comp, 2): f for f in desc(e, "negativa")}
    for f in n_apoio.values():
        assert f.n * math.pi * (f.bitola_mm / 1000) ** 2 / 4 >= 5e-4 - 1e-12


def test_viga_um_vao_sem_negativa():
    e = viga()
    assert desc(e, "negativa") == [] and len(desc(e, "porta-estribos")) == 1
    assert [f.pos for f in e.ferros] == ["N1", "N2", "N3"]


def test_viga_dois_vaos_com_negativa_no_apoio_central():
    e = viga(as_neg=4e-4, apoios_x=[0.0, 4.0, 9.0], L=9.0)
    negs = desc(e, "negativa")
    assert len(negs) == 1                                          # só o apoio central
    fi = negs[0].bitola_mm
    assert negs[0].comp == pytest.approx(0.25 * 4.0 + 0.25 * 5.0, abs=1e-9)
    assert negs[0].n * math.pi * (fi / 1000) ** 2 / 4 >= 4e-4


def test_balanco():
    e = viga(as_neg=4e-4, apoios_x=[0.0, 4.0], L=5.5)              # balanço de 1,5 m à direita
    negs = desc(e, "negativa")
    assert len(negs) == 1 and negs[0].comp == pytest.approx(0.25 * 4.0 + (1.5 - 0.03) + 0.0)


def test_estribos_espacamento():
    e = viga(asw_s=3e-4)
    est = e.ferros[-1]
    # φ5: A = 2·π·0,005²/4 = 3,927e-5 m²; s = A/3e-4 = 0,1309 → 13 cm (múltiplo de 0,5 cm abaixo); s_max = min(0,6d=0,273; 0,30)
    assert est.bitola_mm == 5.0 and est.descricao == "estribos c/ 13 cm"
    assert est.n == math.ceil((5.0 - 0.06) / 0.13) + 1
    assert est.comp == pytest.approx(2 * ((0.2 - 0.06) + (0.5 - 0.06)) + 2 * 0.07)


def test_estribo_limitado_pelo_maximo():
    e = viga(asw_s=1e-5)
    assert e.ferros[-1].descricao == "estribos c/ 27 cm"           # 0,6·0,455 = 0,273 -> 27 cm


def test_nao_cabe_levanta():
    with pytest.raises(ValueError, match="não cabe"):
        viga(b=0.10, as_pos=30e-4)


def test_estribos_nao_cabem():
    with pytest.raises(ValueError, match="Estribos"):
        viga(asw_s=5e-3)


def test_volume_forma():
    e = viga()
    assert e.concreto_m3 == pytest.approx(0.2 * 0.5 * 5.0) and e.forma_m2 == pytest.approx((0.2 + 1.0) * 5.0)


def test_a_partir_do_resultado():
    p = projeto_padrao()
    r = calcular_projeto(p)
    e = detalhar_viga_resultado(p, r)
    adotada = next(c.resultado for c in r.checks_por_grupo["Flexão – momento positivo (armadura inferior)"] if "adotada" in c.nome)
    assert area(desc(e, "positiva")[0]) >= adotada - 1e-12


def test_prancha_viga_dxf_e_pdf(tmp_path):
    e = viga(as_neg=4e-4, apoios_x=[0.0, 4.0, 9.0], L=9.0)
    pr = montar_prancha_viga(e)
    exportar_dxf_prancha(pr, str(tmp_path / "v.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "v.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "v.dxf")).modelspace()
    circulos = [c for c in msp if c.dxftype() == "CIRCLE"]
    n1 = desc(e, "positiva")[0].n
    n_neg = desc(e, "negativa")[0].n
    assert len(circulos) == n1 + 2 + n_neg
    textos = " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert "QUADRO DE FERROS" in textos and "N1" in textos and "SEÇÃO" in textos
    assert (tmp_path / "v.pdf").read_bytes()[:4] == b"%PDF"
    assert pr["peso_total"] == pytest.approx(e.peso_aco)
