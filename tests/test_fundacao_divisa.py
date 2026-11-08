import ezdxf
import pytest
from estrutcalc.core.fundacao_divisa import SapataDivisa, calcular_divisa, elemento_divisa, montar_prancha_divisa
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_equilibrio_da_alavanca():
    sp = SapataDivisa()
    r = calcular_divisa(sp)
    e = (r.B1 - sp.ap1) / 2
    assert r.e == pytest.approx(e)
    assert r.r1 == pytest.approx(sp.n1k * sp.dist / (sp.dist - e))
    assert r.delta_n == pytest.approx(r.r1 - sp.n1k)
    # momentos em torno da reação do pilar interno (R2 = N2 − ΔN): R1·(dist − e) = N1·dist
    assert r.r1 * (sp.dist - e) == pytest.approx(sp.n1k * sp.dist)
    assert r.md == pytest.approx(1.4 * sp.n1k * e) and r.vd == pytest.approx(1.4 * sp.n1k)


def test_sapata_de_divisa_nao_passa_de_2_vezes_a_largura_e_atende():
    r = calcular_divisa(SapataDivisa())
    assert r.A1 <= 2.0 * r.B1 + 1e-9 and r.ok and r.s1.ok and r.s2.ok


def test_alivio_reduz_carga_da_interna():
    r = calcular_divisa(SapataDivisa(alivio=0.5))
    r0 = calcular_divisa(SapataDivisa(alivio=0.0))
    assert r.s2.sapata.nk == pytest.approx(900e3 - 0.5 * r.delta_n)
    assert r0.s2.sapata.nk == pytest.approx(900e3) and r.s2.n_base < r0.s2.n_base


def test_alivio_anula_carga():
    with pytest.raises(ValueError, match="alívio"):
        calcular_divisa(SapataDivisa(n1k=800e3, n2k=100e3, alivio=1.0))


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        calcular_divisa(SapataDivisa(alivio=1.5))
    with pytest.raises(ValueError):
        calcular_divisa(SapataDivisa(n1k=0))


def test_viga_armadura_cobre_momento():
    r = calcular_divisa(SapataDivisa())
    top = r.viga.ferros[0]
    assert top.descricao.startswith("armadura negativa") and top.n >= 2
    import math
    as_top = top.n * math.pi * (top.bitola_mm / 1000) ** 2 / 4
    ad = next(c.resultado for c in r.checks_por_grupo["Viga de equilíbrio"] if "calculada" in c.nome)
    assert as_top >= ad - 1e-12


def test_elemento_e_prancha(tmp_path):
    r = calcular_divisa(SapataDivisa())
    e = elemento_divisa(r)
    assert {f.pos.split("-")[0] for f in e.ferros} == {"D", "I", "V"}
    assert e.concreto_m3 > r.s1.A * r.s1.B * r.s1.h
    pr = montar_prancha_divisa(r)
    exportar_dxf_prancha(pr, str(tmp_path / "d.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "d.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "d.dxf")).modelspace()
    assert "DIVISA" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "d.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)
