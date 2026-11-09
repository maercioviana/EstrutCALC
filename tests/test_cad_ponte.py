import pytest
from estrutcalc.cad.dxf_io import exportar_dxf, importar_dxf
from estrutcalc.cad.modelo import Desenho
from estrutcalc.cad.ponte import desenho_para_pavimento, pavimento_para_desenho
from estrutcalc.core import pavimento as pv


def test_ida_e_volta_pavimento_desenho_pavimento():
    ed = pv.gerar_grade([5.0, 4.0], [4.0, 3.0], n_pavimentos=6, sigma_adm_MPa=0.3)
    d = pavimento_para_desenho(ed)
    assert set(d.camadas) >= {"PILARES", "VIGAS", "LAJES", "TEXTOS"}
    tipos = {}
    for e in d.entidades.values():
        tipos.setdefault(e.camada, []).append(e.tipo)
    assert len(tipos["PILARES"]) == 9 and len(tipos["VIGAS"]) == 12 and len(tipos["LAJES"]) == 4 and len(tipos["TEXTOS"]) == 4 + 12 + 9
    ed2, avisos = desenho_para_pavimento(d, ed)
    assert avisos == [] and len(ed2.pilares) == 9 and len(ed2.vigas) == 12 and len(ed2.lajes) == 4
    assert ed2.n_pavimentos == 6 and ed2.sigma_adm_MPa == 0.3                      # parâmetros vêm do edifício-base
    assert {(p.x, p.y) for p in ed2.pilares} == {(p.x, p.y) for p in ed.pilares}
    pv.validar(ed2)


def test_ida_e_volta_com_dxf(tmp_path):
    ed = pv.gerar_grade([5.0], [4.0])
    f = str(tmp_path / "planta.dxf")
    exportar_dxf(pavimento_para_desenho(ed), f)
    d, _ = importar_dxf(f)
    ed2, avisos = desenho_para_pavimento(d)
    assert len(ed2.pilares) == 4 and len(ed2.vigas) == 4 and len(ed2.lajes) == 1 and avisos == []


def test_desenho_livre_vira_pavimento():
    d = Desenho()
    d.nova_camada("PILARES")
    d.nova_camada("VIGAS")
    d.definir_camada_ativa("PILARES")
    for x, y in ((0, 0), (6, 0), (6, 3), (0, 3)):
        d.retangulo((x - 0.15, y - 0.2), (x + 0.15, y + 0.2))
    d.definir_camada_ativa("VIGAS")
    d.linha((0, 0), (6, 0))
    d.polilinha([(6, 0), (6, 3), (0, 3)])                       # polilinha aberta vira duas vigas
    d.linha((0, 3), (0, 0))
    d.linha((0, 0), (6, 3))                                      # diagonal: ignorada com aviso
    ed, avisos = desenho_para_pavimento(d)
    assert len(ed.pilares) == 4 and len(ed.vigas) == 4 and ed.pilares[0].bx == pytest.approx(0.3) and ed.pilares[0].by == pytest.approx(0.4)
    assert any("nem a y" in a or "ignorada" in a for a in avisos)


def test_erros_da_conversao():
    d = Desenho()
    d.linha((0, 0), (1, 0))
    with pytest.raises(ValueError, match="não tem pilares"):
        desenho_para_pavimento(d)
    d.nova_camada("PILARES")
    d.definir_camada_ativa("PILARES")
    d.retangulo((0, 0), (0.3, 0.3))
    d.retangulo((5, 0), (5.3, 0.3))
    d.nova_camada("VIGAS")
    d.definir_camada_ativa("VIGAS")
    d.linha((0.15, 0.15), (9, 9))                                # ponta solta
    ed, avisos = desenho_para_pavimento(d)
    assert not ed.vigas and "não está sobre um pilar" in avisos[0]
