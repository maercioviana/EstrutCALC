"""Verificações de parede de alvenaria estrutural de blocos (NBR 16868-1:2020). Unidades SI, exceto as funções de
resistência do prisma (fbk, fpk, fk, fd) que usam MPa, como nas tabelas da norma.

Etiquetas: ED_CONF = valor confirmado em fonte aberta que aplica a NBR 16868-1:2020 (TCC da UFCG, 2023);
ED_MEM = valor escrito de memória, a conferir contra o texto da norma. Coeficientes em PARAMETROS.
"""
import math

ED_CONF = "NBR 16868-1:2020 (confirmado)"
ED_MEM = "NBR 16868-1:2020 (de memória; conferir)"
PARAMETROS = dict(
    gamma_m=2.0,                                   # alvenaria (confirmado)
    eficiencia_bloco=0.70, eficiencia_pequena_parede=0.85, eficiencia_tijolo=0.60, fator_parcial=0.80,  # confirmados
    eps_alvenaria=0.0030, eps_aco_max=0.010, es_aco=210e9, bloco_retangular=0.8,                        # confirmados
    lambda_max=24.0,                               # de memória
    fvk_gama=2.0)                                  # de memória
P = PARAMETROS
FBK_FPK = ((4.0, 3.2), (8.0, 6.0), (12.0, 8.4), (16.0, 10.4))   # blocos vazados de concreto (confirmado)


def fpk_de_fbk(fbk: float) -> float:
    if not FBK_FPK[0][0] <= fbk <= FBK_FPK[-1][0]:
        raise ValueError("fbk fora da tabela de blocos de concreto (4 a 16 MPa): informe o fpk do ensaio de prisma.")
    for (x0, y0), (x1, y1) in zip(FBK_FPK, FBK_FPK[1:]):
        if fbk <= x1:
            return y0 + (y1 - y0) * (fbk - x0) / (x1 - x0)
    return FBK_FPK[-1][1]


def fk_de_fpk(fpk: float, material: str = "bloco", argamassamento: str = "total") -> float:
    ef = P["eficiencia_tijolo"] if material == "tijolo" else P["eficiencia_bloco"]
    return fpk * ef * (P["fator_parcial"] if argamassamento == "parcial" else 1.0)


def fd_de_fk(fk: float) -> float:
    return fk / P["gamma_m"]


def hef_efetivo(h: float, topo: str) -> float:
    if topo not in ("travado", "livre"):
        raise ValueError('O topo da parede deve ser "travado" ou "livre".')
    return h if topo == "travado" else 2 * h


def redutor(lam: float) -> float:
    return 1 - (lam / 40) ** 3


def compressao_simples(nd: float, L: float, t: float, h: float, topo: str, fd: float) -> dict:
    lam = hef_efetivo(h, topo) / t
    r = redutor(lam)
    nrd = fd * L * t * r
    return dict(**{"lambda": lam}, R=r, N_rd=nrd, util=abs(nd) / nrd if nrd > 0 else math.inf,
                fora_escopo=lam > P["lambda_max"], item=ED_MEM + "; fd: " + ED_CONF)


def flexo_compressao_armada(nd: float, md: float, L: float, t: float, d: float, fd: float, fyd: float) -> dict:
    """Estádio III, armadura concentrada à distância d da borda comprimida: bloco retangular 0,8·x com fd."""
    if nd < 0:
        raise ValueError("A força normal da parede deve ser de compressão (Nd ≥ 0).")
    if not 0 < d <= L:
        raise ValueError("A posição d da armadura deve estar entre 0 e o comprimento L da parede.")
    nd, md = nd, abs(md)
    ms = md + nd * (d - L / 2)              # momento em relação à armadura
    base = dict(item=ED_CONF, ok=False, x=float("nan"), as_nec=float("nan"), sigma_s=float("nan"), dominio="")
    disc = (1.25 * d) ** 2 - ms / (0.32 * t * fd)
    if disc < 0:
        return dict(base, mensagem="Seção insuficiente: a alvenaria comprimida não equilibra Md (aumente L, t ou fpk).")
    x = 1.25 * d - math.sqrt(disc)
    if x > d:
        return dict(base, x=x, mensagem="Linha neutra abaixo da armadura (armadura comprimida): fora do escopo.")
    x_lim = P["eps_alvenaria"] / (P["eps_alvenaria"] + P["eps_aco_max"]) * d
    if x < x_lim:
        dominio, sig = "2", fyd
    else:
        dominio, sig = "3/4", min(P["es_aco"] * (d - x) / x * P["eps_alvenaria"], fyd)
    rc = P["bloco_retangular"] * x * t * fd
    as_nec = max((rc - nd) / sig, 0.0)
    return dict(base, ok=True, x=x, as_nec=as_nec, sigma_s=sig, dominio=dominio, mensagem="")


def nao_armada_tensoes(nd: float, md: float, L: float, t: float, fd: float) -> dict:
    a, w = L * t, t * L**2 / 6
    smax, smin = abs(nd) / a + abs(md) / w, abs(nd) / a - abs(md) / w
    return dict(sigma_max=smax, sigma_min=smin, tracao=smin < 0, util=smax / fd, item=ED_MEM)


def cisalhamento(vd: float, L: float, t: float, sigma_pre: float, fvk0: float, limite: float) -> dict:
    fvk = min(fvk0 + 0.5 * sigma_pre, limite)
    vrd = fvk / P["fvk_gama"] * t * L
    return dict(fvk=fvk, V_rd=vrd, util=abs(vd) / vrd if vrd > 0 else math.inf, item=ED_MEM)
