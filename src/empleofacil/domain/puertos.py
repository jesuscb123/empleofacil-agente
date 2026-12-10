"""Interfaces (puertos) que la capa de aplicación usa sin conocer su implementación."""

from pathlib import Path
from typing import Protocol

from empleofacil.domain.modelos import (
    BorradorCreado,
    CartaPresentacion,
    ContactoEmpresa,
    Documento,
    FragmentoConocimiento,
    OfertaEmpleo,
    TipoConocimiento,
)


class ErrorFuenteOfertas(Exception):
    """Una fuente de ofertas externa no ha respondido correctamente."""


class RepositorioOfertas(Protocol):
    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]: ...


class ErrorBusquedaContacto(Exception):
    """La fuente de contactos no ha podido responder (clave inválida, cuota agotada, red...)."""


class BuscadorContactoEmpresa(Protocol):
    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        """Devuelve solo buzones genéricos; lanza ErrorBusquedaContacto si la fuente falla."""
        ...


class CargadorDocumentos(Protocol):
    def cargar(self, ruta: Path, tipo: TipoConocimiento) -> Documento: ...


class Troceador(Protocol):
    def trocear(self, documento: Documento) -> list[FragmentoConocimiento]: ...


class IndexadorFragmentos(Protocol):
    def indexar(self, fragmentos: list[FragmentoConocimiento]) -> None: ...


class RecuperadorConocimiento(Protocol):
    def recuperar(
        self, consulta: str, limite: int = 5, tipo: TipoConocimiento | None = None
    ) -> list[FragmentoConocimiento]: ...


class GeneradorEmbeddings(Protocol):
    def embeber_documentos(self, textos: list[str]) -> list[list[float]]: ...

    def embeber_consulta(self, texto: str) -> list[float]: ...


class ServicioBorradores(Protocol):
    def crear_borrador(
        self, carta: CartaPresentacion, ruta_cv: Path, destinatario: str | None
    ) -> BorradorCreado: ...
