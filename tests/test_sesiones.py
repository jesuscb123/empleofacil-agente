from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import LLMResult

from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.conversacion import EventoAprobacionPendiente, EventoMensaje, EventoRespuesta
from empleofacil.domain.modelos import TipoConocimiento
from empleofacil.infrastructure.llm.presupuesto import PresupuestoAgotadoError
from empleofacil.infrastructure.observabilidad.trazas import TrazadorNulo
from empleofacil.sesiones import FabricaSesiones, LimitesSesion
from empleofacil.infrastructure.contactos.sin_buscador import BuscadorContactoNulo
from test_agente import ModeloGuionizado, RepositorioOfertasFijo, ServicioBorradoresEspia
from test_almacen_chroma import EmbeddingsPorPalabrasClave

LIMITES = LimitesSesion(presupuesto_sesion_usd=0.5, presupuesto_total_usd=5.0, pasos_maximos_agente=20)


def crear_fabrica(
    tmp_path: Path, respuestas: list[AIMessage], servicio=None, limites=LIMITES, modelo=None
) -> FabricaSesiones:
    guia = tmp_path / "guia.md"
    guia.write_text("Las cartas deben ser breves.", encoding="utf-8")
    return FabricaSesiones(
        modelo=modelo or ModeloGuionizado(responses=respuestas),
        embeddings=EmbeddingsPorPalabrasClave(),
        repositorio_ofertas=RepositorioOfertasFijo(),
        contactos=ServicioContactoOfertas(BuscadorContactoNulo()),
        servicio_borradores=servicio,
        trazador=TrazadorNulo(),
        rutas_documentacion_empresa=[guia],
        limites=limites,
    )


def crear_cv(tmp_path: Path, nombre: str = "cv.md") -> Path:
    ruta = tmp_path / nombre
    ruta.write_text("Proyecto en Python con Django", encoding="utf-8")
    return ruta


def test_cada_sesion_indexa_su_propio_cv(tmp_path: Path):
    fabrica = crear_fabrica(tmp_path, [AIMessage(content="hola")])

    sesion = fabrica.crear_sesion(crear_cv(tmp_path))

    assert sesion.indexacion.documentos == 1 and sesion.indexacion.fragmentos == 1
    assert sesion.puede_crear_borradores is False


def test_la_conversacion_emite_mensajes_y_respuesta_final(tmp_path: Path):
    respuestas = [
        AIMessage(content="", tool_calls=[{"name": "recuperar_datos_candidato", "args": {"consulta": "python"}, "id": "1"}]),
        AIMessage(content="Tienes experiencia con Django."),
    ]
    sesion = crear_fabrica(tmp_path, respuestas).crear_sesion(crear_cv(tmp_path))

    eventos = list(sesion.conversacion.enviar("¿Qué sé hacer?"))

    resultado_herramienta = [e.mensaje.content for e in eventos if isinstance(e, EventoMensaje) and e.mensaje.type == "tool"]
    assert "Django" in resultado_herramienta[0]
    assert eventos[-1] == EventoRespuesta("Tienes experiencia con Django.")


def test_el_borrador_espera_aprobacion_y_adjunta_el_cv_de_la_sesion(tmp_path: Path):
    servicio = ServicioBorradoresEspia()
    respuestas = [
        AIMessage(content="", tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "1"}]),
        AIMessage(content="", tool_calls=[{
            "name": "crear_borrador_gmail",
            "args": {"identificador_oferta": "ef-001", "asunto": "Candidatura", "cuerpo": "Hola"},
            "id": "2",
        }]),
        AIMessage(content="Borrador creado."),
    ]
    sesion = crear_fabrica(tmp_path, respuestas, servicio).crear_sesion(crear_cv(tmp_path))

    eventos = list(sesion.conversacion.enviar("python"))
    assert isinstance(eventos[-1], EventoAprobacionPendiente)
    assert eventos[-1].acciones[0]["args"]["asunto"] == "Candidatura"
    assert servicio.borradores == []

    eventos = list(sesion.conversacion.resolver_aprobacion([{"type": "approve"}]))
    assert eventos[-1] == EventoRespuesta("Borrador creado.")
    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]


def test_el_presupuesto_total_se_comparte_entre_sesiones(tmp_path: Path):
    limites = LimitesSesion(presupuesto_sesion_usd=0.5, presupuesto_total_usd=0.0001, pasos_maximos_agente=20)
    fabrica = crear_fabrica(tmp_path, [AIMessage(content="hola")], limites=limites)
    sesion = fabrica.crear_sesion(crear_cv(tmp_path))
    gasto_de_otras_sesiones = LLMResult(generations=[], llm_output={"token_usage": {"cost": 0.01}})
    fabrica.contador_total.on_llm_end(gasto_de_otras_sesiones)

    with pytest.raises(PresupuestoAgotadoError):
        list(sesion.conversacion.enviar("hola"))
