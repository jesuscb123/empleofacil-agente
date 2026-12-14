from pathlib import Path

import pytest

from empleofacil.domain.modelos import Documento, TipoConocimiento
from empleofacil.infrastructure.documentos.cargador_local import (
    CargadorDocumentosLocal,
    DocumentoVacioError,
    FormatoDocumentoNoSoportadoError,
)
from empleofacil.infrastructure.documentos.troceador_texto import TroceadorTexto


def test_carga_markdown_con_su_fuente_y_tipo(tmp_path: Path):
    ruta = tmp_path / "guia.md"
    ruta.write_text("# Guía\n\nSé breve.", encoding="utf-8")

    documento = CargadorDocumentosLocal().cargar(ruta, TipoConocimiento.EMPRESA)

    assert documento == Documento("# Guía\n\nSé breve.", "guia.md", TipoConocimiento.EMPRESA)


def test_rechaza_formatos_no_soportados(tmp_path: Path):
    ruta = tmp_path / "cv.docx"
    ruta.write_bytes(b"x")

    with pytest.raises(FormatoDocumentoNoSoportadoError):
        CargadorDocumentosLocal().cargar(ruta, TipoConocimiento.CANDIDATO)


def test_rechaza_documentos_sin_texto(tmp_path: Path):
    ruta = tmp_path / "vacio.txt"
    ruta.write_text("   ", encoding="utf-8")

    with pytest.raises(DocumentoVacioError):
        CargadorDocumentosLocal().cargar(ruta, TipoConocimiento.CANDIDATO)


def test_trocea_respetando_el_tamano_y_conservando_metadatos():
    documento = Documento("palabra " * 300, "cv.pdf", TipoConocimiento.CANDIDATO)

    fragmentos = TroceadorTexto(tamano_fragmento=200, solapamiento=20).trocear(documento)

    assert len(fragmentos) > 1
    assert all(len(fragmento.texto) <= 200 for fragmento in fragmentos)
    assert all((fragmento.fuente, fragmento.tipo) == ("cv.pdf", TipoConocimiento.CANDIDATO) for fragmento in fragmentos)
