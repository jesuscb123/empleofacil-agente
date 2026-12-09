"""Conversa con el agente de candidaturas desde la terminal (antes de tener la interfaz Gradio).

Muestra cada herramienta que usa el agente para que se vea en qué está trabajando.
Requisitos: .env con OpenRouter y haber ejecutado scripts/indexar_conocimiento.py.
Uso: python scripts/chat_agente.py   (escribe "salir" para terminar)
"""

import sys
import time
import uuid
from pathlib import Path

import httpx
import openai
from dotenv import load_dotenv
from langchain_core.messages import AIMessage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from empleofacil.arranque import construir_agente
from empleofacil.config import ConfiguracionIncompletaError
from empleofacil.presentation.progreso import describir_mensaje, extraer_mensajes

PALABRAS_SALIDA = {"salir", "exit", "quit"}


def conversar_un_turno(agente, mensaje: str, configuracion_conversacion: dict) -> str:
    """Ejecuta un turno mostrando el progreso y devuelve la última respuesta del orquestador."""
    respuesta_final = ""
    inicio = time.monotonic()
    for espacio, actualizacion in agente.stream(
        {"messages": [{"role": "user", "content": mensaje}]},
        configuracion_conversacion,
        stream_mode="updates",
        subgraphs=True,
    ):
        es_subagente = bool(espacio)
        for mensaje_agente in extraer_mensajes(actualizacion):
            for linea in describir_mensaje(mensaje_agente, es_subagente):
                print(f"{linea}   [{time.monotonic() - inicio:.0f}s]", flush=True)
            if not es_subagente and isinstance(mensaje_agente, AIMessage) and mensaje_agente.content:
                respuesta_final = mensaje_agente.content
    return respuesta_final


def main() -> int:
    load_dotenv()
    configuracion_conversacion = {"configurable": {"thread_id": str(uuid.uuid4())}}

    with httpx.Client(timeout=20) as cliente_http:
        try:
            agente = construir_agente(cliente_http)
        except ConfiguracionIncompletaError as error:
            print(f"❌ {error}")
            return 1

        print("Asistente de EmpleoFácil. ¿Qué tipo de empleo buscas? (\"salir\" para terminar)\n")
        while (mensaje := input("Tú: ").strip()).lower() not in PALABRAS_SALIDA:
            if not mensaje:
                continue
            print("  · 🤔 pensando…", flush=True)
            try:
                respuesta = conversar_un_turno(agente, mensaje, configuracion_conversacion)
            except openai.APITimeoutError:
                print("\n❌ El modelo no ha respondido a tiempo. Los modelos gratuitos a veces se saturan: "
                      "prueba de nuevo o cambia OPENROUTER_MODEL en .env.\n")
                continue
            except openai.RateLimitError:
                print("\n❌ Has alcanzado el límite de peticiones del modelo gratuito. "
                      "Espera un poco o cambia OPENROUTER_MODEL en .env.\n")
                continue
            print(f"\nEmpleoFácil: {respuesta}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
