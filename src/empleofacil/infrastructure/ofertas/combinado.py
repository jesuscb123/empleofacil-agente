"""Une varias fuentes de ofertas en una sola, transparente para el agente."""

from empleofacil.domain.modelos import OfertaEmpleo
from empleofacil.domain.puertos import RepositorioOfertas


class RepositorioOfertasCombinado:
    def __init__(self, fuentes: list[RepositorioOfertas]) -> None:
        self._fuentes = fuentes

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        ofertas: list[OfertaEmpleo] = []
        for fuente in self._fuentes:
            ofertas.extend(fuente.buscar(consulta, ubicacion))
        return ofertas
