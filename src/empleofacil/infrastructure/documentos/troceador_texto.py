"""Divide documentos en fragmentos solapados aptos para búsqueda semántica."""

from langchain_text_splitters import RecursiveCharacterTextSplitter

from empleofacil.domain.modelos import Documento, FragmentoConocimiento


class TroceadorTexto:
    def __init__(self, tamano_fragmento: int = 800, solapamiento: int = 120) -> None:
        self._divisor = RecursiveCharacterTextSplitter(
            chunk_size=tamano_fragmento,
            chunk_overlap=solapamiento,
            separators=["\n## ", "\n\n", "\n", ". ", " "],
        )

    def trocear(self, documento: Documento) -> list[FragmentoConocimiento]:
        return [
            FragmentoConocimiento(texto=texto, fuente=documento.fuente, tipo=documento.tipo)
            for texto in self._divisor.split_text(documento.texto)
        ]
