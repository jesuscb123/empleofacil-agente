"""Embeddings multilingües con la familia de modelos E5 (funciona bien en español)."""

from typing import Protocol, Sequence

MODELO_POR_DEFECTO = "intfloat/multilingual-e5-small"


class ModeloSentenceTransformer(Protocol):
    def encode(self, sentences: Sequence[str], normalize_embeddings: bool) -> Sequence: ...


class GeneradorEmbeddingsE5:
    """Los modelos E5 esperan los prefijos "passage: " y "query: " para rendir bien."""

    def __init__(self, modelo: ModeloSentenceTransformer) -> None:
        self._modelo = modelo

    def embeber_documentos(self, textos: list[str]) -> list[list[float]]:
        return self._codificar([f"passage: {texto}" for texto in textos])

    def embeber_consulta(self, texto: str) -> list[float]:
        return self._codificar([f"query: {texto}"])[0]

    def _codificar(self, textos: list[str]) -> list[list[float]]:
        vectores = self._modelo.encode(textos, normalize_embeddings=True)
        return [list(map(float, vector)) for vector in vectores]


def crear_generador_e5(nombre_modelo: str = MODELO_POR_DEFECTO) -> GeneradorEmbeddingsE5:
    from sentence_transformers import SentenceTransformer

    return GeneradorEmbeddingsE5(SentenceTransformer(nombre_modelo))
