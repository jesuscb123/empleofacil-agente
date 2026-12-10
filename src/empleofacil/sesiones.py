"""Composición del Space: recursos compartidos y una sesión aislada por cada visitante.

Como arranque.py, es una raíz de composición: aquí se eligen las implementaciones concretas.
"""

import uuid
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import crear_agente_candidaturas
from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador
from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.conversacion import ConversacionCandidatura
from empleofacil.application.indexacion import ResultadoIndexacion, ServicioIndexacion
from empleofacil.domain.modelos import TipoConocimiento
from empleofacil.domain.puertos import GeneradorEmbeddings, RepositorioOfertas, ServicioBorradores
from empleofacil.infrastructure.documentos.cargador_local import CargadorDocumentosLocal
from empleofacil.infrastructure.documentos.troceador_texto import TroceadorTexto
from empleofacil.infrastructure.llm.presupuesto import (
    ContadorCostePorLlamada,
    GuardianPresupuesto,
)
from empleofacil.infrastructure.observabilidad.trazas import Trazador
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_temporal,
)


@dataclass(frozen=True)
class LimitesSesion:
    presupuesto_sesion_usd: float
    presupuesto_total_usd: float
    pasos_maximos_agente: int


@dataclass
class SesionCandidato:
    conversacion: ConversacionCandidatura
    contador_sesion: ContadorCostePorLlamada
    guardian_sesion: GuardianPresupuesto
    guardian_total: GuardianPresupuesto
    indexacion: ResultadoIndexacion
    puede_crear_borradores: bool


class FabricaSesiones:
    """Lo costoso (modelo de embeddings, LLM, Gmail) se crea una vez y lo comparten todas las sesiones."""

    def __init__(
        self,
        modelo: BaseChatModel,
        embeddings: GeneradorEmbeddings,
        repositorio_ofertas: RepositorioOfertas,
        contactos: ServicioContactoOfertas,
        servicio_borradores: ServicioBorradores | None,
        trazador: Trazador,
        rutas_documentacion_empresa: list[Path],
        limites: LimitesSesion,
        aviso_gmail: str | None = None,
    ) -> None:
        self._modelo = modelo
        self._embeddings = embeddings
        self._repositorio_ofertas = repositorio_ofertas
        self._contactos = contactos  # Compartido: la caché por empresa ahorra créditos de Hunter.
        self._servicio_borradores = servicio_borradores
        self._trazador = trazador
        self._rutas_documentacion_empresa = rutas_documentacion_empresa
        self._limites = limites
        self.aviso_gmail = aviso_gmail  # Por qué no hay borradores, si no los hay.
        self._cliente_chroma = chromadb.EphemeralClient()
        self._contador_total = ContadorCostePorLlamada()
        self._guardian_total = GuardianPresupuesto(self._contador_total, limites.presupuesto_total_usd)

    @property
    def trazador(self) -> Trazador:
        return self._trazador

    @property
    def contador_total(self) -> ContadorCostePorLlamada:
        return self._contador_total

    def crear_sesion(self, ruta_cv: Path) -> SesionCandidato:
        id_sesion = uuid.uuid4().hex
        almacen = AlmacenConocimientoChroma(
            crear_coleccion_temporal(self._cliente_chroma, id_sesion), self._embeddings
        )
        indexacion = self._indexar(almacen, ruta_cv)

        registro = RegistroOfertas()
        herramientas = HerramientasCandidaturas(
            self._repositorio_ofertas, almacen, registro, self._contactos
        )
        borrador = (
            HerramientaBorrador(self._servicio_borradores, registro, self._contactos, ruta_cv)
            if self._servicio_borradores
            else None
        )
        agente = crear_agente_candidaturas(self._modelo, herramientas, InMemorySaver(), borrador)

        contador_sesion = ContadorCostePorLlamada()
        guardian_sesion = GuardianPresupuesto(contador_sesion, self._limites.presupuesto_sesion_usd)
        callbacks = [
            contador_sesion,
            self._contador_total,
            guardian_sesion,
            self._guardian_total,
            *self._trazador.callbacks(),
        ]
        conversacion = ConversacionCandidatura(
            agente, id_sesion, callbacks, self._limites.pasos_maximos_agente
        )
        return SesionCandidato(
            conversacion=conversacion,
            contador_sesion=contador_sesion,
            guardian_sesion=guardian_sesion,
            guardian_total=self._guardian_total,
            indexacion=indexacion,
            puede_crear_borradores=borrador is not None,
        )

    def _indexar(self, almacen: AlmacenConocimientoChroma, ruta_cv: Path) -> ResultadoIndexacion:
        servicio = ServicioIndexacion(CargadorDocumentosLocal(), TroceadorTexto(), almacen)
        servicio.indexar(self._rutas_documentacion_empresa, TipoConocimiento.EMPRESA)
        return servicio.indexar([ruta_cv], TipoConocimiento.CANDIDATO)
