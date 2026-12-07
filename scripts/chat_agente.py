"""Conversa con el agente de candidaturas desde la terminal (antes de tener la interfaz Gradio).

Requisitos: .env con OpenRouter y haber ejecutado scripts/indexar_conocimiento.py.
Uso: python scripts/chat_agente.py   (escribe "salir" para terminar)
"""

import sys
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from empleofacil.arranque import construir_agente
from empleofacil.config import ConfiguracionIncompletaError

PALABRAS_SALIDA = {"salir", "exit", "quit"}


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
            resultado = agente.invoke(
                {"messages": [{"role": "user", "content": mensaje}]}, configuracion_conversacion
            )
            print(f"\nEmpleoFácil: {resultado['messages'][-1].content}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
