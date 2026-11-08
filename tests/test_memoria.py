import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pypdf import PdfReader
from estrutcalc.core.calculo import AVISO, calcular_projeto, projeto_padrao
from estrutcalc.report.memoria import gerar_memoria


def _texto(caminho):
    return " ".join(p.extract_text() for p in PdfReader(caminho).pages)


def test_gera_pdf_com_normas_e_aviso(tmp_path):
    p = projeto_padrao()
    r = calcular_projeto(p)
    f = tmp_path / "memoria.pdf"
    gerar_memoria(p, r, str(f))
    assert f.exists() and f.stat().st_size > 2048
    texto = _texto(str(f))
    assert "NBR 6118:2023" in texto
    assert "Cisalhamento" in texto
    assert "engenheiro responsável" in texto
    assert "5" in texto and "kN/m" in texto


def test_pdf_com_secao_insuficiente_nao_quebra(tmp_path):
    p = projeto_padrao()
    p.cargas_g = 400e3
    r = calcular_projeto(p)
    f = tmp_path / "m.pdf"
    gerar_memoria(p, r, str(f))
    assert "insuficiente" in _texto(str(f))
