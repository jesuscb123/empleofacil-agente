"""Ofertas reales primero; el catálogo de ejemplo solo cuando la fuente real no da nada."""

import logging

from empleofacil.domain.errores import ErrorFuenteOfertas
from empleofacil.domain.modelos import OfertaEmpleo
from empleofacil.domain.puertos import RepositorioOfertas

registro_eventos = logging.getLogger(__name__)


class RepositorioOfertasConRespaldo:
    """Combina dos repositorios cualesquiera: no sabe cuál es Adzuna ni cuál el catálogo."""

    def __init__(self, principal: RepositorioOfertas, respaldo: RepositorioOfertas) -> None:
        self._principal = principal
        self._respaldo = respaldo

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        ofertas = self._buscar_en_principal(consulta, ubicacion)
        if ofertas:
            return ofertas
        registro_eventos.warning("La fuente principal no tiene ofertas para %r: se usan las de ejemplo.", consulta)
        return self._respaldo.buscar(consulta, ubicacion)

    def _buscar_en_principal(self, consulta: str, ubicacion: str | None) -> list[OfertaEmpleo]:
        """Si la fuente principal falla, se trata como si no hubiera encontrado nada."""
        try:
            return self._principal.buscar(consulta, ubicacion)
        except ErrorFuenteOfertas as error:
            registro_eventos.warning("%s Se usan las ofertas de ejemplo.", error)
            return []
