import math

import ezdxf
import pytest
from estrutcalc.core.reservatorio import Reservatorio, calcular_reservatorio, elemento_reservatorio, montar_prancha_reservatorio
from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
from estrutcalc.report.prancha_pdf import gerar_pdf_prancha


def test_referencia_atende():
    r = calcular_reservatorio(Reservatorio())
    assert r.ok and r.sigma_solo > 0
    a1 = math.pi * (r.verticais["bitola_mm"] / 1000) ** 2 / 4 / r.verticais["espac"]
    ms = 10e3 * 2.0**3 / 6
    assert a1 >= ms / (0.9 * r.d * 150e6) - 1e-12                       # tensão no aço em serviço ≤ 150 MPa


def test_pressao_cresce_para_baixo_e_armadura_tambem():
    r = calcular_reservatorio(Reservatorio())
    as_z = [z["as_efetivo"] for z in r.horizontais]
    assert as_z[0] <= as_z[1] <= as_z[2] and len(as_z) == 3


def test_mais_agua_mais_aco():
    a = calcular_reservatorio(Reservatorio(H=1.5))
    b = calcular_reservatorio(Reservatorio(H=2.5, h_parede=0.25))
    assert b.verticais["bitola_mm"] / b.verticais["espac"] ** 0.5 >= 0 and b.elem.peso_aco > a.elem.peso_aco


def test_parede_fina_levanta():
    with pytest.raises(ValueError):
        calcular_reservatorio(Reservatorio(H=5.0, h_parede=0.10))


def test_solo_fraco_reprova():
    assert not calcular_reservatorio(Reservatorio(sigma_adm_MPa=0.02)).ok


def test_entradas_invalidas():
    with pytest.raises(ValueError):
        calcular_reservatorio(Reservatorio(H=0))


def test_elemento_e_prancha(tmp_path):
    r = calcular_reservatorio(Reservatorio())
    e = elemento_reservatorio(r)
    assert any(f.pos.startswith("T-") for f in e.ferros) and any(f.pos.startswith("R") for f in e.ferros)
    pc = 2 * ((3.0 + 0.2) + (2.5 + 0.2))
    assert e.concreto_m3 > pc * 2.2 * 0.2
    pr = montar_prancha_reservatorio(r)
    exportar_dxf_prancha(pr, str(tmp_path / "r.dxf"))
    gerar_pdf_prancha(pr, str(tmp_path / "r.pdf"))
    msp = ezdxf.readfile(str(tmp_path / "r.dxf")).modelspace()
    assert "CORTE" in " ".join(t.dxf.text for t in msp if t.dxftype() == "TEXT")
    assert (tmp_path / "r.pdf").read_bytes()[:4] == b"%PDF" and pr["peso_total"] == pytest.approx(e.peso_aco)
