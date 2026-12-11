"""Pruebas del chat de terminal con teclado y pantalla simulados."""

from contextlib import nullcontext

from empleofacil.application.conversacion import EventoAprobacionPendiente, EventoRespuesta
from empleofacil.domain.errores import ModeloSinRespuestaError, PresupuestoAgotadoError
from empleofacil.presentation.chat_terminal import ChatTerminal


class Teclado:
    """Devuelve, en orden, las respuestas que escribiría el candidato."""

    def __init__(self, *respuestas: str) -> None:
        self._respuestas = list(respuestas)

    def __call__(self, pregunta: str) -> str:
        return self._respuestas.pop(0)


class TrazadorEspia:
    def __init__(self) -> None:
        self.turnos: list[str] = []
        self.cerrado = False

    def callbacks(self):
        return []

    def turno(self, id_sesion, mensaje):
        self.turnos.append(mensaje)
        return nullcontext()

    def url_ultima_traza(self):
        return None

    def cerrar(self):
        self.cerrado = True


class ConversacionGuionizada:
    """Sustituye a ConversacionCandidatura: cada llamada devuelve el siguiente evento del guion."""

    id_sesion = "sesion-terminal"

    def __init__(self, *eventos_o_errores) -> None:
        self._guion = list(eventos_o_errores)
        self.mensajes: list[str] = []
        self.decisiones: list[list[dict]] = []

    def enviar(self, mensaje):
        self.mensajes.append(mensaje)
        return self._siguiente()

    def resolver_aprobacion(self, decisiones):
        self.decisiones.append(decisiones)
        return self._siguiente()

    def _siguiente(self):
        elemento = self._guion.pop(0)
        if isinstance(elemento, Exception):
            raise elemento
        yield elemento


def ejecutar_chat(conversacion, teclado, describir_gasto=lambda: "gasto: 0 $"):
    pantalla: list[str] = []
    trazador = TrazadorEspia()
    ChatTerminal(conversacion, trazador, describir_gasto, leer=teclado, escribir=pantalla.append).ejecutar()
    return pantalla, trazador


def test_responde_y_termina_al_escribir_salir():
    conversacion = ConversacionGuionizada(EventoRespuesta("Hay 3 ofertas."))

    pantalla, trazador = ejecutar_chat(conversacion, Teclado("", "python", "salir"))

    assert conversacion.mensajes == ["python"]  # El mensaje vacío se ignora.
    assert any("Hay 3 ofertas." in linea for linea in pantalla)
    assert trazador.turnos == ["python"] and trazador.cerrado


def test_pide_aprobacion_del_borrador_y_la_envia_al_agente():
    accion = {"args": {"identificador_oferta": "ef-001", "asunto": "Candidatura", "cuerpo": "Hola"}}
    conversacion = ConversacionGuionizada(EventoAprobacionPendiente([accion]), EventoRespuesta("Borrador creado."))

    pantalla, _ = ejecutar_chat(conversacion, Teclado("adelante", "s", "salir"))

    assert conversacion.decisiones == [[{"type": "approve"}]]
    assert any("Asunto: Candidatura" in linea for linea in pantalla)


def test_un_error_del_turno_se_explica_y_el_chat_sigue():
    conversacion = ConversacionGuionizada(ModeloSinRespuestaError("lento"), EventoRespuesta("Ya respondo."))

    pantalla, _ = ejecutar_chat(conversacion, Teclado("hola", "otra vez", "salir"))

    assert any("no ha respondido a tiempo" in linea for linea in pantalla)
    assert conversacion.mensajes == ["hola", "otra vez"]


def test_el_presupuesto_agotado_termina_el_chat():
    conversacion = ConversacionGuionizada(PresupuestoAgotadoError(0.6, 0.5))

    pantalla, trazador = ejecutar_chat(conversacion, Teclado("hola", "esto no se lee"))

    assert any("Presupuesto agotado" in linea for linea in pantalla) and trazador.cerrado


def test_si_tras_un_turno_ya_no_queda_presupuesto_se_termina():
    def gasto_agotado() -> str:
        raise PresupuestoAgotadoError(0.6, 0.5)

    conversacion = ConversacionGuionizada(EventoRespuesta("Hola."))

    pantalla, _ = ejecutar_chat(conversacion, Teclado("hola", "esto no se lee"), gasto_agotado)

    assert any("PRESUPUESTO_SESION_USD" in linea for linea in pantalla)
