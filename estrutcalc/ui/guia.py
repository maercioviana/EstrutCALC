"""Guia: janela flutuante que conduz o projeto passo a passo, do arquivo novo à lista de materiais.

O estado de cada passo é lido do próprio lançamento. O que não deixa marca nele (conferir a escala, gerar um PDF) fica em `marcados`,
que vale para esta sessão."""
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QListWidget, QProgressBar, QPushButton, QVBoxLayout, QWidget

from estrutcalc.core import modelo_estrutural as me
from estrutcalc.ui.painel_lancamento import EIXO

PILARES_MINIMOS = 4                     # uma laje com viga nas quatro bordas


@dataclass(frozen=True)
class Passo:
    chave: str
    titulo: str
    texto: str
    botao: str
    fazer: Callable                     # recebe a janela
    pronto: Callable = lambda j: False  # recebe a janela; o que está em `marcados` também conta
    manual: bool = False                # mostra a caixa "Já conferi"


def _modelo(j) -> me.Modelo:
    return j.painel_lancamento.modelo


def _ferramenta(nome: str) -> Callable:
    def f(j):
        p = j.painel_lancamento
        if not p.iniciado:
            p.comecar_do_zero()
        p.abas_lado.setCurrentIndex(0)
        p.definir_ferramenta(nome)
    return f


def _lancar_eixos(j):
    p = j.painel_lancamento
    if p.base is None:
        p.comecar_do_zero()             # leva aos campos da grade
    else:
        _ferramenta(EIXO)(j)


def _aba(n: int) -> Callable:
    return lambda j: j.painel_lancamento.abas_lado.setCurrentIndex(n)


def _eixos_prontos(j) -> bool:
    return bool(me.intersecoes(_modelo(j))) or _pilares_prontos(j)


def _pilares_prontos(j) -> bool:
    return len(_modelo(j).pavimentos[0].pilares) >= PILARES_MINIMOS


def _vigas_prontas(j) -> bool:
    return _pilares_prontos(j) and all({p.nome for p in pav.pilares} <= {n for v in pav.vigas for n in (v.p1, v.p2)} for pav in _modelo(j).pavimentos)


def _sem_erros(j) -> bool:
    return _pilares_prontos(j) and not any(a.grave for a in me.verificar(_modelo(j)))


PASSOS = (
    Passo("arquivo", "Criar e salvar o projeto", "Salve logo no começo (Ctrl+S) e volte a salvar durante o trabalho: o programa não salva sozinho.",
          "Salvar projeto…", lambda j: j._dialogo_salvar(), lambda j: j.caminho_atual is not None),
    Passo("base", "Importar a planta", "Traga a arquitetura em DWG ou DXF e confirme a unidade; ela fica no fundo para você lançar por cima. DWG exige "
          "um conversor instalado. Sem planta, siga direto para os eixos.",
          "Importar planta…", lambda j: j.painel_lancamento.dialogo_base(), lambda j: j.painel_lancamento.base is not None or _eixos_prontos(j)),
    Passo("escala", "Conferir a escala", "Clique em dois pontos de distância conhecida e digite a medida real. Faça isto antes dos eixos: mudar a escala "
          "depois não move o que já foi lançado. Se as medidas já estão certas, marque a caixa. Sem planta, o passo não se aplica.",
          "Calibrar por dois pontos", lambda j: j.painel_lancamento.definir_ferramenta("Calibrar"),
          lambda j: j.painel_lancamento.base is None and _eixos_prontos(j), manual=True),
    Passo("eixos", "Lançar os eixos", "Clique dentro de uma parede e depois num segundo ponto: o eixo sai pelo centro da parede. Com Ortogonal (F8) ligado ele é "
          "vertical ou horizontal; desligado, liga os dois centros em qualquer ângulo. Lance ao menos dois eixos que se cruzem. Sem planta, digite os "
          "vãos da grade.", "Lançar eixos", _lancar_eixos, _eixos_prontos),
    Passo("pilares", "Lançar os pilares", "Defina a seção (bx × by) e o giro no painel e clique nos cruzamentos dos eixos. São necessários ao menos quatro. O botão "
          "direito encerra e devolve a seta: duplo clique num elemento edita. As vigas só ligam pilares alinhados em x ou y.", "Lançar pilares", _ferramenta("Pilar"), _pilares_prontos),
    Passo("vigas", "Lançar as vigas", "Clique nos pilares em sequência; o botão direito encerra. Marque “com alvenaria em cima” onde houver parede. O passo fecha "
          "quando todo pilar recebe uma viga.", "Lançar vigas", _ferramenta("Viga"), _vigas_prontas),
    Passo("lajes", "Lançar as lajes", "Clique em dois cantos opostos de cada painel. A laje precisa de viga nas quatro bordas.",
          "Lançar lajes", _ferramenta("Laje"), lambda j: any(p.lajes for p in _modelo(j).pavimentos)),
    Passo("pavimentos", "Definir os pavimentos", "Copie o pavimento pronto para cima e ajuste cada um: nome, pé-direito e cargas g e q. Se a estrutura tem só um "
          "pavimento, confira os dados dele e marque a caixa.", "Abrir pavimentos", _aba(1), lambda j: len(_modelo(j).pavimentos) > 1, manual=True),
    Passo("dados", "Conferir materiais e solo", "Confira fck, classe de agressividade, peso da alvenaria, tensão admissível do solo ou os dados das estacas. Os "
          "valores iniciais são só exemplos: use os do seu projeto e da sondagem.", "Abrir dados gerais", _aba(3), manual=True),
    Passo("verificar", "Verificar o modelo", "Aponta pilar que não desce, laje sem viga e lajes sobrepostas. Clique num aviso para ir ao elemento. “Corrigir "
          "problemas” propõe consertos e só aplica os que você autorizar. Confira também as Vistas. O passo fecha quando não resta nenhum erro.", "Verificar modelo", lambda j: j.painel_lancamento.verificar(), _sem_erros),
    Passo("calcular", "Calcular a estrutura", "Faz a descida de cargas e dimensiona lajes, vigas, pilares e fundações. O que não atende aparece em vermelho: aumente a "
          "seção e calcule de novo. O passo fecha quando todos os elementos atendem.", "Calcular (F5)", lambda j: j.calcular_lancamento(),
          lambda j: j.resultado_lancamento is not None and all(e.ok for e in j.resultado_lancamento.elementos)),
    Passo("memoria", "Gerar a memória de cálculo", "PDF com as verificações de cada elemento e o item da norma. Para mudar as barras antes, use Edifício → Editar barras. O programa é um apoio: a conferência e a "
          "responsabilidade técnica são do engenheiro.", "Gerar memória (PDF)…", lambda j: j._dialogo_memoria_lancamento()),
    Passo("materiais", "Gerar a lista de materiais", "Aço por bitola, concreto e fôrma de toda a estrutura calculada. Também sai em Excel, pelo menu Relatório.",
          "Gerar lista (PDF)…", lambda j: j._dialogo_materiais("pdf")),
)
CHAVES = [p.chave for p in PASSOS]
SAIDAS = {"memoria", "materiais"}       # perdem a validade quando o modelo muda


class PainelGuia(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.marcados: set = set()
        self.feitos: set = set()
        self.atual = 0
        self._base = None
        self.progresso = QProgressBar()
        self.progresso.setMaximum(len(PASSOS))
        self.progresso.setFormat("%v de %m passos")
        self.lista = QListWidget()
        self.lista.setAccessibleName("Passos do projeto")
        self.lista.addItems(CHAVES)
        self.lista.currentRowChanged.connect(self.ir_para)
        self.titulo, self.texto = QLabel(), QLabel()
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        for r in (self.titulo, self.texto):
            r.setWordWrap(True)
        self.caixa = QCheckBox("Já conferi este passo")
        self.caixa.clicked.connect(self._ao_marcar)
        self.botao = QPushButton()
        self.botao.setStyleSheet("font-weight: 600; padding: 6px")
        self.botao.clicked.connect(self.executar)
        self.anterior, self.proximo = QPushButton("Anterior"), QPushButton("Próximo")
        self.anterior.clicked.connect(lambda: self.ir_para(self.atual - 1))
        self.proximo.clicked.connect(lambda: self.ir_para(self.atual + 1))
        v = QVBoxLayout(self)
        v.addWidget(self.progresso)
        v.addWidget(self.lista, 1)
        for w in (self.titulo, self.texto, self.caixa, self.botao):
            v.addWidget(w)
        rodape = QHBoxLayout()
        rodape.addWidget(self.anterior)
        rodape.addWidget(self.proximo)
        v.addLayout(rodape)
        self._espera = QTimer(self)                 # um lançamento redesenha várias vezes: confere uma só
        self._espera.setSingleShot(True)
        self._espera.setInterval(250)
        self._espera.timeout.connect(self.atualizar)

    def agendar(self) -> None:
        if self.isVisible():
            self._espera.start()

    def marcar(self, chave: str, sim: bool = True) -> None:
        (self.marcados.add if sim else self.marcados.discard)(chave)
        self.agendar()

    def modelo_mudou(self) -> None:
        self.marcados -= SAIDAS
        self.agendar()

    def reiniciar(self) -> None:
        """Projeto novo ou aberto."""
        self.marcados.clear()
        self.atualizar()
        self.ir_para(self.pendente())

    def pendente(self) -> int:
        """O primeiro passo por fazer (o último, se está tudo feito)."""
        return next((i for i, c in enumerate(CHAVES) if c not in self.feitos), len(CHAVES) - 1)

    def atualizar(self) -> None:
        j = self.janela
        if self._base is not j.painel_lancamento.base:              # outra planta: a escala precisa ser conferida de novo
            self._base = j.painel_lancamento.base
            self.marcados.discard("escala")
        antes = self.feitos
        self.feitos = {p.chave for p in PASSOS if p.chave in self.marcados or p.pronto(j)}
        chave = CHAVES[self.atual]
        if chave in self.feitos and chave not in antes:             # terminou o passo aberto: segue para o próximo
            self.atual = self.pendente()
        self._mostrar()

    def ir_para(self, i: int) -> None:
        self.atual = max(0, min(i, len(PASSOS) - 1))
        self._mostrar()

    def executar(self) -> None:
        self.janela.mostrar(self.janela.painel_lancamento)
        PASSOS[self.atual].fazer(self.janela)
        self.agendar()

    def _ao_marcar(self, sim: bool) -> None:
        self.marcar(CHAVES[self.atual], sim)
        self.atualizar()

    def _mostrar(self) -> None:
        passo, pendente = PASSOS[self.atual], self.pendente()
        self.progresso.setValue(len(self.feitos))
        self.lista.blockSignals(True)
        for i, p in enumerate(PASSOS):
            sinal = "✓" if p.chave in self.feitos else "▶" if i == pendente else "   "
            self.lista.item(i).setText(f"{sinal}  {i + 1}. {p.titulo}")
        self.lista.setCurrentRow(self.atual)
        self.lista.blockSignals(False)
        self.titulo.setText(f"{self.atual + 1}. {passo.titulo}")
        self.texto.setText(passo.texto)
        self.botao.setText(passo.botao)
        self.caixa.setVisible(passo.manual)
        self.caixa.setChecked(passo.chave in self.feitos)
        self.caixa.setEnabled(passo.chave in self.marcados or passo.chave not in self.feitos)
        self.anterior.setEnabled(self.atual > 0)
        self.proximo.setEnabled(self.atual < len(PASSOS) - 1)

    def showEvent(self, ev):
        super().showEvent(ev)
        self.atualizar()
