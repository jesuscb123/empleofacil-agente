"""Punto de entrada del Space de Hugging Face (también se puede ejecutar en local: python app.py).

Gradio en los Spaces busca una variable `demo` a nivel de módulo; si no la encuentra, la app se
detiene nada más arrancar. Por eso la página se construye fuera de cualquier función.
"""

# En hardware ZeroGPU de Hugging Face, `spaces` debe importarse antes que torch (lo carga
# sentence-transformers). En CPU o en local no existe y no hace falta.
try:
    import spaces  # noqa: F401
except ImportError:
    pass

import logging
import sys
from pathlib import Path
from typing import Callable

import gradio as gr
import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from empleofacil.arranque import CARPETA_PRIVADA, construir_fabrica_sesiones, describir_fuentes_externas
from empleofacil.config import (
    ConfiguracionSpace,
    cargar_configuracion_openrouter,
    cargar_configuracion_space,
    cargar_configuracion_trazas,
    cargar_limites_gasto,
    cargar_token_gmail,
)
from empleofacil.presentation.estilo import opciones_de_aspecto
from empleofacil.presentation.interfaz_gradio import InterfazCandidaturas
from empleofacil.sesiones import LimitesSesion

MENSAJE_ACCESO = "Demo de EmpleoFácil. Introduce cualquier usuario y la contraseña que te han facilitado."


def calcular_limites(configuracion_space: ConfiguracionSpace) -> LimitesSesion:
    limites_gasto = cargar_limites_gasto()
    return LimitesSesion(
        presupuesto_sesion_usd=limites_gasto.presupuesto_sesion_usd,
        presupuesto_total_usd=configuracion_space.presupuesto_total_usd,
        pasos_maximos_agente=limites_gasto.pasos_maximos_agente,
    )


def construir_demo(configuracion_space: ConfiguracionSpace) -> gr.Blocks:
    fabrica = construir_fabrica_sesiones(
        httpx.Client(timeout=20),
        cargar_configuracion_openrouter(),
        cargar_token_gmail(CARPETA_PRIVADA),
        cargar_configuracion_trazas(),
        calcular_limites(configuracion_space),
    )
    return InterfazCandidaturas(fabrica).construir()


def validador_contrasena(clave: str | None) -> Callable[[str, str], bool] | None:
    """Sin clave no se pide contraseña. Cualquier nombre de usuario vale: solo se comprueba la contraseña."""
    if not clave:
        return None

    def contrasena_correcta(_usuario: str, contrasena: str) -> bool:
        return contrasena == clave

    return contrasena_correcta


# WARNING y no INFO: a nivel INFO httpx escribiría las URL de Adzuna y Hunter con sus claves.
logging.basicConfig(level=logging.WARNING, format="⚠️  %(name)s: %(message)s")
load_dotenv()
print(describir_fuentes_externas())
configuracion_space = cargar_configuracion_space()
demo = construir_demo(configuracion_space)

if __name__ == "__main__":
    demo.launch(
        auth=validador_contrasena(configuracion_space.clave_acceso),
        auth_message=MENSAJE_ACCESO,
        # Sin el servidor Node de renderizado: evita procesos hijo que chocan con las trazas de Langfuse.
        ssr_mode=False,
        **opciones_de_aspecto(),
    )
