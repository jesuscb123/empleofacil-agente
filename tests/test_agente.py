"""Pruebas del agente completo (DeepAgents) con un modelo falso que sigue un guion."""

from pathlib import Path

from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from empleofacil.application.agente.fabrica import crear_agente_candidaturas, montar_agente_candidato
from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador
from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from dobles import (
    ModeloGuionizado,
    RecuperadorEspia,
    RepositorioOfertasFijo,
    ServicioBorradoresEspia,
    crear_contactos,
    llamada_herramienta,
)

CONFIGURACION = {"configurable": {"thread_id": "prueba"}}


def crear_herramientas(repositorio=None, registro=None) -> HerramientasCandidaturas:
    return HerramientasCandidaturas(
        repositorio or RepositorioOfertasFijo(), RecuperadorEspia(), registro or RegistroOfertas(), crear_contactos()
    )


def mensaje_usuario(texto: str) -> dict:
    return {"messages": [{"role": "user", "content": texto}]}


def test_el_agente_invoca_buscar_ofertas_y_responde():
    repositorio = RepositorioOfertasFijo()
    modelo = ModeloGuionizado(responses=[
        llamada_herramienta("buscar_ofertas", {"consulta": "python"}),
        AIMessage(content="He encontrado 1 oferta. ¿A cuál quieres postular?"),
    ])
    agente = crear_agente_candidaturas(modelo, crear_herramientas(repositorio), InMemorySaver())

    resultado = agente.invoke(mensaje_usuario("Busco trabajo de Python"), CONFIGURACION)

    assert repositorio.consultas == [("python", None)]
    assert "¿A cuál quieres postular?" in resultado["messages"][-1].content


class ModeloQueRegistraHerramientas(ModeloGuionizado):
    herramientas_ofrecidas: list[set[str]] = []

    def bind_tools(self, tools, **kwargs):
        nombres = {herramienta["name"] if isinstance(herramienta, dict) else herramienta.name for herramienta in tools}
        ModeloQueRegistraHerramientas.herramientas_ofrecidas.append(nombres)
        return self


def test_el_agente_no_ofrece_herramientas_de_archivos_ni_subagente_generico():
    ModeloQueRegistraHerramientas.herramientas_ofrecidas = []
    modelo = ModeloQueRegistraHerramientas(responses=[AIMessage(content="¿Qué buscas?")])
    agente = crear_agente_candidaturas(modelo, crear_herramientas(), InMemorySaver())

    agente.invoke(mensaje_usuario("hola"), CONFIGURACION)

    assert ModeloQueRegistraHerramientas.herramientas_ofrecidas[0] == {
        "buscar_ofertas", "obtener_oferta", "recuperar_datos_candidato", "task"
    }


def guion_con_borrador() -> list[AIMessage]:
    return [
        llamada_herramienta("buscar_ofertas", {"consulta": "python"}, "1"),
        llamada_herramienta(
            "crear_borrador_gmail",
            {"identificador_oferta": "ef-001", "asunto": "Candidatura", "cuerpo": "Estimado equipo"},
            "2",
        ),
        AIMessage(content="Listo."),
    ]


def test_el_borrador_no_se_crea_hasta_que_el_candidato_lo_aprueba():
    servicio = ServicioBorradoresEspia()
    registro = RegistroOfertas()
    borrador = HerramientaBorrador(servicio, registro, crear_contactos(), Path("cv.pdf"))
    agente = crear_agente_candidaturas(
        ModeloGuionizado(responses=guion_con_borrador()), crear_herramientas(registro=registro), InMemorySaver(), borrador
    )

    agente.invoke(mensaje_usuario("python"), CONFIGURACION)
    assert servicio.borradores == []
    assert agente.get_state(CONFIGURACION).interrupts

    agente.invoke(Command(resume={"decisions": [{"type": "approve"}]}), CONFIGURACION)
    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]


def montar(servicio_borradores=None, ruta_cv=None, respuestas=None):
    return montar_agente_candidato(
        modelo=ModeloGuionizado(responses=respuestas or [AIMessage(content="hola")]),
        repositorio_ofertas=RepositorioOfertasFijo(),
        recuperador=RecuperadorEspia(),
        contactos=crear_contactos(),
        memoria_conversacion=InMemorySaver(),
        servicio_borradores=servicio_borradores,
        ruta_cv=ruta_cv,
    )


def test_montar_sin_servicio_de_correo_no_permite_borradores():
    assert montar().puede_crear_borradores is False


def test_montar_sin_cv_no_permite_borradores_aunque_haya_correo():
    assert montar(ServicioBorradoresEspia()).puede_crear_borradores is False


def test_montar_comparte_las_ofertas_entre_la_busqueda_y_el_borrador():
    servicio = ServicioBorradoresEspia()
    montado = montar(servicio, Path("cv.pdf"), guion_con_borrador())

    montado.agente.invoke(mensaje_usuario("python"), CONFIGURACION)
    montado.agente.invoke(Command(resume={"decisions": [{"type": "approve"}]}), CONFIGURACION)

    assert montado.puede_crear_borradores is True
    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]
