"""Chat con el agente desde la terminal.

Leer del teclado y escribir en pantalla se inyectan (`leer` y `escribir`), así que se puede
probar sin teclado. El gasto se consulta con `describir_gasto`, que también llega desde fuera.
"""

import time
from typing import Callable, Iterator

from empleofacil.application.conversacion import (
    ConversacionCandidatura,
    EventoAprobacionPendiente,
    EventoConversacion,
    EventoMensaje,
    EventoRespuesta,
)
from empleofacil.application.puertos import Trazador
from empleofacil.domain.errores import ErrorTurnoAgente, PresupuestoAgotadoError
from empleofacil.presentation.aprobacion import decidir_acciones
from empleofacil.presentation.mensajes_error import describir_error_turno
from empleofacil.presentation.progreso import describir_mensaje

PALABRAS_SALIDA = {"salir", "exit", "quit"}
SUGERENCIA_PRESUPUESTO = "Sube PRESUPUESTO_SESION_USD en .env si quieres seguir."


class ConversacionSinRespuestaError(Exception):
    """La conversación ha terminado sin respuesta final ni aprobación pendiente."""


class ChatTerminal:
    def __init__(
        self,
        conversacion: ConversacionCandidatura,
        trazador: Trazador,
        describir_gasto: Callable[[], str],
        leer: Callable[[str], str] = input,
        escribir: Callable[[str], None] = print,
    ) -> None:
        self._conversacion = conversacion
        self._trazador = trazador
        self._describir_gasto = describir_gasto  # Lanza PresupuestoAgotadoError si ya no queda saldo.
        self._leer = leer
        self._escribir = escribir

    def ejecutar(self) -> None:
        """Bucle principal: hasta que el candidato escriba «salir» o se agote el presupuesto."""
        self._escribir('¿Qué tipo de empleo buscas? ("salir" para terminar)\n')
        while (mensaje := self._leer_mensaje()) is not None:
            if not self._atender_mensaje(mensaje):
                break
        self._trazador.cerrar()

    def _leer_mensaje(self) -> str | None:
        """Devuelve el siguiente mensaje no vacío, o None si el candidato quiere salir."""
        while True:
            mensaje = self._leer("Tú: ").strip()
            if mensaje.lower() in PALABRAS_SALIDA:
                return None
            if mensaje:
                return mensaje

    def _atender_mensaje(self, mensaje: str) -> bool:
        """Responde a un mensaje. Devuelve False si hay que terminar el chat."""
        self._escribir("  · 🤔 pensando…")
        try:
            self._responder(mensaje)
        except PresupuestoAgotadoError as error:
            self._escribir(f"\n🛑 {error} Se ha cortado antes de la siguiente llamada al modelo.")
            return False
        except ErrorTurnoAgente as error:
            self._escribir(f"\n{describir_error_turno(error)}\n")
        return self._mostrar_gasto()

    def _responder(self, mensaje: str) -> None:
        with self._trazador.turno(self._conversacion.id_sesion, mensaje):
            respuesta = self._conversar_un_turno(mensaje)
        self._escribir(f"\nEmpleoFácil: {respuesta}\n")
        if url_traza := self._trazador.url_ultima_traza():
            self._escribir(f"  🔍 Traza: {url_traza}")

    def _conversar_un_turno(self, mensaje: str) -> str:
        """Si el agente pide aprobación para un borrador, se la pide al candidato y continúa."""
        evento_final = self._mostrar_progreso(self._conversacion.enviar(mensaje))
        while isinstance(evento_final, EventoAprobacionPendiente):
            decisiones = decidir_acciones(evento_final.acciones, preguntar=self._leer, mostrar=self._escribir)
            evento_final = self._mostrar_progreso(self._conversacion.resolver_aprobacion(decisiones))
        return evento_final.texto

    def _mostrar_progreso(
        self, eventos: Iterator[EventoConversacion]
    ) -> EventoRespuesta | EventoAprobacionPendiente:
        """Escribe el progreso con los segundos transcurridos y devuelve el evento final."""
        inicio = time.monotonic()
        for evento in eventos:
            if not isinstance(evento, EventoMensaje):
                return evento
            segundos = time.monotonic() - inicio
            for linea in describir_mensaje(evento.mensaje, evento.es_subagente):
                self._escribir(f"{linea}   [{segundos:.0f}s]")
        raise ConversacionSinRespuestaError("La conversación terminó sin respuesta")

    def _mostrar_gasto(self) -> bool:
        """Muestra lo gastado. Devuelve False si ya se ha superado el presupuesto."""
        try:
            self._escribir(self._describir_gasto())
        except PresupuestoAgotadoError as error:
            self._escribir(f"🛑 {error} {SUGERENCIA_PRESUPUESTO}")
            return False
        return True
