"""Janela de edição de barras e o mixin que guarda as edições no projeto e as leva para memórias, pranchas e lista de materiais."""
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from estrutcalc.core import ferro as fe
from estrutcalc.core.edificio_calculo import detalhar_elemento, detalhar_fundacoes
from estrutcalc.ui.janela_fundacoes import TIPOS

BITOLAS = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)
GRUPOS = {"relatorio": None, "fundacoes": "fundacoes", "outros": "outros", "edificio": "edificio"}      # None: todos


@dataclass
class ItemBarras:
    chave: str                                 # onde a edição fica guardada no projeto
    titulo: str
    grupo: str
    calculados: list                           # ferros que o cálculo deu


class JanelaBarras(QDialog):
    """Edita uma cópia das edições; quem abriu lê `edicoes` depois de OK."""

    def __init__(self, itens: list, edicoes: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edição de barras")
        self.resize(900, 520)
        self.itens, self.edicoes = itens, dict(edicoes)
        self._montando = False
        self.combo = QComboBox()
        self.combo.setMinimumWidth(360)
        for i in itens:
            self.combo.addItem(i.titulo)
        self.combo.currentIndexChanged.connect(lambda _: self._carregar())
        self.tabela = QTableWidget(0, 7)
        self.tabela.setHorizontalHeaderLabels(["Pos.", "φ (mm)", "Qtd.", "Comp. (m)", "Descrição", "Peso (kg)", "Calculado"])
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.verticalHeader().hide()
        self.tabela.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.tabela.setColumnWidth(6, 170)
        self.rotulo = QLabel()
        self.rotulo.setWordWrap(True)
        self.rotulo.setTextFormat(Qt.RichText)
        linha = QHBoxLayout()
        for texto, fn in (("Adicionar", self.adicionar), ("Duplicar", self.duplicar), ("Remover", self.remover), ("Voltar ao calculado", self.restaurar)):
            b = QPushButton(texto)
            b.clicked.connect(lambda _=False, f=fn: f())
            linha.addWidget(b)
        self.botao_revisado = QPushButton("Já revisei: manter estas barras")
        self.botao_revisado.clicked.connect(lambda _=False: self._guardar())
        linha.addWidget(self.botao_revisado)
        linha.addStretch(1)
        self.botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.botoes.accepted.connect(self.accept)
        self.botoes.rejected.connect(self.reject)
        topo = QHBoxLayout()
        topo.addWidget(QLabel("Elemento"))
        topo.addWidget(self.combo, 1)
        v = QVBoxLayout(self)
        v.addLayout(topo)
        v.addWidget(self.tabela, 1)
        v.addLayout(linha)
        v.addWidget(self.rotulo)
        v.addWidget(self.botoes)
        self._carregar()

    @property
    def item(self) -> ItemBarras:
        return self.itens[self.combo.currentIndex()]

    # ------------------------------------------------------------ tabela
    def _carregar(self) -> None:
        e = self.edicoes.get(self.item.chave)
        self._preencher([fe.Ferro(**f) for f in e["ferros"]] if e else self.item.calculados)

    def _preencher(self, ferros: list, linha: int = 0) -> None:
        self._montando = True
        calc = {f.pos: f for f in self.item.calculados}
        self.tabela.setRowCount(0)
        self.tabela.setRowCount(len(ferros))
        for i, f in enumerate(ferros):
            pos, desc = QLineEdit(f.pos), QLineEdit(f.descricao)
            fi = QComboBox()
            for b in sorted({*BITOLAS, f.bitola_mm}):
                fi.addItem(f"{b:g}".replace(".", ","), b)
            fi.setCurrentIndex(fi.findData(f.bitola_mm))
            n = QSpinBox()
            n.setRange(1, 100000)
            n.setValue(f.n)
            comp = QDoubleSpinBox()
            comp.setRange(0.01, 1000)
            comp.setSingleStep(0.05)
            comp.setValue(f.comp)
            comp.setProperty("exato", f.comp)              # a tela mostra 2 casas; sem mexer no campo, vale o valor do cálculo
            comp.valueChanged.connect(lambda _, c=comp: c.setProperty("exato", None))
            for sinal in (pos.textChanged, desc.textChanged, fi.currentIndexChanged, n.valueChanged, comp.valueChanged):
                sinal.connect(lambda *_: self._ao_mudar())
            for j, w in enumerate((pos, fi, n, comp, desc)):
                self.tabela.setCellWidget(i, j, w)
            c = calc.get(f.pos)
            self.tabela.setItem(i, 5, QTableWidgetItem())
            self.tabela.setItem(i, 6, QTableWidgetItem(f"{c.n} φ {c.bitola_mm:g}  C={c.comp:.2f}" if c else "—"))
        if ferros:
            self.tabela.selectRow(min(linha, len(ferros) - 1))
        self._montando = False
        self._mostrar()

    def ferros(self) -> list:
        saida = []
        for i in range(self.tabela.rowCount()):
            pos, fi, n, comp, desc = (self.tabela.cellWidget(i, j) for j in range(5))
            exato = comp.property("exato")
            saida.append(fe.Ferro(pos.text().strip(), fi.currentData(), n.value(), comp.value() if exato is None else exato, desc.text().strip()))
        return saida

    # ------------------------------------------------------------ edição
    def _ao_mudar(self) -> None:
        if not self._montando:
            self._guardar()

    def _guardar(self) -> None:
        ferros = self.ferros()
        if ferros == self.item.calculados:
            self.edicoes.pop(self.item.chave, None)
        else:
            self.edicoes[self.item.chave] = fe.nova_edicao(self.item.calculados, ferros)
        self._mostrar()

    def _refazer(self, ferros: list, linha: int) -> None:
        self._preencher(ferros, linha)
        self._guardar()

    def adicionar(self) -> None:
        ferros = self.ferros()
        usados, k = {f.pos for f in ferros + self.item.calculados}, 1
        while f"N{k}" in usados:
            k += 1
        self._refazer([*ferros, fe.Ferro(f"N{k}", 10.0, 1, 1.0, "acrescentada")], len(ferros))

    def duplicar(self) -> None:
        i, ferros = self.tabela.currentRow(), self.ferros()
        if i < 0:
            return
        base = fe.pos_base(ferros[i].pos)
        nova = next((base + s for s in "abcdefghijklmnopqrstuvwxyz" if base + s not in {f.pos for f in ferros}), None)
        if nova:
            self._refazer([*ferros[:i + 1], fe.Ferro(nova, ferros[i].bitola_mm, ferros[i].n, ferros[i].comp, ferros[i].descricao), *ferros[i + 1:]], i + 1)

    def remover(self) -> None:
        i, ferros = self.tabela.currentRow(), self.ferros()
        if i >= 0:
            self._refazer(ferros[:i] + ferros[i + 1:], i)

    def restaurar(self) -> None:
        self.edicoes.pop(self.item.chave, None)
        self._carregar()

    # ------------------------------------------------------------ situação
    def _mostrar(self) -> None:
        ferros, item = self.ferros(), self.item
        for i, f in enumerate(ferros):
            self.tabela.item(i, 5).setText(f"{f.peso:.1f}")
        edicao = self.edicoes.get(item.chave)
        revisar = edicao is not None and fe.desatualizada(item.calculados, edicao)
        problemas = fe.faltas(item.calculados, ferros)
        if revisar:
            problemas.insert(0, "REVISAR: o cálculo mudou depois da edição destas barras.")
        self.botao_revisado.setVisible(revisar)
        peso, peso_c = sum(f.peso for f in ferros), sum(f.peso for f in item.calculados)
        texto = f"Peso: {peso:.1f} kg (calculado {peso_c:.1f} kg). " + ("Barras editadas." if edicao else "Barras do cálculo, sem edição.")
        self.rotulo.setText(texto + "".join(f'<br><b style="color:#c0392b">⚠ {p}</b>' for p in problemas))
        for i, it in enumerate(self.itens):
            self.combo.setItemText(i, it.titulo + (" (editado)" if it.chave in self.edicoes else ""))

    def accept(self) -> None:
        for i, item in enumerate(self.itens):
            e = self.edicoes.get(item.chave)
            try:
                fe.validar_ferros([fe.Ferro(**f) for f in e["ferros"]] if e else [])
            except ValueError as erro:
                self.combo.setCurrentIndex(i)
                self.rotulo.setText(f'<b style="color:#c0392b">{erro}</b>')
                return
        super().accept()


class BarrasMixin:
    """`self.barras`: chave -> edição (ver core.ferro). As chaves de vários elementos têm a forma "edificio/V3@1"."""

    def _resultados_simples(self) -> list:
        """[(chave, título, grupo, resultado, resultado -> ElementoDetalhado)] dos módulos que geram um elemento só."""
        from estrutcalc.core.detalhe_laje import detalhar_laje
        from estrutcalc.core.detalhe_pilar import detalhar_pilar
        from estrutcalc.core.detalhe_viga import detalhar_viga_resultado
        from estrutcalc.core.elemento_sapata import elemento_sapata
        return [("viga", "Viga", "", self.ultimo_resultado, lambda r: detalhar_viga_resultado(self.projeto, r)),
                ("pilar", "Pilar", "", self.ultimo_resultado_pilar, detalhar_pilar),
                ("laje", "Laje", "", self.ultimo_resultado_laje, detalhar_laje),
                ("sapata", "Sapata isolada", "fundacoes", self.ultimo_resultado_sapata, elemento_sapata),
                *((f"fund/{t}", d.rotulo, d.grupo, self.resultados_fund[t], d.elemento) for t, d in TIPOS.items())]

    def _resultados_multiplos(self) -> list:
        return [("portico", self.ultimo_resultado_portico), ("edificio", self.resultado_edificio), ("lancamento", self.resultado_lancamento)]

    def ligar_barras(self) -> None:
        """Entrega a cada resultado em memória as barras editadas dele. Chamar depois de cada cálculo e de cada edição."""
        for chave, _, _, r, _ in self._resultados_simples():
            if r is not None:
                r.edicao = self.barras.get(chave)
        for prefixo, r in self._resultados_multiplos():
            if r is not None:
                r.edicoes = {k.split("/", 1)[1]: e for k, e in self.barras.items() if k.startswith(prefixo + "/")}

    def itens_barras(self) -> list:
        from estrutcalc.core.detalhe_portico import detalhar_portico
        itens = []

        def incluir(chave: str, titulo: str, grupo: str, obter: Callable) -> None:
            try:
                e = obter()
            except (ValueError, AttributeError):                # não dimensionado: não há barras a editar
                return
            if e.desenho:
                itens.append(ItemBarras(chave, titulo, grupo, e.desenho))
        for chave, titulo, grupo, r, f in self._resultados_simples():
            if r is not None:
                incluir(chave, titulo, grupo, lambda r=r, f=f: f(r))
        for prefixo, r in self._resultados_multiplos():
            if r is None:
                continue
            if prefixo == "portico":
                for e in detalhar_portico(r):
                    incluir(f"portico/{e.nome}", f"Pórtico: {e.nome}", "", lambda e=e: e)
                continue
            origem = {"edificio": "Edifício", "lancamento": "Lançamento"}[prefixo]
            for e in r.elementos:
                incluir(f"{prefixo}/{e.nome}", f"{origem}: pav. {e.pavimento}, {e.tipo} {e.nome.split('@')[0]}", "edificio", lambda r=r, e=e: detalhar_elemento(r, e))
            for e in detalhar_fundacoes(r):
                incluir(f"{prefixo}/fundação {e.nome}", f"{origem}: fundação {e.nome}", "fundacoes edificio", lambda e=e: e)
        return itens

    def acao_barras(self, A, menu: str):
        return A("Editar barras…", None, None, lambda: self.editar_barras(menu))

    def editar_barras(self, menu: str = "relatorio") -> None:
        grupo = GRUPOS[menu]
        itens = [i for i in self.itens_barras() if grupo is None or grupo in i.grupo.split()]
        if not itens:
            self.mostrar_erro("Calcule antes o elemento cujas barras deseja editar.")
            return
        janela = JanelaBarras(itens, self.barras, self)
        if janela.exec() == QDialog.Accepted:
            self.definir_barras(janela.edicoes)

    def definir_barras(self, edicoes: dict) -> None:
        if edicoes != self.barras:
            self.barras = edicoes
            self.painel_lancamento.alterado = True            # fechar sem salvar pergunta antes
            self.ligar_barras()
            self.statusBar().showMessage("Barras editadas: valem nas memórias, pranchas e lista de materiais.", 6000)
