"""Correos genéricos de empresas a través de Hunter.io (https://hunter.io/api-documentation/v2)."""

import httpx

from empleofacil.domain.errores import ErrorBusquedaContacto
from empleofacil.domain.modelos import ContactoEmpresa

URL_BUSQUEDA_DOMINIO = "https://api.hunter.io/v2/domain-search"
# El plan gratuito no permite pedir más de 10 resultados por búsqueda.
RESULTADOS_MAXIMOS_PLAN_GRATUITO = 10


class BuscadorContactoHunter:
    """Busca por nombre de empresa y pide solo buzones genéricos (type=generic).

    Así nunca se obtienen correos de personas concretas, que serían datos personales (RGPD).
    """

    def __init__(self, api_key: str, cliente_http: httpx.Client) -> None:
        self._api_key = api_key
        self._cliente_http = cliente_http

    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        correos = self._pedir_correos(empresa)
        return [self._a_contacto(correo) for correo in correos if correo.get("type") == "generic"]

    def _pedir_correos(self, empresa: str) -> list[dict]:
        parametros = {
            "company": empresa,
            "type": "generic",
            "limit": RESULTADOS_MAXIMOS_PLAN_GRATUITO,
            "api_key": self._api_key,
        }
        try:
            respuesta = self._cliente_http.get(URL_BUSQUEDA_DOMINIO, params=parametros)
            respuesta.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise ErrorBusquedaContacto(describir_error_hunter(error.response.status_code)) from error
        except httpx.HTTPError as error:
            raise ErrorBusquedaContacto(f"No se pudo contactar con Hunter: {error}") from error

        return respuesta.json().get("data", {}).get("emails", [])

    @staticmethod
    def _a_contacto(correo: dict) -> ContactoEmpresa:
        return ContactoEmpresa(
            correo=correo["value"],
            departamento=correo.get("department"),
            confianza=correo.get("confidence") or 0,
        )


def describir_error_hunter(codigo_estado: int) -> str:
    """Explica en palabras sencillas los códigos de error que devuelve Hunter."""
    motivos = {
        401: "la clave HUNTER_API_KEY no es válida",
        403: "se ha superado el límite de peticiones por segundo",
        429: "se han agotado los créditos del mes",
    }
    return f"Hunter no ha respondido: {motivos.get(codigo_estado, f'error HTTP {codigo_estado}')}."
