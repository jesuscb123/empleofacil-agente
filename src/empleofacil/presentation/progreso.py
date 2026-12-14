"""Traduce los eventos del agente en líneas de progreso legibles para el candidato."""

from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

LONGITUD_MAXIMA_RESULTADO = 120
LONGITUD_MAXIMA_TEXTO_SUBAGENTE = 80
SANGRIA_ORQUESTADOR = "  · "
SANGRIA_SUBAGENTE = "    ↳ "
AVISO_RESPUESTA_CORTADA = "⚠️  respuesta cortada por el límite de tokens (sube OPENROUTER_MAX_TOKENS en .env)"


def describir_mensaje(mensaje: BaseMessage, es_subagente: bool) -> Iterator[str]:
    """Devuelve cero o más líneas de progreso para un mensaje del agente."""
    sangria = SANGRIA_SUBAGENTE if es_subagente else SANGRIA_ORQUESTADOR
    if isinstance(mensaje, AIMessage):
        lineas = _describir_mensaje_del_modelo(mensaje, es_subagente)
    elif isinstance(mensaje, ToolMessage):
        lineas = [_describir_resultado_herramienta(mensaje)]
    else:
        lineas = []
    for linea in lineas:
        yield f"{sangria}{linea}"


def _describir_mensaje_del_modelo(mensaje: AIMessage, es_subagente: bool) -> Iterator[str]:
    if mensaje.response_metadata.get("finish_reason") == "length":
        yield AVISO_RESPUESTA_CORTADA
    for llamada in mensaje.tool_calls:
        yield _describir_llamada_herramienta(llamada)
    # El texto final de un subagente es lo único que recibe el orquestador: conviene ver que no llega vacío.
    if es_subagente and not mensaje.tool_calls:
        texto = mensaje.text.strip()
        yield f"💬 {len(texto)} caracteres: {texto[:LONGITUD_MAXIMA_TEXTO_SUBAGENTE]!r}"


def _describir_llamada_herramienta(llamada: dict) -> str:
    argumentos = ", ".join(f"{nombre}={valor!r}" for nombre, valor in llamada["args"].items())
    return f"🔧 {llamada['name']}({argumentos[:LONGITUD_MAXIMA_RESULTADO]})"


def _describir_resultado_herramienta(mensaje: ToolMessage) -> str:
    resumen = str(mensaje.content).replace("\n", " ")[:LONGITUD_MAXIMA_RESULTADO]
    return f"✅ {mensaje.name}: {resumen}"
