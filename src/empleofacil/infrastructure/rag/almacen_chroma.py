"""Base de conocimiento vectorial sobre Chroma."""

import hashlib
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection

from empleofacil.domain.modelos import FragmentoConocimiento, TipoConocimiento
from empleofacil.domain.puertos import GeneradorEmbeddings

NOMBRE_COLECCION = "conocimiento_empleofacil"


class AlmacenConocimientoChroma:
    """Implementa IndexadorFragmentos y RecuperadorConocimiento."""

    def __init__(self, coleccion: Collection, embeddings: GeneradorEmbeddings) -> None:
        self._coleccion = coleccion
        self._embeddings = embeddings

    def indexar(self, fragmentos: list[FragmentoConocimiento]) -> None:
        # upsert con id derivado del contenido: reindexar no duplica fragmentos.
        self._coleccion.upsert(
            ids=[self._identificador(fragmento) for fragmento in fragmentos],
            documents=[fragmento.texto for fragmento in fragmentos],
            embeddings=self._embeddings.embeber_documentos([f.texto for f in fragmentos]),
            metadatas=[{"fuente": f.fuente, "tipo": f.tipo.value} for f in fragmentos],
        )

    def recuperar(
        self, consulta: str, limite: int = 5, tipo: TipoConocimiento | None = None
    ) -> list[FragmentoConocimiento]:
        resultado = self._coleccion.query(
            query_embeddings=[self._embeddings.embeber_consulta(consulta)],
            n_results=limite,
            where={"tipo": tipo.value} if tipo else None,
        )
        return [
            FragmentoConocimiento(
                texto=texto,
                fuente=metadatos["fuente"],
                tipo=TipoConocimiento(metadatos["tipo"]),
            )
            for texto, metadatos in zip(resultado["documents"][0], resultado["metadatas"][0])
        ]

    def cantidad_fragmentos(self) -> int:
        return self._coleccion.count()

    @staticmethod
    def _identificador(fragmento: FragmentoConocimiento) -> str:
        contenido = f"{fragmento.fuente}|{fragmento.texto}".encode("utf-8")
        return hashlib.sha256(contenido).hexdigest()


def crear_coleccion_persistente(ruta_indice: Path) -> Collection:
    cliente = chromadb.PersistentClient(path=str(ruta_indice))
    # Sin función de embeddings propia de Chroma: los vectores los aporta GeneradorEmbeddings.
    return cliente.get_or_create_collection(
        NOMBRE_COLECCION, embedding_function=None, metadata={"hnsw:space": "cosine"}
    )


def crear_coleccion_temporal(cliente: chromadb.ClientAPI, identificador_sesion: str) -> Collection:
    """Colección en memoria para una sesión del Space: el CV de cada visitante no se guarda en disco."""
    return cliente.create_collection(
        f"sesion-{identificador_sesion}", embedding_function=None, metadata={"hnsw:space": "cosine"}
    )
