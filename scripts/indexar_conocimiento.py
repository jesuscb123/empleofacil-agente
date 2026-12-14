"""Indexa el CV del candidato (data/privado) y la documentación de EmpleoFácil (data/conocimiento).

Uso: python scripts/indexar_conocimiento.py ["consulta de prueba"]
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from empleofacil.application.indexacion import ServicioIndexacion
from empleofacil.arranque import (
    CARPETA_CONOCIMIENTO_EMPRESA,
    CARPETA_PRIVADA,
    RUTA_INDICE,
)
from empleofacil.domain.modelos import TipoConocimiento
from empleofacil.infrastructure.documentos.cargador_local import (
    CargadorDocumentosLocal,
    DocumentoVacioError,
    FormatoDocumentoNoSoportadoError,
)
from empleofacil.infrastructure.documentos.troceador_texto import TroceadorTexto
from empleofacil.infrastructure.rag.almacen_chroma import (
    AlmacenConocimientoChroma,
    crear_coleccion_persistente,
)
from empleofacil.infrastructure.rag.embeddings_e5 import crear_generador_e5

CARPETAS_POR_TIPO = {
    TipoConocimiento.CANDIDATO: CARPETA_PRIVADA,
    TipoConocimiento.EMPRESA: CARPETA_CONOCIMIENTO_EMPRESA,
}
EXTENSIONES = {".pdf", ".md", ".txt"}
CONSULTA_POR_DEFECTO = "experiencia con Python y proyectos de backend"
FRAGMENTOS_DE_PRUEBA = 3
CARACTERES_MOSTRADOS = 300


def listar_documentos(carpeta: Path) -> list[Path]:
    return sorted(ruta for ruta in carpeta.glob("*") if ruta.suffix.lower() in EXTENSIONES)


def indexar_carpetas(servicio: ServicioIndexacion) -> bool:
    """Indexa cada carpeta con su tipo. Devuelve False si algún documento no se puede leer."""
    for tipo, carpeta in CARPETAS_POR_TIPO.items():
        rutas = listar_documentos(carpeta)
        if not rutas:
            print(f"⚠️  No hay documentos en {carpeta.relative_to(RAIZ)}")
            continue
        try:
            resultado = servicio.indexar(rutas, tipo)
        except (FormatoDocumentoNoSoportadoError, DocumentoVacioError) as error:
            print(f"❌ {error}")
            return False
        print(f"✅ {tipo.value}: {resultado.documentos} documentos, {resultado.fragmentos} fragmentos")
    return True


def probar_recuperacion(almacen: AlmacenConocimientoChroma, consulta: str) -> None:
    print(f"\n🔎 Prueba de recuperación: «{consulta}»")
    for fragmento in almacen.recuperar(consulta, limite=FRAGMENTOS_DE_PRUEBA):
        print(f"\n[{fragmento.tipo.value} · {fragmento.fuente}]\n{fragmento.texto[:CARACTERES_MOSTRADOS]}")


def main() -> int:
    almacen = AlmacenConocimientoChroma(crear_coleccion_persistente(RUTA_INDICE), crear_generador_e5())
    servicio = ServicioIndexacion(CargadorDocumentosLocal(), TroceadorTexto(), almacen)
    if not indexar_carpetas(servicio):
        return 1
    probar_recuperacion(almacen, sys.argv[1] if len(sys.argv) > 1 else CONSULTA_POR_DEFECTO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
