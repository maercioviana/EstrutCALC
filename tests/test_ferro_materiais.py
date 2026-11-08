import pytest
from estrutcalc.core.ferro import ElementoDetalhado, Ferro, peso_linear
from estrutcalc.core.materiais import lista_de
from estrutcalc.io.materiais_xlsx import exportar_materiais_xlsx
from estrutcalc.report.materiais_pdf import gerar_materiais_pdf


def elementos():
    a = ElementoDetalhado("V1", "viga", [Ferro("N1", 12.5, 10, 2.0), Ferro("N2", 8.0, 4, 1.5)], 0.5, 4.0)
    b = ElementoDetalhado("P1", "pilar", [Ferro("N1", 12.5, 8, 3.0)], 0.3, 2.4, ["exemplo de aviso"])
    return [a, b]


def test_ferro_peso():
    f = Ferro("N1", 12.5, 10, 2.0)
    assert f.total == pytest.approx(20.0) and f.peso == pytest.approx(20 * 0.00617 * 12.5**2)
    assert peso_linear(10) == pytest.approx(0.617)


def test_quadro_elemento():
    q = elementos()[0].quadro()
    assert [x["pos"] for x in q] == ["N1", "N2"] and q[0]["total"] == pytest.approx(20.0)
    assert elementos()[0].peso_aco == pytest.approx(sum(x["peso"] for x in q))


def test_lista_soma_e_perda():
    ls = lista_de(elementos())
    por = ls.aco_por_bitola()
    assert list(por) == [8.0, 12.5]
    assert por[12.5] == pytest.approx((20 + 24) * 0.00617 * 12.5**2)
    assert ls.aco_total() == pytest.approx(sum(e.peso_aco for e in ls.elementos))
    assert ls.aco_total_com_perda() == pytest.approx(ls.aco_total() * 1.10)
    assert ls.concreto_total() == pytest.approx(0.8) and ls.forma_total() == pytest.approx(6.4)
    with pytest.raises(ValueError):
        lista_de([], perda=-0.1)


def test_lista_vazia_e_aviso(tmp_path):
    assert lista_de([]).aco_total() == 0 and lista_de([]).avisos() == []
    assert lista_de(elementos()).avisos() == ["P1: exemplo de aviso"]
    exportar_materiais_xlsx(lista_de([]), str(tmp_path / "v.xlsx"))
    gerar_materiais_pdf(lista_de([]), str(tmp_path / "v.pdf"))


def test_xlsx_formulas(tmp_path):
    from openpyxl import load_workbook
    ls = lista_de(elementos())
    f = tmp_path / "m.xlsx"
    exportar_materiais_xlsx(ls, str(f))
    wb = load_workbook(str(f))
    assert wb.sheetnames == ["Resumo", "V1", "P1", "Concreto e fôrma"]
    v1 = wb["V1"]
    assert v1["C3"].value == 10 and v1["D3"].value == 2.0 and v1["E3"].value == "=C3*D3"
    assert v1["F3"].value.startswith("=E3*0.00617*B3^2") and v1["F5"].value == "=SUM(F3:F4)"
    res = wb["Resumo"]
    celulas = [c.value for linha in res.iter_rows() for c in linha if isinstance(c.value, str)]
    assert any(c.startswith("=SUM(B4:B5)") for c in celulas) and any(c.startswith("=B") and "(1+B" in c for c in celulas)
    assert any(c.startswith("=SUMIF('V1'") and "'P1'" in c for c in celulas)
    assert any("exemplo de aviso" in c for c in celulas)
    cf = wb["Concreto e fôrma"]
    assert cf["C4"].value == "=SUM(C2:C3)" and cf["E2"].value == "='V1'!F5"


def test_pdf_materiais(tmp_path):
    f = tmp_path / "m.pdf"
    gerar_materiais_pdf(lista_de(elementos()), str(f))
    assert f.read_bytes()[:4] == b"%PDF" and f.stat().st_size > 1500
