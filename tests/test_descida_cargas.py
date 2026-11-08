import pytest
from estrutcalc.core.caixas import Caixa
from estrutcalc.core.descida_cargas import ParametrosCargas, descer_cargas

P = ParametrosCargas(gamma_concreto=25.0, gamma_alvenaria=14.0, g_adicional=1.5, q=2.0, tol=0.10)


def coluna(nome, x, y, z0=0.0, z1=2.6, b=0.25, h=0.25):
    return Caixa(nome, "pilar", (x - b / 2, y - h / 2, z0), (x + b / 2, y + h / 2, z1))


def viga_x(nome, x0, x1, y, z0=2.6, z1=3.0, b=0.20):
    return Caixa(nome, "viga", (x0, y - b / 2, z0), (x1, y + b / 2, z1))


def viga_y(nome, x, y0, y1, z0=2.6, z1=3.0, b=0.20):
    return Caixa(nome, "viga", (x - b / 2, y0, z0), (x + b / 2, y1, z1))


def laje(nome, x0, x1, y0, y1, z1=3.0, esp=0.12):
    return Caixa(nome, "laje", (x0, y0, z1 - esp), (x1, y1, z1))


def edificio_simples():
    """Laje 4 × 5 m sobre 4 vigas e 4 pilares de canto."""
    cs = [coluna(f"P{i}", x, y) for i, (x, y) in enumerate(((0, 0), (4, 0), (4, 5), (0, 5)), 1)]
    vs = [viga_x("VS", 0, 4, 0), viga_x("VN", 0, 4, 5), viga_y("VO", 0, 0, 5), viga_y("VL", 4, 0, 5)]
    return cs + vs + [laje("L1", 0, 4, 0, 5)]


def test_edificio_simples_cargas_a_mao_e_simetria():
    r = descer_cargas(edificio_simples(), P)
    area_g, area_q = 25 * 0.12 + 1.5, 2.0
    # lx = 4 < ly = 5: triângulos nas bordas de 4 m (A = lx²/4 = 4) e trapézios nas de 5 m (A = lx·ly/2 − lx²/4 = 6)
    vs = {v.nome: v for v in r.vigas}
    assert vs["VS"].g_total == pytest.approx(area_g * 4 + 25 * 0.2 * 0.4 * 4)      # 18 + 8 kN
    assert vs["VO"].g_total == pytest.approx(area_g * 6 + 25 * 0.2 * 0.4 * 5)      # 27 + 10 kN
    assert vs["VS"].q_total == pytest.approx(area_q * 4) and vs["VO"].q_total == pytest.approx(area_q * 6)
    total_g = area_g * 20 + 25 * 0.2 * 0.4 * 18 + 4 * 25 * 0.25 * 0.25 * 2.6
    total_q = 2.0 * 20
    assert r.total_aplicado_g == pytest.approx(total_g) and r.total_aplicado_q == pytest.approx(total_q)
    assert r.total_descido_g == pytest.approx(total_g) and r.total_descido_q == pytest.approx(total_q)
    for p in r.pilares:                       # simetria: cada pilar recebe um quarto
        assert p.ng == pytest.approx(total_g / 4) and p.nq == pytest.approx(total_q / 4)
    assert r.avisos == []


def test_viga_continua_sobre_tres_pilares():
    cs = [coluna("P1", 0, 0), coluna("P2", 4, 0), coluna("P3", 8, 0)]
    v = viga_x("V", 0, 8, 0)
    r = descer_cargas(cs + [v], P)
    w = 25 * 0.2 * 0.4                           # 2 kN/m de peso próprio
    pil = {p.nome: p for p in r.pilares}
    own = 25 * 0.25 * 0.25 * 2.6
    assert pil["P1"].ng == pytest.approx(3 * w * 4 / 8 + own)          # 3wL/8
    assert pil["P2"].ng == pytest.approx(5 * w * 4 / 4 + own)          # 5wL/4
    assert pil["P3"].ng == pytest.approx(3 * w * 4 / 8 + own)
    viga = r.vigas[0]
    assert [round(u, 6) for _, u in viga.apoios] == [0.0, 4.0, 8.0]


def test_viga_secundaria_apoia_em_vigas_principais():
    cs = [coluna(f"P{i}", x, y) for i, (x, y) in enumerate(((0, 0), (4, 0), (4, 5), (0, 5)), 1)]
    prim = [viga_x("VS", 0, 4, 0), viga_x("VN", 0, 4, 5)]
    sec = viga_y("VSEC", 2, 0, 5)
    r = descer_cargas(cs + prim + [sec], P)
    w = 25 * 0.2 * 0.4
    vs = {v.nome: v for v in r.vigas}
    assert [n for n, _ in vs["VSEC"].apoios] == ["VS", "VN"]
    assert vs["VS"].g_total == pytest.approx(w * 4 + w * 5 / 2)          # + reação da secundária (5 kN)
    total = w * (4 + 4 + 5) + 4 * 25 * 0.25 * 0.25 * 2.6
    assert r.total_descido_g == pytest.approx(total)


def test_borda_de_laje_sem_viga_gera_aviso_e_perda():
    itens = [c for c in edificio_simples() if c.nome != "VN"]
    r = descer_cargas(itens, P)
    assert any("sem apoio" in a and "L1" in a for a in r.avisos)
    assert r.total_descido_g < r.total_aplicado_g - 1.0


def test_dois_pavimentos_somam_ate_a_base():
    base = edificio_simples()
    cima = []
    for c in base:
        z0, z1 = c.min[2] + 3.0, c.max[2] + 3.0
        cima.append(Caixa(c.nome + "'", c.categoria, (c.min[0], c.min[1], z0), (c.max[0], c.max[1], z1)))
    r = descer_cargas(base + cima, P)
    total_g = 2 * (25 * 0.12 + 1.5) * 20 + 2 * 25 * 0.2 * 0.4 * 18 + 8 * 25 * 0.25 * 0.25 * 2.6
    assert r.total_aplicado_g == pytest.approx(total_g) and r.total_descido_g == pytest.approx(total_g)
    inferior = {p.nome: p for p in r.pilares}
    assert inferior["P1"].ng == pytest.approx(total_g / 4)
    assert inferior["P1'"].ng == pytest.approx(total_g / 8)
    assert inferior["P1"].nq == pytest.approx(2 * 2.0 * 20 / 4)


def test_parede_sobre_viga_vira_carga_linear():
    cs = [coluna("P1", 0, 0), coluna("P2", 4, 0)]
    v = viga_x("V", 0, 4, 0)
    parede = Caixa("W", "parede", (0, -0.07, 3.0), (4, 0.07, 5.6))          # 4 m × 0,14 m × 2,6 m sobre a viga
    r = descer_cargas(cs + [v, parede], P)
    peso_parede = 14.0 * 0.14 * 4 * 2.6
    assert r.vigas[0].g_total == pytest.approx(25 * 0.2 * 0.4 * 4 + peso_parede)
    assert r.total_descido_g == pytest.approx(25 * 0.2 * 0.4 * 4 + peso_parede + 2 * 25 * 0.25 * 0.25 * 2.6)


def test_parede_sobre_laje_espalha_na_area():
    r = descer_cargas(edificio_simples() + [Caixa("W", "parede", (1, 2.43, 3.0), (3, 2.57, 5.6))], P)
    peso = 14.0 * 0.14 * 2 * 2.6
    base = descer_cargas(edificio_simples(), P)
    assert r.total_descido_g == pytest.approx(base.total_descido_g + peso)


def test_parede_sem_apoio_e_pilar_sem_apoio_abaixo():
    r = descer_cargas(edificio_simples() + [Caixa("W", "parede", (10, 10, 8.0), (12, 10.14, 10.6)),
                                            coluna("PX", 20, 20, 5.0, 8.0)], P)
    assert any("W" in a and "sem apoio" in a for a in r.avisos)
    assert any("PX" in a for a in r.avisos)


def test_viga_com_um_so_apoio_avisa():
    r = descer_cargas([coluna("P1", 0, 0), viga_x("V", 0, 4, 0)], P)
    assert any("V" in a and "apoios" in a for a in r.avisos)


def test_resultado_expoe_dados_para_os_modulos():
    r = descer_cargas(edificio_simples(), P)
    v = next(v for v in r.vigas if v.nome == "VS")
    assert v.comprimento == pytest.approx(4.0) and v.secao == pytest.approx((0.20, 0.40))
    assert v.g_linear == pytest.approx(v.g_total / 4.0) and v.q_linear == pytest.approx(v.q_total / 4.0)
    p = r.pilares[0]
    assert p.secao == pytest.approx((0.25, 0.25)) and p.altura == pytest.approx(2.6)
    l = r.lajes[0]
    assert l.area == pytest.approx(20) and l.espessura == pytest.approx(0.12)


def test_sem_elementos():
    r = descer_cargas([], P)
    assert r.pilares == [] and r.total_aplicado_g == 0
