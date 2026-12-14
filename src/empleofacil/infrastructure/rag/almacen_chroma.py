"""Base de conocimiento vectorial sobre Chroma."""

import hashlib
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection

from empleofacil.domain.modelos import FragmentoConocimiento, TipoConocimiento
from empleofacil.domain.puertos import GeneradorEmbeddings

NOMBRE_COLECCION = "conocimiento_empleofacil"


class AlmacenConocimientoChroma:
    """Implementa los puertos IndexadorFragmentos y RecuperadorConocimiento.

    Los vectores los calcula el GeneradorEmbeddings inyectado, no Chroma.
    """

    def __init__(self, coleccion: Collection, embeddings: GeneradorEmbeddings) -> None:
        self._coleccion = coleccion
        self._embeddings = embeddings

    def indexar(self, fragmentos: list[FragmentoConocimiento]) -> None:
        # upsert con id derivado del contenido: reindexar no duplica fragmentos.
        textos = [fragmento.texto for fragmento in fragmentos]
        self._coleccion.upsert(
            ids=[self._identificador(fragmento) for fragmento in fragmentos],
            documents=textos,
            embeddings=self._embeddings.embeber_documentos(textos),
            metadatas=[self._metadatos(fragmento) for fragmento in fragmentos],
        )

    def recuperar(
        self,
        consulta: str,
        limite: int = 5,
        tipo: TipoConocimiento | None = None,
        fuente: str | None = None,
    ) -> list[FragmentoConocimiento]:
        resultado = self._coleccion.query(
            query_embeddings=[self._embeddings.embeber_consulta(consulta)],
            n_results=limite,
            where=self._filtro(tipo, fuente),
        )
        # Chroma devuelve una lista por cada consulta; aquí siempre se hace una sola.
        textos, lista_metadatos = resultado["documents"][0], resultado["metadatas"][0]
        return [self._a_fragmento(texto, metadatos) for texto, metadatos in zip(textos, lista_metadatos)]

    def cantidad_fragmentos(self) -> int:
        return self._coleccion.count()

    @staticmethod
    def _filtro(tipo: TipoConocimiento | None, fuente: str | None) -> dict | None:
        """Chroma exige "$and" para combinar más de una condición."""
        condiciones = []
        if tipo:
            condiciones.append({"tipo": tipo.value})
        if fuente:
            condiciones.append({"fuente": fuente})
        if not condiciones:
            return None
        return condiciones[0] if len(condiciones) == 1 else {"$and": condiciones}

    @staticmethod
    def _metadatos(fragmento: FragmentoConocimiento) -> dict[str, str]:
        return {"fuente": fragmento.fuente, "tipo": fragmento.tipo.value}

    @staticmethod
    def _a_fragmento(texto: str, metadatos: dict) -> FragmentoConocimiento:
        return FragmentoConocimiento(
            texto=texto, fuente=metadatos["fuente"], tipo=TipoConocimiento(metadatos["tipo"])
        )

    @staticmethod
    def _identificador(fragmento: FragmentoConocimiento) -> str:
        contenido = f"{fragmento.fuente}|{fragmento.texto}".encode("utf-8")
        return hashlib.sha256(contenido).hexdigest()


# Sin función de embeddings propia de Chroma (los vectores los aporta GeneradorEmbeddings) y
# comparando por ángulo (coseno), que es lo que mejor funciona con los vectores de E5.
OPCIONES_COLECCION = {"embedding_function": None, "metadata": {"hnsw:space": "cosine"}}


def crear_coleccion_persistente(ruta_indice: Path) -> Collection:
    """Colección guardada en disco: la usa el chat de terminal con el CV de data/privado."""
    cliente = chromadb.PersistentClient(path=str(ruta_indice))
    return cliente.get_or_create_collection(NOMBRE_COLECCION, **OPCIONES_COLECCION)


def crear_coleccion_temporal(cliente: chromadb.ClientAPI, identificador_sesion: str) -> Collection:
    """Colección en memoria para una sesión del Space: el CV de cada visitante no se guarda en disco."""
    return cliente.create_collection(f"sesion-{identificador_sesion}", **OPCIONES_COLECCION)
