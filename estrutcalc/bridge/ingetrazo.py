"""Cliente da ponte de IA do IngeTrazo (TCP em loopback, JSON por linha) e geradores do código Python que a ponte executa.

Protocolo (lido do código aberto do IngeTrazo, plugins/ai_bridge.py): requisição {"id", "tool", "args"} e resposta
{"id", "ok": true, "result"} ou {"id", "ok": false, "error"}. Ferramentas: run_python(code), query_model(),
screenshot(width, height), undo(), redo(). A ponte atende UM cliente por vez e não tem autenticação (só loopback).
O EstrutCALC abre uma conexão por chamada, para não segurar a vaga da ponte.
"""
import itertools
import json
import os
import socket
from dataclasses import dataclass

import numpy as np

from estrutcalc.core.cena3d import Elemento3D, malha

PREFIXO = "EstrutCALC - "   # ASCII: não depende da codificação da ponte
PORTA_PADRAO = 4763
CORES = {"pilar": (0.50, 0.55, 0.55), "viga": (0.18, 0.44, 0.77), "laje": (0.18, 0.62, 0.36),
         "parede": (0.76, 0.46, 0.29), "barra": (0.56, 0.27, 0.68)}


class ErroIngeTrazo(Exception):
    """Falha ao falar com a ponte do IngeTrazo."""


class ClienteIngeTrazo:
    def __init__(self, host: str = "127.0.0.1", porta: int | None = None, timeout_conexao: float = 3.0,
                 timeout_resposta: float = 130.0):
        self.host = host
        self.porta = porta or int(os.environ.get("INGETRAZO_AI_PORT", PORTA_PADRAO))
        self.timeout_conexao, self.timeout_resposta = timeout_conexao, timeout_resposta
        self._ids = itertools.count(1)

    def chamar(self, ferramenta: str, **args):
        try:
            sock = socket.create_connection((self.host, self.porta), timeout=self.timeout_conexao)
        except OSError as e:
            raise ErroIngeTrazo(
                f"Não foi possível conectar ao IngeTrazo em {self.host}:{self.porta} ({e}). Abra o IngeTrazo e "
                "ligue a ponte (aba IA da bandeja lateral → Start bridge, ou Extensões → AI Bridge).") from e
        with sock:
            sock.settimeout(self.timeout_resposta)
            req = {"id": next(self._ids), "tool": ferramenta, "args": args}
            try:
                sock.sendall((json.dumps(req) + "\n").encode("utf-8"))
                buf = b""
                while not buf.endswith(b"\n"):
                    pedaco = sock.recv(65536)
                    if not pedaco:
                        break
                    buf += pedaco
            except (TimeoutError, socket.timeout) as e:
                raise ErroIngeTrazo(
                    f"O IngeTrazo não respondeu em {self.timeout_resposta:g} s. A ponte atende um cliente por vez: "
                    "se um assistente (MCP) estiver conectado a ela, feche-o e tente de novo.") from e
            except OSError as e:
                raise ErroIngeTrazo(f"Falha de comunicação com o IngeTrazo: {e}") from e
        try:
            resp = json.loads(buf.decode("utf-8"))
            ok = resp["ok"]
        except (ValueError, KeyError, TypeError) as e:
            raise ErroIngeTrazo(f"Resposta inválida da ponte do IngeTrazo: {buf[:120]!r}") from e
        if not ok:
            raise ErroIngeTrazo(str(resp.get("error", "erro desconhecido na ponte")))
        return resp.get("result")

    def consultar_modelo(self):
        return self.chamar("query_model")

    def executar_python(self, codigo: str):
        return self.chamar("run_python", code=codigo)

    def captura_de_tela(self, largura: int = 1024, altura: int = 768):
        return self.chamar("screenshot", width=largura, height=altura)

    def desfazer(self):
        return self.chamar("undo")

    def refazer(self):
        return self.chamar("redo")


# ------------------------------------------------------------------ cena -> código do IngeTrazo
def faces_orientadas(e: Elemento3D):
    """Malha do elemento com todas as faces anti-horárias vistas de fora (exigência do IngeTrazo)."""
    v, faces = malha(e)
    n = len(v) // 2
    laterais = faces[:-2]                       # perfil anti-horário: as laterais já saem para fora
    base = list(range(n - 1, -1, -1))           # tampa inicial: normal para -eixo
    topo = list(range(n, 2 * n))                # tampa final: normal para +eixo
    return v, laterais + [base, topo]


def codigo_para_cena(cena: list, prefixo: str = PREFIXO) -> str:
    """Código Python para a ponte: substitui os grupos do EstrutCALC por um grupo por elemento da cena."""
    if not cena:
        raise ValueError("A cena 3D está vazia: não há o que enviar ao IngeTrazo.")
    dados = []
    for e in cena:
        v, faces = faces_orientadas(e)
        dados.append((e.nome, CORES.get(e.categoria, (0.6, 0.6, 0.6)),
                      [[round(float(c), 6) for c in p] for p in v], [list(map(int, f)) for f in faces]))
    return (
        f"PREFIXO = {ascii(prefixo)}\n"
        f"DADOS = {ascii(dados)}\n"
        "groups[:] = [g for g in groups if not str(getattr(g, 'name', '')).startswith(PREFIXO)]\n"
        "for nome, cor, verts, faces in DADOS:\n"
        "    m = Mesh()\n"
        "    for idx in faces:\n"
        "        f = m.add_face([QVector3D(*verts[i]) for i in idx])\n"
        "        f.attrs['color'] = tuple(cor) + (1.0,)\n"
        "    groups.append(Group(m, name=PREFIXO + nome))\n"
        "print(len(DADOS), 'elementos enviados')\n")


# ------------------------------------------------------------------ modelo do IngeTrazo -> cena
@dataclass
class GrupoIngeTrazo:
    nome: str
    layer: str
    min: tuple
    max: tuple
    n_vertices: int


def codigo_para_ler_modelo() -> str:
    return (
        "import json\n"
        "_dados = []\n"
        "for _g in groups:\n"
        "    try:\n"
        "        _vs = [[v.position.x(), v.position.y(), v.position.z()] for v in _g.mesh.vertices]\n"
        "    except Exception:\n"
        "        _vs = []\n"
        "    _l = getattr(_g, 'layer', '')\n"
        "    _dados.append([str(getattr(_g, 'name', '')), str(getattr(_l, 'name', _l) or ''), _vs])\n"
        "print('ECALC_JSON=' + json.dumps(_dados))\n")


def grupos_de_resultado(resultado) -> list:
    if isinstance(resultado, dict) and resultado.get("error"):
        raise ErroIngeTrazo(f"O IngeTrazo recusou o código: {resultado['error']}")
    saida = resultado.get("stdout", "") if isinstance(resultado, dict) else str(resultado or "")
    for linha in saida.splitlines():
        if linha.startswith("ECALC_JSON="):
            try:
                brutos = json.loads(linha[len("ECALC_JSON="):])
            except ValueError as e:
                raise ErroIngeTrazo("Resposta do IngeTrazo ilegível.") from e
            grupos = []
            for nome, layer, vs in brutos:
                if vs:
                    a = np.array(vs, float)
                    grupos.append(GrupoIngeTrazo(nome, layer, tuple(a.min(axis=0)), tuple(a.max(axis=0)), len(vs)))
            return grupos
    raise ErroIngeTrazo("O IngeTrazo não devolveu o modelo (saída sem dados).")


def elementos_de_grupos(grupos: list) -> list:
    """Cada grupo vira um bloco (caixa envolvente) vertical: o IngeTrazo não informa a seção dos membros."""
    elementos = []
    for g in grupos:
        dx, dy = max(g.max[0] - g.min[0], 1e-3), max(g.max[1] - g.min[1], 1e-3)
        dz = g.max[2] - g.min[2]
        cx, cy = (g.min[0] + g.max[0]) / 2, (g.min[1] + g.max[1]) / 2
        if dz <= 1e-9:
            dz = 1e-3
        elementos.append(Elemento3D(g.nome, "barra", (cx, cy, g.min[2]), (cx, cy, g.min[2] + dz), ("ret", dx, dy),
                                    "importado do IngeTrazo (caixa envolvente)"))
    return elementos
