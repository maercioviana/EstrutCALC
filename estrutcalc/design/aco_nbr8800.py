"""Dimensionamento de barras de aço de perfil I - método dos estados limites (NBR 8800).

ATENÇÃO: as fórmulas seguem a formulação da NBR 8800:2008 (que o autor deve conferir contra a edição 2024, cujo
texto não foi acessado). Coeficientes e limites ficam em PARAMETROS, para ajuste em um único lugar. Perfil I
duplamente simétrico; perfis laminados têm os raios de concordância ignorados. Unidades SI (N, m, Pa).
"""
import math

from estrutcalc.design.perfil_i import PerfilI
from estrutcalc.materials.aco_estrutural import AcoEstrutural

EDICAO = "NBR 8800 (formulação 2008; conferir edição 2024)"
E_ACO, G_ACO = 200e9, 77e9
PARAMETROS = dict(
    gamma_a1=1.10, gamma_a2=1.35, sigma_r_fy=0.30,
    lambda_max_compressao=200.0, lambda_max_tracao=300.0,
    # flexão
    fla_p=3.76, fla_r=5.70, flm_p=0.38, flm_r_laminado=0.83, flm_r_soldado=0.95,
    flt_p=1.76, flt_fator_r=1.38, mcr_flm_laminado=0.69, mcr_flm_soldado=0.90,
    # compressão (flambagem local, grupos 4, 5 e 2 da tabela F.1)
    q_mesa_laminado_r=0.56, q_mesa_laminado_s=1.03, q_mesa_soldado_r=0.64, q_mesa_soldado_s=1.17,
    q_alma_r=1.49, ca_alma=0.34, kc_min=0.35, kc_max=0.76,
    # cortante
    kv=5.0, v_p=1.10, v_r=1.37, v_pl=0.60,
)
P = PARAMETROS


def chi(lambda0: float) -> float:
    """Fator de redução da resistência à compressão (curva única)."""
    return 0.658 ** (lambda0**2) if lambda0 <= 1.5 else 0.877 / lambda0**2


def kc(perfil: PerfilI) -> float:
    return min(P["kc_max"], max(P["kc_min"], 4 / math.sqrt(perfil.h / perfil.tw)))


def cb_momentos(m_max: float, m_a: float, m_b: float, m_c: float) -> float:
    """Cb = 12,5·Mmax/(2,5·Mmax + 3·MA + 4·MB + 3·MC) ≤ 3,0 (valores absolutos; A, B, C a 1/4, 1/2, 3/4)."""
    m_max, m_a, m_b, m_c = abs(m_max), abs(m_a), abs(m_b), abs(m_c)
    if m_max == 0:
        return 1.0
    return min(3.0, 12.5 * m_max / (2.5 * m_max + 3 * m_a + 4 * m_b + 3 * m_c))


# ---------------------------------------------------------------- tração
def resistencia_tracao(perfil: PerfilI, aco: AcoEstrutural, area_furos: float = 0.0, ct: float = 1.0) -> dict:
    ag = perfil.area
    an = ag - area_furos
    if an <= 0:
        raise ValueError("A área dos furos excede a área da seção.")
    esc = ag * aco.fy / P["gamma_a1"]
    rup = ct * an * aco.fu / P["gamma_a2"]
    return dict(N_rd=min(esc, rup), escoamento=esc, ruptura=rup,
                governa="escoamento da seção bruta" if esc <= rup else "ruptura da seção líquida")


# ------------------------------------------------------------ compressão
def fator_q(perfil: PerfilI, aco: AcoEstrutural, laminado: bool) -> dict:
    """Q = Qs·Qa (flambagem local de mesas e alma comprimidas, tabela F.1 e F.2)."""
    ef = math.sqrt(E_ACO / aco.fy)
    b_t = perfil.bf / 2 / perfil.tf
    if laminado:
        lim_r, lim_s = P["q_mesa_laminado_r"] * ef, P["q_mesa_laminado_s"] * ef
        qs = 1.0 if b_t <= lim_r else (1.415 - 0.74 * b_t * math.sqrt(aco.fy / E_ACO) if b_t <= lim_s
                                       else 0.69 * E_ACO / (aco.fy * b_t**2))
    else:
        k = kc(perfil)
        ef_k = math.sqrt(E_ACO * k / aco.fy)
        lim_r, lim_s = P["q_mesa_soldado_r"] * ef_k, P["q_mesa_soldado_s"] * ef_k
        qs = 1.0 if b_t <= lim_r else (1.415 - 0.65 * b_t * math.sqrt(aco.fy / (k * E_ACO)) if b_t <= lim_s
                                       else 0.90 * E_ACO * k / (aco.fy * b_t**2))
    h_t = perfil.h / perfil.tw
    if h_t <= P["q_alma_r"] * ef:
        qa = 1.0
    else:  # largura efetiva com σ = fy (simplificação conservadora)
        sig = aco.fy
        bef = min(perfil.h, 1.92 * perfil.tw * math.sqrt(E_ACO / sig) * (1 - P["ca_alma"] / h_t * math.sqrt(E_ACO / sig)))
        qa = (perfil.area - (perfil.h - bef) * perfil.tw) / perfil.area
    return dict(Qs=qs, Qa=qa, Q=qs * qa, b_t=b_t, h_t=h_t)


def resistencia_compressao(perfil: PerfilI, aco: AcoEstrutural, laminado: bool, klx: float, kly: float,
                           klz: float) -> dict:
    if min(klx, kly, klz) <= 0:
        raise ValueError("Os comprimentos de flambagem devem ser maiores que zero.")
    q = fator_q(perfil, aco, laminado)
    ag = perfil.area
    nex = math.pi**2 * E_ACO * perfil.Ix / klx**2
    ney = math.pi**2 * E_ACO * perfil.Iy / kly**2
    nez = (math.pi**2 * E_ACO * perfil.Cw / klz**2 + G_ACO * perfil.J) / perfil.r0_quadrado
    ne = min(nex, ney, nez)
    l0 = math.sqrt(q["Q"] * ag * aco.fy / ne)
    ch = chi(l0)
    lam_x, lam_y = klx / perfil.rx, kly / perfil.ry
    modo = {nex: "flambagem por flexão em x", ney: "flambagem por flexão em y", nez: "flambagem por torção"}[ne]
    return dict(N_rd=ch * q["Q"] * ag * aco.fy / P["gamma_a1"], chi=ch, lambda0=l0, Ne=ne, Nex=nex, Ney=ney, Nez=nez,
                Q=q, lam_x=lam_x, lam_y=lam_y, lam_max=max(lam_x, lam_y), governa=modo)


# ---------------------------------------------------------------- flexão
def _mn_interpolado(mp, mr, lam, lam_p, lam_r):
    return mp - (mp - mr) * (lam - lam_p) / (lam_r - lam_p)


def momento_x(perfil: PerfilI, aco: AcoEstrutural, laminado: bool, Lb: float, cb: float) -> dict:
    """Flexão em torno do eixo de maior inércia: FLA, FLM e FLT (anexo G)."""
    if Lb <= 0:
        raise ValueError("O comprimento destravado Lb deve ser maior que zero.")
    fy, E = aco.fy, E_ACO
    sr = P["sigma_r_fy"] * fy
    mp = min(perfil.Zx * fy, 1.5 * perfil.Wx * fy)
    mr = (fy - sr) * perfil.Wx
    ef = math.sqrt(E / fy)
    # FLA
    lam_a, lp_a, lr_a = perfil.h / perfil.tw, P["fla_p"] * ef, P["fla_r"] * ef
    if lam_a > lr_a:
        raise ValueError("Perfil com alma esbelta (h/tw acima do limite λr): o anexo H da norma não é coberto.")
    mn_fla = mp if lam_a <= lp_a else _mn_interpolado(mp, perfil.Wx * fy, lam_a, lp_a, lr_a)
    # FLM
    lam_m, lp_m = perfil.bf / 2 / perfil.tf, P["flm_p"] * ef
    k = kc(perfil)
    if laminado:
        lr_m = P["flm_r_laminado"] * math.sqrt(E / (fy - sr))
        mcr_m = P["mcr_flm_laminado"] * E * perfil.Wx / lam_m**2
    else:
        lr_m = P["flm_r_soldado"] * math.sqrt(E * k / (fy - sr))
        mcr_m = P["mcr_flm_soldado"] * E * k * perfil.Wx / lam_m**2
    if lam_m <= lp_m:
        mn_flm = mp
    elif lam_m <= lr_m:
        mn_flm = _mn_interpolado(mp, mr, lam_m, lp_m, lr_m)
    else:
        mn_flm = min(mcr_m, mp)
    # FLT
    ry, j, cw, iy = perfil.ry, perfil.J, perfil.Cw, perfil.Iy
    lam_t, lp_t = Lb / ry, P["flt_p"] * ef
    beta1 = (fy - sr) * perfil.Wx / (E * j)
    lr_t = P["flt_fator_r"] * math.sqrt(iy * j) / (ry * j * beta1) * math.sqrt(
        1 + math.sqrt(1 + 27 * cw * beta1**2 / iy))
    mcr = cb * math.pi**2 * E * iy / Lb**2 * math.sqrt(cw / iy * (1 + 0.039 * j * Lb**2 / cw))
    if lam_t <= lp_t:
        mn_flt = mp
    elif lam_t <= lr_t:
        mn_flt = min(mp, cb * _mn_interpolado(mp, mr, lam_t, lp_t, lr_t))
    else:
        mn_flt = min(mcr, mp)
    mn = min(mn_fla, mn_flm, mn_flt)
    governa = ("plastificação" if mn >= mp - 1e-9 else
               "FLT" if mn == mn_flt else "FLM" if mn == mn_flm else "FLA")
    return dict(M_rd=mn / P["gamma_a1"], Mn=mn, Mp=mp, Mr=mr, mn_fla=mn_fla, mn_flm=mn_flm, mn_flt=mn_flt, Mcr=mcr,
                lam_fla=lam_a, lam_flm=lam_m, lam_flt=lam_t, Lp=lp_t * ry, Lr=lr_t * ry,
                classe_mesa="compacta" if lam_m <= lp_m else "semicompacta" if lam_m <= lr_m else "esbelta",
                classe_alma="compacta" if lam_a <= lp_a else "semicompacta", governa=governa)


def momento_y(perfil: PerfilI, aco: AcoEstrutural, laminado: bool) -> dict:
    """Flexão em torno do eixo de menor inércia: só flambagem local da mesa (FLM)."""
    fy, E = aco.fy, E_ACO
    sr = P["sigma_r_fy"] * fy
    mp = min(perfil.Zy * fy, 1.5 * perfil.Wy * fy)
    mr = (fy - sr) * perfil.Wy
    ef = math.sqrt(E / fy)
    lam, lp = perfil.bf / 2 / perfil.tf, P["flm_p"] * ef
    k = kc(perfil)
    if laminado:
        lr, mcr = P["flm_r_laminado"] * math.sqrt(E / (fy - sr)), P["mcr_flm_laminado"] * E * perfil.Wy / lam**2
    else:
        lr, mcr = P["flm_r_soldado"] * math.sqrt(E * k / (fy - sr)), P["mcr_flm_soldado"] * E * k * perfil.Wy / lam**2
    mn = mp if lam <= lp else _mn_interpolado(mp, mr, lam, lp, lr) if lam <= lr else min(mcr, mp)
    return dict(M_rd=mn / P["gamma_a1"], Mn=mn, Mp=mp, lam=lam)


# --------------------------------------------------------------- cortante
def cortante(perfil: PerfilI, aco: AcoEstrutural) -> dict:
    """Força cortante na alma, sem enrijecedores transversais (kv = 5)."""
    aw = perfil.d * perfil.tw
    vpl = P["v_pl"] * aw * aco.fy
    lam = perfil.h / perfil.tw
    raiz = math.sqrt(P["kv"] * E_ACO / aco.fy)
    lp, lr = P["v_p"] * raiz, P["v_r"] * raiz
    vn = vpl if lam <= lp else lp / lam * vpl if lam <= lr else 1.24 * (lp / lam) ** 2 * vpl
    return dict(V_rd=vn / P["gamma_a1"], Vn=vn, Vpl=vpl, lam=lam, lam_p=lp, lam_r=lr)


# -------------------------------------------------------------- interação
def interacao(nsd: float, nrd: float, mx: float, mxrd: float, my: float, myrd: float) -> float:
    """Flexão composta (item 5.5.1.2): retorna o lado esquerdo da equação (deve ser ≤ 1)."""
    if nrd <= 0:
        return math.inf
    razao = abs(nsd) / nrd
    flex = abs(mx) / mxrd + (abs(my) / myrd if myrd else 0.0)
    return razao + 8 / 9 * flex if razao >= 0.2 else razao / 2 + flex
