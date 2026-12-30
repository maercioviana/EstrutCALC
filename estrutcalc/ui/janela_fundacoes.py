"""Mixin da janela: abas das fundações da fase 2 (corrida, bloco sobre estacas, associada, divisa, radier)."""
from dataclasses import asdict
from types import SimpleNamespace

from PySide6.QtWidgets import QFileDialog

from estrutcalc.core import fundacao_associada as fa
from estrutcalc.core import fundacao_bloco as fb
from estrutcalc.core import fundacao_corrida as fc
from estrutcalc.core import fundacao_divisa as fd
from estrutcalc.core import escada as ec
from estrutcalc.core import fundacao_radier as fr
from estrutcalc.core import reservatorio as rs
from estrutcalc.ui import campos_fundacoes as cf
from estrutcalc.ui.painel_generico import PainelGenerico

TIPOS = {
    "corrida": SimpleNamespace(rotulo="Sapata corrida", classe=fc.SapataCorrida, campos=cf.CAMPOS_CORRIDA, calcular=fc.calcular_corrida,
                               elemento=fc.elemento_corrida, prancha=fc.montar_prancha_corrida, desenhar=fc.desenhar_corrida,
                               titulo="sapata corrida", botao="Dimensionar / verificar sapata corrida"),
    "bloco": SimpleNamespace(rotulo="Bloco sobre estacas", classe=fb.BlocoEstacas, campos=cf.CAMPOS_BLOCO, calcular=fb.calcular_bloco,
                             elemento=fb.elemento_bloco, prancha=fb.montar_prancha_bloco, desenhar=fb.desenhar_bloco,
                             titulo="bloco sobre estacas", botao="Dimensionar / verificar bloco"),
    "associada": SimpleNamespace(rotulo="Sapata associada", classe=fa.SapataAssociada, campos=cf.CAMPOS_ASSOCIADA,
                                 calcular=fa.calcular_associada, elemento=fa.elemento_associada, prancha=fa.montar_prancha_associada,
                                 desenhar=fa.desenhar_associada, titulo="sapata associada", botao="Dimensionar / verificar sapata associada"),
    "divisa": SimpleNamespace(rotulo="Sapata de divisa", classe=fd.SapataDivisa, campos=cf.CAMPOS_DIVISA, calcular=fd.calcular_divisa,
                              elemento=fd.elemento_divisa, prancha=fd.montar_prancha_divisa, desenhar=fd.desenhar_divisa,
                              titulo="sapata de divisa com viga de equilíbrio", botao="Dimensionar / verificar sapata de divisa"),
    "radier": SimpleNamespace(rotulo="Radier", classe=fr.Radier, campos=cf.CAMPOS_RADIER, calcular=fr.calcular_radier,
                              elemento=fr.elemento_radier, prancha=fr.montar_prancha_radier, desenhar=fr.desenhar_radier,
                              titulo="radier", botao="Dimensionar / verificar radier"),
    "escada": SimpleNamespace(rotulo="Escada", classe=ec.Escada, campos=cf.CAMPOS_ESCADA, calcular=ec.calcular_escada,
                              elemento=ec.elemento_escada, prancha=ec.montar_prancha_escada, desenhar=ec.desenhar_escada,
                              titulo="escada", botao="Dimensionar / verificar escada", grupo="outros"),
    "reservatorio": SimpleNamespace(rotulo="Reservatório", classe=rs.Reservatorio, campos=cf.CAMPOS_RESERVATORIO,
                                    calcular=rs.calcular_reservatorio, elemento=rs.elemento_reservatorio,
                                    prancha=rs.montar_prancha_reservatorio, desenhar=rs.desenhar_reservatorio,
                                    titulo="reservatório", botao="Dimensionar / verificar reservatório", grupo="outros"),
}
for _t in TIPOS.values():
    if not hasattr(_t, "grupo"):
        _t.grupo = "fundacoes"


class FundacoesMixin:
    def _criar_abas_fundacoes(self):
        self.paineis_fund, self.resultados_fund = {}, {}
        for tipo, t in TIPOS.items():
            painel = PainelGenerico(t.classe, t.campos, t.botao, t.desenhar)
            painel.calcular_pedido.connect(lambda _=False, k=tipo: self.calcular_fundacao(k))
            self.abas.addTab(painel, t.rotulo)
            self.paineis_fund[tipo] = painel
            self.resultados_fund[tipo] = None

    def calcular_fundacao(self, tipo: str):
        self.resultados_fund[tipo] = None
        try:
            r = TIPOS[tipo].calcular(self.paineis_fund[tipo].ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return None
        self.resultados_fund[tipo] = r
        self.ligar_barras()
        self.paineis_fund[tipo].desenhar(r)
        from estrutcalc.ui.resultados import html_resultados
        self.painel_resultados.setHtml(html_resultados(r.checks_por_grupo))
        self.statusBar().showMessage(f"{TIPOS[tipo].rotulo} dimensionado(a) e verificado(a).", 4000)
        return r

    def _resultado_fundacao(self, tipo: str):
        if self.resultados_fund[tipo] is None:
            self.calcular_fundacao(tipo)
        return self.resultados_fund[tipo]

    def gerar_relatorio_fundacao(self, tipo: str, caminho: str) -> bool:
        r = self._resultado_fundacao(tipo)
        if r is None:
            return False
        from estrutcalc.report.memoria import gerar_memoria_fundacao
        t = TIPOS[tipo]
        gerar_memoria_fundacao(t.titulo, asdict(self.paineis_fund[tipo].ler()), r, caminho, t.desenhar, t.elemento)
        self.statusBar().showMessage(f"Memória gerada em {caminho}", 6000)
        return True

    def exportar_prancha_fundacao(self, tipo: str, caminho: str, formato: str) -> bool:
        r = self._resultado_fundacao(tipo)
        if r is None:
            return False
        pr = TIPOS[tipo].prancha(r)
        if formato == "dxf":
            from estrutcalc.io.dxf_prancha import exportar_dxf_prancha
            exportar_dxf_prancha(pr, caminho)
        else:
            from estrutcalc.report.prancha_pdf import gerar_pdf_prancha
            gerar_pdf_prancha(pr, caminho)
        self.statusBar().showMessage(f"Prancha gerada em {caminho}", 6000)
        return True

    def _dialogo_fundacao(self, tipo: str, o_que: str):
        nome = self.paineis_fund[tipo].widgets["nome"].text()
        if o_que == "memoria":
            c, _ = QFileDialog.getSaveFileName(self, "Memória de cálculo", f"{nome}.pdf", "PDF (*.pdf)")
            if c:
                self.gerar_relatorio_fundacao(tipo, c)
        else:
            c, _ = QFileDialog.getSaveFileName(self, "Prancha", f"{nome}-prancha.{o_que}", f"{o_que.upper()} (*.{o_que})")
            if c:
                self.exportar_prancha_fundacao(tipo, c, o_que)

    def acoes_fundacoes(self, A, grupo: str = "fundacoes") -> list:
        acoes = []
        for tipo, t in TIPOS.items():
            if t.grupo != grupo:
                continue
            acoes.append(A(f"Memória — {t.rotulo} (PDF)…", "pdf", None, lambda _=False, k=tipo: self._dialogo_fundacao(k, "memoria")))
            acoes.append(A(f"Prancha — {t.rotulo} (DXF)…", None, None, lambda _=False, k=tipo: self._dialogo_fundacao(k, "dxf")))
            acoes.append(A(f"Prancha — {t.rotulo} (PDF)…", "pdf", None, lambda _=False, k=tipo: self._dialogo_fundacao(k, "pdf")))
        return acoes

    def fundacoes_para_dict(self) -> dict:
        return {tipo: p.para_dict() for tipo, p in self.paineis_fund.items()}

    def fundacoes_de_dict(self, dados: dict | None) -> None:
        for tipo, p in self.paineis_fund.items():
            if dados and tipo in dados:
                p.de_dict(dados[tipo])
            else:
                p.escrever(TIPOS[tipo].classe())
                p.desenhar(None)

    def fundacoes_limpar(self) -> None:
        for tipo in TIPOS:
            self.resultados_fund[tipo] = None
        self.fundacoes_de_dict(None)

    def elementos_fundacoes(self) -> list:
        from estrutcalc.core.ferro import ElementoDetalhado
        saida = []
        for tipo, t in TIPOS.items():
            r = self.resultados_fund.get(tipo)
            if r is None:
                continue
            try:
                saida.append(t.elemento(r))
            except ValueError as e:
                saida.append(ElementoDetalhado(t.rotulo, tipo, [], 0.0, 0.0, [str(e)]))
        return saida
