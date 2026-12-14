"""Comprueba que la clave de OpenRouter funciona y que el modelo elegido responde.

Uso: python scripts/probar_openrouter.py
"""

import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from empleofacil.config import (
    ConfiguracionIncompletaError,
    cargar_configuracion_openrouter,
)
from empleofacil.infrastructure.llm.openrouter import (
    ClaveOpenRouterInvalidaError,
    consultar_estado_clave,
    crear_modelo_chat,
)


def main() -> int:
    load_dotenv()
    try:
        configuracion = cargar_configuracion_openrouter()
        with httpx.Client(timeout=30) as cliente_http:
            estado = consultar_estado_clave(configuracion, cliente_http)
    except (ConfiguracionIncompletaError, ClaveOpenRouterInvalidaError) as error:
        print(f"❌ {error}")
        return 1

    print(f"✅ Clave válida. Uso: {estado.get('usage')} · Límite: {estado.get('limit')}")

    respuesta = crear_modelo_chat(configuracion).invoke(
        "Responde solo con: EmpleoFácil conectado."
    )
    print(f"✅ Modelo {configuracion.modelo} responde: {respuesta.content}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
