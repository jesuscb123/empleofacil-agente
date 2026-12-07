"""Interfaces (puertos) que la capa de aplicación usa sin conocer su implementación."""

from typing import Protocol

from empleofacil.domain.modelos import (
    BorradorCreado,
    CartaPresentacion,
    FragmentoConocimiento,
    OfertaEmpleo,
)


class RepositorioOfertas(Protocol):
    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]: ...


class RecuperadorConocimiento(Protocol):
    def recuperar(self, consulta: str, limite: int = 5) -> list[FragmentoConocimiento]: ...


class ServicioBorradores(Protocol):
    def crear_borrador(
        self, carta: CartaPresentacion, ruta_cv: str, destinatario: str
    ) -> BorradorCreado: ...
