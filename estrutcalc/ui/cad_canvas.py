"""Tela de desenho estilo CAD (matplotlib no Qt): zoom pela roda, pan com o botão do meio, captura de pontos, modo ortogonal, janela de seleção e elástico.

O controlador (ver `ControladorDesenho` e `ControladorEdificio`) decide o que cada clique significa; a tela só cuida de navegação e interação."""
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt

from estrutcalc.ui.cad_pintura import pintar_janela, pintar_primitivas, pintar_snap

TOL_PX = 12
LIMIAR_ARRASTO_PX = 6


class CanvasCAD(FigureCanvasQTAgg):
    def __init__(self, ctrl, parent=None):
        self.fig = Figure(figsize=(7, 6))
        super().__init__(self.fig)
        self.setParent(parent)
        self.ctrl = ctrl
        self.ax = self.fig.add_axes((0.045, 0.05, 0.945, 0.93))
        self.centro = (0.0, 0.0)
        self.escala = 40.0                         # pixels por unidade do desenho
        self.ortho = False
        self.snap_ativo = True
        self._fundo = None
        self._sobrepostos: list = []
        self._press = None
        self._pan = None
        self.cursor = (0.0, 0.0)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        for ev, fn in (("button_press_event", self._ao_apertar), ("button_release_event", self._ao_soltar), ("motion_notify_event", self._ao_mover),
                       ("scroll_event", self._ao_rolar), ("key_press_event", self._ao_tecla), ("draw_event", self._ao_desenhar),
                       ("resize_event", self._ao_redimensionar)):
            self.mpl_connect(ev, fn)

    # ------------------------------------------------------------ vista
    def _aplicar_vista(self):
        w, h = max(self.ax.bbox.width, 50.0), max(self.ax.bbox.height, 50.0)
        meia_w, meia_h = w / self.escala / 2, h / self.escala / 2
        self.ax.set_xlim(self.centro[0] - meia_w, self.centro[0] + meia_w)
        self.ax.set_ylim(self.centro[1] - meia_h, self.centro[1] + meia_h)

    def redesenhar(self):
        self.ax.clear()
        self.ax.tick_params(labelsize=7)
        self.ax.grid(True, lw=0.3, alpha=0.5)
        self._sobrepostos = []
        self._aplicar_vista()
        self.ctrl.desenhar(self.ax)
        self._aplicar_vista()                         # o controlador pode ter mexido nos limites: a vista do usuário prevalece
        self.draw_idle()

    def zoom_extensao(self, margem: float = 0.08):
        b = self.ctrl.limites()
        if b is None:
            return
        x0, y0, x1, y1 = b
        w, h = max(x1 - x0, 1e-6), max(y1 - y0, 1e-6)
        self.centro = ((x0 + x1) / 2, (y0 + y1) / 2)
        pw, ph = max(self.ax.bbox.width, 50.0), max(self.ax.bbox.height, 50.0)
        self.escala = min(pw / (w * (1 + 2 * margem)), ph / (h * (1 + 2 * margem)))
        self.redesenhar()

    def zoom_em(self, x: float, y: float, fator: float):
        """Zoom mantendo o ponto (x, y) do desenho fixo na tela."""
        nova = max(1e-3, min(self.escala * fator, 1e6))
        f = self.escala / nova
        self.centro = (x + (self.centro[0] - x) * f, y + (self.centro[1] - y) * f)
        self.escala = nova
        self.redesenhar()

    def pan_por(self, dx_px: float, dy_px: float):
        self.centro = (self.centro[0] - dx_px / self.escala, self.centro[1] - dy_px / self.escala)
        self.redesenhar()

    def tol_unidades(self) -> float:
        return TOL_PX / self.escala

    # ------------------------------------------------------------ ponto efetivo (ortho + captura)
    def ponto_efetivo(self, p_raw):
        base = self.ctrl.base_atual()
        p = p_raw
        if self.ortho and base is not None:
            dx, dy = p[0] - base[0], p[1] - base[1]
            p = (p[0], base[1]) if abs(dx) >= abs(dy) else (base[0], p[1])
        if self.snap_ativo:
            s = self.ctrl.snap(p_raw, self.tol_unidades(), base)
            if s is not None:
                return s[0], s[1]
        passo = self.ctrl.passo_grade()
        if passo and self.snap_ativo:
            return (round(p[0] / passo) * passo, round(p[1] / passo) * passo), "grade"
        return p, None

    # ------------------------------------------------------------ interação (métodos públicos testáveis)
    def clicar_em(self, x: float, y: float, botao: int = 1):
        if botao == 3:
            self.ctrl.ao_enter()
        else:
            p, _ = self.ponto_efetivo((x, y))
            self.ctrl.ao_clicar((x, y), p)
        self._limpar_sobreposicao()

    def janela_em(self, p1, p2):
        self.ctrl.ao_janela(p1, p2)
        self._limpar_sobreposicao()

    def mover_para(self, x: float, y: float, janela_de=None):
        p, tipo = self.ponto_efetivo((x, y))
        self.cursor = p
        prims, texto = self.ctrl.ao_mover(p)
        artistas = []
        if prims:
            artistas += pintar_primitivas(self.ax, prims)
        if janela_de is not None:
            artistas += pintar_janela(self.ax, janela_de, (x, y))
        if tipo and tipo != "grade":
            artistas += pintar_snap(self.ax, p, tipo)
        self._sobrepor(artistas)
        return p, tipo, texto

    def _limpar_sobreposicao(self):
        self._sobrepor([])

    def _sobrepor(self, artistas):
        for a in self._sobrepostos:
            try:
                a.remove()
            except (ValueError, NotImplementedError):
                pass
        self._sobrepostos = list(artistas)
        if self._fundo is not None and artistas:
            self.restore_region(self._fundo)
            for a in artistas:
                self.ax.draw_artist(a)
            self.blit(self.ax.bbox)
        else:
            self.draw_idle()

    # ------------------------------------------------------------ eventos do matplotlib
    def _ao_desenhar(self, _ev):
        self._fundo = self.copy_from_bbox(self.ax.bbox)

    def _ao_redimensionar(self, _ev):
        self._fundo = None
        self._aplicar_vista()

    def _dados(self, ev):
        return (float(ev.xdata), float(ev.ydata)) if ev.xdata is not None and ev.ydata is not None else None

    def _ao_apertar(self, ev):
        if ev.inaxes is not self.ax:
            return
        self.setFocus()
        if ev.button == 2:
            self._pan = (ev.x, ev.y)
        elif ev.button == 1:
            self._press = (ev.x, ev.y, self._dados(ev))
        elif ev.button == 3 and self._dados(ev):
            self.clicar_em(*self._dados(ev), botao=3)

    def _ao_mover(self, ev):
        if self._pan is not None and ev.x is not None:
            self.pan_por(ev.x - self._pan[0], ev.y - self._pan[1])
            self._pan = (ev.x, ev.y)
            return
        d = self._dados(ev)
        if d is None:
            return
        janela = None
        if self._press is not None and (abs(ev.x - self._press[0]) > LIMIAR_ARRASTO_PX or abs(ev.y - self._press[1]) > LIMIAR_ARRASTO_PX):
            janela = self._press[2]
        self.mover_para(d[0], d[1], janela)

    def _ao_soltar(self, ev):
        if ev.button == 2:
            self._pan = None
            return
        if ev.button != 1 or self._press is None:
            return
        x0, y0, p0 = self._press
        self._press = None
        d = self._dados(ev)
        if p0 is None or d is None:
            return
        if abs(ev.x - x0) > LIMIAR_ARRASTO_PX or abs(ev.y - y0) > LIMIAR_ARRASTO_PX:
            self.janela_em(p0, d)
        else:
            self.clicar_em(*p0, botao=1)

    def _ao_rolar(self, ev):
        d = self._dados(ev)
        if d is not None:
            self.zoom_em(d[0], d[1], 1.2 if ev.step > 0 else 1 / 1.2)

    def _ao_tecla(self, ev):
        k = (ev.key or "").lower()
        if k == "escape":
            self.ctrl.ao_cancelar()
        elif k in ("enter", "return"):
            self.ctrl.ao_enter()
        elif k == "f8":
            self.ortho = not self.ortho
            self.ctrl.ao_mensagem(f"Modo ortogonal {'ligado' if self.ortho else 'desligado'}.")
        elif k == "f3":
            self.snap_ativo = not self.snap_ativo
            self.ctrl.ao_mensagem(f"Captura de pontos {'ligada' if self.snap_ativo else 'desligada'}.")
        elif k in ("delete", "backspace"):
            self.ctrl.ao_tecla("delete")
