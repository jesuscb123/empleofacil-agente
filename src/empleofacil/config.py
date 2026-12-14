"""Carga de la configuración de la aplicación desde variables de entorno.

Cada función recibe el entorno como parámetro (por defecto, las variables del sistema).
Así los tests pueden pasar un diccionario cualquiera sin tocar el entorno real.
Aquí se validan los valores: si algo está mal, se avisa al arrancar y no a mitad de una conversación.
"""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, TypeVar

from empleofacil.domain.modelos import MAXIMO_CURRICULUMS

Numero = TypeVar("Numero", int, float)

VALORES_VERDADEROS = {"true", "1", "si", "sí"}
SEPARADOR_DATOS_PRIVADOS = ";"
SEPARADOR_RUTAS_CV = ";"
NOMBRE_TOKEN_GMAIL = "token_gmail.json"
URL_LANGFUSE_POR_DEFECTO = "https://cloud.langfuse.com"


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


# --- Lectura de valores sueltos -------------------------------------------------------


def leer_texto(entorno: Mapping[str, str], nombre: str) -> str:
    """Devuelve el valor sin espacios alrededor, o "" si la variable no existe."""
    return entorno.get(nombre, "").strip()


def leer_texto_opcional(entorno: Mapping[str, str], nombre: str) -> str | None:
    return leer_texto(entorno, nombre) or None


def leer_booleano(entorno: Mapping[str, str], nombre: str, por_defecto: bool) -> bool:
    valor = leer_texto(entorno, nombre).lower()
    if not valor:
        return por_defecto
    return valor in VALORES_VERDADEROS


def leer_numero(
    entorno: Mapping[str, str], nombre: str, por_defecto: Numero, tipo: Callable[[str], Numero]
) -> Numero:
    """Lee un número positivo; si la variable no está, usa el valor por defecto."""
    valor = leer_texto(entorno, nombre)
    if not valor:
        return por_defecto
    try:
        numero = tipo(valor)
    except ValueError as error:
        raise ConfiguracionInvalidaError(
            f"{nombre} debe ser un número (valor actual: {valor!r})."
        ) from error
    if numero <= 0:
        raise ConfiguracionInvalidaError(f"{nombre} debe ser mayor que cero.")
    return numero


def leer_lista(entorno: Mapping[str, str], nombre: str, separador: str) -> list[str]:
    """Parte el valor por el separador y descarta los trozos vacíos."""
    trozos = entorno.get(nombre, "").split(separador)
    return [trozo for trozo in trozos if trozo.strip()]


# --- Modelo de lenguaje (OpenRouter) -------------------------------------------------------


@dataclass(frozen=True)
class ConfiguracionOpenRouter:
    api_key: str
    modelo: str
    url_base: str = "https://openrouter.ai/api/v1"
    # Los modelos gratuitos pueden quedarse en cola: mejor fallar con un error claro que colgarse.
    segundos_espera_maximos: int = 90
    reintentos: int = 1
    max_tokens_respuesta: int = 4000
    # Modelo que elige el CV para cada oferta; puede ser uno gratuito o más barato que el del agente.
    modelo_selector_cv: str | None = None

    @property
    def modelo_eleccion_cv(self) -> str:
        """Sin MODELO_SELECTOR_CV se usa el mismo modelo que el agente."""
        return self.modelo_selector_cv or self.modelo


def cargar_configuracion_openrouter(
    entorno: Mapping[str, str] = os.environ,
) -> ConfiguracionOpenRouter:
    """OpenRouter es obligatorio: sin clave o sin modelo se lanza ConfiguracionIncompletaError."""
    api_key = leer_texto(entorno, "OPENROUTER_API_KEY")
    modelo = leer_texto(entorno, "OPENROUTER_MODEL")
    comprobar_obligatorias({"OPENROUTER_API_KEY": api_key, "OPENROUTER_MODEL": modelo})
    return ConfiguracionOpenRouter(
        api_key=api_key,
        modelo=modelo,
        max_tokens_respuesta=leer_numero(entorno, "OPENROUTER_MAX_TOKENS", 4000, int),
        modelo_selector_cv=leer_texto_opcional(entorno, "MODELO_SELECTOR_CV"),
    )


def comprobar_obligatorias(valores_por_variable: dict[str, str]) -> None:
    faltantes = [nombre for nombre, valor in valores_por_variable.items() if not valor]
    if faltantes:
        raise ConfiguracionIncompletaError(faltantes)


# --- Límites de gasto ---------------------------------------------------------------------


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


# --- Fuentes de ofertas y contactos ---------------------------------------------------------


@dataclass(frozen=True)
class CredencialesAdzuna:
    app_id: str
    app_key: str


def cargar_credenciales_adzuna(
    entorno: Mapping[str, str] = os.environ,
) -> CredencialesAdzuna | None:
    """Adzuna es opcional: sin credenciales se devuelve None y solo se usa el catálogo."""
    app_id = leer_texto(entorno, "ADZUNA_APP_ID")
    app_key = leer_texto(entorno, "ADZUNA_APP_KEY")
    if not (app_id and app_key):
        return None
    return CredencialesAdzuna(app_id, app_key)


def cargar_clave_hunter(entorno: Mapping[str, str] = os.environ) -> str | None:
    """Hunter.io es opcional: sin clave, las ofertas sin correo dan borradores sin destinatario."""
    return leer_texto_opcional(entorno, "HUNTER_API_KEY")


# --- Gmail ------------------------------------------------------------------------------------


def cargar_token_gmail(carpeta_privada: Path, entorno: Mapping[str, str] = os.environ) -> str | None:
    """Token de GMAIL_TOKEN_JSON (secreto del Space) o, si no está, de data/privado/token_gmail.json."""
    token_json = leer_texto(entorno, "GMAIL_TOKEN_JSON")
    if token_json:
        return token_json
    ruta_token = carpeta_privada / NOMBRE_TOKEN_GMAIL
    if ruta_token.exists():
        return ruta_token.read_text(encoding="utf-8").strip() or None
    return None


# --- CV del chat de terminal ------------------------------------------------------------------


def buscar_rutas_cv(carpeta_privada: Path, entorno: Mapping[str, str] = os.environ) -> list[Path]:
    """Los CV indicados en CV_RUTA (separados por ";") o, si no, los PDF de data/privado.

    Se devuelven como mucho MAXIMO_CURRICULUMS, por orden alfabético, y solo los que existen.
    """
    rutas_configuradas = leer_lista(entorno, "CV_RUTA", SEPARADOR_RUTAS_CV)
    if rutas_configuradas:
        candidatas = [Path(ruta.strip()) for ruta in rutas_configuradas]
    else:
        candidatas = sorted(carpeta_privada.glob("*.pdf"))
    return [ruta for ruta in candidatas if ruta.exists()][:MAXIMO_CURRICULUMS]


# --- Space de Hugging Face ------------------------------------------------------------------


@dataclass(frozen=True)
class ConfiguracionSpace:
    """Protecciones del Space público de Hugging Face."""

    clave_acceso: str | None  # Sin clave, cualquiera con el enlace puede usarlo.
    presupuesto_total_usd: float  # Tope de gasto sumando todas las sesiones del Space.


def cargar_configuracion_space(entorno: Mapping[str, str] = os.environ) -> ConfiguracionSpace:
    return ConfiguracionSpace(
        clave_acceso=leer_texto_opcional(entorno, "CLAVE_ACCESO"),
        presupuesto_total_usd=leer_numero(entorno, "PRESUPUESTO_TOTAL_USD", 5.0, float),
    )


# --- Trazas (Langfuse) ---------------------------------------------------------------------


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
    public_key = leer_texto(entorno, "LANGFUSE_PUBLIC_KEY")
    secret_key = leer_texto(entorno, "LANGFUSE_SECRET_KEY")
    if not (public_key and secret_key):
        return None
    return ConfiguracionTrazas(
        public_key=public_key,
        secret_key=secret_key,
        url_base=leer_texto(entorno, "LANGFUSE_BASE_URL") or URL_LANGFUSE_POR_DEFECTO,
        trazas_publicas=leer_booleano(entorno, "TRAZAS_PUBLICAS", por_defecto=True),
        terminos_privados=leer_lista(entorno, "DATOS_PRIVADOS_TRAZAS", SEPARADOR_DATOS_PRIVADOS),
    )
