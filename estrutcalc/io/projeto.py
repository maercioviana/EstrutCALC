"""Arquivo de projeto .ecalc (JSON versionado)."""
import json
import os
from dataclasses import asdict, dataclass

from estrutcalc.core.viga import Apoio, CargaDistribuida, CargaPontual, Viga

VERSAO = 1


class ErroProjeto(Exception):
    """Falha ao ler ou gravar um arquivo de projeto."""


@dataclass
class Projeto:
    nome: str
    viga: Viga
    secao: dict  # b, h, d em metros
    fck_MPa: float
    aco: str
    cargas_g: float  # N/m
    cargas_q: float  # N/m
    laje: dict | None = None  # dados da laje (opcional; arquivos da fase 1 não têm)
    pilar: dict | None = None  # dados do pilar (opcional)
    portico: dict | None = None  # dados do pórtico (opcional)
    barra_aco: dict | None = None  # dados da barra de aço estrutural (opcional)
    barra_madeira: dict | None = None  # dados da peça de madeira (opcional)
    parede_alvenaria: dict | None = None  # dados da parede de alvenaria (opcional)
    sapata: dict | None = None  # dados da sapata isolada (opcional)
    fundacoes: dict | None = None  # corrida, bloco, associada, divisa e radier (opcional)
    edificio: dict | None = None  # pavimento tipo, pavimentos, solo (opcional)
    desenho2d: dict | None = None  # desenho 2D livre estilo CAD (opcional)
    barras: dict | None = None  # barras editadas pelo usuário, por elemento (opcional)
    modelo: dict | None = None  # lançamento estrutural: eixos, pavimentos e base DWG/DXF (opcional)


def salvar(projeto: Projeto, caminho: str) -> None:
    dados = {"versao": VERSAO, **asdict(projeto)}
    temp = f"{caminho}.tmp"
    try:                                    # grava ao lado e troca: uma falha no meio não destrói o arquivo anterior
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(temp, caminho)
    except (OSError, TypeError, ValueError) as e:
        if os.path.exists(temp):
            os.remove(temp)
        raise ErroProjeto(f"Não foi possível salvar o arquivo: {e}") from e


def abrir(caminho: str) -> Projeto:
    try:
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)
    except OSError as e:
        raise ErroProjeto(f"Não foi possível abrir o arquivo: {e}") from e
    except ValueError as e:
        raise ErroProjeto("O arquivo não é um projeto EstrutCALC válido.") from e
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO:
        raise ErroProjeto("Versão de arquivo desconhecida; este projeto não pode ser aberto.")
    try:
        v = dados["viga"]
        viga = Viga(v["comprimento"], v["ei"],
                    [Apoio(**a) for a in v["apoios"]],
                    [CargaDistribuida(**c) for c in v["distribuidas"]],
                    [CargaPontual(**c) for c in v["pontuais"]])
        return Projeto(dados["nome"], viga, dados["secao"], dados["fck_MPa"], dados["aco"],
                       dados["cargas_g"], dados["cargas_q"], dados.get("laje"), dados.get("pilar"), dados.get("portico"), dados.get("barra_aco"),
                       dados.get("barra_madeira"), dados.get("parede_alvenaria"), dados.get("sapata"), dados.get("fundacoes"), dados.get("edificio"), dados.get("desenho2d"), dados.get("barras"), dados.get("modelo"))
    except (KeyError, TypeError) as e:
        raise ErroProjeto("O arquivo de projeto está incompleto ou danificado.") from e
