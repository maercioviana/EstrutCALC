"""Verificações de peça de madeira de seção retangular (estados limites). Unidades SI.

"Misto etiquetado": o que foi confirmado da NBR 7190-1:2022 usa a etiqueta ED_2022; o resto segue a NBR 7190:1997
(cancelada) e usa ED_1997. Todos os coeficientes ficam em PARAMETROS. Cada função devolve um dict com 'util'
(solicitação/resistência, ≤ 1 atende) e 'item' (edição de origem).
"""
import math
from dataclasses import dataclass

from estrutcalc.materials.madeira import ClasseMadeira

ED_2022 = "NBR 7190-1:2022"
ED_1997 = "NBR 7190:1997 (cancelada; conferir 2022)"
KM = 0.7                       # 2022 (era 0,5 na 1997), seção retangular
PARAMETROS = dict(gamma_wc=1.4, gamma_wt=1.8, gamma_wv=1.8,        # 1997
                  lambda_curta=40.0, lambda_med=80.0, lambda_max=140.0,   # 1997 (a 2022 mudou a classificação)
                  ea_fator=300.0,                                  # ea = L0/300 (1997)
                  limite_flecha=200.0)                             # L/200 (1997)
P = PARAMETROS


@dataclass(frozen=True)
class SecaoRet:
    b: float   # largura
    h: float   # altura (plano da flexão Mx)

    def __post_init__(self):
        if self.b <= 0 or self.h <= 0:
            raise ValueError("As dimensões da seção devem ser maiores que zero.")

    @property
    def area(self): return self.b * self.h
    @property
    def Wx(self): return self.b * self.h**2 / 6
    @property
    def Wy(self): return self.h * self.b**2 / 6
    @property
    def Ix(self): return self.b * self.h**3 / 12
    @property
    def Iy(self): return self.h * self.b**3 / 12
    @property
    def ix(self): return self.h / math.sqrt(12)
    @property
    def iy(self): return self.b / math.sqrt(12)


def resistencias_de_calculo(classe: ClasseMadeira, kmod: float) -> dict:
    return dict(fc0d=kmod * classe.fc0k / P["gamma_wc"], ft0d=kmod * classe.ft0k / P["gamma_wt"],
                fv0d=kmod * classe.fv0k / P["gamma_wv"], fmd=kmod * classe.fc0k / P["gamma_wc"],
                ec0ef=kmod * classe.ec0m)


def tracao(nd: float, s: SecaoRet, ft0d: float) -> dict:
    sig = abs(nd) / s.area
    return dict(sigma=sig, util=sig / ft0d, item=ED_1997)


def cisalhamento(vd: float, s: SecaoRet, fv0d: float) -> dict:
    tau = 1.5 * abs(vd) / s.area
    return dict(tau=tau, util=tau / fv0d, item=ED_1997)


def flexao(mx: float, my: float, s: SecaoRet, fmd: float) -> dict:
    """Flexão simples ou oblíqua: σx/fmd + kM·σy/fmd ≤ 1 e kM·σx/fmd + σy/fmd ≤ 1 (kM = 0,7)."""
    sx, sy = abs(mx) / s.Wx, abs(my) / s.Wy
    return dict(sigma_x=sx, sigma_y=sy, util=max(sx / fmd + KM * sy / fmd, KM * sx / fmd + sy / fmd),
                item=f"{ED_2022} (kM = 0,7; fmd = fc0d)")


def flexo_tracao(nd: float, mx: float, my: float, s: SecaoRet, ft0d: float, fmd: float) -> dict:
    sn, sx, sy = abs(nd) / s.area, abs(mx) / s.Wx, abs(my) / s.Wy
    u = max(sn / ft0d + sx / fmd + KM * sy / fmd, sn / ft0d + KM * sx / fmd + sy / fmd)
    return dict(util=u, item=ED_1997 + f"; kM = 0,7 ({ED_2022})")


def compressao(nd: float, mx: float, my: float, l0x: float, l0y: float, s: SecaoRet, fc0d: float,
               ec0ef: float) -> dict:
    """Compressão com flexão: curta (λ ≤ 40) ou medianamente esbelta (40 < λ ≤ 80, ed = e1·FE/(FE − Nd))."""
    if min(l0x, l0y) <= 0:
        raise ValueError("Os comprimentos de flambagem devem ser maiores que zero.")
    nd = abs(nd)
    lam_x, lam_y = l0x / s.ix, l0y / s.iy
    lam = max(lam_x, lam_y)
    classe = "curta" if lam <= P["lambda_curta"] else "medianamente esbelta" if lam <= P["lambda_med"] else "esbelta"
    base = dict(lambda_x=lam_x, lambda_y=lam_y, lambda_max=lam, classe=classe, item=ED_1997 + f"; kM = 0,7 ({ED_2022})",
                fora_escopo=lam > P["lambda_med"])
    if lam > P["lambda_med"]:
        return dict(base, util=math.inf)
    sn = nd / s.area
    sig = {}
    for eixo, m, l0, lam_e, inercia, w in (("x", mx, l0x, lam_x, s.Ix, s.Wx), ("y", my, l0y, lam_y, s.Iy, s.Wy)):
        e1 = abs(m) / nd if nd else 0.0
        if lam_e > P["lambda_curta"]:
            e1 += l0 / P["ea_fator"]
            fe = math.pi**2 * ec0ef * inercia / l0**2
            if nd >= fe:
                return dict(base, util=math.inf, FE=fe, mensagem="Nd ≥ carga crítica de Euler FE.")
            ed = e1 * fe / (fe - nd)
        else:
            ed = e1
        sig[eixo] = nd * ed / w
    u = max(sn / fc0d + sig["x"] / fc0d + KM * sig["y"] / fc0d, sn / fc0d + KM * sig["x"] / fc0d + sig["y"] / fc0d)
    return dict(base, util=u, sigma_n=sn, sigma_mx=sig["x"], sigma_my=sig["y"])


def flecha(q_servico: float, vao: float, ec0ef: float, inercia: float) -> dict:
    delta = 5 * q_servico * vao**4 / (384 * ec0ef * inercia)
    lim = vao / P["limite_flecha"]
    return dict(delta=delta, limite=lim, util=delta / lim, item=ED_1997)
