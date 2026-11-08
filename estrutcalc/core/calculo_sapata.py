"""Verificação e dimensionamento de sapata isolada (a UI e a prancha só exibem o resultado)."""
import math
from dataclasses import dataclass, field, replace

from estrutcalc.core.sapata import Sapata
from estrutcalc.design import sapata as s
from estrutcalc.design.check import Check
from estrutcalc.design.detalhe_sapata import detalhar
from estrutcalc.materials.aco import Aco
from estrutcalc.materials.concreto import Concreto

GAMMA_CONCRETO = 25e3     # N/m³
FS_MINIMO = 1.5           # tombamento e deslizamento (de memória; conferir)
CAP_MOMENTO = 1.3         # σmax ≤ 1,3·σadm com momento (de memória; conferir)


@dataclass
class ResultadoSapata:
    sapata: Sapata
    A: float
    B: float
    h: float
    d: float
    rigida_x: bool
    rigida_y: bool
    n_base: float
    tensoes: dict
    armadura_x: dict          # barras paralelas a A (distribuídas em B)
    armadura_y: dict          # barras paralelas a B (distribuídas em A)
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def rigida(self) -> bool:
        return self.rigida_x and self.rigida_y

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def _pesos(sp: Sapata, A: float, B: float, h: float) -> float:
    return GAMMA_CONCRETO * A * B * h + sp.gamma_solo * A * B * max(sp.prof - h, 0.0)


def _momentos_base(sp: Sapata, h: float) -> tuple[float, float]:
    """(Mx, My) na base, com a horizontal agindo no topo da sapata; somados em módulo (conservador)."""
    return abs(sp.mkx) + abs(sp.hky) * h, abs(sp.mky) + abs(sp.hkx) * h


def _altura_auto(sp: Sapata, A: float, B: float) -> float:
    return max(0.30, s.arredondar_5cm(max(s.altura_minima_rigida(A, sp.ap), s.altura_minima_rigida(B, sp.bp))))


def _tensao_ok(sp: Sapata, A: float, B: float, h: float, sig_adm: float) -> bool:
    n = sp.nk + _pesos(sp, A, B, h)
    mx, my = _momentos_base(sp, h)
    try:
        t = s.tensoes_solo(n, mx, my, A, B)
    except ValueError:
        return False
    teto = sig_adm * (CAP_MOMENTO if (mx or my) else 1.0)
    return n / (A * B) <= sig_adm and t["sigma_max"] <= teto and t["area_comprimida"] >= 0.5 * A * B


def _dimensionar(sp: Sapata, sig_adm: float) -> tuple[float, float]:
    a_nec = s.area_necessaria(sp.nk, sp.pp_pct, sig_adm)
    A, B = sp.A, sp.B
    if A and B:
        return A, B
    if A:
        return A, s.arredondar_5cm(a_nec / A)
    if B:
        return s.arredondar_5cm(a_nec / B), B
    lado = s.arredondar_5cm(math.sqrt(a_nec))
    mom_x, mom_y = abs(sp.mky) + abs(sp.hkx) * 0.5, abs(sp.mkx) + abs(sp.hky) * 0.5   # ao longo de A, ao longo de B
    A = B = max(lado, sp.ap + 0.05, sp.bp + 0.05)
    for _ in range(400):
        h = sp.h or _altura_auto(sp, A, B)
        if _tensao_ok(sp, A, B, h, sig_adm):
            return A, B
        if mom_x == mom_y == 0:
            A = B = round(A + 0.05, 2)                       # sem momento: sapata quadrada
        elif mom_x > mom_y or (mom_x == mom_y and A <= B):
            A = round(A + 0.05, 2)
        else:
            B = round(B + 0.05, 2)
    raise ValueError("Não foi possível dimensionar a sapata para o solo informado (tensão admissível muito baixa?).")


def _calcular_sapata(sp: Sapata) -> ResultadoSapata:
    if sp.nk <= 0:
        raise ValueError("A normal Nk deve ser de compressão (maior que zero).")
    if min(sp.ap, sp.bp, sp.sigma_adm_MPa, sp.cobrimento, sp.gamma_f) <= 0:
        raise ValueError("Dimensões do pilar, tensão do solo, cobrimento e γf devem ser maiores que zero.")
    conc, aco = Concreto(sp.fck_MPa), Aco("CA", sp.fyk_MPa)
    sig_adm = sp.sigma_adm_MPa * 1e6
    A, B = _dimensionar(sp, sig_adm)
    if sp.ap >= A or sp.bp >= B:
        raise ValueError("O pilar não cabe na sapata: aumente A e B ou reduza o pilar.")
    h = sp.h or _altura_auto(sp, A, B)
    d = h - sp.cobrimento - 0.01
    if d <= 0:
        raise ValueError("Altura da sapata insuficiente para o cobrimento.")
    peso = _pesos(sp, A, B, h)
    n_base = sp.nk + peso
    mx, my = _momentos_base(sp, h)
    t = s.tensoes_solo(n_base, mx, my, A, B)
    t_liq = s.tensoes_solo(sp.nk, mx, my, A, B)          # sem pesos: base do dimensionamento estrutural

    g, util = {}, {}
    media = n_base / (A * B)
    teto = sig_adm * (CAP_MOMENTO if (mx or my) else 1.0)
    rig_x, rig_y = s.e_rigida(h, A, sp.ap), s.e_rigida(h, B, sp.bp)

    g["Dimensões"] = [
        Check("Área necessária", "A·B ≥ Nk(1 + pp)/σadm", {"pp": sp.pp_pct}, s.area_necessaria(sp.nk, sp.pp_pct, sig_adm),
              "m²", s.ED_MEM),
        Check("Sapata adotada A × B × h", "múltiplos de 5 cm", {"A [m]": A, "B [m]": B, "h [m]": h}, A * B, "m²", s.ED_MEM),
        Check("Altura útil d", "d = h − cobrimento − 1 cm", {"h [m]": h}, d, "m", s.ED_MEM)]
    ok_media = media <= sig_adm
    ok_max = t["sigma_max"] <= teto
    ok_area = t["area_comprimida"] >= 0.5 * A * B
    g["Solo"] = [
        Check("Peso próprio + solo sobre a sapata", "γc·A·B·h + γsolo·A·B·(prof − h)", {"prof [m]": sp.prof}, peso, "N",
              s.ED_MEM),
        Check("Tensão média", "σm = (Nk + P)/(A·B) ≤ σadm", {"σadm [MPa]": sp.sigma_adm_MPa}, media / 1e6, "MPa", s.ED_MEM,
              ok_media, "" if ok_media else "Tensão média acima da admissível."),
        Check("Tensão máxima", "σmax ≤ σadm (ou 1,3·σadm com momento)", {"σmin [MPa]": t["sigma_min"] / 1e6},
              t["sigma_max"] / 1e6, "MPa", s.ED_MEM, ok_max, "" if ok_max else "Tensão máxima acima do limite."),
        Check("Área comprimida", "A_c ≥ 50 % de A·B (e ≤ lado/3)", {"ex [m]": t["ex"], "ey [m]": t["ey"]},
              t["area_comprimida"], "m²", s.ED_MEM, ok_area,
              "" if ok_area else "Contato parcial excessivo: aumente a sapata.")]
    util["Tensão máxima no solo"] = t["sigma_max"] / teto
    fs_tx = s.tombamento(n_base, mx, B)
    fs_ty = s.tombamento(n_base, my, A)
    fs_t = min(fs_tx, fs_ty)
    h_res = math.hypot(sp.hkx, sp.hky)
    fs_d = s.deslizamento(n_base, h_res, sp.atrito_graus, sp.coesao_kPa * 1e3, A, B)
    g["Estabilidade"] = [
        Check("Tombamento", "FS = N·lado/2 / M ≥ 1,5", {}, fs_t if math.isfinite(fs_t) else 999.0,
              "", s.ED_MEM, fs_t >= FS_MINIMO, "" if fs_t >= FS_MINIMO else "Coeficiente de tombamento abaixo de 1,5."),
        Check("Deslizamento", "FS = (N·tanφ + c·A·B)/H ≥ 1,5", {"φ [°]": sp.atrito_graus},
              fs_d if math.isfinite(fs_d) else 999.0, "", s.ED_MEM, fs_d >= FS_MINIMO,
              "" if fs_d >= FS_MINIMO else "Coeficiente de deslizamento abaixo de 1,5.")]
    util["Tombamento"] = FS_MINIMO / fs_t if math.isfinite(fs_t) else 0.0
    util["Deslizamento"] = FS_MINIMO / fs_d if math.isfinite(fs_d) else 0.0

    nd = sp.gamma_f * t_liq["sigma_max"] * A * B          # carga equivalente de cálculo (conservador com momento)
    sig_d = sp.gamma_f * t_liq["sigma_max"]
    g["Rigidez"] = [
        Check("Direção x", "rígida se h ≥ (A − ap)/3", {"h mín [m]": s.altura_minima_rigida(A, sp.ap)}, h, "m", s.ED_MEM),
        Check("Direção y", "rígida se h ≥ (B − bp)/3", {"h mín [m]": s.altura_minima_rigida(B, sp.bp)}, h, "m", s.ED_MEM)]

    def armar(rigida, a, ap, nome, larg):
        """Armadura paralela a `a`, distribuída na largura `larg`."""
        if rigida:
            r = s.armadura_bielas(nd, a, ap, d, aco.fyd)
            as_nec = r["as_nec"]
            gr = [Check(f"Armadura {nome} (bielas)", "Rs = Nd(a − ap)/(8d); As = Rs/fyd", {"Rs [kN]": r["rs"] / 1e3},
                        as_nec, "m²", s.ED_MEM)]
            as_min = 0.0015 * larg * h
        else:
            r = s.armadura_flexao(sig_d, a, ap, larg, d, h, conc.fcd, aco.fyd)
            as_nec, as_min = r["as_nec"], r["as_min"]
            gr = [Check(f"Armadura {nome} (flexão)", "Md = σd·b·l²/2, l = (a − ap)/2 + 0,15ap; x ≤ 0,45d",
                        {"Md [kN·m]": r["md"] / 1e3}, as_nec, "m²", s.ED_MEM, r["ok"],
                        "" if r["ok"] else "Seção insuficiente à flexão: aumente h.")]
        as_adot = max(as_nec if as_nec == as_nec else 0.0, as_min)
        det = detalhar(as_adot, larg, a, sp.cobrimento, h, ap, sp.fck_MPa, aco.fyd)
        gr.append(Check(f"Armadura mínima {nome}", "As,min = 0,15 % de b·h", {}, as_min, "m²", s.ED_MEM))
        gr.append(Check(f"Barras {nome} (adotadas)",
                        f"{det['n']} φ {det['bitola_mm']:g} c/ {det['espac'] * 100:.1f} cm, comprimento {det['comp_barra']:.2f} m",
                        {"As adotada [cm²]": det["as_efetivo"] * 1e4}, det["as_efetivo"], "m²", s.ED_MEM,
                        det["as_efetivo"] + 1e-12 >= as_adot))
        gr.append(Check(f"Ancoragem {nome}", "0,7·lb ≤ comprimento disponível (gancho nas pontas)",
                        {"lb nec [m]": det["lb_nec"], "disponível [m]": det["disponivel"]}, det["lb_nec"], "m", s.ED_MEM,
                        det["ancora_ok"], "" if det["ancora_ok"] else "Comprimento de ancoragem insuficiente: aumente a sapata."))
        return det, gr

    det_x, g["Armadura x"] = armar(rig_x, A, sp.ap, "x", B)
    det_y, g["Armadura y"] = armar(rig_y, B, sp.bp, "y", A)

    cont = []
    b_c = s.biela_compressao(nd, sp.ap, sp.bp, d, sp.fck_MPa, conc.fcd)
    cont.append(Check("Compressão no contorno do pilar", "τSd = Nd/(u0·d) ≤ 0,27·αv2·fcd", {"limite [MPa]": b_c["limite"] / 1e6},
                      b_c["tensao"] / 1e6, "MPa", s.ED_MEM, b_c["util"] <= 1.0,
                      "" if b_c["util"] <= 1.0 else "Esmagamento da biela: aumente h."))
    util["Biela no contorno do pilar"] = b_c["util"]
    if not (rig_x and rig_y):
        rho = math.sqrt(det_x["as_efetivo"] / (B * d) * det_y["as_efetivo"] / (A * d))
        p = s.puncao(nd, sig_d, sp.ap, sp.bp, d, sp.fck_MPa, rho)
        cont.append(Check("Punção (contorno C' a 2d)", "τSd ≤ τRd1 = 0,13(1 + √(20/d))(100ρ·fck)^(1/3)",
                          {"τRd1 [MPa]": p["tau_rd1"] / 1e6, "ρ": rho}, p["tau_sd"] / 1e6, "MPa", s.ED_MEM,
                          p["util"] <= 1.0, "" if p["util"] <= 1.0 else "Punção: aumente a altura ou a armadura."))
        util["Punção"] = p["util"]
    g["Punção/biela"] = cont
    return ResultadoSapata(sp, A, B, h, d, rig_x, rig_y, n_base, t, det_x, det_y, util, g)


def calcular_sapata(sp: Sapata) -> ResultadoSapata:
    """Dimensiona e verifica a sapata; com A e B automáticos, aumenta em passos de 5 cm até a ancoragem das barras caber."""
    r = _calcular_sapata(sp)
    if sp.A or sp.B:
        return r
    A, B = r.A, r.B
    for _ in range(30):
        if not any(c.ok is False and c.nome.startswith("Ancoragem") for cs in r.checks_por_grupo.values() for c in cs):
            break
        A, B = round(A + 0.05, 2), round(B + 0.05, 2)
        r = _calcular_sapata(replace(sp, A=A, B=B))
    return r
