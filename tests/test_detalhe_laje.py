import math

import ezdxf
import pytest
from estrutcalc.core.calculo_laje import COBRIMENTO_LAJE_CM, calcular_laje
from estrutcalc.core.detalhe_laje import detalhar_laje, montar_prancha_laje
from estrutcalc.core.laje import Laje
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def engastada():
    return Laje(bordas={"x0": "engastada", "x1": "apoiada", "y0": "apoiada", "y1": "apoiada"})


def test_armaduras_estruturadas_iguais_ao_check():
    r = calcular_laje(Laje())
    assert set(r.armaduras) == {"x_pos", "y_pos"}
    textos = [c.nome for c in r.checks_por_grupo["Detalhamento sugerido (por metro)"]]
    phi, s = r.armaduras["x_pos"]
    assert any(f"φ{phi:g} c/{s:g} cm" in t for t in textos)


def test_laje_apoiada():
    r = calcular_laje(Laje())
    e = detalhar_laje(r)
    assert [f.pos for f in e.ferros] == ["N1", "N2"]
    c = COBRIMENTO_LAJE_CM["II"] / 100
    phi, s = r.armaduras["x_pos"]
    assert e.ferros[0].n == math.floor((5.0 - 2 * c) / (s / 100) + 1e-9) + 1       # barras paralelas a x, ao longo de ly
    assert e.ferros[0].comp == pytest.approx(4.0 - 2 * c)
    assert e.concreto_m3 == pytest.approx(4 * 5 * 0.12) and e.forma_m2 == pytest.approx(20.0)


def test_laje_engastada_tem_negativa():
    r = calcular_laje(engastada())
    e = detalhar_laje(r)
    neg = [f for f in e.ferros if f.descricao.startswith("negativa")]
    assert len(neg) == 1 and neg[0].comp == pytest.approx(0.25 * 4.0 + 0.10 + (0.12 - 2 * COBRIMENTO_LAJE_CM["II"] / 100))


def test_area_por_metro_cobre_adotada():
    r = calcular_laje(Laje())
    for chave in ("x_pos", "y_pos"):
        phi, s = r.armaduras[chave]
        adotada = next(c for g, cs in r.checks_por_grupo.items() for c in cs
                       if "adotada" in c.nome and chave[0] in g.lower().split("direção ")[-1][:1])
        assert math.pi * (phi / 1000) ** 2 / 4 / (s / 100) >= adotada.resultado * 0.999


def test_laje_sem_armadura_levanta():
    r = calcular_laje(Laje())
    r.armaduras.clear()
    with pytest.raises(ValueError, match="não tem armadura"):
        detalhar_laje(r)


def test_prancha_laje_dxf(tmp_path):
    e = detalhar_laje(calcular_laje(engastada()))
    pr = montar_prancha_laje(e)
    exportar_dxf_prancha(pr, str(tmp_path / "l.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "l.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "l.dxf")).modelspace()
    n_barras = sum(f.n for f in e.ferros)
    linhas_armadura = [x for x in msp if x.dxftype() == "LINE" and x.dxf.layer == "ARMADURA"]
    assert len(linhas_armadura) == n_barras
    assert "PLANTA DE ARMAÇÃO" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "l.pdf").read_bytes()[:4] == b"%PDF"
