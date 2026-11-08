"""Ícones simples desenhados neste projeto (SVG de traço, licença MIT)."""
from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_CORPOS = {
    "novo": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M12 11v6M9 14h6"/>',
    "abrir": '<path d="M3 7h6l2 2h10v10H3z"/>',
    "salvar": '<path d="M4 4h14l2 2v14H4z"/><path d="M8 4v5h8V4"/><path d="M8 20v-6h8v6"/>',
    "calcular": '<path d="M7 4l13 8-13 8z"/>',
    "viga": '<rect x="3" y="9" width="18" height="6"/>',
    "apoio": '<path d="M12 8l6 10H6z"/><path d="M4 18h16"/>',
    "carga": '<path d="M5 5h14"/><path d="M8 5v10M12 5v10M16 5v10"/><path d="M6 13l2 3 2-3M10 13l2 3 2-3M14 13l2 3 2-3"/>',
    "zoom": '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>',
    "pdf": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 13h6M9 17h6"/>',
    "desfazer": '<path d="M9 7L4 12l5 5"/><path d="M4 12h10a6 6 0 010 8h-3"/>',
    "refazer": '<path d="M15 7l5 5-5 5"/><path d="M20 12H10a6 6 0 000 8h3"/>',
    "tema": '<circle cx="12" cy="12" r="8"/><path d="M12 4v16"/>',
    "grafico": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M7 16l4-6 3 3 5-7"/>',
    "selecionar": '<path d="M5 3l14 8-6 2-3 6z"/>',
    "engaste": '<path d="M8 4v16"/><path d="M8 7l-4 3M8 11l-4 3M8 15l-4 3"/><path d="M8 12h12"/>',
    "apagar": '<path d="M5 7h14"/><path d="M9 7V4h6v3"/><path d="M7 7l1 13h8l1-13"/>',
    "pontual": '<path d="M12 3v14"/><path d="M7 12l5 6 5-6"/>',
    "cubo": '<path d="M12 3l8 4v10l-8 4-8-4V7z"/><path d="M12 12l8-5M12 12v9M12 12L4 7"/>',
}


def icone(nome: str, cor: str = "#333333", tamanho: int = 24) -> QIcon:
    corpo = _CORPOS.get(nome, _CORPOS["viga"])
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{cor}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{corpo}</svg>')
    render = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pix = QPixmap(tamanho, tamanho)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    render.render(p)
    p.end()
    return QIcon(pix)
