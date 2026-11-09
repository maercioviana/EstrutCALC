"""Mixin da janela: aba Desenho 2D (CAD livre) e a ponte com a planta do edifício."""
from PySide6.QtWidgets import QFileDialog

from estrutcalc.cad.dxf_io import exportar_dxf
from estrutcalc.cad.ponte import desenho_para_pavimento, pavimento_para_desenho
from estrutcalc.ui.painel_desenho2d import PainelDesenho2D


class CadMixin:
    def _criar_aba_desenho(self):
        self.painel_desenho = PainelDesenho2D()
        self.abas.addTab(self.painel_desenho, "Desenho 2D")

    def enviar_planta_ao_desenho(self) -> bool:
        ed = self.painel_edificio.ler()
        if not ed.pilares:
            self.mostrar_erro("O edifício não tem pilares: gere a grade ou desenhe o pavimento antes.")
            return False
        self.painel_desenho.de_dict(pavimento_para_desenho(ed).para_dict())
        self.painel_desenho.zoom_extensao()
        self.abas.setCurrentWidget(self.painel_desenho)
        self.statusBar().showMessage("Planta do pavimento enviada ao Desenho 2D (camadas PILARES, VIGAS, LAJES, TEXTOS).", 8000)
        return True

    def converter_desenho_em_pavimento(self) -> bool:
        try:
            ed, avisos = desenho_para_pavimento(self.painel_desenho.desenho, self.painel_edificio.ler())
        except ValueError as e:
            self.mostrar_erro(str(e))
            return False
        self.painel_edificio.escrever(ed)
        self.abas.setCurrentWidget(self.painel_edificio)
        resumo = f"Pavimento criado do desenho: {len(ed.pilares)} pilares, {len(ed.vigas)} vigas, {len(ed.lajes)} lajes."
        if avisos:
            resumo += f" {len(avisos)} aviso(s): {avisos[0]}"
        self.statusBar().showMessage(resumo, 10000)
        self.painel_edificio.escrever_log(resumo)
        for a in avisos:
            self.painel_edificio.escrever_log(a)
        return True

    def exportar_planta_dxf(self, caminho: str) -> bool:
        ed = self.painel_edificio.ler()
        if not ed.pilares:
            self.mostrar_erro("O edifício não tem pilares: gere a grade ou desenhe o pavimento antes.")
            return False
        exportar_dxf(pavimento_para_desenho(ed), caminho)
        self.statusBar().showMessage(f"Planta do pavimento exportada em {caminho}", 6000)
        return True

    def _dialogo_planta_dxf(self):
        c, _ = QFileDialog.getSaveFileName(self, "Exportar planta do pavimento", "planta-pavimento.dxf", "DXF (*.dxf)")
        if c:
            self.exportar_planta_dxf(c)

    def acoes_ponte(self, A) -> list:
        return [A("Enviar planta do pavimento ao Desenho 2D", None, None, self.enviar_planta_ao_desenho),
                A("Converter Desenho 2D em pavimento", None, None, self.converter_desenho_em_pavimento),
                A("Exportar planta do pavimento (DXF)…", None, None, self._dialogo_planta_dxf)]

    def acoes_desenho(self, A) -> list:
        p = self.painel_desenho
        return [A("Abrir DXF no Desenho 2D…", None, None, p.abrir_dxf_dialogo), A("Salvar Desenho 2D (DXF)…", None, None, p.salvar_dxf_dialogo),
                A("Exportar imagem do Desenho 2D…", None, None, p.exportar_imagem_dialogo)]

    def desenho_para_dict(self) -> dict:
        return self.painel_desenho.para_dict()

    def desenho_de_dict(self, dados) -> None:
        self.painel_desenho.de_dict(dados)
