"""Construcción del agente de candidaturas con DeepAgents."""

from deepagents import (
    GeneralPurposeSubagentProfile,
    HarnessProfile,
    SubAgent,
    create_deep_agent,
    register_harness_profile,
)
from deepagents._models import get_model_provider
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver

from empleofacil.application.agente.herramienta_borrador import (
    NOMBRE_HERRAMIENTA_BORRADOR,
    HerramientaBorrador,
)
from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.application.agente.instrucciones import (
    INSTRUCCIONES_ORQUESTADOR,
    INSTRUCCIONES_REDACTOR,
    INSTRUCCIONES_VERIFICADOR,
)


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


def aplicar_perfil_sin_archivos(modelo: BaseChatModel) -> None:
    """DeepAgents asocia los perfiles al proveedor del modelo (p. ej. "openai" para OpenRouter)."""
    register_harness_profile(get_model_provider(modelo), PERFIL_SOLO_HERRAMIENTAS_PROPIAS)


def crear_agente_candidaturas(
    modelo: BaseChatModel,
    herramientas: HerramientasCandidaturas,
    memoria_conversacion: BaseCheckpointSaver,
    herramienta_borrador: HerramientaBorrador | None = None,
):
    """Sin herramienta_borrador el agente prepara cartas pero no crea borradores (útil sin Gmail)."""
    aplicar_perfil_sin_archivos(modelo)
    disponibles = herramientas.como_herramientas_langchain()

    redactor = SubAgent(
        name="redactor-cartas",
        description=(
            "Redacta la carta de presentación para UNA oferta. Pásale el identificador de la "
            "oferta y cualquier preferencia del candidato."
        ),
        system_prompt=INSTRUCCIONES_REDACTOR,
        tools=[
            disponibles["obtener_oferta"],
            disponibles["consultar_guia_cartas"],
            disponibles["recuperar_datos_candidato"],
        ],
    )
    verificador = SubAgent(
        name="verificador-cartas",
        description="Comprueba que una carta no contiene datos del candidato inventados. Pásale la carta completa.",
        system_prompt=INSTRUCCIONES_VERIFICADOR,
        tools=[disponibles["recuperar_datos_candidato"]],
    )

    herramientas_orquestador = [
        disponibles["buscar_ofertas"],
        disponibles["obtener_oferta"],
        disponibles["recuperar_datos_candidato"],
    ]
    if herramienta_borrador:
        herramientas_orquestador.append(herramienta_borrador.como_herramienta_langchain())

    return create_deep_agent(
        model=modelo,
        tools=herramientas_orquestador,
        system_prompt=INSTRUCCIONES_ORQUESTADOR,
        subagents=[redactor, verificador],
        checkpointer=memoria_conversacion,
        # Decisión humana: el candidato aprueba o rechaza cada borrador antes de crearlo.
        interrupt_on={NOMBRE_HERRAMIENTA_BORRADOR: {"allowed_decisions": ["approve", "reject"]}},
        name="agente-candidaturas-empleofacil",
    )
