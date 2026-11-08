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


def test_memoria_da_laje_tem_dados_normas_e_armaduras(tmp_path):
    from estrutcalc.core.calculo_laje import calcular_laje
    from estrutcalc.core.laje import Laje
    from estrutcalc.report.memoria import gerar_memoria_laje
    l = Laje(lx=4.0, ly=5.0, bordas={"x0": "engastada", "x1": "apoiada", "y0": "apoiada", "y1": "apoiada"})
    f = tmp_path / "laje.pdf"
    gerar_memoria_laje(calcular_laje(l), str(f))
    texto = _texto(str(f))
    assert "laje maciça" in texto and "NBR 6118:2023" in texto
    assert "negativa" in texto and "Detalhamento" in texto and "φ" in texto
    assert "engenheiro responsável" in texto


def test_memoria_do_pilar(tmp_path):
    from estrutcalc.core.calculo_pilar import calcular_pilar
    from estrutcalc.core.pilar import Pilar
    from estrutcalc.report.memoria import gerar_memoria_pilar
    f = tmp_path / "pilar.pdf"
    gerar_memoria_pilar(calcular_pilar(Pilar()), str(f))
    texto = _texto(str(f))
    assert "pilar" in texto and "NBR 6118:2023" in texto
    assert "Armadura adotada" in texto and "Estribos" in texto and "engenheiro responsável" in texto


def test_memoria_do_pilar_com_lambda_acima_de_90_nao_quebra(tmp_path):
    from estrutcalc.core.calculo_pilar import calcular_pilar
    from estrutcalc.core.pilar import Pilar
    from estrutcalc.report.memoria import gerar_memoria_pilar
    f = tmp_path / "pilar.pdf"
    gerar_memoria_pilar(calcular_pilar(Pilar(le_h=15.0)), str(f))
    assert "90" in _texto(str(f))


def test_memoria_do_portico(tmp_path):
    from estrutcalc.core.calculo_portico import calcular_portico
    from estrutcalc.core.portico import Portico
    from estrutcalc.report.memoria import gerar_memoria_portico
    f = tmp_path / "portico.pdf"
    gerar_memoria_portico(calcular_portico(Portico(vaos=[5.0], n_pavimentos=2)), str(f))
    texto = _texto(str(f))
    assert "pórtico" in texto and "NBR 8681" in texto and "NBR 6118:2023" in texto
    assert "V1-1" in texto and "P1-1" in texto and "engenheiro responsável" in texto


def test_memoria_da_barra_de_aco(tmp_path):
    from estrutcalc.core.barra_aco import BarraAco
    from estrutcalc.core.calculo_aco import calcular_barra_aco
    from estrutcalc.report.memoria import gerar_memoria_aco
    f = tmp_path / "aco.pdf"
    gerar_memoria_aco(calcular_barra_aco(BarraAco(nsd=200e3)), str(f))
    texto = _texto(str(f))
    assert "barra de aço" in texto and "NBR 8800" in texto and "2024" in texto
    assert "Cortante resistente" in texto and "engenheiro responsável" in texto


def test_memoria_da_madeira_traz_o_aviso_de_edicoes(tmp_path):
    from estrutcalc.core.barra_madeira import BarraMadeira
    from estrutcalc.core.calculo_madeira import calcular_barra_madeira
    from estrutcalc.report.memoria import gerar_memoria_madeira
    f = tmp_path / "madeira.pdf"
    gerar_memoria_madeira(calcular_barra_madeira(BarraMadeira()), str(f))
    texto = " ".join(_texto(str(f)).split())   # a quebra de linha do título pode separar as palavras
    assert "peça de madeira" in texto and "7190-1:2022" in texto and "cancelada" in texto
    assert "Cisalhamento" in texto or "cisalhamento" in texto
    assert "engenheiro responsável" in texto


def test_memoria_da_alvenaria_traz_etiquetas(tmp_path):
    from estrutcalc.core.calculo_alvenaria import calcular_parede
    from estrutcalc.core.parede_alvenaria import ParedeAlvenaria
    from estrutcalc.report.memoria import gerar_memoria_alvenaria
    f = tmp_path / "alv.pdf"
    gerar_memoria_alvenaria(calcular_parede(ParedeAlvenaria()), str(f))
    texto = " ".join(_texto(str(f)).split())
    assert "alvenaria estrutural" in texto and "NBR 16868-1:2020" in texto
    assert "confirmado" in texto and "conferir" in texto and "engenheiro responsável" in texto


def test_memoria_da_sapata_traz_etiquetas(tmp_path):
    from estrutcalc.core.calculo_sapata import calcular_sapata
    from estrutcalc.core.sapata import Sapata
    from estrutcalc.report.memoria import gerar_memoria_sapata
    f = tmp_path / "sap.pdf"
    gerar_memoria_sapata(calcular_sapata(Sapata()), str(f))
    texto = " ".join(_texto(str(f)).split())
    assert f.read_bytes()[:4] == b"%PDF"
    assert "sapata isolada" in texto and "NBR 6122" in texto and "conferir" in texto
    assert "engenheiro responsável" in texto


def test_memorias_trazem_quadro_de_ferros(tmp_path):
    from estrutcalc.core.calculo import calcular_projeto, projeto_padrao
    from estrutcalc.core.calculo_laje import calcular_laje
    from estrutcalc.core.calculo_pilar import calcular_pilar
    from estrutcalc.core.calculo_portico import calcular_portico
    from estrutcalc.core.laje import Laje
    from estrutcalc.core.pilar import Pilar
    from estrutcalc.core.portico import Portico
    from estrutcalc.report.memoria import gerar_memoria, gerar_memoria_laje, gerar_memoria_pilar, gerar_memoria_portico
    p = projeto_padrao()
    for nome, gerar, args in (("viga", gerar_memoria, (p, calcular_projeto(p))), ("laje", gerar_memoria_laje, (calcular_laje(Laje()),)),
                              ("pilar", gerar_memoria_pilar, (calcular_pilar(Pilar()),)),
                              ("portico", gerar_memoria_portico, (calcular_portico(Portico()),))):
        f = tmp_path / f"{nome}.pdf"
        gerar(*args, str(f))
        texto = " ".join(_texto(str(f)).split())
        assert "Detalhamento e quadro de ferros" in texto and "Peso (kg)" in texto, nome
