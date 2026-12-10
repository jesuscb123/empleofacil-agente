"""Carga de la configuración de la aplicación desde variables de entorno."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


class ConfiguracionInvalidaError(Exception):
    """Una variable de entorno tiene un valor que no se puede interpretar."""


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
    max_tokens_respuesta: int = 4000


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

    return ConfiguracionOpenRouter(
        api_key=api_key,
        modelo=modelo,
        max_tokens_respuesta=leer_numero(entorno, "OPENROUTER_MAX_TOKENS", 4000, int),
    )


@dataclass(frozen=True)
class LimitesGasto:
    """Topes para no consumir el saldo de golpe al probar modelos de pago."""

    presupuesto_sesion_usd: float
    pasos_maximos_agente: int


def cargar_limites_gasto(entorno: Mapping[str, str] = os.environ) -> LimitesGasto:
    return LimitesGasto(
        presupuesto_sesion_usd=leer_numero(entorno, "PRESUPUESTO_SESION_USD", 0.50, float),
        pasos_maximos_agente=leer_numero(entorno, "PASOS_MAXIMOS_AGENTE", 40, int),
    )


def leer_numero(entorno: Mapping[str, str], nombre: str, por_defecto, tipo):
    valor = entorno.get(nombre, "").strip()
    if not valor:
        return por_defecto
    try:
        numero = tipo(valor)
    except ValueError as error:
        raise ConfiguracionInvalidaError(f"{nombre} debe ser un número (valor actual: {valor!r}).") from error
    if numero <= 0:
        raise ConfiguracionInvalidaError(f"{nombre} debe ser mayor que cero.")
    return numero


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


def cargar_clave_hunter(entorno: Mapping[str, str] = os.environ) -> str | None:
    """Hunter.io es opcional: sin clave, las ofertas sin correo dan borradores sin destinatario."""
    return entorno.get("HUNTER_API_KEY", "").strip() or None


NOMBRE_TOKEN_GMAIL = "token_gmail.json"


@dataclass(frozen=True)
class ConfiguracionGmail:
    token_json: str
    ruta_cv: Path


def cargar_token_gmail(carpeta_privada: Path, entorno: Mapping[str, str] = os.environ) -> str | None:
    """Token de GMAIL_TOKEN_JSON (secreto del Space) o de data/privado/token_gmail.json."""
    token_json = entorno.get("GMAIL_TOKEN_JSON", "").strip()
    ruta_token = carpeta_privada / NOMBRE_TOKEN_GMAIL
    if not token_json and ruta_token.exists():
        token_json = ruta_token.read_text(encoding="utf-8")
    return token_json or None


def cargar_configuracion_gmail(
    carpeta_privada: Path, entorno: Mapping[str, str] = os.environ
) -> ConfiguracionGmail | None:
    """Gmail es opcional: devuelve None si falta el token o el CV.

    El CV se toma de CV_RUTA o del primer PDF de data/privado.
    """
    token_json = cargar_token_gmail(carpeta_privada, entorno)
    ruta_cv_configurada = entorno.get("CV_RUTA", "").strip()
    ruta_cv = Path(ruta_cv_configurada) if ruta_cv_configurada else next(
        iter(sorted(carpeta_privada.glob("*.pdf"))), None
    )

    if not token_json or ruta_cv is None or not ruta_cv.exists():
        return None
    return ConfiguracionGmail(token_json=token_json, ruta_cv=ruta_cv)


@dataclass(frozen=True)
class ConfiguracionSpace:
    """Protecciones del Space público de Hugging Face."""

    clave_acceso: str | None  # Sin clave, cualquiera con el enlace puede usarlo.
    presupuesto_total_usd: float  # Tope de gasto sumando todas las sesiones del Space.


def cargar_configuracion_space(entorno: Mapping[str, str] = os.environ) -> ConfiguracionSpace:
    return ConfiguracionSpace(
        clave_acceso=entorno.get("CLAVE_ACCESO", "").strip() or None,
        presupuesto_total_usd=leer_numero(entorno, "PRESUPUESTO_TOTAL_USD", 5.0, float),
    )


@dataclass(frozen=True)
class ConfiguracionTrazas:
    public_key: str
    secret_key: str
    url_base: str
    trazas_publicas: bool
    terminos_privados: list[str]


def cargar_configuracion_trazas(entorno: Mapping[str, str] = os.environ) -> ConfiguracionTrazas | None:
    """Langfuse es opcional: devuelve None si faltan las claves.

    DATOS_PRIVADOS_TRAZAS: textos separados por ";" que se ocultarán en las trazas
    (nombre completo, dirección...). Correos, teléfonos y DNI se ocultan siempre.
    """
    public_key = entorno.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = entorno.get("LANGFUSE_SECRET_KEY", "").strip()
    if not (public_key and secret_key):
        return None
    return ConfiguracionTrazas(
        public_key=public_key,
        secret_key=secret_key,
        url_base=entorno.get("LANGFUSE_BASE_URL", "").strip() or "https://cloud.langfuse.com",
        trazas_publicas=entorno.get("TRAZAS_PUBLICAS", "true").strip().lower() in {"true", "1", "si", "sí"},
        terminos_privados=[t for t in entorno.get("DATOS_PRIVADOS_TRAZAS", "").split(";") if t.strip()],
    )
