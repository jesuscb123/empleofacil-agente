"""Decisión humana antes de la acción autónoma: el candidato aprueba o rechaza cada borrador."""

from dataclasses import dataclass
from typing import Callable

from empleofacil.domain.modelos import Curriculum

RESPUESTAS_AFIRMATIVAS = {"s", "si", "sí", "y", "yes"}
MOTIVO_RECHAZO_POR_DEFECTO = "El candidato no aprueba la carta."
SEPARADOR = "-" * 60


@dataclass(frozen=True)
class DatosBorrador:
    """Lo que el candidato necesita ver de una acción pendiente para decidir."""

    identificador_oferta: str | None
    asunto: str | None
    cuerpo: str | None
    identificador_cv: str | None = None

    @classmethod
    def desde_accion(cls, accion: dict) -> "DatosBorrador":
        """La acción llega del agente con los argumentos de la herramienta en "args"."""
        argumentos = accion.get("args", {})
        return cls(
            identificador_oferta=argumentos.get("identificador_oferta"),
            asunto=argumentos.get("asunto"),
            cuerpo=argumentos.get("cuerpo"),
            identificador_cv=argumentos.get("identificador_cv"),
        )


def describir_borrador(borrador: DatosBorrador) -> str:
    """Versión de texto plano para la terminal."""
    return (
        f"\n📧 Borrador para la oferta {borrador.identificador_oferta}\n"
        f"CV adjunto: {borrador.identificador_cv}\n"
        f"Asunto: {borrador.asunto}\n"
        f"{SEPARADOR}\n{borrador.cuerpo}\n{SEPARADOR}"
    )


def decision_aprobar() -> dict:
    return {"type": "approve"}


def decision_rechazar(motivo: str) -> dict:
    return {"type": "reject", "message": motivo.strip() or MOTIVO_RECHAZO_POR_DEFECTO}


def decision_cambiar_curriculum(curriculum: Curriculum) -> dict:
    """Cambiar el CV obliga a rehacer la carta: si no, el texto y el adjunto no coincidirían."""
    return decision_rechazar(
        f"Prefiero usar el CV {curriculum.identificador} ({curriculum.nombre}) para esta oferta. "
        f"Llama a elegir_cv con identificador_cv_candidato={curriculum.identificador} y rehaz la "
        "carta basándote solo en ese CV."
    )


def es_respuesta_afirmativa(respuesta: str) -> bool:
    return respuesta.strip().lower() in RESPUESTAS_AFIRMATIVAS


def decidir_acciones(
    acciones: list[dict], preguntar: Callable[[str], str], mostrar: Callable[[str], None] = print
) -> list[dict]:
    """Pregunta al candidato por cada acción pendiente (versión de terminal).

    `preguntar` y `mostrar` se inyectan para poder probarlo sin teclado.
    """
    return [decidir_accion(accion, preguntar, mostrar) for accion in acciones]


def decidir_accion(accion: dict, preguntar: Callable[[str], str], mostrar: Callable[[str], None]) -> dict:
    mostrar(describir_borrador(DatosBorrador.desde_accion(accion)))
    if es_respuesta_afirmativa(preguntar("¿Creo este borrador en Gmail? (s/n): ")):
        return decision_aprobar()
    return decision_rechazar(preguntar("¿Qué quieres cambiar de la carta? "))
