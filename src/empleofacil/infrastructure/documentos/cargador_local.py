"""Carga documentos PDF, Markdown y texto plano desde disco."""

from pathlib import Path

from pypdf import PdfReader

from empleofacil.domain.modelos import Documento, TipoConocimiento

EXTENSIONES_TEXTO = {".md", ".txt"}
EXTENSION_PDF = ".pdf"


class FormatoDocumentoNoSoportadoError(Exception):
    def __init__(self, ruta: Path) -> None:
        super().__init__(
            f"Formato no soportado: {ruta.name}. Usa PDF, Markdown (.md) o texto (.txt)."
        )


class DocumentoVacioError(Exception):
    def __init__(self, ruta: Path) -> None:
        super().__init__(
            f"No se ha podido extraer texto de {ruta.name}. "
            "Si es un PDF escaneado, exporta una versión con texto seleccionable."
        )


class CargadorDocumentosLocal:
    def cargar(self, ruta: Path, tipo: TipoConocimiento) -> Documento:
        texto = self._extraer_texto(ruta).strip()
        if not texto:
            raise DocumentoVacioError(ruta)
        return Documento(texto=texto, fuente=ruta.name, tipo=tipo)

    def _extraer_texto(self, ruta: Path) -> str:
        extension = ruta.suffix.lower()
        if extension == EXTENSION_PDF:
            return self._extraer_texto_pdf(ruta)
        if extension in EXTENSIONES_TEXTO:
            return ruta.read_text(encoding="utf-8")
        raise FormatoDocumentoNoSoportadoError(ruta)

    @staticmethod
    def _extraer_texto_pdf(ruta: Path) -> str:
        paginas = PdfReader(ruta).pages
        return "\n".join(pagina.extract_text() or "" for pagina in paginas)
