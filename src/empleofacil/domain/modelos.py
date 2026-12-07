"""Entidades del dominio. No dependen de ningún framework ni servicio externo."""

from dataclasses import dataclass


@dataclass(frozen=True)
class OfertaEmpleo:
    identificador: str
    titulo: str
    empresa: str
    ubicacion: str
    descripcion: str
    url: str
    correo_contacto: str | None = None


@dataclass(frozen=True)
class FragmentoConocimiento:
    """Trozo de texto recuperado por RAG (CV, proyectos, guía de cartas u ofertas)."""

    texto: str
    fuente: str


@dataclass(frozen=True)
class CartaPresentacion:
    oferta: OfertaEmpleo
    asunto: str
    cuerpo: str


@dataclass(frozen=True)
class BorradorCreado:
    identificador: str
    destinatario: str
