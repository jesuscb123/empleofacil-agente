"""Construcción del agente de candidaturas con DeepAgents.

El agente tiene un orquestador (habla con el candidato) y dos subagentes especializados:
uno redacta la carta y otro comprueba que no se inventa nada del candidato.
"""

from dataclasses import dataclass

from deepagents import (
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    SubAgent,
    create_deep_agent,
    register_harness_profile,
)
from deepagents._models import get_model_provider
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver

from empleofacil.application.agente.herramienta_borrador import (
    NOMBRE_HERRAMIENTA_BORRADOR,
    HerramientaBorrador,
)
from empleofacil.application.agente.herramienta_curriculum import HerramientaEleccionCurriculum
from empleofacil.application.agente.herramientas import (
    BUSCAR_OFERTAS,
    CONSULTAR_GUIA_CARTAS,
    OBTENER_OFERTA,
    RECUPERAR_DATOS_CANDIDATO,
    HerramientasCandidaturas,
)
from empleofacil.application.agente.instrucciones import (
    INSTRUCCIONES_ORQUESTADOR,
    INSTRUCCIONES_REDACTOR,
    INSTRUCCIONES_VERIFICADOR,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.eleccion_curriculum import (
    RegistroEleccionesCurriculum,
    ServicioEleccionCurriculum,
)
from empleofacil.application.puertos import AgenteConversacional, SelectorCurriculum
from empleofacil.domain.puertos import (
    RecuperadorConocimiento,
    RepositorioOfertas,
    ServicioBorradores,
)

NOMBRE_AGENTE = "agente-candidaturas-empleofacil"
NOMBRE_REDACTOR = "redactor-cartas"
NOMBRE_VERIFICADOR = "verificador-cartas"

# DeepAgents añade por defecto herramientas de archivos (ls, glob, grep, read_file...) sobre un
# sistema de archivos virtual vacío. El agente perdía minutos explorándolo en vez de usar el RAG,
# así que se ocultan, igual que el subagente genérico.
HERRAMIENTAS_DE_ARCHIVOS = frozenset(
    {"ls", "read_file", "write_file", "edit_file", "delete", "glob", "grep", "execute"}
)
PERFIL_SOLO_HERRAMIENTAS_PROPIAS = HarnessProfile(
    excluded_tools=HERRAMIENTAS_DE_ARCHIVOS,
    general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False),
)
# Decisión humana: el candidato aprueba o rechaza cada borrador antes de crearlo.
APROBACION_DEL_BORRADOR = {NOMBRE_HERRAMIENTA_BORRADOR: {"allowed_decisions": ["approve", "reject"]}}


def aplicar_perfil_sin_archivos(modelo: BaseChatModel) -> None:
    """DeepAgents asocia los perfiles al proveedor del modelo (p. ej. "openai" para OpenRouter)."""
    register_harness_profile(get_model_provider(modelo), PERFIL_SOLO_HERRAMIENTAS_PROPIAS)


def crear_subagente_redactor(herramientas: dict[str, BaseTool]) -> SubAgent:
    return SubAgent(
        name=NOMBRE_REDACTOR,
        description=(
            "Redacta la carta de presentación para UNA oferta. Pásale el identificador de la "
            "oferta y cualquier preferencia del candidato."
        ),
        system_prompt=INSTRUCCIONES_REDACTOR,
        tools=[
            herramientas[OBTENER_OFERTA],
            herramientas[CONSULTAR_GUIA_CARTAS],
            herramientas[RECUPERAR_DATOS_CANDIDATO],
        ],
    )


def crear_subagente_verificador(herramientas: dict[str, BaseTool]) -> SubAgent:
    return SubAgent(
        name=NOMBRE_VERIFICADOR,
        description="Comprueba que una carta no contiene datos del candidato inventados. Pásale la carta completa.",
        system_prompt=INSTRUCCIONES_VERIFICADOR,
        tools=[herramientas[RECUPERAR_DATOS_CANDIDATO]],
    )


def seleccionar_herramientas_orquestador(
    herramientas: dict[str, BaseTool],
    herramienta_borrador: HerramientaBorrador | None,
    herramienta_eleccion_cv: HerramientaEleccionCurriculum | None = None,
) -> list[BaseTool]:
    seleccionadas = [
        herramientas[BUSCAR_OFERTAS],
        herramientas[OBTENER_OFERTA],
        herramientas[RECUPERAR_DATOS_CANDIDATO],
    ]
    if herramienta_eleccion_cv:
        seleccionadas.append(herramienta_eleccion_cv.como_herramienta_langchain())
    if herramienta_borrador:
        seleccionadas.append(herramienta_borrador.como_herramienta_langchain())
    return seleccionadas


def crear_agente_candidaturas(
    modelo: BaseChatModel,
    herramientas: HerramientasCandidaturas,
    memoria_conversacion: BaseCheckpointSaver,
    herramienta_borrador: HerramientaBorrador | None = None,
    herramienta_eleccion_cv: HerramientaEleccionCurriculum | None = None,
) -> AgenteConversacional:
    """Sin herramienta_borrador el agente prepara cartas pero no crea borradores (útil sin Gmail).

    Sin herramienta_eleccion_cv (no hay CV cargados) el agente busca en todo lo indexado.
    """
    aplicar_perfil_sin_archivos(modelo)
    disponibles = herramientas.como_herramientas_langchain()
    return create_deep_agent(
        model=modelo,
        tools=seleccionar_herramientas_orquestador(disponibles, herramienta_borrador, herramienta_eleccion_cv),
        system_prompt=INSTRUCCIONES_ORQUESTADOR,
        subagents=[crear_subagente_redactor(disponibles), crear_subagente_verificador(disponibles)],
        checkpointer=memoria_conversacion,
        interrupt_on=APROBACION_DEL_BORRADOR,
        name=NOMBRE_AGENTE,
    )


@dataclass(frozen=True)
class AgenteMontado:
    agente: AgenteConversacional
    puede_crear_borradores: bool
    elecciones_curriculum: RegistroEleccionesCurriculum  # Para mostrarlas y cambiarlas desde la interfaz.


def montar_agente_candidato(
    modelo: BaseChatModel,
    repositorio_ofertas: RepositorioOfertas,
    recuperador: RecuperadorConocimiento,
    contactos: ServicioContactoOfertas,
    memoria_conversacion: BaseCheckpointSaver,
    servicio_borradores: ServicioBorradores | None = None,
    curriculums: CurriculumsCandidato | None = None,
    selector_curriculum: SelectorCurriculum | None = None,
) -> AgenteMontado:
    """Junta todas las piezas del agente de un candidato (lo usan el chat de terminal y el Space).

    Las herramientas de elegir CV y de borradores solo se ofrecen si hay CV y un selector que
    decida (el borrador adjunta siempre el CV elegido); la de borradores, además, si hay correo.
    """
    registro = RegistroOfertas()  # Compartido por las herramientas de búsqueda, CV y borrador.
    elecciones = RegistroEleccionesCurriculum()  # Compartido por la elección, la búsqueda y la interfaz.
    herramientas = HerramientasCandidaturas(repositorio_ofertas, recuperador, registro, contactos, elecciones)
    eleccion_curriculum = (
        ServicioEleccionCurriculum(selector_curriculum, elecciones, curriculums)
        if selector_curriculum and curriculums
        else None
    )
    herramienta_eleccion_cv = (
        HerramientaEleccionCurriculum(eleccion_curriculum, registro) if eleccion_curriculum else None
    )
    herramienta_borrador = (
        HerramientaBorrador(servicio_borradores, registro, contactos, eleccion_curriculum)
        if servicio_borradores and eleccion_curriculum
        else None
    )
    agente = crear_agente_candidaturas(
        modelo, herramientas, memoria_conversacion, herramienta_borrador, herramienta_eleccion_cv
    )
    return AgenteMontado(
        agente=agente,
        puede_crear_borradores=herramienta_borrador is not None,
        elecciones_curriculum=elecciones,
    )
