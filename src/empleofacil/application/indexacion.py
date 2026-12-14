"""Caso de uso: guardar documentos (CV, guía de cartas) en la base de conocimiento del agente."""

from dataclasses import dataclass
from pathlib import Path

from empleofacil.domain.modelos import FragmentoConocimiento, TipoConocimiento
from empleofacil.domain.puertos import (
    CargadorDocumentos,
    IndexadorFragmentos,
    Troceador,
)


@dataclass(frozen=True)
class ResultadoIndexacion:
    documentos: int
    fragmentos: int


class ServicioIndexacion:
    """Lee cada documento, lo parte en trozos y guarda los trozos para buscarlos después."""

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
        fragmentos = self._trocear_documentos(rutas, tipo)
        if fragmentos:
            self._indexador.indexar(fragmentos)
        return ResultadoIndexacion(documentos=len(rutas), fragmentos=len(fragmentos))

    def _trocear_documentos(self, rutas: list[Path], tipo: TipoConocimiento) -> list[FragmentoConocimiento]:
        fragmentos: list[FragmentoConocimiento] = []
        for ruta in rutas:
            documento = self._cargador.cargar(ruta, tipo)
            fragmentos.extend(self._troceador.trocear(documento))
        return fragmentos
