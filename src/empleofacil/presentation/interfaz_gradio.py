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
from empleofacil.application.curriculums import describir_problema_curriculums
from empleofacil.application.sesion import ProveedorSesiones, SesionCandidato
from empleofacil.domain.errores import ErrorTurnoAgente
from empleofacil.domain.modelos import MAXIMO_CURRICULUMS, Curriculum, EleccionCurriculum
from empleofacil.presentation.aprobacion import (
    DatosBorrador,
    decision_aprobar,
    decision_cambiar_curriculum,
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
CABECERA_HTML = """
<div class="cabecera">
  <span class="etiqueta">EMPLEOFÁCIL · ASISTENTE CON IA</span>
  <h1>Tu próxima candidatura, lista en minutos</h1>
  <p>Sube tus CV, dime qué trabajo buscas y yo me encargo del resto. Tú solo revisas y envías.</p>
  <div class="pasos">
    <span class="paso">🔎 Busco ofertas y las puntúo según tus CV</span>
    <span class="paso">🧭 Elijo el CV que mejor encaja con cada oferta</span>
    <span class="paso">✍️ Redacto una carta adaptada a la oferta</span>
    <span class="paso">✅ Te la enseño para que la apruebes</span>
    <span class="paso">📧 Dejo el borrador en Gmail con tu CV</span>
  </div>
</div>
"""
COMO_FUNCIONA = """\
### 💡 Cómo funciona
1. **Sube hasta 3 CV** en PDF, por ejemplo uno por perfil (backend, móvil, datos...). Solo se usan durante esta sesión.
2. **Cuéntame qué buscas**: puesto, tecnología y, si quieres, ciudad.
3. **Elige una oferta** de la tabla que te propongo. Elegiré el CV que mejor encaja y te diré por qué.
4. **Revisa la carta y el CV** y apruébalos, pide cambios o elige otro CV.
"""
NOTA_PRIVACIDAD = "🔒 Nunca se envía nada: el borrador queda en tu Gmail para que lo revises tú."
BIENVENIDA_CHAT = """\
### 👋 ¡Hola! Soy tu asistente de candidaturas
Sube tus CV a la izquierda y dime qué trabajo buscas.
"""
EJEMPLOS_MENSAJE = [
    "Busco trabajo de backend junior con Python en remoto",
    "Ofertas de desarrollador Android en Málaga",
    "Quiero empezar como analista de datos en Sevilla",
]
TEXTO_SUBE_CV = f"Sube tu CV en PDF para empezar (hasta {MAXIMO_CURRICULUMS}, uno por perfil)."
TEXTO_PRIMERO_CV = "Primero sube tu CV en PDF."
TEXTO_REVISA_CARTA = "He preparado la carta. Revísala abajo y dime si creo el borrador en Gmail."
TEXTO_GMAIL_NO_CONFIGURADO = "Gmail no está configurado."
TEXTO_CV_SIN_ELEGIR = "📎 El CV se elegirá al crear el borrador. Si prefieres uno concreto, elígelo abajo."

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
    nombres = " · ".join(f"`{cv.identificador}` {cv.nombre}" for cv in sesion.curriculums.todos())
    estado = f"✅ CV cargados: {nombres} ({sesion.indexacion.fragmentos} fragmentos indexados)"
    if not sesion.puede_crear_borradores:
        estado += f" ⚠️ Solo se prepararán cartas, sin borrador: {aviso_gmail or TEXTO_GMAIL_NO_CONFIGURADO}"
    return estado + "."


def formatear_valoraciones(eleccion: EleccionCurriculum, curriculums: list[Curriculum]) -> str:
    nombres = {cv.identificador: cv.nombre for cv in curriculums}
    filas = [
        f"| `{valoracion.identificador_cv}` {nombres.get(valoracion.identificador_cv, '')} "
        f"| {valoracion.puntuacion}/10 | {', '.join(valoracion.habilidades_coincidentes) or '—'} |"
        for valoracion in eleccion.valoraciones
    ]
    return "\n".join(["| CV | Nota | Coincide en |", "| --- | --- | --- |", *filas])


def formatear_eleccion_cv(eleccion: EleccionCurriculum | None, curriculums: list[Curriculum]) -> str:
    """Qué CV se adjunta y por qué, para que el candidato pueda decidir si lo cambia."""
    if eleccion is None:
        return TEXTO_CV_SIN_ELEGIR
    adjunto = eleccion.curriculum
    texto = (
        f"**📎 CV adjunto:** `{adjunto.identificador}` {adjunto.nombre} · decidido por: "
        f"{eleccion.metodo.value}\n\n**Por qué:** {eleccion.motivo}"
    )
    if eleccion.valoraciones:
        texto += "\n\n" + formatear_valoraciones(eleccion, curriculums)
    return texto


def opciones_curriculum(curriculums: list[Curriculum]) -> list[tuple[str, str]]:
    """Pares (texto visible, valor) para el desplegable de CV."""
    return [(f"{cv.identificador} · {cv.nombre}", cv.identificador) for cv in curriculums]


# --- Estado visible ------------------------------------------------------------------------


@dataclass
class Pantalla:
    """Estado visible tras cada paso: lo que devuelven los manejadores de Gradio."""

    historial: list
    actividad: dict = field(default_factory=mensaje_actividad)
    panel_aprobacion_visible: bool = False
    borrador: str = ""
    explicacion_cv: str = ""
    selector_cv: dict = field(default_factory=gr.update)
    borrador_pendiente: DatosBorrador | None = None  # Se guarda para saber a qué oferta se refiere.
    pie: str = ""

    def como_salidas(self) -> tuple:
        """Mismo orden que la lista de salidas que se conecta en la página."""
        return (
            self.historial,
            gr.update(visible=self.panel_aprobacion_visible),
            self.borrador,
            self.explicacion_cv,
            self.selector_cv,
            self.borrador_pendiente,
            self.pie,
        )

    def anadir_respuesta(self, texto: str) -> None:
        self.historial.append(mensaje_asistente(texto))

    def anadir_actividad(self, lineas: str) -> None:
        if lineas:
            self.actividad["content"] += lineas + "\n"

    def mostrar_borrador(self, borrador: DatosBorrador, sesion: SesionCandidato) -> None:
        self.panel_aprobacion_visible = True
        self.borrador = formatear_borrador(borrador)
        self.borrador_pendiente = borrador
        self._mostrar_curriculum(borrador, sesion)
        self.anadir_respuesta(TEXTO_REVISA_CARTA)

    def _mostrar_curriculum(self, borrador: DatosBorrador, sesion: SesionCandidato) -> None:
        curriculums = sesion.curriculums.todos()
        eleccion = sesion.elecciones_curriculum.obtener(borrador.identificador_oferta or "")
        adjunto = eleccion.curriculum if eleccion else None
        self.explicacion_cv = formatear_eleccion_cv(eleccion, curriculums)
        self.selector_cv = gr.update(
            choices=opciones_curriculum(curriculums),
            value=adjunto.identificador if adjunto else None,
            interactive=len(curriculums) > 1,
        )

    def terminar_actividad(self) -> None:
        self.actividad["metadata"]["status"] = "done"


def aplicar_evento(evento: EventoConversacion, pantalla: Pantalla, sesion: SesionCandidato) -> None:
    """Refleja en la pantalla un evento de la conversación."""
    if isinstance(evento, EventoMensaje):
        pantalla.anadir_actividad("\n".join(describir_mensaje(evento.mensaje, evento.es_subagente)))
    elif isinstance(evento, EventoAprobacionPendiente):
        pantalla.mostrar_borrador(DatosBorrador.desde_accion(evento.acciones[0]), sesion)
    elif isinstance(evento, EventoRespuesta) and evento.texto:
        pantalla.anadir_respuesta(evento.texto)


@dataclass(frozen=True)
class PanelAprobacion:
    """Tarjeta con la carta y los botones para aprobarla o pedir cambios."""

    grupo: gr.Column
    borrador: gr.Markdown
    explicacion_cv: gr.Markdown
    selector_cv: gr.Dropdown
    motivo: gr.Textbox
    boton_aprobar: gr.Button
    boton_rechazar: gr.Button


@dataclass(frozen=True)
class ComponentesPagina:
    """Piezas de la página que hay que conectar con los manejadores."""

    sesion: gr.State
    borrador_pendiente: gr.State
    archivo_cv: gr.File
    estado_cv: gr.Markdown
    conversacion: gr.Chatbot
    entrada: gr.Textbox
    boton_enviar: gr.Button
    panel: PanelAprobacion
    pie: gr.Markdown

    def salidas_turno(self) -> list:
        """Mismo orden que Pantalla.como_salidas()."""
        return [
            self.conversacion,
            self.panel.grupo,
            self.panel.borrador,
            self.panel.explicacion_cv,
            self.panel.selector_cv,
            self.borrador_pendiente,
            self.pie,
        ]


class InterfazCandidaturas:
    def __init__(self, proveedor_sesiones: ProveedorSesiones) -> None:
        self._proveedor_sesiones = proveedor_sesiones

    # --- Manejadores (los llama Gradio) ----------------------------------------------------

    def cargar_cv(self, rutas_cv: list[str] | None):
        if not rutas_cv:
            return None, TEXTO_SUBE_CV, []
        rutas = [Path(ruta) for ruta in rutas_cv]
        problema = describir_problema_curriculums(rutas)
        if problema:
            return None, f"⚠️ {problema}", []
        sesion = self._proveedor_sesiones.crear_sesion(rutas)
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

    def aprobar(
        self,
        identificador_cv_elegido: str | None,
        borrador_pendiente: DatosBorrador | None,
        historial: list,
        sesion: SesionCandidato,
    ) -> Iterator[tuple]:
        """Si el candidato ha cambiado el CV en el desplegable, se rehace la carta en vez de aprobarla."""
        curriculum_elegido = sesion.curriculums.obtener(identificador_cv_elegido or "")
        if borrador_pendiente and curriculum_elegido and self._es_cambio_de_curriculum(
            sesion, borrador_pendiente, curriculum_elegido
        ):
            yield from self._cambiar_curriculum(curriculum_elegido, borrador_pendiente, historial, sesion)
            return
        yield from self._ejecutar_turno(
            sesion,
            historial + [mensaje_usuario("✅ Apruebo el borrador.")],
            descripcion_traza="aprobación del borrador",
            producir_eventos=lambda: sesion.conversacion.resolver_aprobacion([decision_aprobar()]),
        )

    @staticmethod
    def _es_cambio_de_curriculum(
        sesion: SesionCandidato, borrador: DatosBorrador, curriculum_elegido: Curriculum
    ) -> bool:
        eleccion = sesion.elecciones_curriculum.obtener(borrador.identificador_oferta or "")
        return eleccion is None or eleccion.curriculum != curriculum_elegido

    def _cambiar_curriculum(
        self, curriculum: Curriculum, borrador: DatosBorrador, historial: list, sesion: SesionCandidato
    ) -> Iterator[tuple]:
        """La decisión humana queda registrada antes de que el agente rehaga la carta con ese CV."""
        if borrador.identificador_oferta:
            sesion.elecciones_curriculum.cambiar_por_candidato(borrador.identificador_oferta, curriculum)
        yield from self._ejecutar_turno(
            sesion,
            historial + [mensaje_usuario(f"🔁 Usa mi CV {curriculum.nombre} para esta oferta.")],
            descripcion_traza=f"cambio de CV a {curriculum.identificador}",
            producir_eventos=lambda: sesion.conversacion.resolver_aprobacion(
                [decision_cambiar_curriculum(curriculum)]
            ),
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
        yield from self._mostrar_eventos(turno_trazado, pantalla, sesion)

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
    def _mostrar_eventos(
        producir_eventos: ProductorEventos, pantalla: Pantalla, sesion: SesionCandidato
    ) -> Iterator[tuple]:
        """Actualiza la pantalla con cada evento; si el turno falla, lo explica en el chat."""
        try:
            for evento in iterar_en_segundo_plano(producir_eventos):
                aplicar_evento(evento, pantalla, sesion)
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
        borrador_pendiente = gr.State(None)
        gr.HTML(CABECERA_HTML)
        with gr.Row(equal_height=False):
            with gr.Column(scale=1, min_width=300):
                archivo_cv, estado_cv = InterfazCandidaturas._crear_columna_lateral()
            with gr.Column(scale=3):
                conversacion = InterfazCandidaturas._crear_chat()
                panel = InterfazCandidaturas._crear_panel_aprobacion()
                entrada, boton_enviar = InterfazCandidaturas._crear_caja_mensaje()
                pie = gr.Markdown(elem_classes="pie")
        return ComponentesPagina(
            sesion=sesion,
            borrador_pendiente=borrador_pendiente,
            archivo_cv=archivo_cv,
            estado_cv=estado_cv,
            conversacion=conversacion,
            entrada=entrada,
            boton_enviar=boton_enviar,
            panel=panel,
            pie=pie,
        )

    @staticmethod
    def _crear_columna_lateral() -> tuple[gr.File, gr.Markdown]:
        with gr.Column(elem_classes="tarjeta"):
            gr.Markdown("### 📄 Tus CV")
            archivo_cv = gr.File(
                label=f"Arrastra aquí hasta {MAXIMO_CURRICULUMS} CV (PDF)",
                file_types=[".pdf"],
                file_count="multiple",
                type="filepath",
            )
            estado_cv = gr.Markdown(TEXTO_SUBE_CV, elem_classes="estado-cv")
        with gr.Column(elem_classes="tarjeta"):
            gr.Markdown(COMO_FUNCIONA)
            gr.Markdown(NOTA_PRIVACIDAD, elem_classes="nota-privacidad")
        return archivo_cv, estado_cv

    @staticmethod
    def _crear_chat() -> gr.Chatbot:
        return gr.Chatbot(
            label="Asistente",
            show_label=False,
            height=560,
            placeholder=BIENVENIDA_CHAT,
            elem_classes="chat",
        )

    @staticmethod
    def _crear_caja_mensaje() -> tuple[gr.Textbox, gr.Button]:
        with gr.Row(equal_height=True):
            entrada = gr.Textbox(
                placeholder="Escribe qué trabajo buscas…",
                scale=5,
                show_label=False,
                container=False,
                elem_classes="caja-mensaje",
            )
            boton_enviar = gr.Button("Enviar ➤", variant="primary", scale=1, elem_classes="boton-enviar")
        gr.Examples(examples=EJEMPLOS_MENSAJE, inputs=[entrada], label="Prueba con…")
        return entrada, boton_enviar

    @staticmethod
    def _crear_panel_aprobacion() -> PanelAprobacion:
        """Tarjeta que aparece cuando la carta está lista para que el candidato decida."""
        with gr.Column(visible=False, elem_classes="panel-aprobacion") as grupo:
            gr.Markdown(
                "### ✉️ Revisa tu carta antes de crear el borrador", elem_classes="titulo-panel"
            )
            borrador = gr.Markdown(elem_classes="borrador-carta")
            explicacion_cv = gr.Markdown(elem_classes="eleccion-cv")
            selector_cv = gr.Dropdown(
                label="CV que se adjuntará (si eliges otro, rehago la carta con él)",
                choices=[],
                interactive=True,
            )
            motivo = gr.Textbox(
                label="¿Qué cambiarías?",
                placeholder="Solo si pides cambios. Ej.: menciona mi proyecto de fin de grado",
            )
            with gr.Row():
                boton_aprobar = gr.Button("✅ Crear borrador en Gmail", variant="primary")
                boton_rechazar = gr.Button("✏️ Pedir cambios", variant="secondary")
        return PanelAprobacion(grupo, borrador, explicacion_cv, selector_cv, motivo, boton_aprobar, boton_rechazar)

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
        panel = componentes.panel
        panel.boton_aprobar.click(
            self.aprobar,
            [panel.selector_cv, componentes.borrador_pendiente, componentes.conversacion, componentes.sesion],
            salidas,
        )
        panel.boton_rechazar.click(
            self.rechazar, [panel.motivo, componentes.conversacion, componentes.sesion], salidas
        ).then(vaciar_texto, None, panel.motivo)


def vaciar_texto() -> str:
    """Deja vacía una caja de texto después de enviar su contenido."""
    return ""
