"""Entidades del dominio. No dependen de ningún framework ni servicio externo."""

from dataclasses import dataclass
from enum import Enum


class TipoConocimiento(str, Enum):
    """Origen de un documento, para poder filtrar al recuperar."""

    CANDIDATO = "candidato"  # CV y proyectos del candidato
    EMPRESA = "empresa"  # Guía de cartas y documentación de EmpleoFácil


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
class Documento:
    texto: str
    fuente: str
    tipo: TipoConocimiento


@dataclass(frozen=True)
class FragmentoConocimiento:
    """Trozo de texto indexado o recuperado por RAG."""

    texto: str
    fuente: str
    tipo: TipoConocimiento


@dataclass(frozen=True)
class CartaPresentacion:
    oferta: OfertaEmpleo
    asunto: str
    cuerpo: str


@dataclass(frozen=True)
class BorradorCreado:
    identificador: str
    destinatario: str
