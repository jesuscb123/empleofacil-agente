"""Une varias fuentes de ofertas en una sola, transparente para el agente."""

import logging

from empleofacil.domain.modelos import OfertaEmpleo
from empleofacil.domain.puertos import ErrorFuenteOfertas, RepositorioOfertas

registro_eventos = logging.getLogger(__name__)


class RepositorioOfertasCombinado:
    """Si una fuente falla, se sigue con las demás en vez de dejar al candidato sin ofertas."""

    def __init__(self, fuentes: list[RepositorioOfertas]) -> None:
        self._fuentes = fuentes

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        ofertas: list[OfertaEmpleo] = []
        for fuente in self._fuentes:
            try:
                ofertas.extend(fuente.buscar(consulta, ubicacion))
            except ErrorFuenteOfertas as error:
                registro_eventos.warning("%s", error)
        return ofertas
