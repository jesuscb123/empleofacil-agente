"""Punto de entrada del Space de Hugging Face (también se puede ejecutar en local: python app.py)."""

import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from empleofacil.arranque import CARPETA_PRIVADA, construir_fabrica_sesiones
from empleofacil.config import (
    cargar_configuracion_openrouter,
    cargar_configuracion_space,
    cargar_configuracion_trazas,
    cargar_limites_gasto,
    cargar_token_gmail,
)
from empleofacil.presentation.interfaz_gradio import InterfazCandidaturas
from empleofacil.sesiones import LimitesSesion


def main() -> None:
    load_dotenv()
    configuracion_space = cargar_configuracion_space()
    limites_gasto = cargar_limites_gasto()
    limites = LimitesSesion(
        presupuesto_sesion_usd=limites_gasto.presupuesto_sesion_usd,
        presupuesto_total_usd=configuracion_space.presupuesto_total_usd,
        pasos_maximos_agente=limites_gasto.pasos_maximos_agente,
    )
    fabrica = construir_fabrica_sesiones(
        httpx.Client(timeout=20),
        cargar_configuracion_openrouter(),
        cargar_token_gmail(CARPETA_PRIVADA),
        cargar_configuracion_trazas(),
        limites,
    )
    pagina = InterfazCandidaturas(fabrica).construir()

    clave = configuracion_space.clave_acceso
    pagina.launch(
        # Cualquier nombre de usuario vale: solo se comprueba la contraseña.
        auth=(lambda _usuario, contrasena: contrasena == clave) if clave else None,
        auth_message="Demo de EmpleoFácil. Introduce cualquier usuario y la contraseña que te han facilitado.",
        # Sin el servidor Node de renderizado: evita procesos hijo que chocan con las trazas de Langfuse.
        ssr_mode=False,
    )


if __name__ == "__main__":
    main()
