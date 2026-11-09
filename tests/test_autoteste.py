from estrutcalc.ui.app import autoteste


def test_autoteste_em_processo(tmp_path):
    saida = tmp_path / "saida.txt"
    assert autoteste(str(saida)) == 0
    texto = saida.read_text(encoding="utf-8")
    assert texto.startswith("OK") and "ifc=15" in texto and "dxf=15" in texto and "sapata=1.95x1.95" in texto and "aco=" in texto and "edificio=" in texto and "cad=3" in texto
