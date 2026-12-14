from pathlib import Path

from empleofacil.application.indexacion import ServicioIndexacion
from empleofacil.domain.modelos import Documento, FragmentoConocimiento, TipoConocimiento


class CargadorFalso:
    def cargar(self, ruta: Path, tipo: TipoConocimiento) -> Documento:
        return Documento(texto=f"contenido de {ruta.name}", fuente=ruta.name, tipo=tipo)


class TroceadorEnDos:
    def trocear(self, documento: Documento) -> list[FragmentoConocimiento]:
        return [
            FragmentoConocimiento(texto=f"{documento.texto} #{numero}", fuente=documento.fuente, tipo=documento.tipo)
            for numero in (1, 2)
        ]


class IndexadorEspia:
    def __init__(self) -> None:
        self.llamadas: list[list[FragmentoConocimiento]] = []

    def indexar(self, fragmentos: list[FragmentoConocimiento]) -> None:
        self.llamadas.append(fragmentos)


def test_indexa_todos_los_fragmentos_de_todos_los_documentos():
    indexador = IndexadorEspia()
    servicio = ServicioIndexacion(CargadorFalso(), TroceadorEnDos(), indexador)

    resultado = servicio.indexar([Path("cv.pdf"), Path("proyectos.md")], TipoConocimiento.CANDIDATO)

    assert (resultado.documentos, resultado.fragmentos) == (2, 4)
    assert len(indexador.llamadas) == 1
    assert {fragmento.fuente for fragmento in indexador.llamadas[0]} == {"cv.pdf", "proyectos.md"}
    assert all(fragmento.tipo is TipoConocimiento.CANDIDATO for fragmento in indexador.llamadas[0])


def test_no_llama_al_indexador_si_no_hay_documentos():
    indexador = IndexadorEspia()
    servicio = ServicioIndexacion(CargadorFalso(), TroceadorEnDos(), indexador)

    resultado = servicio.indexar([], TipoConocimiento.EMPRESA)

    assert resultado.fragmentos == 0
    assert indexador.llamadas == []
