"""Acceso a modelos de lenguaje a través de OpenRouter (API compatible con OpenAI)."""

import httpx
import openai
from langchain_openai import ChatOpenAI

from empleofacil.config import ConfiguracionOpenRouter
from empleofacil.domain.errores import LimitePeticionesError, ModeloSinRespuestaError


class ClaveOpenRouterInvalidaError(Exception):
    """OpenRouter rechazó la clave de API."""


def crear_modelo_chat(configuracion: ConfiguracionOpenRouter) -> ChatOpenAI:
    """OpenRouter habla el mismo idioma que la API de OpenAI, así que se usa su cliente."""
    return ChatOpenAI(
        model=configuracion.modelo,
        api_key=configuracion.api_key,
        base_url=configuracion.url_base,
        timeout=configuracion.segundos_espera_maximos,
        max_retries=configuracion.reintentos,
        max_tokens=configuracion.max_tokens_respuesta,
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


def traducir_error_openrouter(error: Exception) -> Exception:
    """Convierte los errores de la librería de OpenAI en errores del dominio.

    Así el resto de la aplicación no necesita saber qué librería se usa para hablar con el modelo.
    Si el error no es uno de los conocidos, se devuelve tal cual.
    """
    if isinstance(error, openai.APITimeoutError):
        return ModeloSinRespuestaError("El modelo no ha respondido a tiempo.")
    if isinstance(error, openai.RateLimitError):
        return LimitePeticionesError("Demasiadas peticiones al modelo.")
    return error


class MedidorGastoOpenRouter:
    """Implementa el puerto MedidorGasto con el uso acumulado de la clave en OpenRouter.

    Al crearse apunta el uso actual; después resta ese valor para saber lo gastado desde entonces.
    """

    def __init__(self, configuracion: ConfiguracionOpenRouter, cliente_http: httpx.Client) -> None:
        self._configuracion = configuracion
        self._cliente_http = cliente_http
        self._uso_inicial = self._uso_actual()

    def gasto_desde_inicio(self) -> float:
        return self._uso_actual() - self._uso_inicial

    def _uso_actual(self) -> float:
        return float(consultar_estado_clave(self._configuracion, self._cliente_http).get("usage") or 0)
