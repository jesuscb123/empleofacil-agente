"""Mensajes que ve el candidato cuando el agente tiene que pararse a mitad de un turno.

La interfaz solo conoce los errores del dominio: no sabe nada de OpenAI ni de LangGraph.
"""

from empleofacil.domain.errores import (
    DemasiadosPasosError,
    ErrorTurnoAgente,
    LimitePeticionesError,
    ModeloSinRespuestaError,
    PresupuestoAgotadoError,
)

MENSAJES_POR_ERROR: dict[type[ErrorTurnoAgente], str] = {
    PresupuestoAgotadoError: "🛑 Se ha alcanzado el límite de gasto de la demo.",
    DemasiadosPasosError: "⚠️ El agente ha dado demasiados pasos en este turno y se ha detenido.",
    ModeloSinRespuestaError: "⏳ El modelo no ha respondido a tiempo. Inténtalo de nuevo.",
    LimitePeticionesError: "⏳ Demasiadas peticiones al modelo. Espera un momento.",
}
MENSAJE_ERROR_GENERICO = "⚠️ El agente se ha detenido"


def describir_error_turno(error: ErrorTurnoAgente) -> str:
    for tipo_error, mensaje in MENSAJES_POR_ERROR.items():
        if isinstance(error, tipo_error):
            return mensaje
    return f"{MENSAJE_ERROR_GENERICO}: {error}"


def describir_error_inesperado(error: Exception) -> str:
    """Incluye el tipo de error para que se pueda saber qué ha fallado sin mirar los registros."""
    return f"❌ Error inesperado ({type(error).__name__}): {error}"
