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
import time
import uuid
from typing import Iterator
from pathlib import Path

import httpx
import openai
from dotenv import load_dotenv
from langgraph.errors import GraphRecursionError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from empleofacil.arranque import (
    CARPETA_PRIVADA,
    IndiceVacioError,
    construir_agente,
    construir_trazador,
)
from empleofacil.application.conversacion import (
    ConversacionCandidatura,
    EventoAprobacionPendiente,
    EventoConversacion,
    EventoMensaje,
)
from empleofacil.config import (
    ConfiguracionIncompletaError,
    ConfiguracionInvalidaError,
    LimitesGasto,
    cargar_configuracion_gmail,
    cargar_configuracion_openrouter,
    cargar_configuracion_trazas,
    cargar_limites_gasto,
)
from empleofacil.infrastructure.llm.openrouter import MedidorGastoOpenRouter
from empleofacil.infrastructure.llm.presupuesto import (
    ContadorCostePorLlamada,
    GuardianPresupuesto,
    MedidorGastoConservador,
    PresupuestoAgotadoError,
)
from empleofacil.presentation.aprobacion import decidir_acciones
from empleofacil.presentation.progreso import describir_mensaje

PALABRAS_SALIDA = {"salir", "exit", "quit"}


def mostrar_eventos(eventos: Iterator[EventoConversacion]) -> EventoConversacion:
    """Imprime el progreso y devuelve el evento final (respuesta o aprobación pendiente)."""
    inicio = time.monotonic()
    for evento in eventos:
        if not isinstance(evento, EventoMensaje):
            return evento
        for linea in describir_mensaje(evento.mensaje, evento.es_subagente):
            print(f"{linea}   [{time.monotonic() - inicio:.0f}s]", flush=True)
    raise RuntimeError("La conversación terminó sin respuesta")


def conversar_un_turno(conversacion: ConversacionCandidatura, mensaje: str) -> str:
    """Un turno completo: si el agente pide aprobación para un borrador, se la pide al candidato."""
    final = mostrar_eventos(conversacion.enviar(mensaje))
    while isinstance(final, EventoAprobacionPendiente):
        decisiones = decidir_acciones(final.acciones, preguntar=input)
        final = mostrar_eventos(conversacion.resolver_aprobacion(decisiones))
    return final.texto


def leer_argumentos() -> argparse.Namespace:
    analizador = argparse.ArgumentParser(description="Chat de terminal con el agente de EmpleoFácil")
    analizador.add_argument("--modelo", help="Id del modelo en OpenRouter; sustituye a OPENROUTER_MODEL")
    return analizador.parse_args()


def mostrar_gasto(
    guardian: GuardianPresupuesto,
    contador: ContadorCostePorLlamada,
    medidor_clave: MedidorGastoOpenRouter,
    limites: LimitesGasto,
) -> None:
    gasto = guardian.comprobar()
    print(
        f"  💶 Gasto de la sesión: {gasto:.4f} $ de {limites.presupuesto_sesion_usd:.2f} $ "
        f"(respuestas: {contador.gasto_desde_inicio():.4f} $ · clave: {medidor_clave.gasto_desde_inicio():.4f} $)\n"
    )


def main() -> int:
    load_dotenv()
    argumentos = leer_argumentos()
    try:
        configuracion_modelo = cargar_configuracion_openrouter()
        limites = cargar_limites_gasto()
    except (ConfiguracionIncompletaError, ConfiguracionInvalidaError) as error:
        print(f"❌ {error}")
        return 1
    if argumentos.modelo:
        configuracion_modelo = dataclasses.replace(configuracion_modelo, modelo=argumentos.modelo)

    with httpx.Client(timeout=20) as cliente_http:
        configuracion_gmail = cargar_configuracion_gmail(CARPETA_PRIVADA)
        if configuracion_gmail is None:
            print("ℹ️  Gmail no configurado: falta data/privado/token_gmail.json (ejecuta "
                  "scripts/autorizar_gmail.py) o no hay ningún PDF en data/privado para adjuntar. "
                  "El agente preparará cartas pero no creará borradores.")
        else:
            print(f"📎 CV que se adjuntará: {configuracion_gmail.ruta_cv.name}")
        try:
            agente = construir_agente(cliente_http, configuracion_modelo, configuracion_gmail)
        except IndiceVacioError as error:
            print(f"❌ {error}")
            return 1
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
            agente,
            id_sesion=str(uuid.uuid4()),
            callbacks=[contador, guardian, *trazador.callbacks()],
            pasos_maximos=limites.pasos_maximos_agente,
        )

        print(f"Asistente de EmpleoFácil · modelo {configuracion_modelo.modelo}")
        print("¿Qué tipo de empleo buscas? (\"salir\" para terminar)\n")
        while (mensaje := input("Tú: ").strip()).lower() not in PALABRAS_SALIDA:
            if not mensaje:
                continue
            print("  · 🤔 pensando…", flush=True)
            try:
                with trazador.turno(conversacion.id_sesion, mensaje):
                    respuesta = conversar_un_turno(conversacion, mensaje)
                print(f"\nEmpleoFácil: {respuesta}\n")
                if url_traza := trazador.url_ultima_traza():
                    print(f"  🔍 Traza: {url_traza}")
            except openai.APITimeoutError:
                print("\n❌ El modelo no ha respondido a tiempo. Prueba de nuevo o cambia de modelo.\n")
            except openai.RateLimitError:
                print("\n❌ Límite de peticiones alcanzado. Espera un poco o cambia de modelo.\n")
            except PresupuestoAgotadoError as error:
                print(f"\n🛑 {error} Se ha cortado antes de la siguiente llamada al modelo.")
                break
            except GraphRecursionError:
                print(f"\n❌ El agente ha superado {limites.pasos_maximos_agente} pasos en este turno y se ha "
                      "detenido para no gastar de más (PASOS_MAXIMOS_AGENTE en .env).\n")
            try:
                mostrar_gasto(guardian, contador, medidor_clave, limites)
            except PresupuestoAgotadoError as error:
                print(f"🛑 {error} Sube PRESUPUESTO_SESION_USD en .env si quieres seguir.")
                break
        trazador.cerrar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
