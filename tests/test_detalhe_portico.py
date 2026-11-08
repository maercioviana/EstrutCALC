import pytest
from estrutcalc.core.calculo_portico import calcular_portico
from estrutcalc.core.calculo_sapata import calcular_sapata
from estrutcalc.core.detalhe_portico import detalhar_portico
from estrutcalc.core.elemento_sapata import elemento_sapata
from estrutcalc.core.portico import Portico
from estrutcalc.core.prancha_sapata import montar_prancha
from estrutcalc.core.sapata import Sapata


def test_elemento_sapata():
    r = calcular_sapata(Sapata())
    e = elemento_sapata(r)
    assert e.quadro() == [{k: q[k] for k in ("pos", "bitola_mm", "n", "comp", "total", "peso")}
                          for q in montar_prancha(r)["quadro_ferros"]]
    assert e.concreto_m3 == pytest.approx(r.A * r.B * r.h) and e.forma_m2 == pytest.approx(2 * (r.A + r.B) * r.h)


def test_portico_gera_um_elemento_por_barra():
    r = calcular_portico(Portico())
    els = detalhar_portico(r)
    assert len(els) == len(r.resumo_vigas) + len(r.resumo_pilares)
    assert [e.tipo for e in els].count("viga") == len(r.resumo_vigas)
    ok = [e for e in els if e.ferros]
    assert ok and all(f.peso > 0 for e in ok for f in e.ferros)


def test_portico_nao_dimensionado_avisa():
    r = calcular_portico(Portico())
    r.resumo_pilares[0]["resultado"] = None
    els = detalhar_portico(r)
    pil = next(e for e in els if e.tipo == "pilar")
    assert pil.ferros == [] and "não dimensionado" in pil.avisos[0]
