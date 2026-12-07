"""Caso de uso: indexar documentos en la base de conocimiento del agente."""

from dataclasses import dataclass
from pathlib import Path

from empleofacil.domain.modelos import TipoConocimiento
from empleofacil.domain.puertos import CargadorDocumentos, IndexadorFragmentos, Troceador


@dataclass(frozen=True)
class ResultadoIndexacion:
    documentos: int
    fragmentos: int


class ServicioIndexacion:
    def __init__(
        self,
        cargador: CargadorDocumentos,
        troceador: Troceador,
        indexador: IndexadorFragmentos,
    ) -> None:
        self._cargador = cargador
        self._troceador = troceador
        self._indexador = indexador

    def indexar(self, rutas: list[Path], tipo: TipoConocimiento) -> ResultadoIndexacion:
        fragmentos = []
        for ruta in rutas:
            documento = self._cargador.cargar(ruta, tipo)
            fragmentos.extend(self._troceador.trocear(documento))

        if fragmentos:
            self._indexador.indexar(fragmentos)

        return ResultadoIndexacion(documentos=len(rutas), fragmentos=len(fragmentos))
