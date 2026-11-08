import json
import pytest
from estrutcalc.core.viga import Apoio, CargaDistribuida, Viga
from estrutcalc.io.projeto import ErroProjeto, Projeto, abrir, salvar


def exemplo():
    viga = Viga(5.0, 1e7, [Apoio(0, "articulado"), Apoio(5, "articulado")], [CargaDistribuida(0, 5, 15e3)])
    return Projeto("Teste", viga, {"b": 0.2, "h": 0.5, "d": 0.45}, 25.0, "CA-50", 10e3, 5e3)


def test_ida_e_volta(tmp_path):
    p = exemplo()
    f = tmp_path / "a.ecalc"
    salvar(p, str(f))
    assert abrir(str(f)) == p


def test_arquivo_corrompido(tmp_path):
    f = tmp_path / "x.ecalc"
    f.write_text("isto não é json", encoding="utf-8")
    with pytest.raises(ErroProjeto):
        abrir(str(f))


def test_versao_desconhecida(tmp_path):
    f = tmp_path / "x.ecalc"
    f.write_text(json.dumps({"versao": 99}), encoding="utf-8")
    with pytest.raises(ErroProjeto):
        abrir(str(f))


def test_arquivo_inexistente(tmp_path):
    with pytest.raises(ErroProjeto):
        abrir(str(tmp_path / "nao_existe.ecalc"))


def test_campos_faltando(tmp_path):
    f = tmp_path / "x.ecalc"
    f.write_text(json.dumps({"versao": 1}), encoding="utf-8")
    with pytest.raises(ErroProjeto):
        abrir(str(f))


def test_arquivo_antigo_sem_tipo_abre_como_permanente(tmp_path):
    p = exemplo()
    f = tmp_path / "a.ecalc"
    salvar(p, str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    for c in dados["viga"]["distribuidas"]:
        c.pop("tipo", None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    assert abrir(str(f)).viga.distribuidas[0].tipo == "g"


def test_projeto_antigo_sem_sapata_abre(tmp_path):
    f = tmp_path / "p.ecalc"
    salvar(Projeto("P", Viga(5.0, 1e7, [Apoio(0.0, "pino"), Apoio(5.0, "rolete")], [], []), {"b": .2, "h": .5, "d": .45},
                   25.0, "CA-50", 1000.0, 500.0), str(f))
    dados = json.loads(f.read_text(encoding="utf-8"))
    dados.pop("sapata", None)
    f.write_text(json.dumps(dados), encoding="utf-8")
    assert abrir(str(f)).sapata is None


def test_projeto_grava_sapata(tmp_path):
    from dataclasses import asdict
    from estrutcalc.core.sapata import Sapata
    f = tmp_path / "p.ecalc"
    salvar(Projeto("P", Viga(5.0, 1e7, [Apoio(0.0, "pino"), Apoio(5.0, "rolete")], [], []), {"b": .2, "h": .5, "d": .45},
                   25.0, "CA-50", 1000.0, 500.0, sapata=asdict(Sapata(nk=900e3))), str(f))
    assert abrir(str(f)).sapata["nk"] == 900e3
