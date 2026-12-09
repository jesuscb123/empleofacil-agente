"""Raíz de composición: el único sitio donde se eligen las implementaciones concretas."""

from pathlib import Path

import httpx
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import crear_agente_candidaturas
from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.config import ConfiguracionOpenRouter, cargar_credenciales_adzuna
from empleofacil.domain.puertos import RepositorioOfertas
from empleofacil.infrastructure.llm.openrouter import crear_modelo_chat
from empleofacil.infrastructure.ofertas.adzuna import RepositorioOfertasAdzuna
from empleofacil.infrastructure.ofertas.catalogo_local import RepositorioOfertasCatalogo
from empleofacil.infrastructure.ofertas.combinado import RepositorioOfertasCombinado
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_persistente,
)
from empleofacil.infrastructure.rag.embeddings_e5 import crear_generador_e5

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
RUTA_CATALOGO = RAIZ_PROYECTO / "data" / "ofertas" / "catalogo_ejemplo.json"
RUTA_INDICE = RAIZ_PROYECTO / "data" / "indice"


def construir_repositorio_ofertas(cliente_http: httpx.Client) -> RepositorioOfertas:
    fuentes: list[RepositorioOfertas] = [RepositorioOfertasCatalogo.desde_json(RUTA_CATALOGO)]
    credenciales = cargar_credenciales_adzuna()
    if credenciales:
        fuentes.append(RepositorioOfertasAdzuna(credenciales, cliente_http))
    return RepositorioOfertasCombinado(fuentes)


def construir_agente(cliente_http: httpx.Client, configuracion_modelo: ConfiguracionOpenRouter):
    recuperador = AlmacenConocimientoChroma(
        crear_coleccion_persistente(RUTA_INDICE), crear_generador_e5()
    )
    herramientas = HerramientasCandidaturas(construir_repositorio_ofertas(cliente_http), recuperador)
    modelo = crear_modelo_chat(configuracion_modelo)
    return crear_agente_candidaturas(modelo, herramientas, InMemorySaver())
