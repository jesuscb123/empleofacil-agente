"""Carga de la configuración de la aplicación desde variables de entorno."""

import os
from dataclasses import dataclass
from typing import Mapping


class ConfiguracionIncompletaError(Exception):
    """Falta una o más variables de entorno obligatorias."""

    def __init__(self, variables_faltantes: list[str]) -> None:
        self.variables_faltantes = variables_faltantes
        super().__init__(
            "Faltan variables de entorno obligatorias: "
            + ", ".join(variables_faltantes)
            + ". Revisa tu archivo .env (usa .env.example como plantilla)."
        )


@dataclass(frozen=True)
class ConfiguracionOpenRouter:
    api_key: str
    modelo: str
    url_base: str = "https://openrouter.ai/api/v1"
    # Los modelos gratuitos pueden quedarse en cola: mejor fallar con un error claro que colgarse.
    segundos_espera_maximos: int = 90
    reintentos: int = 1


def cargar_configuracion_openrouter(
    entorno: Mapping[str, str] = os.environ,
) -> ConfiguracionOpenRouter:
    """Lee la configuración de OpenRouter; el entorno se inyecta para poder testearla."""
    api_key = entorno.get("OPENROUTER_API_KEY", "").strip()
    modelo = entorno.get("OPENROUTER_MODEL", "").strip()

    faltantes = [
        nombre
        for nombre, valor in (("OPENROUTER_API_KEY", api_key), ("OPENROUTER_MODEL", modelo))
        if not valor
    ]
    if faltantes:
        raise ConfiguracionIncompletaError(faltantes)

    return ConfiguracionOpenRouter(api_key=api_key, modelo=modelo)


@dataclass(frozen=True)
class CredencialesAdzuna:
    app_id: str
    app_key: str


def cargar_credenciales_adzuna(
    entorno: Mapping[str, str] = os.environ,
) -> CredencialesAdzuna | None:
    """Adzuna es opcional: sin credenciales se devuelve None y solo se usa el catálogo."""
    app_id = entorno.get("ADZUNA_APP_ID", "").strip()
    app_key = entorno.get("ADZUNA_APP_KEY", "").strip()
    return CredencialesAdzuna(app_id, app_key) if app_id and app_key else None
