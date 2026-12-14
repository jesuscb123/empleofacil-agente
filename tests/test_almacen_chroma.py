import chromadb
import pytest

from empleofacil.domain.modelos import FragmentoConocimiento, TipoConocimiento
from empleofacil.infrastructure.rag.almacen_chroma import AlmacenConocimientoChroma
from empleofacil.infrastructure.rag.embeddings_e5 import GeneradorEmbeddingsE5
from dobles import EmbeddingsPorPalabrasClave

@pytest.fixture
def almacen(request) -> AlmacenConocimientoChroma:
    coleccion = chromadb.EphemeralClient().get_or_create_collection(
        request.node.name, embedding_function=None, metadata={"hnsw:space": "cosine"}
    )
    almacen = AlmacenConocimientoChroma(coleccion, EmbeddingsPorPalabrasClave())
    almacen.indexar(
        [
            FragmentoConocimiento("Proyecto en Python con Django", "cv.pdf", TipoConocimiento.CANDIDATO),
            FragmentoConocimiento("Las cartas deben ser breves", "guia.md", TipoConocimiento.EMPRESA),
        ]
    )
    return almacen


def test_recupera_el_fragmento_mas_parecido(almacen):
    resultado = almacen.recuperar("python django", limite=1)

    assert resultado[0].fuente == "cv.pdf"


def test_filtra_por_tipo_de_conocimiento(almacen):
    resultado = almacen.recuperar("python", limite=5, tipo=TipoConocimiento.EMPRESA)

    assert [fragmento.fuente for fragmento in resultado] == ["guia.md"]


def test_reindexar_no_duplica_fragmentos(almacen):
    almacen.indexar([FragmentoConocimiento("Proyecto en Python con Django", "cv.pdf", TipoConocimiento.CANDIDATO)])

    assert len(almacen.recuperar("python", limite=10)) == 2


class ModeloFalso:
    def __init__(self) -> None:
        self.textos_recibidos: list[str] = []

    def encode(self, sentences, normalize_embeddings):
        self.textos_recibidos.extend(sentences)
        return [[1.0, 0.0] for _ in sentences]


def test_e5_anade_los_prefijos_que_espera_el_modelo():
    modelo = ModeloFalso()
    generador = GeneradorEmbeddingsE5(modelo)

    generador.embeber_documentos(["CV"])
    generador.embeber_consulta("python")

    assert modelo.textos_recibidos == ["passage: CV", "query: python"]


def test_cuenta_los_fragmentos_indexados(almacen):
    assert almacen.cantidad_fragmentos() == 2


def test_filtra_por_tipo_y_por_documento_de_origen(almacen):
    almacen.indexar([FragmentoConocimiento("Apps Android con Kotlin y Python", "cv_android.pdf", TipoConocimiento.CANDIDATO)])

    resultado = almacen.recuperar("python", limite=5, tipo=TipoConocimiento.CANDIDATO, fuente="cv_android.pdf")

    assert [fragmento.fuente for fragmento in resultado] == ["cv_android.pdf"]
