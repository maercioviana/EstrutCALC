"""Verificação de parede de alvenaria estrutural (a UI só exibe o resultado)."""
from dataclasses import dataclass, field

from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
from estrutcalc.core.units import MPa
from estrutcalc.design import alvenaria_nbr16868 as a
from estrutcalc.design.check import Check


@dataclass
class ResultadoAlvenaria:
    parede: ParedeAlvenaria
    fpk: float
    fk: float
    fd: float
    utilizacao: dict = field(default_factory=dict)
    checks_por_grupo: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return all(c.ok is not False for cs in self.checks_por_grupo.values() for c in cs)


def calcular_parede(p: ParedeAlvenaria) -> ResultadoAlvenaria:
    if min(p.L, p.t, p.h) <= 0:
        raise ValueError("Comprimento, espessura e altura da parede devem ser maiores que zero.")
    hef = a.hef_efetivo(p.h, p.topo)
    if p.armada and not 0 < p.d <= p.L:
        raise ValueError("A posição d da armadura deve estar entre 0 e o comprimento da parede.")
    fpk_mpa = p.fpk_MPa if p.fpk_MPa > 0 else a.fpk_de_fbk(p.fbk_MPa)
    fk_mpa = a.fk_de_fpk(fpk_mpa, p.material, p.argamassamento)
    fd_mpa = a.fd_de_fk(fk_mpa)
    res = ResultadoAlvenaria(p, MPa(fpk_mpa), MPa(fk_mpa), MPa(fd_mpa))
    g, util = res.checks_por_grupo, res.utilizacao
    fd = res.fd
    g["Resistências"] = [
        Check("Resistência do prisma fpk", "informada, ou estimada de fbk pela tabela de blocos de concreto",
              {"fbk [MPa]": p.fbk_MPa}, fpk_mpa, "MPa", a.ED_CONF),
        Check("Resistência característica fk", "fk = 0,70·fpk (bloco; 0,60 tijolo) × 0,80 se argamassamento parcial",
              {"material": 0.0}, fk_mpa, "MPa", a.ED_CONF),
        Check("Resistência de cálculo fd", "fd = fk/γm, γm = 2,0", {}, fd_mpa, "MPa", a.ED_CONF)]

    c = a.compressao_simples(p.nd, p.L, p.t, p.h, p.topo, fd)
    lam_ok = not c["fora_escopo"]
    g["Compressão simples"] = [
        Check("Esbeltez da parede", "λ = hef/tef ≤ 24", {"hef [m]": hef, "t [cm]": p.t * 100}, c["lambda"], "", a.ED_MEM,
              lam_ok, "" if lam_ok else f"λ = {c['lambda']:.1f} > {a.P['lambda_max']:g}: parede esbelta demais."),
        Check("Resistência à compressão Nrd", "Nrd = fd·L·t·R, R = 1 − (λ/40)³", {"R": c["R"]}, c["N_rd"], "N", c["item"],
              c["util"] <= 1.0, "" if c["util"] <= 1.0 else f"Nd acima de Nrd (razão {c['util']:.2f}).")]
    util["Compressão simples"] = c["util"]

    if p.md != 0 or (p.armada and p.nd != 0):
        if p.armada:
            fyd = MPa(p.fyk_MPa) / 1.15
            r = a.flexo_compressao_armada(p.nd, p.md, p.L, p.t, p.d, fd, fyd)
            if r["ok"]:
                g["Flexo-compressão (estádio III)"] = [
                    Check("Armadura calculada As", "Nd·es = 0,8·x·t·fd·(d − 0,4·x); As = (Rc − Nd)/σs",
                          {"x [cm]": r["x"] * 100, "x/d": r["x"] / p.d, "σs [MPa]": r["sigma_s"] / 1e6}, r["as_nec"], "m²",
                          r["item"] + f"; domínio {r['dominio']}", True)]
            else:
                g["Flexo-compressão (estádio III)"] = [
                    Check("Armadura calculada As", "Nd·es = 0,8·x·t·fd·(d − 0,4·x)", {}, float("nan"), "", r["item"],
                          False, r["mensagem"])]
        else:
            r = a.nao_armada_tensoes(p.nd, p.md, p.L, p.t, fd)
            ok = not r["tracao"] and r["util"] <= 1.0
            msg = ("" if ok else "Surge tração na seção: é preciso armadura (ou resistência à tração de projeto)."
                   if r["tracao"] else f"σmax acima de fd (razão {r['util']:.2f}).")
            g["Flexo-compressão (não armada)"] = [
                Check("Tensões na seção", "σ = Nd/A ± Md/W; sem tração e σmax ≤ fd",
                      {"σmax [MPa]": r["sigma_max"] / 1e6, "σmin [MPa]": r["sigma_min"] / 1e6}, r["util"], "", r["item"], ok,
                      msg)]
            util["Flexo-compressão"] = r["util"] if not r["tracao"] else max(r["util"], 1.01)
    if p.vd != 0:
        sig = p.n_perm / (p.L * p.t)
        r = a.cisalhamento(p.vd, p.L, p.t, sig, MPa(p.fvk0_MPa), MPa(p.fvk_limite_MPa))
        g["Cisalhamento"] = [Check("Cisalhamento resistente Vrd", "fvk = fvk0 + 0,5·σ ≤ limite; Vrd = fvk/γm·t·L",
                                   {"σ pré-compressão [MPa]": sig / 1e6, "fvk [MPa]": r["fvk"] / 1e6}, r["V_rd"], "N",
                                   r["item"], r["util"] <= 1.0,
                                   "" if r["util"] <= 1.0 else f"Vd acima de Vrd (razão {r['util']:.2f}).")]
        util["Cisalhamento"] = r["util"]
    return res
