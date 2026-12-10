from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import crear_agente_candidaturas
from empleofacil.application.agente.herramientas import (
    LONGITUD_EXTRACTO_DESCRIPCION,
    HerramientasCandidaturas,
    formatear_oferta_listada,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.domain.modelos import ContactoEmpresa, FragmentoConocimiento, OfertaEmpleo, TipoConocimiento

OFERTA = OfertaEmpleo(
    "ef-001", "Backend Junior", "Nubalia", "Madrid", "APIs con FastAPI", "https://x", "rrhh@nubalia.example"
)


class RepositorioOfertasFijo:
    def __init__(self) -> None:
        self.consultas: list[tuple[str, str | None]] = []

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        self.consultas.append((consulta, ubicacion))
        return [OFERTA]


class RecuperadorEspia:
    def __init__(self) -> None:
        self.tipos_pedidos: list[TipoConocimiento | None] = []

    def recuperar(self, consulta, limite=5, tipo=None):
        self.tipos_pedidos.append(tipo)
        return [FragmentoConocimiento("Prácticas con FastAPI", "cv.pdf", TipoConocimiento.CANDIDATO)]


class BuscadorContactoFijo:
    def __init__(self, contactos: list[ContactoEmpresa] | None = None) -> None:
        self._contactos = contactos or []
        self.empresas_consultadas: list[str] = []

    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        self.empresas_consultadas.append(empresa)
        return self._contactos


def crear_contactos(buscador: BuscadorContactoFijo | None = None) -> ServicioContactoOfertas:
    return ServicioContactoOfertas(buscador or BuscadorContactoFijo())


def crear_herramientas():
    return HerramientasCandidaturas(
        RepositorioOfertasFijo(), RecuperadorEspia(), RegistroOfertas(), crear_contactos()
    )


# --- Herramientas -------------------------------------------------------------

def test_buscar_ofertas_muestra_identificador_y_correo():
    resultado = crear_herramientas().buscar_ofertas("python")

    assert "[ef-001]" in resultado and "rrhh@nubalia.example" in resultado


def test_obtener_oferta_solo_funciona_con_ofertas_ya_encontradas():
    herramientas = crear_herramientas()

    assert "Búscala antes" in herramientas.obtener_oferta("ef-001")
    herramientas.buscar_ofertas("python")
    assert "APIs con FastAPI" in herramientas.obtener_oferta("ef-001")


def test_cada_herramienta_de_conocimiento_filtra_por_su_tipo():
    recuperador = RecuperadorEspia()
    herramientas = HerramientasCandidaturas(RepositorioOfertasFijo(), recuperador, RegistroOfertas(), crear_contactos())

    herramientas.recuperar_datos_candidato("python")
    herramientas.consultar_guia_cartas("saludo")

    assert recuperador.tipos_pedidos == [TipoConocimiento.CANDIDATO, TipoConocimiento.EMPRESA]


# --- Agente -------------------------------------------------------------------

class ModeloGuionizado(FakeMessagesListChatModel):
    """Modelo falso que devuelve respuestas predefinidas y acepta herramientas."""

    def bind_tools(self, tools, **kwargs):
        return self


def test_el_agente_invoca_buscar_ofertas_y_responde():
    repositorio = RepositorioOfertasFijo()
    herramientas = HerramientasCandidaturas(repositorio, RecuperadorEspia(), RegistroOfertas(), crear_contactos())
    modelo = ModeloGuionizado(
        responses=[
            AIMessage(
                content="",
                tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "llamada-1"}],
            ),
            AIMessage(content="He encontrado 1 oferta. ¿A cuál quieres postular?"),
        ]
    )
    agente = crear_agente_candidaturas(modelo, herramientas, InMemorySaver())

    resultado = agente.invoke(
        {"messages": [{"role": "user", "content": "Busco trabajo de Python"}]},
        {"configurable": {"thread_id": "prueba"}},
    )

    assert repositorio.consultas == [("python", None)]
    assert "¿A cuál quieres postular?" in resultado["messages"][-1].content


class ModeloQueRegistraHerramientas(ModeloGuionizado):
    herramientas_ofrecidas: list[set[str]] = []

    def bind_tools(self, tools, **kwargs):
        nombres = {t["name"] if isinstance(t, dict) else t.name for t in tools}
        ModeloQueRegistraHerramientas.herramientas_ofrecidas.append(nombres)
        return self


def test_el_agente_no_ofrece_herramientas_de_archivos_ni_subagente_generico():
    ModeloQueRegistraHerramientas.herramientas_ofrecidas = []
    modelo = ModeloQueRegistraHerramientas(responses=[AIMessage(content="¿Qué buscas?")])
    agente = crear_agente_candidaturas(modelo, crear_herramientas(), InMemorySaver())

    agente.invoke({"messages": [{"role": "user", "content": "hola"}]}, {"configurable": {"thread_id": "t"}})

    assert ModeloQueRegistraHerramientas.herramientas_ofrecidas[0] == {
        "buscar_ofertas", "obtener_oferta", "recuperar_datos_candidato", "task"
    }


# --- Borrador en Gmail --------------------------------------------------------

from pathlib import Path  # noqa: E402

from langgraph.types import Command  # noqa: E402

from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador  # noqa: E402
from empleofacil.domain.modelos import BorradorCreado  # noqa: E402


class ServicioBorradoresEspia:
    def __init__(self) -> None:
        self.borradores: list[tuple[str, str]] = []

    def crear_borrador(self, carta, ruta_cv, destinatario):
        self.borradores.append((carta.asunto, destinatario))
        return BorradorCreado("borrador-1", destinatario)


def crear_agente_con_borrador(servicio: ServicioBorradoresEspia):
    registro = RegistroOfertas()
    herramientas = HerramientasCandidaturas(RepositorioOfertasFijo(), RecuperadorEspia(), registro, crear_contactos())
    modelo = ModeloGuionizado(
        responses=[
            AIMessage(content="", tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "1"}]),
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "crear_borrador_gmail",
                    "args": {"identificador_oferta": "ef-001", "asunto": "Candidatura", "cuerpo": "Estimado equipo"},
                    "id": "2",
                }],
            ),
            AIMessage(content="Listo."),
        ]
    )
    borrador = HerramientaBorrador(servicio, registro, crear_contactos(), Path("cv.pdf"))
    return crear_agente_candidaturas(modelo, herramientas, InMemorySaver(), borrador)


def test_el_borrador_no_se_crea_hasta_que_el_candidato_lo_aprueba():
    servicio = ServicioBorradoresEspia()
    agente = crear_agente_con_borrador(servicio)
    configuracion = {"configurable": {"thread_id": "borrador"}}

    agente.invoke({"messages": [{"role": "user", "content": "python"}]}, configuracion)
    assert servicio.borradores == []
    assert agente.get_state(configuracion).interrupts

    agente.invoke(Command(resume={"decisions": [{"type": "approve"}]}), configuracion)
    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]


OFERTA_SIN_CORREO = OfertaEmpleo("adzuna-1", "Backend", "Nubalia", "Madrid", "D", "https://oferta")


def crear_registro_con(oferta: OfertaEmpleo) -> RegistroOfertas:
    registro = RegistroOfertas()
    registro.recordar([oferta])
    return registro


def test_sin_correo_de_contacto_el_borrador_se_crea_sin_destinatario_y_con_el_enlace():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(
        servicio, crear_registro_con(OFERTA_SIN_CORREO), crear_contactos(), Path("cv.pdf")
    )

    resultado = herramienta.crear_borrador("adzuna-1", "A", "C")

    assert servicio.borradores == [("A", None)]
    assert "SIN destinatario" in resultado and "https://oferta" in resultado


def test_el_borrador_usa_el_correo_que_encuentra_el_buscador_de_contactos():
    servicio = ServicioBorradoresEspia()
    buscador = BuscadorContactoFijo([ContactoEmpresa("rrhh@nubalia.es", "hr", 90)])
    herramienta = HerramientaBorrador(
        servicio, crear_registro_con(OFERTA_SIN_CORREO), crear_contactos(buscador), Path("cv.pdf")
    )

    herramienta.crear_borrador("adzuna-1", "A", "C")

    assert servicio.borradores == [("A", "rrhh@nubalia.es")]


class RepositorioOfertasSinCorreo:
    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        return [OFERTA_SIN_CORREO]


def test_buscar_ofertas_muestra_el_correo_encontrado_y_lo_recuerda():
    buscador = BuscadorContactoFijo([ContactoEmpresa("empleo@nubalia.es")])
    registro = RegistroOfertas()
    herramientas = HerramientasCandidaturas(
        RepositorioOfertasSinCorreo(), RecuperadorEspia(), registro, crear_contactos(buscador)
    )

    assert "empleo@nubalia.es" in herramientas.buscar_ofertas("backend")
    assert registro.obtener("adzuna-1").correo_contacto == "empleo@nubalia.es"


def test_buscar_ofertas_incluye_un_extracto_recortado_de_la_descripcion():
    oferta = OfertaEmpleo("a", "T", "E", "U", "palabra " * 200, "https://x")

    extracto = formatear_oferta_listada(oferta).split("\n")[1].strip()

    assert extracto.endswith("…") and len(extracto) <= LONGITUD_EXTRACTO_DESCRIPCION + 1
