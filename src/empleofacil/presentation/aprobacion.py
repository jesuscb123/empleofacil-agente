"""Decisión humana antes de la acción autónoma: el candidato aprueba o rechaza cada borrador."""

from typing import Callable

RESPUESTAS_AFIRMATIVAS = {"s", "si", "sí", "y", "yes"}


def describir_borrador(argumentos: dict) -> str:
    return (
        f"\n📧 Borrador para la oferta {argumentos.get('identificador_oferta')}\n"
        f"Asunto: {argumentos.get('asunto')}\n"
        f"{'-' * 60}\n{argumentos.get('cuerpo')}\n{'-' * 60}"
    )


def decidir_acciones(
    solicitud: dict, preguntar: Callable[[str], str], mostrar: Callable[[str], None] = print
) -> dict:
    """Convierte una interrupción del agente en las decisiones del candidato.

    `preguntar` y `mostrar` se inyectan para poder usar la terminal, Gradio o un test.
    """
    decisiones = []
    for accion in solicitud["action_requests"]:
        mostrar(describir_borrador(accion["args"]))
        respuesta = preguntar("¿Creo este borrador en Gmail? (s/n): ").strip().lower()
        if respuesta in RESPUESTAS_AFIRMATIVAS:
            decisiones.append({"type": "approve"})
        else:
            motivo = preguntar("¿Qué quieres cambiar de la carta? ").strip()
            decisiones.append(
                {"type": "reject", "message": motivo or "El candidato no aprueba la carta."}
            )
    return {"decisions": decisiones}
