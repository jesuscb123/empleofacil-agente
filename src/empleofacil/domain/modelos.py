"""Entidades del dominio. No dependen de ningún framework ni servicio externo."""

from dataclasses import dataclass
from enum import Enum

# Lo usan las fuentes que no publican el nombre de la empresa (p. ej. Adzuna).
EMPRESA_NO_INDICADA = "Empresa no indicada"


class TipoConocimiento(str, Enum):
    """Origen de un documento, para poder filtrar al recuperar."""

    CANDIDATO = "candidato"  # CV y proyectos del candidato
    EMPRESA = "empresa"  # Guía de cartas y documentación de EmpleoFácil


@dataclass(frozen=True)
class OfertaEmpleo:
    """Oferta de trabajo tal y como la muestra el agente al candidato."""

    identificador: str
    titulo: str
    empresa: str
    ubicacion: str
    descripcion: str
    url: str
    correo_contacto: str | None = None


@dataclass(frozen=True)
class ContactoEmpresa:
    """Buzón genérico de una empresa (rrhh@, empleo@...), nunca el de una persona concreta."""

    correo: str
    departamento: str | None = None
    confianza: int = 0  # 0-100, según la fuente


@dataclass(frozen=True)
class Documento:
    """Archivo ya leído (CV, guía de cartas...) antes de partirlo en fragmentos."""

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
    """Carta adaptada a una oferta concreta, lista para ir en el borrador de correo."""

    oferta: OfertaEmpleo
    asunto: str
    cuerpo: str


@dataclass(frozen=True)
class BorradorCreado:
    """Resultado de guardar la candidatura como borrador en el correo del candidato."""

    identificador: str
    destinatario: str | None  # None: el candidato lo completará en Gmail.
