"""Correções propostas para o lançamento. Nada é aplicado aqui sem que a proposta seja passada a `aplicar`: quem escolhe é o usuário."""
from collections.abc import Callable
from dataclasses import dataclass, replace

from estrutcalc.core import modelo_estrutural as me
from estrutcalc.core import pavimento as pv

TOL_EIXO = 0.10                     # pilar a até 10 cm de um eixo é proposto para alinhar
TOL_CANTO = 0.30                    # pilar a até 30 cm do canto da laje serve de apoio para a viga da borda


@dataclass
class Proposta:
    pavimento: int
    elemento: str
    problema: str
    correcao: str
    fazer: Callable                 # recebe o modelo; busca os elementos por nome, pois o modelo pode ser uma cópia


def propor(m: me.Modelo) -> list:
    return _pilares_que_nao_descem(m) + _giros_diferentes(m) + _bordas_sem_viga(m) + _pilares_fora_do_eixo(m)


def aplicar(m: me.Modelo, propostas: list) -> tuple:
    """(modelo corrigido, falhas). Cada proposta vale inteira ou não vale; `m` não é alterado."""
    falhas = []
    m = me.de_dict(me.para_dict(m))
    for p in propostas:
        novo = me.de_dict(me.para_dict(m))
        try:
            p.fazer(novo)
        except ValueError as e:
            falhas.append(f"{p.correcao}: {e}")
        else:
            m = novo
    return m, falhas


def _pilar(m: me.Modelo, i: int, nome: str):
    return next((p for p in m.pavimentos[i].pilares if p.nome == nome), None)


def _pilares_que_nao_descem(m: me.Modelo) -> list:
    saida = []
    for i in range(1, len(m.pavimentos)):
        for p in m.pavimentos[i].pilares:
            if _pilar(m, i - 1, p.nome):
                continue
            faltam = [k for k in range(i) if _pilar(m, k, p.nome) is None]
            # um pilar com outro nome quase no mesmo lugar é decisão do usuário (mover ou apagar), não um pilar que falta
            if any(abs(q.x - p.x) < TOL_CANTO and abs(q.y - p.y) < TOL_CANTO for k in faltam for q in m.pavimentos[k].pilares):
                continue

            def fazer(mod, nome=p.nome, i=i, faltam=tuple(faltam)):
                for k in faltam:
                    mod.pavimentos[k].pilares.append(replace(_pilar(mod, i, nome)))
            onde = ", ".join(m.pavimentos[k].nome for k in faltam)
            saida.append(Proposta(i, p.nome, f"{m.pavimentos[i].nome}: o pilar {p.nome} não desce", f"Criar o pilar {p.nome} em: {onde}", fazer))
    return saida


def _giros_diferentes(m: me.Modelo) -> list:
    saida = []
    for i in range(1, len(m.pavimentos)):
        for p in m.pavimentos[i].pilares:
            baixo = _pilar(m, i - 1, p.nome)
            if baixo is None or me.mesmo_giro(p, baixo):
                continue

            def fazer(mod, nome=p.nome, i=i):
                _pilar(mod, i, nome).ang = _pilar(mod, i - 1, nome).ang
            saida.append(Proposta(i, p.nome, f"{m.pavimentos[i].nome}: o pilar {p.nome} está a {p.ang:g}° e o de baixo a {baixo.ang:g}°",
                                  f"Girar {p.nome} para {baixo.ang:g}°", fazer))
    return saida


def _bordas_sem_viga(m: me.Modelo) -> list:
    saida, vistos = [], set()
    for i, pav in enumerate(m.pavimentos):
        secoes = [(v.b, v.h) for v in pav.vigas]
        b, h = max(secoes, key=secoes.count) if secoes else (0.15, 0.40)
        try:
            bordas = me.bordas_sem_viga(m, i)
        except ValueError:                                          # viga inclinada: a verificação já avisa
            continue
        for laje, borda, eixo, coord, a0, a1 in bordas:
            ao_longo, transversal = ("x", "y") if eixo == "x" else ("y", "x")
            linha = sorted((p for p in pav.pilares if abs(getattr(p, transversal) - coord) <= TOL_CANTO
                            and a0 - TOL_CANTO <= getattr(p, ao_longo) <= a1 + TOL_CANTO), key=lambda p: getattr(p, ao_longo))
            if len(linha) < 2 or getattr(linha[0], ao_longo) > a0 + TOL_CANTO or getattr(linha[-1], ao_longo) < a1 - TOL_CANTO:
                continue
            if any(abs(getattr(p, transversal) - getattr(q, transversal)) > pv.TOL_ALINHAMENTO for p, q in zip(linha, linha[1:])):
                continue
            ligados = {frozenset((v.p1, v.p2)) for v in pav.vigas}
            pares = [(p.nome, q.nome) for p, q in zip(linha, linha[1:]) if frozenset((p.nome, q.nome)) not in ligados]
            chave = (i, frozenset(pares))
            if not pares or chave in vistos:
                continue
            vistos.add(chave)

            def fazer(mod, i=i, pares=tuple(pares), b=b, h=h):
                for p, q in pares:
                    pv.adicionar_viga(mod.planta(i), p, q, b, h)
            saida.append(Proposta(i, laje, f"{pav.nome}: a laje {laje} está sem viga na borda {borda}",
                                  f"Criar viga {b * 100:g}×{h * 100:g} cm: " + ", ".join(f"{p}–{q}" for p, q in pares), fazer))
    return saida


def _pilares_fora_do_eixo(m: me.Modelo) -> list:
    """Uma proposta por eixo: os pilares ligados por viga precisam andar juntos."""
    saida, por_eixo = [], {}
    for i, pav in enumerate(m.pavimentos):
        for p in pav.pilares:
            for d in ("x", "y"):
                eixo = min((e for e in m.eixos if e.direcao == d), key=lambda e: abs(e.pos - getattr(p, d)), default=None)
                if eixo and 0.001 < abs(eixo.pos - getattr(p, d)) <= TOL_EIXO:
                    por_eixo.setdefault((eixo.nome, d, eixo.pos), {}).setdefault(p.nome, (i, abs(eixo.pos - getattr(p, d))))
    for (nome, d, pos), pilares in por_eixo.items():
        def fazer(mod, d=d, pos=pos, nomes=frozenset(pilares)):
            for i, pav in enumerate(mod.pavimentos):
                planta = mod.planta(i)
                for p in pav.pilares:
                    if p.nome in nomes:
                        setattr(p, d, pos)
                for a in pav.pilares:
                    if a.nome in nomes and any(a is not b and abs(a.x - b.x) < me.TOL_POSICAO and abs(a.y - b.y) < me.TOL_POSICAO for b in pav.pilares):
                        raise ValueError(f"o pilar {a.nome} ficaria sobre outro pilar.")
                for v in pav.vigas:
                    pv.eixo_viga(planta, v)                         # ValueError se alguma viga ficar inclinada
        primeiro = next(iter(pilares))
        lista = ", ".join(f"{n} ({dist * 100:.1f} cm)" for n, (_, dist) in pilares.items())
        saida.append(Proposta(pilares[primeiro][0], primeiro, f"Pilar(es) pouco fora do eixo {nome}: {lista}", f"Alinhar ao eixo {nome}: {', '.join(pilares)}", fazer))
    return saida
