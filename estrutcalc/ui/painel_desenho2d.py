"""Aba "Desenho 2D": prancha livre estilo CAD (linha, polilinha, retângulo, círculo, arco, texto, cota; mover, copiar, girar, escalar, espelhar, deslocar,
aparar, estender, matriz...), camadas, captura de pontos, linha de comando e DXF."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estrutcalc.cad import geom as g
from estrutcalc.cad.comandos import Selecao, Sessao
from estrutcalc.cad.base import abrir_base
from estrutcalc.cad.dxf_io import exportar_dxf
from estrutcalc.cad.modelo import COR_ACI, Desenho
from estrutcalc.ui.cad_canvas import CanvasCAD
from estrutcalc.ui.cad_pintura import pintar_desenho

DESENHAR = (("Linha", "LINHA"), ("Polilinha", "POLILINHA"), ("Retângulo", "RETANGULO"), ("Círculo", "CIRCULO"), ("Arco", "ARCO"), ("Texto", "TEXTO"), ("Cota", "COTA"))
EDITAR = (("Mover", "MOVER"), ("Copiar", "COPIAR"), ("Girar", "ROTACIONAR"), ("Escala", "ESCALA"), ("Espelhar", "ESPELHAR"), ("Deslocar", "DESLOCAR"),
          ("Aparar", "APARAR"), ("Estender", "ESTENDER"), ("Matriz", "MATRIZ"), ("Explodir", "EXPLODIR"), ("Juntar", "JUNTAR"), ("Canto", "CANTO"), ("Apagar", "APAGAR"))
NOMES_COR = {1: "1 vermelho", 2: "2 amarelo", 3: "3 verde", 4: "4 ciano", 5: "5 azul", 6: "6 magenta", 7: "7 preto", 8: "8 cinza"}
MODOS_SNAP = ("fim", "medio", "centro", "quad", "inter", "perp", "prox")


class ControladorDesenho:
    """Liga a tela (CanvasCAD) ao desenho e à sessão de comandos."""

    def __init__(self, painel):
        self.p = painel
        self.ultimo_comando = ""

    @property
    def d(self):
        return self.p.desenho

    @property
    def s(self):
        return self.p.sessao

    # ---- protocolo da tela
    def desenhar(self, ax):
        pintar_desenho(ax, self.d, self.s.sel)

    def limites(self):
        b = self.d.limites()
        return b if b is not None else (-1.0, -1.0, 12.0, 9.0)

    def base_atual(self):
        return self.s.prompt.base if self.s.ativo and self.s.prompt is not None else None

    def snap(self, p, tol, base):
        return self.d.snap(p, tol, tuple(self.p.modos_snap()), base)

    def passo_grade(self):
        return self.p.passo_grade()

    def ao_clicar(self, raw, p):
        s = self.s
        if s.ativo:
            tipo = s.prompt.tipo
            if tipo in ("selecao", "objeto"):
                ent = self.d.mais_proxima(raw, self.p.canvas.tol_unidades())
                if ent is None:
                    self.p.escrever_log("Nenhum objeto neste ponto.")
                    return
                self.p.responder(s.entrada(Selecao([ent.id], ponto=raw)))
            elif tipo in ("ponto", "pontonum"):
                self.p.responder(s.entrada(p))
            return
        ent = self.d.mais_proxima(raw, self.p.canvas.tol_unidades())
        if ent is None:
            s.sel.clear()
        elif ent.id in s.sel:
            s.sel.discard(ent.id)
        else:
            s.sel.add(ent.id)
        self.p.atualizar_selecao()

    def ao_janela(self, p1, p2):
        ids = self.d.na_janela(p1, p2)
        if self.s.ativo:
            if self.s.prompt.tipo == "selecao":
                self.p.responder(self.s.entrada(Selecao(ids)))
            return
        self.s.sel = set(ids)
        self.p.atualizar_selecao()

    def ao_mover(self, p):
        self.p.rotulo_coord.setText(f"x = {p[0]:.3f}   y = {p[1]:.3f}")
        return self.s.preview(p), ""

    def ao_enter(self):
        if self.s.ativo:
            self.p.responder(self.s.entrada(""))
        elif self.ultimo_comando:
            self.p.comando(self.ultimo_comando)

    def ao_cancelar(self):
        self.p.responder(self.s.cancelar())
        self.s.sel.clear()
        self.p.atualizar_selecao()

    def ao_tecla(self, tecla):
        if tecla == "delete" and not self.s.ativo and self.s.sel:
            self.p.comando("APAGAR")

    def ao_mensagem(self, msg):
        self.p.escrever_log(msg)


class PainelDesenho2D(QWidget):
    alterado = Signal()

    def __init__(self):
        super().__init__()
        self.desenho = Desenho()
        self.sessao = Sessao(self.desenho)
        self.ctrl = ControladorDesenho(self)
        self.canvas = CanvasCAD(self.ctrl)

        topo = QGridLayout()
        self.botoes = {}
        for linha, (rot, grupo) in enumerate((("Desenhar", DESENHAR), ("Editar", EDITAR))):
            topo.addWidget(QLabel(f"<b>{rot}</b>"), linha, 0)
            for col, (nome, cmd) in enumerate(grupo, start=1):
                b = QPushButton(nome)
                b.clicked.connect(lambda _=False, c=cmd: self.comando(c))
                self.botoes[cmd] = b
                topo.addWidget(b, linha, col)
        geral = QHBoxLayout()
        for nome, fn in (("Desfazer", lambda: self.comando("DESFAZER")), ("Refazer", lambda: self.comando("REFAZER")), ("Zoom extensão", self.zoom_extensao)):
            b = QPushButton(nome)
            b.clicked.connect(lambda _=False, f=fn: f())
            geral.addWidget(b)
        self.chk_ortho = QCheckBox("Ortogonal (F8)")
        self.chk_ortho.toggled.connect(lambda v: setattr(self.canvas, "ortho", v))
        self.chk_snap = QCheckBox("Captura (F3)")
        self.chk_snap.setChecked(True)
        self.chk_snap.toggled.connect(lambda v: setattr(self.canvas, "snap_ativo", v))
        self.chk_grade = QCheckBox("Grade")
        self.chk_grade.setChecked(True)
        self.chk_grade.toggled.connect(lambda _v: self.canvas.redesenhar())
        self.campo_passo = QLineEdit("0.1")
        self.campo_passo.setMaximumWidth(55)
        self.campo_passo.setToolTip("Passo da captura de grade (0 desliga)")
        self.modos = {m: QCheckBox(m) for m in MODOS_SNAP}
        for m, c in self.modos.items():
            c.setChecked(True)
        for w in (self.chk_ortho, self.chk_snap, self.chk_grade, QLabel("passo"), self.campo_passo):
            geral.addWidget(w)
        for c in self.modos.values():
            geral.addWidget(c)
        geral.addStretch(1)
        for nome, fn in (("Abrir DXF…", self.abrir_dxf_dialogo), ("Salvar DXF…", self.salvar_dxf_dialogo), ("Exportar imagem…", self.exportar_imagem_dialogo)):
            b = QPushButton(nome)
            b.clicked.connect(lambda _=False, f=fn: f())
            geral.addWidget(b)

        self.tab_camadas = QTableWidget(0, 5)
        self.tab_camadas.setHorizontalHeaderLabels(["Ativa", "Visível", "Travada", "Nome", "Cor"])
        self.tab_camadas.horizontalHeader().setStretchLastSection(True)
        self.tab_camadas.cellChanged.connect(self._ao_editar_camada)
        self.tab_camadas.cellClicked.connect(self._ao_clicar_camada)
        self.nova_nome = QLineEdit()
        self.nova_nome.setPlaceholderText("nome da camada")
        self.nova_cor = QComboBox()
        self.nova_cor.addItems(list(NOMES_COR.values()))
        b_nova = QPushButton("Nova camada")
        b_nova.clicked.connect(self.nova_camada)
        b_exc = QPushButton("Excluir camada")
        b_exc.clicked.connect(self.excluir_camada)
        b_mov = QPushButton("Selecionados → camada ativa")
        b_mov.clicked.connect(self.mover_selecao_para_ativa)
        lat = QVBoxLayout()
        lat.addWidget(QLabel("<b>Camadas</b>"))
        lat.addWidget(self.tab_camadas)
        lat.addWidget(self.nova_nome)
        lat.addWidget(self.nova_cor)
        for b in (b_nova, b_exc, b_mov):
            lat.addWidget(b)
        lat_w = QWidget()
        lat_w.setLayout(lat)
        lat_w.setMaximumWidth(330)

        self.rotulo_prompt = QLabel("Comando:")
        self.rotulo_coord = QLabel("x = 0.000   y = 0.000")
        self.linha_cmd = QLineEdit()
        self.linha_cmd.setPlaceholderText("Digite um comando (L, PL, REC, C, A, T, M, CO, RO, ESC, MI, O, TR, EX, E, AR, X, J, F, U) ou valores x,y  @dx,dy  @d<ângulo")
        self.linha_cmd.returnPressed.connect(self._enviar_linha)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(90)

        centro = QVBoxLayout()
        centro.addWidget(self.canvas, 1)
        centro.addWidget(self.log)
        linha_cmd = QHBoxLayout()
        linha_cmd.addWidget(self.rotulo_prompt, 1)
        linha_cmd.addWidget(self.rotulo_coord)
        centro.addLayout(linha_cmd)
        centro.addWidget(self.linha_cmd)
        centro_w = QWidget()
        centro_w.setLayout(centro)
        div = QSplitter()
        div.addWidget(centro_w)
        div.addWidget(lat_w)
        div.setStretchFactor(0, 1)
        raiz = QVBoxLayout(self)
        raiz.addLayout(topo)
        raiz.addLayout(geral)
        raiz.addWidget(div, 1)
        self._atualizar_camadas()
        self.canvas.redesenhar()

    # ------------------------------------------------------------ ajustes
    def modos_snap(self):
        return [m for m, c in self.modos.items() if c.isChecked()]

    def passo_grade(self) -> float:
        try:
            return max(float(self.campo_passo.text().replace(",", ".")), 0.0)
        except ValueError:
            return 0.0

    def escrever_log(self, msg: str) -> None:
        if msg:
            self.log.appendPlainText(msg)

    def zoom_extensao(self) -> None:
        self.canvas.zoom_extensao()

    # ------------------------------------------------------------ comandos
    def comando(self, nome: str) -> None:
        self.ctrl.ultimo_comando = nome if nome not in ("DESFAZER", "REFAZER") else self.ctrl.ultimo_comando
        self.responder(self.sessao.iniciar(nome))

    def responder(self, resp) -> None:
        if resp.mensagem:
            self.escrever_log(resp.mensagem)
        self.rotulo_prompt.setText(resp.prompt.texto if resp.prompt is not None else "Comando:")
        self._atualizar_camadas()
        self.canvas.redesenhar()
        self.alterado.emit()

    def _enviar_linha(self) -> None:
        texto = self.linha_cmd.text()
        self.linha_cmd.clear()
        base = self.ctrl.base_atual()
        direcao = g.angulo(base, self.canvas.cursor) if base is not None else None
        if texto:
            self.escrever_log(f"> {texto}")
        if not self.sessao.ativo and texto.strip():
            self.ctrl.ultimo_comando = texto.strip()
        self.responder(self.sessao.digitar(texto, direcao))

    def atualizar_selecao(self) -> None:
        self.escrever_log(f"{len(self.sessao.sel)} objeto(s) selecionado(s)." if self.sessao.sel else "Seleção limpa.")
        self.canvas.redesenhar()

    # ------------------------------------------------------------ camadas
    def _atualizar_camadas(self) -> None:
        t = self.tab_camadas
        t.blockSignals(True)
        t.setRowCount(len(self.desenho.camadas))
        for i, c in enumerate(self.desenho.camadas.values()):
            marcas = (c.nome == self.desenho.camada_ativa, c.visivel, c.travada)
            for j, v in enumerate(marcas):
                it = QTableWidgetItem("")
                it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled)
                it.setCheckState(Qt.Checked if v else Qt.Unchecked)
                t.setItem(i, j, it)
            nome = QTableWidgetItem(c.nome)
            nome.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            t.setItem(i, 3, nome)
            cor = QTableWidgetItem(NOMES_COR.get(c.cor, str(c.cor)))
            cor.setFlags(Qt.ItemIsEnabled)
            t.setItem(i, 4, cor)
        t.blockSignals(False)

    def _ao_editar_camada(self, linha: int, coluna: int) -> None:
        nome = self.tab_camadas.item(linha, 3).text()
        marcado = self.tab_camadas.item(linha, coluna).checkState() == Qt.Checked
        try:
            if coluna == 0 and marcado:
                self.desenho.definir_camada_ativa(nome)
            elif coluna == 1:
                self.desenho.alterar_camada(nome, visivel=marcado)
            elif coluna == 2:
                self.desenho.alterar_camada(nome, travada=marcado)
        except ValueError as e:
            self.escrever_log(str(e))
        self._atualizar_camadas()
        self.canvas.redesenhar()

    def _ao_clicar_camada(self, linha: int, coluna: int) -> None:
        pass

    def nova_camada(self) -> None:
        cor = int(self.nova_cor.currentText().split()[0])
        try:
            self.desenho.nova_camada(self.nova_nome.text().strip(), cor)
            self.desenho.definir_camada_ativa(self.nova_nome.text().strip())
            self.nova_nome.clear()
        except ValueError as e:
            self.escrever_log(str(e))
        self._atualizar_camadas()

    def excluir_camada(self) -> None:
        linha = self.tab_camadas.currentRow()
        if linha < 0:
            self.escrever_log("Selecione uma camada na tabela.")
            return
        try:
            self.desenho.excluir_camada(self.tab_camadas.item(linha, 3).text())
        except ValueError as e:
            self.escrever_log(str(e))
        self._atualizar_camadas()
        self.canvas.redesenhar()

    def mover_selecao_para_ativa(self) -> None:
        if not self.sessao.sel:
            self.escrever_log("Selecione objetos antes (clique ou janela).")
            return
        try:
            self.desenho.move_para_camada(sorted(self.sessao.sel), self.desenho.camada_ativa)
        except ValueError as e:
            self.escrever_log(str(e))
        self.sessao.sel.clear()
        self.canvas.redesenhar()
        self.alterado.emit()

    # ------------------------------------------------------------ arquivos
    def abrir_dxf(self, caminho: str) -> list:
        d, avisos = abrir_base(caminho)
        self.desenho = d
        self.sessao = Sessao(d)
        self._atualizar_camadas()
        self.canvas.zoom_extensao()
        for a in avisos:
            self.escrever_log(a)
        self.escrever_log(f"DXF importado: {len(d.entidades)} objeto(s), {len(d.camadas)} camada(s).")
        self.alterado.emit()
        return avisos

    def salvar_dxf(self, caminho: str) -> None:
        exportar_dxf(self.desenho, caminho)
        self.escrever_log(f"DXF salvo em {caminho}.")

    def exportar_imagem(self, caminho: str) -> None:
        self.canvas.fig.savefig(caminho, dpi=200)
        self.escrever_log(f"Imagem salva em {caminho}.")

    def abrir_dxf_dialogo(self) -> None:
        c, _ = QFileDialog.getOpenFileName(self, "Abrir DXF ou DWG", "", "Desenho CAD (*.dxf *.dwg)")
        if c:
            try:
                self.abrir_dxf(c)
            except ValueError as e:
                self.escrever_log(str(e))

    def salvar_dxf_dialogo(self) -> None:
        c, _ = QFileDialog.getSaveFileName(self, "Salvar DXF", "desenho.dxf", "DXF (*.dxf)")
        if c:
            self.salvar_dxf(c)

    def exportar_imagem_dialogo(self) -> None:
        c, _ = QFileDialog.getSaveFileName(self, "Exportar imagem", "desenho.png", "PNG (*.png);;PDF (*.pdf);;SVG (*.svg)")
        if c:
            self.exportar_imagem(c)

    # ------------------------------------------------------------ projeto
    def para_dict(self) -> dict:
        return self.desenho.para_dict()

    def de_dict(self, dados: dict | None) -> None:
        self.desenho = Desenho.de_dict(dados) if dados else Desenho()
        self.sessao = Sessao(self.desenho)
        self._atualizar_camadas()
        self.canvas.redesenhar()


__all__ = ["PainelDesenho2D", "COR_ACI"]
