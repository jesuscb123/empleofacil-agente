"""Conversación con el agente, independiente de la interfaz (terminal o Gradio).

Traduce la ejecución del grafo de LangGraph en eventos sencillos que la capa de presentación
solo tiene que mostrar: mensajes intermedios, respuesta final y aprobaciones pendientes.
También convierte los fallos técnicos en errores del dominio, para que la interfaz no tenga
que conocer las librerías que hay debajo.
"""

from dataclasses import dataclass
from typing import Any, Callable, Iterator

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from empleofacil.application.puertos import AgenteConversacional
from empleofacil.domain.errores import DemasiadosPasosError, ErrorEmpleoFacil


@dataclass(frozen=True)
class EventoMensaje:
    """Mensaje intermedio del orquestador o de un subagente (llamadas y resultados de herramientas)."""

    mensaje: BaseMessage
    es_subagente: bool


@dataclass(frozen=True)
class EventoRespuesta:
    """Respuesta final del agente en este turno."""

    texto: str


@dataclass(frozen=True)
class EventoAprobacionPendiente:
    """El agente quiere ejecutar acciones que el candidato debe aprobar (crear el borrador)."""

    acciones: list[dict]


EventoConversacion = EventoMensaje | EventoRespuesta | EventoAprobacionPendiente

# Recibe un error técnico (p. ej. de la librería de OpenAI) y devuelve el error del dominio
# equivalente, o el mismo error si no sabe traducirlo. Lo aporta la capa de infraestructura.
TraductorErrores = Callable[[Exception], Exception]


def sin_traduccion(error: Exception) -> Exception:
    return error


def extraer_mensajes(actualizacion: dict) -> list[BaseMessage]:
    """Saca los mensajes nuevos de una actualización del grafo (un diccionario por nodo)."""
    mensajes: list[BaseMessage] = []
    for datos_nodo in actualizacion.values():
        if not isinstance(datos_nodo, dict):
            continue
        contenido = datos_nodo.get("messages", [])
        # Algunos nodos envuelven la lista en un objeto con atributo "value".
        mensajes.extend(getattr(contenido, "value", contenido))
    return mensajes


def es_respuesta_del_orquestador(evento: EventoMensaje) -> bool:
    """Texto que el orquestador dirige al candidato (no una llamada a herramienta ni un subagente)."""
    mensaje = evento.mensaje
    return not evento.es_subagente and isinstance(mensaje, AIMessage) and bool(mensaje.text.strip())


class ConversacionCandidatura:
    """Una conversación con memoria: el agente recuerda los turnos anteriores de la misma sesión."""

    def __init__(
        self,
        agente: AgenteConversacional,
        id_sesion: str,
        callbacks: list[BaseCallbackHandler],
        pasos_maximos: int,
        traducir_error: TraductorErrores = sin_traduccion,
    ) -> None:
        self._agente = agente
        self.id_sesion = id_sesion
        self._pasos_maximos = pasos_maximos
        self._traducir_error = traducir_error
        self._configuracion = {
            "configurable": {"thread_id": id_sesion},
            "recursion_limit": pasos_maximos,
            "callbacks": callbacks,
        }

    def enviar(self, mensaje: str) -> Iterator[EventoConversacion]:
        yield from self._ejecutar_traduciendo_errores({"messages": [{"role": "user", "content": mensaje}]})

    def resolver_aprobacion(self, decisiones: list[dict]) -> Iterator[EventoConversacion]:
        yield from self._ejecutar_traduciendo_errores(Command(resume={"decisions": decisiones}))

    def _ejecutar_traduciendo_errores(self, entrada: Any) -> Iterator[EventoConversacion]:
        try:
            yield from self._ejecutar(entrada)
        except ErrorEmpleoFacil:
            raise  # Ya es un error conocido (p. ej. presupuesto agotado).
        except GraphRecursionError as error:
            raise DemasiadosPasosError(self._pasos_maximos) from error
        except Exception as error:
            traducido = self._traducir_error(error)
            if traducido is error:
                raise
            raise traducido from error

    def _ejecutar(self, entrada: Any) -> Iterator[EventoConversacion]:
        respuesta_final = ""
        for evento in self._transmitir_mensajes(entrada):
            yield evento
            if es_respuesta_del_orquestador(evento):
                respuesta_final = evento.mensaje.text
        yield self._evento_de_cierre(respuesta_final)

    def _transmitir_mensajes(self, entrada: Any) -> Iterator[EventoMensaje]:
        """Va entregando los mensajes a medida que el agente (y sus subagentes) los producen."""
        for espacio_nombres, actualizacion in self._agente.stream(
            entrada, self._configuracion, stream_mode="updates", subgraphs=True
        ):
            es_subagente = bool(espacio_nombres)  # Vacío = orquestador; con nombre = subagente.
            for mensaje in extraer_mensajes(actualizacion):
                yield EventoMensaje(mensaje, es_subagente)

    def _evento_de_cierre(self, respuesta_final: str) -> EventoConversacion:
        """Si el agente se ha parado esperando una aprobación, se avisa; si no, se da la respuesta."""
        interrupciones = self._agente.get_state(self._configuracion).interrupts
        if interrupciones:
            return EventoAprobacionPendiente(interrupciones[0].value["action_requests"])
        return EventoRespuesta(respuesta_final)
