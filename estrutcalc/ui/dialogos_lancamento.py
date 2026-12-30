"""Diálogos do lançamento: edição de um elemento (duplo clique) e autorização das correções automáticas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from estrutcalc.core import pavimento as pv


def campo(minimo, maximo, valor, casas=2, passo=1.0) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(minimo, maximo)
    s.setDecimals(casas)
    s.setSingleStep(passo)
    s.setValue(valor)
    return s


class DialogoElemento(QDialog):
    """Campos de um pilar, viga ou laje; `valores()` devolve em metros e graus o que ficou na tela."""

    def __init__(self, elemento, parent=None):
        super().__init__(parent)
        e = elemento
        self.setWindowTitle(f"Editar {e.nome}")
        f = QFormLayout(self)
        self.campos = {}
        if isinstance(e, pv.PilarP):
            linhas = [("bx", "Largura bx (cm)", campo(14, 200, e.bx * 100, 1), 100), ("by", "Altura by (cm)", campo(14, 200, e.by * 100, 1), 100),
                      ("ang", "Giro (graus, anti-horário)", campo(-180, 180, e.ang, 1, 5), 1), ("x", "Posição x (m)", campo(-10000, 10000, e.x, 4, 0.05), 1),
                      ("y", "Posição y (m)", campo(-10000, 10000, e.y, 4, 0.05), 1)]
        elif isinstance(e, pv.VigaP):
            linhas = [("b", "Largura b (cm)", campo(10, 100, e.b * 100, 1), 100), ("h", "Altura h (cm)", campo(20, 200, e.h * 100, 1, 5), 100)]
        else:
            linhas = [("h", "Espessura (cm)", campo(6, 40, e.h * 100, 1), 100)]
        for chave, rotulo, c, k in linhas:
            self.campos[chave] = (c, k)
            f.addRow(rotulo, c)
        self.chk_alvenaria = None
        if isinstance(e, pv.VigaP):
            self.chk_alvenaria = QCheckBox("com alvenaria em cima")
            self.chk_alvenaria.setChecked(e.alvenaria)
            f.addRow("", self.chk_alvenaria)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        f.addRow(botoes)

    def valores(self) -> dict:
        v = {chave: round(c.value() / k, 6) for chave, (c, k) in self.campos.items()}
        if self.chk_alvenaria is not None:
            v["alvenaria"] = self.chk_alvenaria.isChecked()
        return v


class DialogoCorrecoes(QDialog):
    """Lista as correções propostas, todas desmarcadas: só o que o usuário marcar é aplicado."""

    def __init__(self, propostas: list, sem_correcao: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Correções propostas")
        self.resize(640, 420)
        self.propostas = propostas
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Marque o que você autoriza corrigir. Nada muda antes de “Aplicar marcadas”, e Ctrl+Z desfaz."))
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        for p in propostas:
            item = QListWidgetItem(f"{p.problema}\n    → {p.correcao}")
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
        for texto in sem_correcao:
            item = QListWidgetItem(f"{texto}\n    Sem correção automática: a decisão é sua.")
            item.setFlags(Qt.NoItemFlags)
            self.lista.addItem(item)
        self.lista.itemChanged.connect(lambda _: self._atualizar())
        v.addWidget(self.lista, 1)
        todas = QPushButton("Marcar todas")
        todas.clicked.connect(self.marcar_todas)
        botoes = QDialogButtonBox(QDialogButtonBox.Cancel)
        botoes.addButton(todas, QDialogButtonBox.ActionRole)
        self.botao_aplicar = botoes.addButton("Aplicar marcadas", QDialogButtonBox.AcceptRole)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)
        self._atualizar()

    def marcar_todas(self) -> None:
        for i in range(len(self.propostas)):
            self.lista.item(i).setCheckState(Qt.Checked)

    def marcadas(self) -> list:
        return [p for i, p in enumerate(self.propostas) if self.lista.item(i).checkState() == Qt.Checked]

    def _atualizar(self) -> None:
        self.botao_aplicar.setEnabled(bool(self.marcadas()))
