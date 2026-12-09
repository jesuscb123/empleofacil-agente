"""Traduce los eventos del agente en líneas de progreso legibles para el candidato."""

from typing import Iterator

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage

LONGITUD_MAXIMA_RESULTADO = 120


def extraer_mensajes(actualizacion: dict) -> list[BaseMessage]:
    mensajes: list[BaseMessage] = []
    for datos_nodo in actualizacion.values():
        if not isinstance(datos_nodo, dict):
            continue
        contenido = datos_nodo.get("messages", [])
        # Algunos nodos envuelven la lista en un objeto con atributo "value".
        mensajes.extend(getattr(contenido, "value", contenido))
    return mensajes


def describir_mensaje(mensaje: BaseMessage, es_subagente: bool) -> Iterator[str]:
    sangria = "    ↳ " if es_subagente else "  · "
    if isinstance(mensaje, AIMessage):
        if mensaje.response_metadata.get("finish_reason") == "length":
            yield (f"{sangria}⚠️  respuesta cortada por el límite de tokens "
                   "(sube OPENROUTER_MAX_TOKENS en .env)")
        for llamada in mensaje.tool_calls:
            argumentos = ", ".join(f"{k}={v!r}" for k, v in llamada["args"].items())
            yield f"{sangria}🔧 {llamada['name']}({argumentos[:LONGITUD_MAXIMA_RESULTADO]})"
        if es_subagente and not mensaje.tool_calls:
            texto = mensaje.text.strip()
            yield f"{sangria}💬 {len(texto)} caracteres: {texto[:80]!r}"
    elif isinstance(mensaje, ToolMessage):
        resumen = str(mensaje.content).replace("\n", " ")[:LONGITUD_MAXIMA_RESULTADO]
        yield f"{sangria}✅ {mensaje.name}: {resumen}"
