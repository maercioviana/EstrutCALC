"""Seleção do perfil W mais leve do catálogo que atende a uma barra de aço (todas as verificações do módulo Aço)."""
from dataclasses import replace

from estrutcalc.core.barra_aco import BarraAco
from estrutcalc.core.calculo_aco import ResultadoAco, calcular_barra_aco
from estrutcalc.materials.perfis_w import PerfilW, por_massa


def barra_com_perfil(b: BarraAco, p: PerfilW) -> BarraAco:
    return replace(b, nome=b.nome, d=p.d / 1e3, bf=p.bf / 1e3, tf=p.tf / 1e3, tw=p.tw / 1e3, laminado=True)


def sugerir_perfil(b: BarraAco) -> tuple[PerfilW, ResultadoAco]:
    """Percorre o catálogo por massa crescente e devolve o primeiro perfil que atende; ValueError se nenhum atender."""
    for p in por_massa():
        try:
            r = calcular_barra_aco(barra_com_perfil(b, p))
        except ValueError:
            continue
        if r.ok:
            return p, r
    raise ValueError("Nenhum perfil do catálogo atende a estas solicitações: use perfil soldado ou reveja os esforços e os comprimentos.")
