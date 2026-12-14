"""Composición del Space: recursos compartidos y una sesión aislada por cada visitante.

Como arranque.py, es una raíz de composición: aquí se eligen las implementaciones concretas.
La interfaz web no conoce esta clase, solo la interfaz ProveedorSesiones que cumple.
"""

import uuid
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import montar_agente_candidato
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.conversacion import ConversacionCandidatura
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.indexacion import ResultadoIndexacion, ServicioIndexacion
from empleofacil.application.puertos import SelectorCurriculum, Trazador
from empleofacil.application.sesion import SesionCandidato
from empleofacil.domain.modelos import TipoConocimiento
from empleofacil.domain.puertos import (
    CargadorDocumentos,
    GeneradorEmbeddings,
    RepositorioOfertas,
    ServicioBorradores,
)
from empleofacil.infrastructure.documentos.troceador_texto import TroceadorTexto
from empleofacil.infrastructure.llm.openrouter import traducir_error_openrouter
from empleofacil.infrastructure.llm.presupuesto import (
    ContadorCostePorLlamada,
    GuardianPresupuesto,
)
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_temporal,
)


@dataclass(frozen=True)
class LimitesSesion:
    presupuesto_sesion_usd: float
    presupuesto_total_usd: float
    pasos_maximos_agente: int


class FabricaSesiones:
    """Lo costoso (modelo de embeddings, LLM, Gmail) se crea una vez y lo comparten todas las sesiones."""

    def __init__(
        self,
        modelo: BaseChatModel,
        embeddings: GeneradorEmbeddings,
        repositorio_ofertas: RepositorioOfertas,
        contactos: ServicioContactoOfertas,
        servicio_borradores: ServicioBorradores | None,
        selector_curriculum: SelectorCurriculum,
        cargador_documentos: CargadorDocumentos,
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
        self._selector_curriculum = selector_curriculum
        self._cargador_documentos = cargador_documentos
        self._trazador = trazador
        self._rutas_documentacion_empresa = rutas_documentacion_empresa
        self._limites = limites
        self._aviso_gmail = aviso_gmail
        self._cliente_chroma = chromadb.EphemeralClient()  # En memoria: los CV no se guardan en disco.
        self._contador_total = ContadorCostePorLlamada()
        self._guardian_total = GuardianPresupuesto(self._contador_total, limites.presupuesto_total_usd)

    @property
    def trazador(self) -> Trazador:
        return self._trazador

    @property
    def aviso_gmail(self) -> str | None:
        return self._aviso_gmail

    @property
    def contador_total(self) -> ContadorCostePorLlamada:
        return self._contador_total

    def crear_sesion(self, rutas_cv: list[Path]) -> SesionCandidato:
        """Lanza CurriculumsNoValidosError si los archivos no cumplen las reglas (máximo 3...)."""
        id_sesion = uuid.uuid4().hex
        curriculums = CurriculumsCandidato.cargar(rutas_cv, self._cargador_documentos)
        almacen = self._crear_almacen(id_sesion)
        indexacion = self._indexar_documentos(almacen, curriculums.rutas())
        agente_montado = montar_agente_candidato(
            modelo=self._modelo,
            repositorio_ofertas=self._repositorio_ofertas,
            recuperador=almacen,
            contactos=self._contactos,
            memoria_conversacion=InMemorySaver(),
            servicio_borradores=self._servicio_borradores,
            curriculums=curriculums,
            selector_curriculum=self._selector_curriculum,
        )
        contador_sesion = ContadorCostePorLlamada()
        conversacion = ConversacionCandidatura(
            agente_montado.agente,
            id_sesion,
            callbacks=self._callbacks_de_sesion(contador_sesion),
            pasos_maximos=self._limites.pasos_maximos_agente,
            traducir_error=traducir_error_openrouter,
        )
        return SesionCandidato(
            conversacion=conversacion,
            medidor_gasto=contador_sesion,
            indexacion=indexacion,
            puede_crear_borradores=agente_montado.puede_crear_borradores,
            curriculums=curriculums,
            elecciones_curriculum=agente_montado.elecciones_curriculum,
        )

    def _crear_almacen(self, id_sesion: str) -> AlmacenConocimientoChroma:
        coleccion = crear_coleccion_temporal(self._cliente_chroma, id_sesion)
        return AlmacenConocimientoChroma(coleccion, self._embeddings)

    def _indexar_documentos(self, almacen: AlmacenConocimientoChroma, rutas_cv: list[Path]) -> ResultadoIndexacion:
        """Guarda la guía de cartas de la empresa y los CV del visitante en su propio almacén."""
        servicio = ServicioIndexacion(self._cargador_documentos, TroceadorTexto(), almacen)
        servicio.indexar(self._rutas_documentacion_empresa, TipoConocimiento.EMPRESA)
        return servicio.indexar(rutas_cv, TipoConocimiento.CANDIDATO)

    def _callbacks_de_sesion(self, contador_sesion: ContadorCostePorLlamada) -> list[BaseCallbackHandler]:
        """Cuentan el gasto de la sesión y el total, y cortan si se supera cualquiera de los dos topes."""
        guardian_sesion = GuardianPresupuesto(contador_sesion, self._limites.presupuesto_sesion_usd)
        return [
            contador_sesion,
            self._contador_total,
            guardian_sesion,
            self._guardian_total,
            *self._trazador.callbacks(),
        ]
