"""Raíz de composición: el único sitio donde se eligen las implementaciones concretas."""

from pathlib import Path

import httpx
from langgraph.checkpoint.memory import InMemorySaver

from empleofacil.application.agente.fabrica import crear_agente_candidaturas
from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador
from empleofacil.application.agente.herramientas import HerramientasCandidaturas
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.config import (
    ConfiguracionGmail,
    ConfiguracionOpenRouter,
    ConfiguracionTrazas,
    cargar_clave_hunter,
    cargar_credenciales_adzuna,
)
from empleofacil.infrastructure.observabilidad.anonimizador import AnonimizadorDatosPersonales
from empleofacil.infrastructure.observabilidad.trazas import Trazador, TrazadorLangfuse, TrazadorNulo
from empleofacil.infrastructure.correo.gmail import (
    ErrorGmail,
    ServicioBorradoresGmail,
    crear_cliente_gmail,
)
from empleofacil.domain.puertos import BuscadorContactoEmpresa, RepositorioOfertas
from empleofacil.infrastructure.contactos.hunter import BuscadorContactoHunter
from empleofacil.infrastructure.contactos.sin_buscador import BuscadorContactoNulo
from empleofacil.infrastructure.llm.openrouter import crear_modelo_chat
from empleofacil.infrastructure.ofertas.adzuna import RepositorioOfertasAdzuna
from empleofacil.infrastructure.ofertas.catalogo_local import RepositorioOfertasCatalogo
from empleofacil.infrastructure.ofertas.con_respaldo import RepositorioOfertasConRespaldo
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_persistente,
)
from empleofacil.infrastructure.rag.embeddings_e5 import crear_generador_e5
from empleofacil.sesiones import FabricaSesiones, LimitesSesion

class IndiceVacioError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "La base de conocimiento está vacía: el agente no podría leer tu CV. "
            "Ejecuta antes: python scripts/indexar_conocimiento.py"
        )


RAIZ_PROYECTO = Path(__file__).resolve().parents[2]
RUTA_CATALOGO = RAIZ_PROYECTO / "data" / "ofertas" / "catalogo_ejemplo.json"
CARPETA_CONOCIMIENTO_EMPRESA = RAIZ_PROYECTO / "data" / "conocimiento"
RUTA_INDICE = RAIZ_PROYECTO / "data" / "indice"
CARPETA_PRIVADA = RAIZ_PROYECTO / "data" / "privado"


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
    catalogo = RepositorioOfertasCatalogo.desde_json(RUTA_CATALOGO)
    credenciales = cargar_credenciales_adzuna()
    if credenciales is None:
        return catalogo
    return RepositorioOfertasConRespaldo(RepositorioOfertasAdzuna(credenciales, cliente_http), catalogo)


def construir_servicio_contactos(cliente_http: httpx.Client) -> ServicioContactoOfertas:
    clave_hunter = cargar_clave_hunter()
    buscador: BuscadorContactoEmpresa = (
        BuscadorContactoHunter(clave_hunter, cliente_http) if clave_hunter else BuscadorContactoNulo()
    )
    return ServicioContactoOfertas(buscador)


def construir_herramienta_borrador(
    configuracion_gmail: ConfiguracionGmail | None,
    registro: RegistroOfertas,
    contactos: ServicioContactoOfertas,
) -> HerramientaBorrador | None:
    if configuracion_gmail is None:
        return None
    servicio = ServicioBorradoresGmail(crear_cliente_gmail(configuracion_gmail.token_json))
    return HerramientaBorrador(servicio, registro, contactos, configuracion_gmail.ruta_cv)


def construir_agente(
    cliente_http: httpx.Client,
    configuracion_modelo: ConfiguracionOpenRouter,
    configuracion_gmail: ConfiguracionGmail | None = None,
):
    recuperador = AlmacenConocimientoChroma(
        crear_coleccion_persistente(RUTA_INDICE), crear_generador_e5()
    )
    if recuperador.cantidad_fragmentos() == 0:
        raise IndiceVacioError()
    registro = RegistroOfertas()
    contactos = construir_servicio_contactos(cliente_http)
    herramientas = HerramientasCandidaturas(
        construir_repositorio_ofertas(cliente_http), recuperador, registro, contactos
    )
    modelo = crear_modelo_chat(configuracion_modelo)
    return crear_agente_candidaturas(
        modelo,
        herramientas,
        InMemorySaver(),
        construir_herramienta_borrador(configuracion_gmail, registro, contactos),
    )


def construir_trazador(configuracion: ConfiguracionTrazas | None) -> Trazador:
    if configuracion is None:
        return TrazadorNulo()
    from langfuse import Langfuse

    cliente = Langfuse(
        public_key=configuracion.public_key,
        secret_key=configuracion.secret_key,
        base_url=configuracion.url_base,
        mask=AnonimizadorDatosPersonales(configuracion.terminos_privados),
    )
    return TrazadorLangfuse(cliente, configuracion.trazas_publicas)


def construir_fabrica_sesiones(
    cliente_http: httpx.Client,
    configuracion_modelo: ConfiguracionOpenRouter,
    token_gmail: str | None,
    configuracion_trazas: ConfiguracionTrazas | None,
    limites: LimitesSesion,
) -> FabricaSesiones:
    """Composición para el Space: cada visitante sube su CV y obtiene una sesión aislada."""
    servicio_borradores, aviso_gmail = construir_servicio_borradores(token_gmail)
    return FabricaSesiones(
        modelo=crear_modelo_chat(configuracion_modelo),
        embeddings=crear_generador_e5(),
        repositorio_ofertas=construir_repositorio_ofertas(cliente_http),
        contactos=construir_servicio_contactos(cliente_http),
        servicio_borradores=servicio_borradores,
        trazador=construir_trazador(configuracion_trazas),
        rutas_documentacion_empresa=sorted(CARPETA_CONOCIMIENTO_EMPRESA.glob("*.md")),
        limites=limites,
        aviso_gmail=aviso_gmail,
    )


def construir_servicio_borradores(
    token_gmail: str | None,
) -> tuple[ServicioBorradoresGmail | None, str | None]:
    """Un token ausente o roto no debe tumbar el Space: se arranca sin Gmail y se explica por qué."""
    if not token_gmail:
        return None, "Gmail no está configurado (falta el secreto GMAIL_TOKEN_JSON)."
    try:
        return ServicioBorradoresGmail(crear_cliente_gmail(token_gmail)), None
    except ErrorGmail as error:
        print(f"⚠️  {error}")
        return None, str(error)
