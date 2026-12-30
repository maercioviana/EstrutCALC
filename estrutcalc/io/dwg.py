"""Leitura de DWG: usa um conversor já instalado na máquina (nenhum é embutido) para gerar um DXF temporário."""
import os
import shutil
import subprocess

from ezdxf.addons import odafc

SEM_CONVERSOR = ("Nenhum conversor de DWG encontrado (ODA File Converter ou CADCraft). "
                 "No programa de CAD, salve a planta como DXF e importe o DXF.")


def _cadcraft() -> str | None:
    padrao = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "CADCraft", "cadcraft-cli.exe")
    return padrao if os.path.isfile(padrao) else shutil.which("cadcraft-cli")


def conversor() -> str | None:
    """"oda", "cadcraft" ou None."""
    if odafc.is_installed():
        return "oda"
    return "cadcraft" if _cadcraft() else None


def dwg_para_dxf(caminho: str, pasta: str) -> str:
    """Converte `caminho` (DWG) num DXF dentro de `pasta` e devolve o caminho dele. O original não é alterado."""
    origem = os.path.abspath(caminho)
    if not os.path.isfile(origem):
        raise ValueError(f"O arquivo não existe: {caminho}")
    qual = conversor()
    if qual is None:
        raise ValueError(SEM_CONVERSOR)
    saida = os.path.join(os.path.abspath(pasta), "base.dxf")
    try:
        if qual == "oda":
            odafc.convert(origem, saida)
        else:
            r = subprocess.run([_cadcraft(), "convert", origem, saida], capture_output=True, timeout=300,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode != 0:
                raise ValueError(r.stderr.decode("utf-8", "replace").strip()[:300] or f"código {r.returncode}")
    except Exception as e:  # noqa: BLE001 - conversor externo: qualquer falha vira uma mensagem
        raise ValueError(f"O conversor de DWG ({qual}) não conseguiu ler o arquivo: {e}") from e
    if not os.path.isfile(saida) or os.path.getsize(saida) == 0:
        raise ValueError(f"O conversor de DWG ({qual}) não gerou o DXF.")
    return saida
