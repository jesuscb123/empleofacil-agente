"""Conversación con el agente, independiente de la interfaz (terminal o Gradio).

Traduce la ejecución del grafo de LangGraph en eventos sencillos que la capa de presentación
solo tiene que mostrar: mensajes intermedios, respuesta final y aprobaciones pendientes.
"""

from dataclasses import dataclass
from typing import Any, Iterator

from langchain_core.messages import AIMessage, BaseMessage
from langgraph.types import Command


@dataclass(frozen=True)
class EventoMensaje:
    """Mensaje intermedio del orquestador o de un subagente (llamadas y resultados de herramientas)."""

    mensaje: BaseMessage
    es_subagente: bool


@dataclass(frozen=True)
class EventoRespuesta:
    texto: str


@dataclass(frozen=True)
class EventoAprobacionPendiente:
    """El agente quiere ejecutar acciones que el candidato debe aprobar (crear el borrador)."""

    acciones: list[dict]


EventoConversacion = EventoMensaje | EventoRespuesta | EventoAprobacionPendiente


def extraer_mensajes(actualizacion: dict) -> list[BaseMessage]:
    mensajes: list[BaseMessage] = []
    for datos_nodo in actualizacion.values():
        if not isinstance(datos_nodo, dict):
            continue
        contenido = datos_nodo.get("messages", [])
        # Algunos nodos envuelven la lista en un objeto con atributo "value".
        mensajes.extend(getattr(contenido, "value", contenido))
    return mensajes


class ConversacionCandidatura:
    def __init__(self, agente: Any, id_sesion: str, callbacks: list, pasos_maximos: int) -> None:
        self._agente = agente
        self.id_sesion = id_sesion
        self._configuracion = {
            "configurable": {"thread_id": id_sesion},
            "recursion_limit": pasos_maximos,
            "callbacks": callbacks,
        }

    def enviar(self, mensaje: str) -> Iterator[EventoConversacion]:
        yield from self._ejecutar({"messages": [{"role": "user", "content": mensaje}]})

    def resolver_aprobacion(self, decisiones: list[dict]) -> Iterator[EventoConversacion]:
        yield from self._ejecutar(Command(resume={"decisions": decisiones}))

    def _ejecutar(self, entrada: Any) -> Iterator[EventoConversacion]:
        respuesta_final = ""
        for espacio, actualizacion in self._agente.stream(
            entrada, self._configuracion, stream_mode="updates", subgraphs=True
        ):
            es_subagente = bool(espacio)
            for mensaje in extraer_mensajes(actualizacion):
                yield EventoMensaje(mensaje, es_subagente)
                if not es_subagente and isinstance(mensaje, AIMessage) and mensaje.text.strip():
                    respuesta_final = mensaje.text

        interrupciones = self._agente.get_state(self._configuracion).interrupts
        if interrupciones:
            yield EventoAprobacionPendiente(interrupciones[0].value["action_requests"])
        else:
            yield EventoRespuesta(respuesta_final)
