"""Pruebas unitarias de ConversacionCandidatura con un agente simulado (sin LangGraph real)."""

from dataclasses import dataclass, field

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from empleofacil.application.conversacion import (
    ConversacionCandidatura,
    EventoAprobacionPendiente,
    EventoMensaje,
    EventoRespuesta,
)
from empleofacil.domain.errores import (
    DemasiadosPasosError,
    ModeloSinRespuestaError,
    PresupuestoAgotadoError,
)


@dataclass
class Interrupcion:
    value: dict


@dataclass
class EstadoAgente:
    interrupts: list = field(default_factory=list)


class AgenteSimulado:
    """Devuelve las actualizaciones que se le indiquen y apunta con qué se le ha llamado."""

    def __init__(self, actualizaciones=None, interrupciones=None, error: Exception | None = None) -> None:
        self._actualizaciones = actualizaciones or []
        self._interrupciones = interrupciones or []
        self._error = error
        self.entradas: list = []
        self.configuraciones: list[dict] = []

    def stream(self, entrada, configuracion, **opciones):
        self.entradas.append(entrada)
        self.configuraciones.append(configuracion)
        yield from self._actualizaciones
        if self._error:
            raise self._error

    def get_state(self, configuracion):
        return EstadoAgente(self._interrupciones)


def actualizacion_orquestador(*mensajes):
    return ((), {"model": {"messages": list(mensajes)}})


def actualizacion_subagente(*mensajes):
    return (("redactor:1",), {"model": {"messages": list(mensajes)}})


def crear_conversacion(agente, traducir_error=None) -> ConversacionCandidatura:
    opciones = {"traducir_error": traducir_error} if traducir_error else {}
    return ConversacionCandidatura(agente, "sesion-1", callbacks=[], pasos_maximos=7, **opciones)


def test_emite_los_mensajes_y_la_ultima_respuesta_del_orquestador():
    herramienta = ToolMessage(content="ofertas", name="buscar_ofertas", tool_call_id="1")
    agente = AgenteSimulado([
        actualizacion_orquestador(AIMessage(content="Busco…")),
        actualizacion_orquestador(herramienta),
        actualizacion_orquestador(AIMessage(content="Estas son las ofertas.")),
    ])

    eventos = list(crear_conversacion(agente).enviar("python"))

    assert [type(evento) for evento in eventos] == [EventoMensaje] * 3 + [EventoRespuesta]
    assert eventos[-1] == EventoRespuesta("Estas son las ofertas.")


def test_el_texto_de_un_subagente_no_es_la_respuesta_final():
    agente = AgenteSimulado([
        actualizacion_orquestador(AIMessage(content="Respuesta para el candidato")),
        actualizacion_subagente(AIMessage(content="Carta interna del redactor")),
    ])

    eventos = list(crear_conversacion(agente).enviar("hola"))

    assert eventos[1].es_subagente is True
    assert eventos[-1] == EventoRespuesta("Respuesta para el candidato")


def test_si_el_agente_espera_aprobacion_se_emite_la_accion_pendiente():
    accion = {"name": "crear_borrador_gmail", "args": {"asunto": "Hola"}}
    agente = AgenteSimulado(interrupciones=[Interrupcion({"action_requests": [accion]})])

    eventos = list(crear_conversacion(agente).enviar("adelante"))

    assert eventos == [EventoAprobacionPendiente([accion])]


def test_la_configuracion_lleva_la_sesion_el_limite_de_pasos_y_los_callbacks():
    agente = AgenteSimulado()

    list(crear_conversacion(agente).enviar("hola"))

    assert agente.configuraciones[0] == {
        "configurable": {"thread_id": "sesion-1"}, "recursion_limit": 7, "callbacks": []
    }


def test_resolver_aprobacion_reanuda_el_agente_con_las_decisiones():
    agente = AgenteSimulado()

    list(crear_conversacion(agente).resolver_aprobacion([{"type": "approve"}]))

    assert isinstance(agente.entradas[0], Command)
    assert agente.entradas[0].resume == {"decisions": [{"type": "approve"}]}


def test_demasiados_pasos_se_convierte_en_error_del_dominio():
    agente = AgenteSimulado(error=GraphRecursionError("límite"))

    with pytest.raises(DemasiadosPasosError) as error:
        list(crear_conversacion(agente).enviar("hola"))

    assert error.value.pasos_maximos == 7


def test_los_errores_del_dominio_pasan_sin_cambios():
    agente = AgenteSimulado(error=PresupuestoAgotadoError(1.0, 0.5))

    with pytest.raises(PresupuestoAgotadoError):
        list(crear_conversacion(agente).enviar("hola"))


def test_usa_el_traductor_inyectado_para_los_errores_tecnicos():
    agente = AgenteSimulado(error=TimeoutError("lento"))

    def traducir(error: Exception) -> Exception:
        return ModeloSinRespuestaError("sin respuesta") if isinstance(error, TimeoutError) else error

    with pytest.raises(ModeloSinRespuestaError):
        list(crear_conversacion(agente, traducir).enviar("hola"))


def test_sin_traduccion_el_error_original_se_relanza():
    agente = AgenteSimulado(error=PermissionError("clave no válida"))

    with pytest.raises(PermissionError):
        list(crear_conversacion(agente).enviar("hola"))
