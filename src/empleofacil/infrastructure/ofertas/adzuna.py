"""Ofertas reales de España a través de la API de Adzuna (https://developer.adzuna.com)."""

import httpx

from empleofacil.config import CredencialesAdzuna
from empleofacil.domain.errores import ErrorFuenteOfertas
from empleofacil.domain.modelos import EMPRESA_NO_INDICADA, OfertaEmpleo

URL_BUSQUEDA_ESPANA = "https://api.adzuna.com/v1/api/jobs/es/search/1"


class ErrorAdzuna(ErrorFuenteOfertas):
    """Adzuna rechazó la petición o no respondió correctamente."""


class RepositorioOfertasAdzuna:
    """Implementa el puerto RepositorioOfertas. El cliente HTTP se inyecta para poder simularlo en los tests."""

    def __init__(
        self,
        credenciales: CredencialesAdzuna,
        cliente_http: httpx.Client,
        resultados_por_pagina: int = 10,
    ) -> None:
        self._credenciales = credenciales
        self._cliente_http = cliente_http
        self._resultados_por_pagina = resultados_por_pagina

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        resultados = self._pedir_resultados(self._parametros_busqueda(consulta, ubicacion))
        return [self._a_oferta(resultado) for resultado in resultados]

    def _parametros_busqueda(self, consulta: str, ubicacion: str | None) -> dict:
        parametros = {
            "app_id": self._credenciales.app_id,
            "app_key": self._credenciales.app_key,
            "what": consulta,
            "results_per_page": self._resultados_por_pagina,
            "content-type": "application/json",
        }
        if ubicacion:
            parametros["where"] = ubicacion
        return parametros

    def _pedir_resultados(self, parametros: dict) -> list[dict]:
        try:
            respuesta = self._cliente_http.get(URL_BUSQUEDA_ESPANA, params=parametros)
            respuesta.raise_for_status()
        except httpx.HTTPError as error:
            raise ErrorAdzuna(f"No se pudieron obtener ofertas de Adzuna: {error}") from error

        return respuesta.json().get("results", [])

    @staticmethod
    def _a_oferta(resultado: dict) -> OfertaEmpleo:
        # Adzuna no publica el correo de contacto: se busca después con BuscadorContactoEmpresa.
        return OfertaEmpleo(
            identificador=f"adzuna-{resultado['id']}",
            titulo=resultado.get("title", ""),
            empresa=resultado.get("company", {}).get("display_name", EMPRESA_NO_INDICADA),
            ubicacion=resultado.get("location", {}).get("display_name", ""),
            descripcion=resultado.get("description", ""),
            url=resultado.get("redirect_url", ""),
            correo_contacto=None,
        )
