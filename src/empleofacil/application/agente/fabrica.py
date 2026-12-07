"""Construcción del agente de candidaturas con DeepAgents."""

from deepagents import SubAgent, create_deep_agent
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver

from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.application.agente.instrucciones import (
    INSTRUCCIONES_ORQUESTADOR,
    INSTRUCCIONES_REDACTOR,
    INSTRUCCIONES_VERIFICADOR,
)


def crear_agente_candidaturas(
    modelo: BaseChatModel,
    herramientas: HerramientasCandidaturas,
    memoria_conversacion: BaseCheckpointSaver,
):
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

    return create_deep_agent(
        model=modelo,
        tools=[
            disponibles["buscar_ofertas"],
            disponibles["obtener_oferta"],
            disponibles["recuperar_datos_candidato"],
        ],
        system_prompt=INSTRUCCIONES_ORQUESTADOR,
        subagents=[redactor, verificador],
        checkpointer=memoria_conversacion,
        name="agente-candidaturas-empleofacil",
    )
