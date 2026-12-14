"""Interfaces (puertos) que la capa de aplicación usa sin conocer su implementación.

Un puerto dice QUÉ se puede pedir (buscar ofertas, crear un borrador...), nunca CÓMO se hace.
Así, por ejemplo, el servicio de contactos sabe que hay "un buscador de contactos", pero no
sabe si detrás está Hunter.io, otra API o un sustituto vacío.
"""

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

# --- Ofertas y contactos ---------------------------------------------------------


class RepositorioOfertas(Protocol):
    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        """Lanza ErrorFuenteOfertas si la fuente externa falla."""
        ...


class BuscadorContactoEmpresa(Protocol):
    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        """Devuelve solo buzones genéricos; lanza ErrorBusquedaContacto si la fuente falla."""
        ...


# --- Base de conocimiento (RAG) ------------------------------------------------------


class CargadorDocumentos(Protocol):
    def cargar(self, ruta: Path, tipo: TipoConocimiento) -> Documento: ...


class Troceador(Protocol):
    def trocear(self, documento: Documento) -> list[FragmentoConocimiento]: ...


class IndexadorFragmentos(Protocol):
    def indexar(self, fragmentos: list[FragmentoConocimiento]) -> None: ...


class RecuperadorConocimiento(Protocol):
    def recuperar(
        self,
        consulta: str,
        limite: int = 5,
        tipo: TipoConocimiento | None = None,
        fuente: str | None = None,
    ) -> list[FragmentoConocimiento]:
        """`fuente` limita la búsqueda a un documento concreto (p. ej. uno de los CV)."""
        ...


class GeneradorEmbeddings(Protocol):
    """Convierte textos en vectores numéricos para poder compararlos por significado."""

    def embeber_documentos(self, textos: list[str]) -> list[list[float]]: ...

    def embeber_consulta(self, texto: str) -> list[float]: ...


# --- Correo ----------------------------------------------------------------------------


class ServicioBorradores(Protocol):
    def crear_borrador(
        self, carta: CartaPresentacion, ruta_cv: Path, destinatario: str | None
    ) -> BorradorCreado:
        """Lanza ErrorCreacionBorrador si el servicio de correo falla."""
        ...


# --- Gasto ---------------------------------------------------------------------------------


class MedidorGasto(Protocol):
    def gasto_desde_inicio(self) -> float:
        """Dólares gastados en el modelo de lenguaje desde que se creó el medidor."""
        ...
