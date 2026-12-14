"""Raíz de composición: el único sitio donde se eligen las implementaciones concretas.

Las demás capas solo conocen interfaces (puertos). Aquí se decide, por ejemplo, que el
repositorio de ofertas es Adzuna con el catálogo de respaldo, o que los borradores van a Gmail.
"""

import dataclasses
import logging
from pathlib import Path

import httpx
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import (
    AgenteMontado,
    montar_agente_candidato,
)
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.eleccion_curriculum import SelectorCurriculumConJuez
from empleofacil.application.puertos import SelectorCurriculum, Trazador
from empleofacil.config import (
    ConfiguracionOpenRouter,
    ConfiguracionTrazas,
    cargar_clave_hunter,
    cargar_credenciales_adzuna,
)
from empleofacil.domain.puertos import (
    BuscadorContactoEmpresa,
    RepositorioOfertas,
    ServicioBorradores,
)
from empleofacil.infrastructure.contactos.hunter import BuscadorContactoHunter
from empleofacil.infrastructure.contactos.sin_buscador import BuscadorContactoNulo
from empleofacil.infrastructure.correo.gmail import (
    ErrorGmail,
    ServicioBorradoresGmail,
    crear_cliente_gmail,
)
from empleofacil.infrastructure.documentos.cargador_local import CargadorDocumentosLocal
from empleofacil.infrastructure.llm.juez_curriculums import JuezCurriculumsLLM
from empleofacil.infrastructure.llm.openrouter import crear_modelo_chat
from empleofacil.infrastructure.observabilidad.anonimizador import (
    AnonimizadorDatosPersonales,
)
from empleofacil.infrastructure.observabilidad.trazas import (
    TrazadorLangfuse,
    TrazadorNulo,
)
from empleofacil.infrastructure.ofertas.adzuna import RepositorioOfertasAdzuna
from empleofacil.infrastructure.ofertas.catalogo_local import RepositorioOfertasCatalogo
from empleofacil.infrastructure.ofertas.con_respaldo import (
    RepositorioOfertasConRespaldo,
)
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_persistente,
)
from empleofacil.infrastructure.rag.embeddings_e5 import crear_generador_e5
from empleofacil.sesiones import FabricaSesiones, LimitesSesion

registro_eventos = logging.getLogger(__name__)

RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
RUTA_CATALOGO = RAIZ_PROYECTO / "data" / "ofertas" / "catalogo_ejemplo.json"
CARPETA_CONOCIMIENTO_EMPRESA = RAIZ_PROYECTO / "data" / "conocimiento"
RUTA_INDICE = RAIZ_PROYECTO / "data" / "indice"
CARPETA_PRIVADA = RAIZ_PROYECTO / "data" / "privado"

AVISO_GMAIL_SIN_TOKEN = "Gmail no está configurado (falta el secreto GMAIL_TOKEN_JSON)."


class IndiceVacioError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "La base de conocimiento está vacía: el agente no podría leer tu CV. "
            "Ejecuta antes: python scripts/indexar_conocimiento.py"
        )


# --- Fuentes de ofertas y contactos ------------------------------------------------------


def describir_fuentes_externas() -> str:
    """Resumen para la consola al arrancar: qué fuentes reales están activas y cuáles faltan."""
    adzuna = (
        "Adzuna activo (las ofertas de ejemplo solo si Adzuna no encuentra nada)"
        if cargar_credenciales_adzuna()
        else "Adzuna NO configurado (faltan ADZUNA_APP_ID/ADZUNA_APP_KEY): solo ofertas de ejemplo"
    )
    hunter = "Hunter activo" if cargar_clave_hunter() else "Hunter NO configurado (falta HUNTER_API_KEY)"
    return f"🔌 {adzuna} · {hunter}"


def construir_repositorio_ofertas(cliente_http: httpx.Client) -> RepositorioOfertas:
    """Con Adzuna configurado: ofertas reales y el catálogo solo de respaldo. Sin Adzuna: solo catálogo."""
    catalogo = RepositorioOfertasCatalogo.desde_json(RUTA_CATALOGO)
    credenciales = cargar_credenciales_adzuna()
    if credenciales is None:
        return catalogo
    return RepositorioOfertasConRespaldo(RepositorioOfertasAdzuna(credenciales, cliente_http), catalogo)


def construir_buscador_contactos(cliente_http: httpx.Client) -> BuscadorContactoEmpresa:
    clave_hunter = cargar_clave_hunter()
    if clave_hunter is None:
        return BuscadorContactoNulo()
    return BuscadorContactoHunter(clave_hunter, cliente_http)


def construir_servicio_contactos(cliente_http: httpx.Client) -> ServicioContactoOfertas:
    return ServicioContactoOfertas(construir_buscador_contactos(cliente_http))


# --- Elección del CV para cada oferta -------------------------------------------------------


def construir_selector_curriculum(configuracion_modelo: ConfiguracionOpenRouter) -> SelectorCurriculum:
    """El juez es un modelo de OpenRouter, el del agente u otro indicado en MODELO_SELECTOR_CV."""
    configuracion_juez = dataclasses.replace(configuracion_modelo, modelo=configuracion_modelo.modelo_eleccion_cv)
    return SelectorCurriculumConJuez(JuezCurriculumsLLM(crear_modelo_chat(configuracion_juez)))


# --- Correo y trazas ---------------------------------------------------------------------


def construir_servicio_borradores(
    token_gmail: str | None,
) -> tuple[ServicioBorradores | None, str | None]:
    """Devuelve el servicio de borradores y, si no se ha podido crear, el motivo.

    Un token ausente o roto no debe tumbar la aplicación: se arranca sin Gmail y se explica por qué.
    """
    if not token_gmail:
        return None, AVISO_GMAIL_SIN_TOKEN
    try:
        return ServicioBorradoresGmail(crear_cliente_gmail(token_gmail)), None
    except ErrorGmail as error:
        registro_eventos.warning("%s", error)
        return None, str(error)


def construir_trazador(configuracion: ConfiguracionTrazas | None) -> Trazador:
    if configuracion is None:
        return TrazadorNulo()
    from langfuse import Langfuse  # Solo se carga si de verdad se van a guardar trazas.

    cliente = Langfuse(
        public_key=configuracion.public_key,
        secret_key=configuracion.secret_key,
        base_url=configuracion.url_base,
        mask=AnonimizadorDatosPersonales(configuracion.terminos_privados),
    )
    return TrazadorLangfuse(cliente, configuracion.trazas_publicas)


# --- Chat de terminal (un candidato, CV ya indexado en disco) ----------------------------------


def abrir_indice_en_disco() -> AlmacenConocimientoChroma:
    almacen = AlmacenConocimientoChroma(crear_coleccion_persistente(RUTA_INDICE), crear_generador_e5())
    if almacen.cantidad_fragmentos() == 0:
        raise IndiceVacioError()
    return almacen


def construir_agente(
    cliente_http: httpx.Client,
    configuracion_modelo: ConfiguracionOpenRouter,
    rutas_cv: list[Path],
    token_gmail: str | None = None,
) -> AgenteMontado:
    """Sin token de Gmail el agente prepara cartas pero no crea borradores.

    Los CV de `rutas_cv` deben estar ya indexados en disco (scripts/indexar_conocimiento.py).
    """
    servicio_borradores, _ = construir_servicio_borradores(token_gmail)
    curriculums = CurriculumsCandidato.cargar(rutas_cv, CargadorDocumentosLocal()) if rutas_cv else None
    return montar_agente_candidato(
        modelo=crear_modelo_chat(configuracion_modelo),
        repositorio_ofertas=construir_repositorio_ofertas(cliente_http),
        recuperador=abrir_indice_en_disco(),
        contactos=construir_servicio_contactos(cliente_http),
        memoria_conversacion=InMemorySaver(),
        servicio_borradores=servicio_borradores,
        curriculums=curriculums,
        selector_curriculum=construir_selector_curriculum(configuracion_modelo),
    )


# --- Space de Hugging Face (cada visitante sube su CV) -------------------------------------------


def construir_fabrica_sesiones(
    cliente_http: httpx.Client,
    configuracion_modelo: ConfiguracionOpenRouter,
    token_gmail: str | None,
    configuracion_trazas: ConfiguracionTrazas | None,
    limites: LimitesSesion,
) -> FabricaSesiones:
    """Cada visitante sube sus CV (hasta 3) y obtiene una sesión aislada."""
    servicio_borradores, aviso_gmail = construir_servicio_borradores(token_gmail)
    return FabricaSesiones(
        modelo=crear_modelo_chat(configuracion_modelo),
        embeddings=crear_generador_e5(),
        repositorio_ofertas=construir_repositorio_ofertas(cliente_http),
        contactos=construir_servicio_contactos(cliente_http),
        servicio_borradores=servicio_borradores,
        selector_curriculum=construir_selector_curriculum(configuracion_modelo),
        cargador_documentos=CargadorDocumentosLocal(),
        trazador=construir_trazador(configuracion_trazas),
        rutas_documentacion_empresa=sorted(CARPETA_CONOCIMIENTO_EMPRESA.glob("*.md")),
        limites=limites,
        aviso_gmail=aviso_gmail,
    )
