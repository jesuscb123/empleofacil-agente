"""Acceso a modelos de lenguaje a través de OpenRouter (API compatible con OpenAI)."""

import httpx
from langchain_openai import ChatOpenAI

from empleofacil.config import ConfiguracionOpenRouter


class ClaveOpenRouterInvalidaError(Exception):
    """OpenRouter rechazó la clave de API."""


def crear_modelo_chat(configuracion: ConfiguracionOpenRouter) -> ChatOpenAI:
    return ChatOpenAI(
        model=configuracion.modelo,
        api_key=configuracion.api_key,
        base_url=configuracion.url_base,
        timeout=configuracion.segundos_espera_maximos,
        max_retries=configuracion.reintentos,
    )


def consultar_estado_clave(
    configuracion: ConfiguracionOpenRouter, cliente_http: httpx.Client
) -> dict:
    """Devuelve el uso y el límite de la clave según el endpoint /key de OpenRouter."""
    respuesta = cliente_http.get(
        f"{configuracion.url_base}/key",
        headers={"Authorization": f"Bearer {configuracion.api_key}"},
    )
    if respuesta.status_code == 401:
        raise ClaveOpenRouterInvalidaError("La clave de OpenRouter no es válida.")
    respuesta.raise_for_status()
    return respuesta.json()["data"]
