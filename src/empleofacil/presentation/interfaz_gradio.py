"""Interfaz web (Gradio) del asistente de candidaturas de EmpleoFácil.

Solo se ocupa de mostrar cosas y recoger lo que escribe el candidato. Las sesiones las crea
un ProveedorSesiones que llega desde fuera, así que esta capa no sabe nada de Chroma, Gmail
ni Langfuse.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

import gradio as gr

from empleofacil.application.conversacion import (
    EventoAprobacionPendiente,
    EventoConversacion,
    EventoMensaje,
    EventoRespuesta,
)
from empleofacil.application.sesion import ProveedorSesiones, SesionCandidato
from empleofacil.domain.errores import ErrorTurnoAgente
from empleofacil.presentation.aprobacion import (
    DatosBorrador,
    decision_aprobar,
    decision_rechazar,
)
from empleofacil.presentation.mensajes_error import (
    describir_error_inesperado,
    describir_error_turno,
)
from empleofacil.presentation.progreso import describir_mensaje
from empleofacil.presentation.segundo_plano import iterar_en_segundo_plano

registro_eventos = logging.getLogger(__name__)

TITULO_PAGINA = "EmpleoFácil · Asistente de candidaturas"
TITULO_ACTIVIDAD = "🔧 Actividad del agente"
PRESENTACION = """\
# EmpleoFácil · Asistente de candidaturas
Sube tu CV, dime qué trabajo buscas y el asistente:
1. busca ofertas y las puntúa según tu CV,
2. redacta una carta adaptada a la oferta que elijas,
3. **te la enseña para que la apruebes** y deja un **borrador en Gmail** con tu CV adjunto. Nunca envía nada.
"""
TEXTO_SUBE_CV = "Sube tu CV en PDF para empezar."
TEXTO_PRIMERO_CV = "Primero sube tu CV en PDF."
TEXTO_REVISA_CARTA = "He preparado la carta. Revísala abajo y dime si creo el borrador en Gmail."
TEXTO_GMAIL_NO_CONFIGURADO = "Gmail no está configurado."

# Cada producir_eventos es una función sin argumentos que pone en marcha el turno del agente.
ProductorEventos = Callable[[], Iterator[EventoConversacion]]


# --- Mensajes del historial del chat ---------------------------------------------------


def mensaje_usuario(texto: str) -> dict:
    return {"role": "user", "content": texto}


def mensaje_asistente(texto: str) -> dict:
    return {"role": "assistant", "content": texto}


def mensaje_actividad() -> dict:
    """Bloque plegable donde se va escribiendo lo que hace el agente mientras trabaja."""
    return {"role": "assistant", "content": "", "metadata": {"title": TITULO_ACTIVIDAD, "status": "pending"}}


# --- Textos ----------------------------------------------------------------------------------


def formatear_borrador(borrador: DatosBorrador) -> str:
    return (
        f"### 📧 Borrador para la oferta `{borrador.identificador_oferta}`\n"
        f"**Asunto:** {borrador.asunto}\n\n{borrador.cuerpo}"
    )


def formatear_pie(sesion: SesionCandidato, url_traza: str | None) -> str:
    pie = f"💶 Gasto de esta sesión: {sesion.medidor_gasto.gasto_desde_inicio():.4f} $"
    if url_traza:
        pie += f" · 🔍 [Ver traza en Langfuse]({url_traza})"
    return pie


def formatear_estado_cv(sesion: SesionCandidato, aviso_gmail: str | None) -> str:
    estado = f"✅ CV cargado: {sesion.indexacion.fragmentos} fragmentos indexados"
    if not sesion.puede_crear_borradores:
        estado += f" ⚠️ Solo se prepararán cartas, sin borrador: {aviso_gmail or TEXTO_GMAIL_NO_CONFIGURADO}"
    return estado + "."


# --- Estado visible ------------------------------------------------------------------------


@dataclass
class Pantalla:
    """Estado visible tras cada paso: lo que devuelven los manejadores de Gradio."""

    historial: list
    actividad: dict = field(default_factory=mensaje_actividad)
    panel_aprobacion_visible: bool = False
    borrador: str = ""
    pie: str = ""

    def como_salidas(self) -> tuple:
        """Mismo orden que la lista de salidas que se conecta en la página."""
        return (
            self.historial,
            gr.update(visible=self.panel_aprobacion_visible),
            self.borrador,
            self.pie,
        )

    def anadir_respuesta(self, texto: str) -> None:
        self.historial.append(mensaje_asistente(texto))

    def anadir_actividad(self, lineas: str) -> None:
        if lineas:
            self.actividad["content"] += lineas + "\n"

    def mostrar_borrador(self, borrador: DatosBorrador) -> None:
        self.panel_aprobacion_visible = True
        self.borrador = formatear_borrador(borrador)
        self.anadir_respuesta(TEXTO_REVISA_CARTA)

    def terminar_actividad(self) -> None:
        self.actividad["metadata"]["status"] = "done"


def aplicar_evento(evento: EventoConversacion, pantalla: Pantalla) -> None:
    """Refleja en la pantalla un evento de la conversación."""
    if isinstance(evento, EventoMensaje):
        pantalla.anadir_actividad("\n".join(describir_mensaje(evento.mensaje, evento.es_subagente)))
    elif isinstance(evento, EventoAprobacionPendiente):
        pantalla.mostrar_borrador(DatosBorrador.desde_accion(evento.acciones[0]))
    elif isinstance(evento, EventoRespuesta) and evento.texto:
        pantalla.anadir_respuesta(evento.texto)


@dataclass(frozen=True)
class ComponentesPagina:
    """Piezas de la página que hay que conectar con los manejadores."""

    sesion: gr.State
    archivo_cv: gr.File
    estado_cv: gr.Markdown
    conversacion: gr.Chatbot
    entrada: gr.Textbox
    boton_enviar: gr.Button
    panel_aprobacion: gr.Group
    borrador: gr.Markdown
    motivo: gr.Textbox
    boton_aprobar: gr.Button
    boton_rechazar: gr.Button
    pie: gr.Markdown

    def salidas_turno(self) -> list:
        return [self.conversacion, self.panel_aprobacion, self.borrador, self.pie]


class InterfazCandidaturas:
    def __init__(self, proveedor_sesiones: ProveedorSesiones) -> None:
        self._proveedor_sesiones = proveedor_sesiones

    # --- Manejadores (los llama Gradio) ----------------------------------------------------

    def cargar_cv(self, ruta_cv: str | None):
        if not ruta_cv:
            return None, TEXTO_SUBE_CV, []
        sesion = self._proveedor_sesiones.crear_sesion(Path(ruta_cv))
        return sesion, formatear_estado_cv(sesion, self._proveedor_sesiones.aviso_gmail), []

    def enviar(self, mensaje: str, historial: list, sesion: SesionCandidato | None) -> Iterator[tuple]:
        if sesion is None:
            yield Pantalla(historial + [mensaje_asistente(TEXTO_PRIMERO_CV)]).como_salidas()
            return
        if not mensaje.strip():
            return
        yield from self._ejecutar_turno(
            sesion,
            historial + [mensaje_usuario(mensaje)],
            descripcion_traza=mensaje,
            producir_eventos=lambda: sesion.conversacion.enviar(mensaje),
        )

    def aprobar(self, historial: list, sesion: SesionCandidato) -> Iterator[tuple]:
        yield from self._ejecutar_turno(
            sesion,
            historial + [mensaje_usuario("✅ Apruebo el borrador.")],
            descripcion_traza="aprobación del borrador",
            producir_eventos=lambda: sesion.conversacion.resolver_aprobacion([decision_aprobar()]),
        )

    def rechazar(self, motivo: str, historial: list, sesion: SesionCandidato) -> Iterator[tuple]:
        yield from self._ejecutar_turno(
            sesion,
            historial + [mensaje_usuario(f"✏️ Cambios: {motivo or 'no me convence'}")],
            descripcion_traza="rechazo del borrador",
            producir_eventos=lambda: sesion.conversacion.resolver_aprobacion([decision_rechazar(motivo)]),
        )

    # --- Ejecución de un turno ---------------------------------------------------------------

    def _ejecutar_turno(
        self,
        sesion: SesionCandidato,
        historial: list,
        descripcion_traza: str,
        producir_eventos: ProductorEventos,
    ) -> Iterator[tuple]:
        pantalla = Pantalla(historial)
        pantalla.historial.append(pantalla.actividad)
        yield pantalla.como_salidas()  # Muestra el mensaje del candidato antes de que el agente empiece.

        turno_trazado = self._trazar(sesion, descripcion_traza, producir_eventos)
        yield from self._mostrar_eventos(turno_trazado, pantalla)

        pantalla.terminar_actividad()
        pantalla.pie = formatear_pie(sesion, self._proveedor_sesiones.trazador.url_ultima_traza())
        yield pantalla.como_salidas()

    def _trazar(
        self, sesion: SesionCandidato, descripcion: str, producir_eventos: ProductorEventos
    ) -> ProductorEventos:
        """Envuelve el turno en una traza para que todo lo que haga el agente cuelgue de ella."""
        trazador = self._proveedor_sesiones.trazador

        def turno_trazado() -> Iterator[EventoConversacion]:
            with trazador.turno(sesion.conversacion.id_sesion, descripcion):
                yield from producir_eventos()

        return turno_trazado

    @staticmethod
    def _mostrar_eventos(producir_eventos: ProductorEventos, pantalla: Pantalla) -> Iterator[tuple]:
        """Actualiza la pantalla con cada evento; si el turno falla, lo explica en el chat."""
        try:
            for evento in iterar_en_segundo_plano(producir_eventos):
                aplicar_evento(evento, pantalla)
                yield pantalla.como_salidas()
        except ErrorTurnoAgente as error:
            pantalla.anadir_respuesta(describir_error_turno(error))
        except Exception as error:
            # Último recurso: sin esto Gradio solo muestra "Error" y no se sabe qué ha fallado.
            registro_eventos.exception("Fallo inesperado durante el turno del agente")
            pantalla.anadir_respuesta(describir_error_inesperado(error))

    # --- Construcción de la página -----------------------------------------------------------

    def construir(self) -> gr.Blocks:
        with gr.Blocks(title=TITULO_PAGINA) as pagina:
            componentes = self._crear_componentes()
            self._conectar_eventos(componentes)
        return pagina

    @staticmethod
    def _crear_componentes() -> ComponentesPagina:
        sesion = gr.State(None)
        gr.Markdown(PRESENTACION)
        with gr.Row():
            archivo_cv = gr.File(label="Tu CV (PDF)", file_types=[".pdf"], type="filepath", scale=2)
            estado_cv = gr.Markdown(TEXTO_SUBE_CV)
        conversacion = gr.Chatbot(label="Asistente", height=520)
        with gr.Row():
            entrada = gr.Textbox(
                placeholder="Ej.: busco trabajo de backend junior con Python en remoto",
                scale=5,
                show_label=False,
            )
            boton_enviar = gr.Button("Enviar", variant="primary", scale=1)
        with gr.Group(visible=False) as panel_aprobacion:
            borrador = gr.Markdown()
            motivo = gr.Textbox(label="¿Qué cambiarías? (solo si pides cambios)")
            with gr.Row():
                boton_aprobar = gr.Button("✅ Crear borrador en Gmail", variant="primary")
                boton_rechazar = gr.Button("✏️ Pedir cambios")
        pie = gr.Markdown()
        return ComponentesPagina(
            sesion=sesion,
            archivo_cv=archivo_cv,
            estado_cv=estado_cv,
            conversacion=conversacion,
            entrada=entrada,
            boton_enviar=boton_enviar,
            panel_aprobacion=panel_aprobacion,
            borrador=borrador,
            motivo=motivo,
            boton_aprobar=boton_aprobar,
            boton_rechazar=boton_rechazar,
            pie=pie,
        )

    def _conectar_eventos(self, componentes: ComponentesPagina) -> None:
        salidas = componentes.salidas_turno()
        componentes.archivo_cv.change(
            self.cargar_cv,
            [componentes.archivo_cv],
            [componentes.sesion, componentes.estado_cv, componentes.conversacion],
        )
        for disparador in (componentes.boton_enviar.click, componentes.entrada.submit):
            disparador(
                self.enviar, [componentes.entrada, componentes.conversacion, componentes.sesion], salidas
            ).then(vaciar_texto, None, componentes.entrada)
        componentes.boton_aprobar.click(self.aprobar, [componentes.conversacion, componentes.sesion], salidas)
        componentes.boton_rechazar.click(
            self.rechazar, [componentes.motivo, componentes.conversacion, componentes.sesion], salidas
        ).then(vaciar_texto, None, componentes.motivo)


def vaciar_texto() -> str:
    """Deja vacía una caja de texto después de enviar su contenido."""
    return ""
