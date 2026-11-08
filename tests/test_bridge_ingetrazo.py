import json
import socket
import threading

import numpy as np
import pytest
from estrutcalc.bridge.ingetrazo import (ClienteIngeTrazo, ErroIngeTrazo, codigo_para_cena, codigo_para_ler_modelo,
                                         faces_orientadas, grupos_de_resultado)
from estrutcalc.core.cena3d import Elemento3D, cena_do_portico, malha
from estrutcalc.core.portico import Portico


class ServidorFalso:
    """Imita a ponte do IngeTrazo: TCP em loopback, JSON por linha, um cliente por vez."""

    def __init__(self, respostas):
        self.respostas = respostas      # função (req) -> dict de resposta, ou None para não responder
        self.requisicoes = []
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen(1)
        self.porta = self.srv.getsockname()[1]
        self.thread = threading.Thread(target=self._servir, daemon=True)
        self.thread.start()

    def _servir(self):
        while True:
            try:
                conn, _ = self.srv.accept()
            except OSError:
                return
            with conn:
                buf = b""
                while b"\n" not in buf:
                    d = conn.recv(65536)
                    if not d:
                        break
                    buf += d
                if not buf:
                    continue
                req = json.loads(buf.split(b"\n")[0])
                self.requisicoes.append(req)
                resp = self.respostas(req)
                if resp is not None:
                    conn.sendall((json.dumps(dict(resp, id=req["id"])) + "\n").encode())
                else:
                    import time
                    time.sleep(1.0)

    def fechar(self):
        self.srv.close()


@pytest.fixture
def servidor():
    s = ServidorFalso(lambda req: {"ok": True, "result": {"tool": req["tool"], "args": req["args"]}})
    yield s
    s.fechar()


def test_chamada_envia_json_por_linha_e_le_a_resposta(servidor):
    c = ClienteIngeTrazo(porta=servidor.porta)
    r = c.chamar("query_model")
    assert r == {"tool": "query_model", "args": {}}
    r = c.chamar("screenshot", width=640, height=480)
    assert servidor.requisicoes[-1]["tool"] == "screenshot" and servidor.requisicoes[-1]["args"] == {"width": 640, "height": 480}
    assert servidor.requisicoes[0]["id"] != servidor.requisicoes[1]["id"]


def test_atalhos_chamam_as_ferramentas_certas(servidor):
    c = ClienteIngeTrazo(porta=servidor.porta)
    c.consultar_modelo()
    c.executar_python("print(1)")
    c.desfazer()
    c.refazer()
    c.captura_de_tela(800, 600)
    ferramentas = [r["tool"] for r in servidor.requisicoes]
    assert ferramentas == ["query_model", "run_python", "undo", "redo", "screenshot"]
    assert servidor.requisicoes[1]["args"] == {"code": "print(1)"}


def test_erro_devolvido_pela_ponte():
    s = ServidorFalso(lambda req: {"ok": False, "error": "ValueError: unknown tool"})
    try:
        with pytest.raises(ErroIngeTrazo, match="unknown tool"):
            ClienteIngeTrazo(porta=s.porta).chamar("xyz")
    finally:
        s.fechar()


def test_ponte_desligada_orienta_o_usuario():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    porta = sock.getsockname()[1]
    sock.close()                      # nada escuta nessa porta
    with pytest.raises(ErroIngeTrazo, match="ligue a ponte"):
        ClienteIngeTrazo(porta=porta, timeout_conexao=1.0).chamar("query_model")


def test_sem_resposta_menciona_um_cliente_por_vez():
    s = ServidorFalso(lambda req: None)
    try:
        with pytest.raises(ErroIngeTrazo, match="um cliente por vez"):
            ClienteIngeTrazo(porta=s.porta, timeout_resposta=0.3).chamar("query_model")
    finally:
        s.fechar()


def test_resposta_que_nao_e_json():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def servir():
        conn, _ = srv.accept()
        conn.recv(1024)
        conn.sendall(b"HTTP/1.1 400 nope\n")
        conn.close()

    threading.Thread(target=servir, daemon=True).start()
    try:
        with pytest.raises(ErroIngeTrazo, match="(?i)resposta"):
            ClienteIngeTrazo(porta=srv.getsockname()[1]).chamar("query_model")
    finally:
        srv.close()


def _volume_com_sinal(v, faces):
    """Teorema da divergência: positivo se as faces estão anti-horárias vistas de fora (polígonos em leque)."""
    total = 0.0
    for f in faces:
        p = v[f]
        for k in range(1, len(f) - 1):
            total += np.dot(p[0], np.cross(p[k], p[k + 1])) / 6
    return total


def test_faces_orientadas_para_fora_pilar_retangular():
    e = Elemento3D("c", "pilar", (1, 2, 0), (1, 2, 3), ("ret", 0.4, 0.25))
    v, faces = faces_orientadas(e)
    assert _volume_com_sinal(v, faces) == pytest.approx(0.4 * 0.25 * 3)


def test_faces_orientadas_para_fora_viga_inclinada_e_perfil_i():
    viga = Elemento3D("v", "viga", (0, 0, 3), (5, 2, 4), ("ret", 0.2, 0.5))
    v, faces = faces_orientadas(viga)
    assert _volume_com_sinal(v, faces) == pytest.approx(0.2 * 0.5 * np.linalg.norm((5, 2, 1)))
    i = Elemento3D("b", "barra", (0, 0, 0), (4, 0, 0), ("I", 0.4, 0.2, 0.0125, 0.008))
    v, faces = faces_orientadas(i)
    assert len(faces) == 14
    assert _volume_com_sinal(v, faces) == pytest.approx((2 * 0.2 * 0.0125 + 0.375 * 0.008) * 4)


def test_codigo_gerado_executa_com_o_escopo_do_ingetrazo_simulado():
    cena = cena_do_portico(Portico(vaos=[5.0], n_pavimentos=1))
    codigo = codigo_para_cena(cena)
    compile(codigo, "<cena>", "exec")

    class Vec:
        def __init__(self, x, y, z):
            self.c = (x, y, z)

    class Face:
        def __init__(self, loop):
            self.loop, self.attrs = loop, {}

    class Mesh:
        def __init__(self):
            self.faces = []

        def add_face(self, loop):
            f = Face(list(loop))
            self.faces.append(f)
            return f

    class Group:
        def __init__(self, mesh, name=""):
            self.mesh, self.name = mesh, name

    antigo = Group(Mesh(), "EstrutCALC - antigo")
    outro = Group(Mesh(), "Engenheiro")
    escopo = {"Mesh": Mesh, "Group": Group, "QVector3D": Vec, "groups": [antigo, outro]}
    exec(codigo, escopo)
    nomes = [g.name for g in escopo["groups"]]
    assert "EstrutCALC - antigo" not in nomes and "Engenheiro" in nomes          # substitui só os do EstrutCALC
    novos = [g for g in escopo["groups"] if g.name.startswith("EstrutCALC - ")]
    assert len(novos) == len(cena) == 3     # 2 pilares + 1 viga
    assert all(len(g.mesh.faces) == 6 for g in novos)
    assert all(len(f.attrs["color"]) == 4 for g in novos for f in g.mesh.faces)


def test_codigo_para_cena_vazia_e_invalida():
    with pytest.raises(ValueError):
        codigo_para_cena([])


def test_ler_modelo_e_interpretar_resposta():
    codigo = codigo_para_ler_modelo()
    compile(codigo, "<ler>", "exec")
    saida = "lixo\nECALC_JSON=" + json.dumps([["Viga A", "Vigas", [[0, 0, 0], [2, 0, 0], [2, 1, 3]]], ["vazio", "", []]]) + "\n"
    grupos = grupos_de_resultado({"stdout": saida, "stderr": "", "error": None, "changed": False})
    assert len(grupos) == 1 and grupos[0].nome == "Viga A" and grupos[0].layer == "Vigas"
    assert grupos[0].min == (0, 0, 0) and grupos[0].max == (2, 1, 3)
    with pytest.raises(ErroIngeTrazo):
        grupos_de_resultado({"stdout": "", "stderr": "Traceback...", "error": "boom", "changed": False})


def test_codigo_gerado_e_somente_ascii_mesmo_com_nomes_acentuados():
    e = Elemento3D("Pórtico ção", "viga", (0, 0, 0), (2, 0, 0), ("ret", 0.2, 0.4))
    codigo = codigo_para_cena([e])
    assert codigo.isascii()
    escopo = {}

    class _M:
        def __init__(self):
            self.n = 0

        def add_face(self, loop):
            self.n += 1

            class F:
                attrs = {}
            return F()

    class _G:
        def __init__(self, m, name=""):
            self.name = name

    escopo.update(Mesh=_M, Group=_G, QVector3D=lambda *a: a, groups=[])
    exec(codigo, escopo)
    assert escopo["groups"][0].name == "EstrutCALC - Pórtico ção"
