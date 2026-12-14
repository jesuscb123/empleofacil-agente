"""Entidades del dominio. No dependen de ningún framework ni servicio externo."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

# Cada CV se centra en un perfil distinto (backend, móvil, datos...); más serían difíciles de comparar.
MAXIMO_CURRICULUMS = 3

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


# --- Selección del CV más adecuado para cada oferta ------------------------------------------


@dataclass(frozen=True)
class Curriculum:
    """Uno de los CV que ha subido el candidato, con su texto ya extraído."""

    identificador: str  # "cv-1", "cv-2"...: lo que el agente usa para referirse a él.
    ruta: Path
    texto: str

    @property
    def nombre(self) -> str:
        return self.ruta.name


@dataclass(frozen=True)
class ValoracionCurriculum:
    """Cuánto encaja un CV con una oferta y qué habilidades pedidas cubre."""

    identificador_cv: str
    puntuacion: int  # 0-10
    habilidades_coincidentes: tuple[str, ...] = ()


class MetodoEleccionCurriculum(str, Enum):
    """Quién ha decidido el CV: queda en la explicación y en las trazas."""

    UNICO = "único CV disponible"
    JUEZ_LLM = "modelo de lenguaje"
    RESPALDO = "respaldo: primer CV"
    CANDIDATO = "elegido por el candidato"


@dataclass(frozen=True)
class EleccionCurriculum:
    """CV elegido para una oferta y por qué."""

    identificador_oferta: str
    curriculum: Curriculum
    motivo: str
    metodo: MetodoEleccionCurriculum
    valoraciones: tuple[ValoracionCurriculum, ...] = ()


@dataclass(frozen=True)
class VeredictoJuezCurriculum:
    """Lo que responde el juez (un modelo de lenguaje) al comparar los CV con una oferta."""

    identificador_cv_elegido: str
    motivo: str
    valoraciones: tuple[ValoracionCurriculum, ...]
