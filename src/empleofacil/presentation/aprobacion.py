"""Decisión humana antes de la acción autónoma: el candidato aprueba o rechaza cada borrador."""

from typing import Callable

RESPUESTAS_AFIRMATIVAS = {"s", "si", "sí", "y", "yes"}


def describir_borrador(argumentos: dict) -> str:
    return (
        f"\n📧 Borrador para la oferta {argumentos.get('identificador_oferta')}\n"
        f"Asunto: {argumentos.get('asunto')}\n"
        f"{'-' * 60}\n{argumentos.get('cuerpo')}\n{'-' * 60}"
    )


def decision_aprobar() -> dict:
    return {"type": "approve"}


def decision_rechazar(motivo: str) -> dict:
    return {"type": "reject", "message": motivo.strip() or "El candidato no aprueba la carta."}


def decidir_acciones(
    acciones: list[dict], preguntar: Callable[[str], str], mostrar: Callable[[str], None] = print
) -> list[dict]:
    """Pregunta al candidato por cada acción pendiente (versión de terminal).

    `preguntar` y `mostrar` se inyectan para poder probarlo sin teclado.
    """
    decisiones = []
    for accion in acciones:
        mostrar(describir_borrador(accion["args"]))
        respuesta = preguntar("¿Creo este borrador en Gmail? (s/n): ").strip().lower()
        if respuesta in RESPUESTAS_AFIRMATIVAS:
            decisiones.append(decision_aprobar())
        else:
            decisiones.append(decision_rechazar(preguntar("¿Qué quieres cambiar de la carta? ")))
    return decisiones
