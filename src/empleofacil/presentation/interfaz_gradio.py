"""Interfaz web (Gradio) del asistente de candidaturas de EmpleoFácil."""

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import gradio as gr
import openai
from langgraph.errors import GraphRecursionError

from empleofacil.application.conversacion import (
    EventoAprobacionPendiente,
    EventoConversacion,
    EventoMensaje,
    EventoRespuesta,
)
from empleofacil.infrastructure.llm.presupuesto import PresupuestoAgotadoError
from empleofacil.presentation.aprobacion import decision_aprobar, decision_rechazar
from empleofacil.presentation.progreso import describir_mensaje
from empleofacil.presentation.segundo_plano import iterar_en_segundo_plano
from empleofacil.sesiones import FabricaSesiones, SesionCandidato

TITULO_ACTIVIDAD = "🔧 Actividad del agente"
registro = logging.getLogger(__name__)

PRESENTACION = """\
# EmpleoFácil · Asistente de candidaturas
Sube tu CV, dime qué trabajo buscas y el asistente:
1. busca ofertas y las puntúa según tu CV,
2. redacta una carta adaptada a la oferta que elijas,
3. **te la enseña para que la apruebes** y deja un **borrador en Gmail** con tu CV adjunto. Nunca envía nada.
"""

ERRORES_CONOCIDOS = {
    PresupuestoAgotadoError: "🛑 Se ha alcanzado el límite de gasto de la demo.",
    GraphRecursionError: "⚠️ El agente ha dado demasiados pasos en este turno y se ha detenido.",
    openai.APITimeoutError: "⏳ El modelo no ha respondido a tiempo. Inténtalo de nuevo.",
    openai.RateLimitError: "⏳ Demasiadas peticiones al modelo. Espera un momento.",
}


@dataclass
class Pantalla:
    """Estado visible tras cada paso: lo que devuelven los manejadores de Gradio."""

    historial: list
    panel_aprobacion_visible: bool = False
    borrador: str = ""
    pie: str = ""

    def como_salidas(self) -> tuple:
        return (
            self.historial,
            gr.update(visible=self.panel_aprobacion_visible),
            self.borrador,
            self.pie,
        )


def mensaje_para_error(error: Exception) -> str:
    return next(texto for tipo, texto in ERRORES_CONOCIDOS.items() if isinstance(error, tipo))


def formatear_borrador(acciones: list[dict]) -> str:
    argumentos = acciones[0]["args"]
    return (
        f"### 📧 Borrador para la oferta `{argumentos.get('identificador_oferta')}`\n"
        f"**Asunto:** {argumentos.get('asunto')}\n\n{argumentos.get('cuerpo')}"
    )


def formatear_pie(sesion: SesionCandidato, url_traza: str | None) -> str:
    gasto = sesion.contador_sesion.gasto_desde_inicio()
    pie = f"💶 Gasto de esta sesión: {gasto:.4f} $"
    return pie + (f" · 🔍 [Ver traza en Langfuse]({url_traza})" if url_traza else "")


class InterfazCandidaturas:
    def __init__(self, fabrica: FabricaSesiones) -> None:
        self._fabrica = fabrica

    # --- Manejadores -----------------------------------------------------------

    def cargar_cv(self, ruta_cv: str | None):
        if not ruta_cv:
            return None, "Sube tu CV en PDF para empezar.", []
        sesion = self._fabrica.crear_sesion(Path(ruta_cv))
        aviso_gmail = (
            ""
            if sesion.puede_crear_borradores
            else f" ⚠️ Solo se prepararán cartas, sin borrador: {self._fabrica.aviso_gmail or 'Gmail no está configurado.'}"
        )
        estado = f"✅ CV cargado: {sesion.indexacion.fragmentos} fragmentos indexados{aviso_gmail}."
        return sesion, estado, []

    def enviar(self, mensaje: str, historial: list, sesion: SesionCandidato | None) -> Iterator[tuple]:
        if sesion is None:
            yield Pantalla(historial + [{"role": "assistant", "content": "Primero sube tu CV en PDF."}]).como_salidas()
            return
        if not mensaje.strip():
            return
        historial = historial + [{"role": "user", "content": mensaje}]
        yield from self._ejecutar(sesion, historial, mensaje, lambda: sesion.conversacion.enviar(mensaje))

    def aprobar(self, historial: list, sesion: SesionCandidato) -> Iterator[tuple]:
        historial = historial + [{"role": "user", "content": "✅ Apruebo el borrador."}]
        yield from self._ejecutar(
            sesion, historial, "aprobación del borrador",
            lambda: sesion.conversacion.resolver_aprobacion([decision_aprobar()]),
        )

    def rechazar(self, motivo: str, historial: list, sesion: SesionCandidato) -> Iterator[tuple]:
        historial = historial + [{"role": "user", "content": f"✏️ Cambios: {motivo or 'no me convence'}"}]
        yield from self._ejecutar(
            sesion, historial, "rechazo del borrador",
            lambda: sesion.conversacion.resolver_aprobacion([decision_rechazar(motivo)]),
        )

    # --- Ejecución de un turno ---------------------------------------------------

    def _ejecutar(self, sesion: SesionCandidato, historial: list, entrada: str, producir) -> Iterator[tuple]:
        actividad = {"role": "assistant", "content": "", "metadata": {"title": TITULO_ACTIVIDAD, "status": "pending"}}
        historial = historial + [actividad]
        pantalla = Pantalla(historial)
        trazador = self._fabrica.trazador

        def turno_trazado() -> Iterator[EventoConversacion]:
            with trazador.turno(sesion.conversacion.id_sesion, entrada):
                yield from producir()

        yield pantalla.como_salidas()  # Muestra el mensaje del candidato antes de que el agente empiece.
        try:
            for evento in iterar_en_segundo_plano(turno_trazado):
                self._aplicar_evento(evento, pantalla, actividad)
                yield pantalla.como_salidas()
        except tuple(ERRORES_CONOCIDOS) as error:
            pantalla.historial.append({"role": "assistant", "content": mensaje_para_error(error)})
        except Exception as error:
            # Último recurso: sin esto Gradio solo muestra "Error" y no se sabe qué ha fallado.
            registro.exception("Fallo inesperado durante el turno del agente")
            pantalla.historial.append(
                {"role": "assistant", "content": f"❌ Error inesperado ({type(error).__name__}): {error}"}
            )
        actividad["metadata"]["status"] = "done"
        pantalla.pie = formatear_pie(sesion, trazador.url_ultima_traza())
        yield pantalla.como_salidas()

    @staticmethod
    def _aplicar_evento(evento: EventoConversacion, pantalla: Pantalla, actividad: dict) -> None:
        if isinstance(evento, EventoMensaje):
            lineas = "\n".join(describir_mensaje(evento.mensaje, evento.es_subagente))
            if lineas:
                actividad["content"] += lineas + "\n"
        elif isinstance(evento, EventoAprobacionPendiente):
            pantalla.panel_aprobacion_visible = True
            pantalla.borrador = formatear_borrador(evento.acciones)
            pantalla.historial.append(
                {"role": "assistant", "content": "He preparado la carta. Revísala abajo y dime si creo el borrador en Gmail."}
            )
        elif isinstance(evento, EventoRespuesta) and evento.texto:
            pantalla.historial.append({"role": "assistant", "content": evento.texto})

    # --- Construcción de la página -------------------------------------------------

    def construir(self) -> gr.Blocks:
        with gr.Blocks(title="EmpleoFácil · Asistente de candidaturas") as pagina:
            sesion = gr.State(None)
            gr.Markdown(PRESENTACION)
            with gr.Row():
                archivo_cv = gr.File(label="Tu CV (PDF)", file_types=[".pdf"], type="filepath", scale=2)
                estado_cv = gr.Markdown("Sube tu CV en PDF para empezar.")
            conversacion = gr.Chatbot(label="Asistente", height=520)
            with gr.Row():
                entrada = gr.Textbox(placeholder="Ej.: busco trabajo de backend junior con Python en remoto", scale=5, show_label=False)
                boton_enviar = gr.Button("Enviar", variant="primary", scale=1)
            with gr.Group(visible=False) as panel_aprobacion:
                borrador = gr.Markdown()
                motivo = gr.Textbox(label="¿Qué cambiarías? (solo si pides cambios)")
                with gr.Row():
                    boton_aprobar = gr.Button("✅ Crear borrador en Gmail", variant="primary")
                    boton_rechazar = gr.Button("✏️ Pedir cambios")
            pie = gr.Markdown()

            salidas = [conversacion, panel_aprobacion, borrador, pie]
            archivo_cv.change(self.cargar_cv, [archivo_cv], [sesion, estado_cv, conversacion])
            for disparador in (boton_enviar.click, entrada.submit):
                disparador(self.enviar, [entrada, conversacion, sesion], salidas).then(lambda: "", None, entrada)
            boton_aprobar.click(self.aprobar, [conversacion, sesion], salidas)
            boton_rechazar.click(self.rechazar, [motivo, conversacion, sesion], salidas).then(lambda: "", None, motivo)
        return pagina
