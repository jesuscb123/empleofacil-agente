"""Conversa con el agente de candidaturas desde la terminal (antes de tener la interfaz Gradio).

Muestra cada herramienta que usa el agente y lo gastado en la sesión. Antes de cada llamada
al modelo comprueba el gasto y corta en cuanto se supera PRESUPUESTO_SESION_USD.
Requisitos: .env con OpenRouter y haber ejecutado scripts/indexar_conocimiento.py.

Uso:
  python scripts/chat_agente.py                                   (modelo de OPENROUTER_MODEL)
  python scripts/chat_agente.py --modelo anthropic/claude-sonnet-5.5   (para comparar modelos)
Escribe "salir" para terminar.
"""

import argparse
import dataclasses
import sys
import uuid
from pathlib import Path
from typing import Callable

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from empleofacil.application.agente.fabrica import AgenteMontado
from empleofacil.application.conversacion import ConversacionCandidatura
from empleofacil.arranque import (
    CARPETA_PRIVADA,
    IndiceVacioError,
    construir_agente,
    construir_trazador,
)
from empleofacil.config import (
    ConfiguracionIncompletaError,
    ConfiguracionInvalidaError,
    ConfiguracionOpenRouter,
    LimitesGasto,
    buscar_rutas_cv,
    cargar_configuracion_openrouter,
    cargar_configuracion_trazas,
    cargar_limites_gasto,
    cargar_token_gmail,
)
from empleofacil.infrastructure.llm.openrouter import (
    MedidorGastoOpenRouter,
    traducir_error_openrouter,
)
from empleofacil.infrastructure.llm.presupuesto import (
    ContadorCostePorLlamada,
    GuardianPresupuesto,
    MedidorGastoConservador,
)
from empleofacil.presentation.chat_terminal import ChatTerminal


def leer_argumentos() -> argparse.Namespace:
    analizador = argparse.ArgumentParser(description="Chat de terminal con el agente de EmpleoFácil")
    analizador.add_argument("--modelo", help="Id del modelo en OpenRouter; sustituye a OPENROUTER_MODEL")
    return analizador.parse_args()


def cargar_configuracion(modelo_elegido: str | None) -> tuple[ConfiguracionOpenRouter, LimitesGasto]:
    configuracion_modelo = cargar_configuracion_openrouter()
    if modelo_elegido:
        configuracion_modelo = dataclasses.replace(configuracion_modelo, modelo=modelo_elegido)
    return configuracion_modelo, cargar_limites_gasto()


def avisar_estado_gmail(rutas_cv: list[Path], agente: AgenteMontado) -> None:
    if rutas_cv:
        nombres = ", ".join(ruta.name for ruta in rutas_cv)
        print(f"📎 CV disponibles (el agente elige uno por oferta): {nombres}")
    if agente.puede_crear_borradores:
        return
    print("ℹ️  Gmail no configurado: falta data/privado/token_gmail.json (ejecuta "
          "scripts/autorizar_gmail.py), el token no es válido o no hay ningún PDF en data/privado "
          "para adjuntar. El agente preparará cartas pero no creará borradores.")


def crear_descripcion_gasto(
    guardian: GuardianPresupuesto,
    contador: ContadorCostePorLlamada,
    medidor_clave: MedidorGastoOpenRouter,
    limites: LimitesGasto,
) -> Callable[[], str]:
    """Devuelve la función que el chat llama tras cada turno para enseñar lo gastado."""

    def describir_gasto() -> str:
        gasto = guardian.comprobar()  # Lanza PresupuestoAgotadoError si ya no queda saldo.
        return (
            f"  💶 Gasto de la sesión: {gasto:.4f} $ de {limites.presupuesto_sesion_usd:.2f} $ "
            f"(respuestas: {contador.gasto_desde_inicio():.4f} $ · "
            f"clave: {medidor_clave.gasto_desde_inicio():.4f} $)\n"
        )

    return describir_gasto


def main() -> int:
    load_dotenv()
    argumentos = leer_argumentos()
    try:
        configuracion_modelo, limites = cargar_configuracion(argumentos.modelo)
    except (ConfiguracionIncompletaError, ConfiguracionInvalidaError) as error:
        print(f"❌ {error}")
        return 1

    with httpx.Client(timeout=20) as cliente_http:
        rutas_cv = buscar_rutas_cv(CARPETA_PRIVADA)
        try:
            agente = construir_agente(
                cliente_http, configuracion_modelo, rutas_cv, cargar_token_gmail(CARPETA_PRIVADA)
            )
        except IndiceVacioError as error:
            print(f"❌ {error}")
            return 1
        avisar_estado_gmail(rutas_cv, agente)

        # El gasto se mide de dos formas y se usa la mayor (ver README, «Límites de gasto»).
        contador = ContadorCostePorLlamada()
        medidor_clave = MedidorGastoOpenRouter(configuracion_modelo, cliente_http)
        guardian = GuardianPresupuesto(
            MedidorGastoConservador([contador, medidor_clave]), limites.presupuesto_sesion_usd
        )
        configuracion_trazas = cargar_configuracion_trazas()
        if configuracion_trazas is None:
            print("ℹ️  Langfuse no configurado: no se guardarán trazas.")
        trazador = construir_trazador(configuracion_trazas)
        conversacion = ConversacionCandidatura(
            agente.agente,
            id_sesion=str(uuid.uuid4()),
            callbacks=[contador, guardian, *trazador.callbacks()],
            pasos_maximos=limites.pasos_maximos_agente,
            traducir_error=traducir_error_openrouter,
        )

        print(f"Asistente de EmpleoFácil · modelo {configuracion_modelo.modelo}")
        ChatTerminal(
            conversacion,
            trazador,
            crear_descripcion_gasto(guardian, contador, medidor_clave, limites),
        ).ejecutar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
