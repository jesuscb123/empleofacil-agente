"""Indexa el CV del candidato (data/privado) y la documentación de EmpleoFácil (data/conocimiento).

Uso: python scripts/indexar_conocimiento.py ["consulta de prueba"]
"""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from empleofacil.application.indexacion import ServicioIndexacion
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
    TipoConocimiento.CANDIDATO: RAIZ / "data" / "privado",
    TipoConocimiento.EMPRESA: RAIZ / "data" / "conocimiento",
}
EXTENSIONES = {".pdf", ".md", ".txt"}
CONSULTA_POR_DEFECTO = "experiencia con Python y proyectos de backend"


def listar_documentos(carpeta: Path) -> list[Path]:
    return sorted(ruta for ruta in carpeta.glob("*") if ruta.suffix.lower() in EXTENSIONES)


def main() -> int:
    almacen = AlmacenConocimientoChroma(
        crear_coleccion_persistente(RAIZ / "data" / "indice"), crear_generador_e5()
    )
    servicio = ServicioIndexacion(CargadorDocumentosLocal(), TroceadorTexto(), almacen)

    for tipo, carpeta in CARPETAS_POR_TIPO.items():
        rutas = listar_documentos(carpeta)
        if not rutas:
            print(f"⚠️  No hay documentos en {carpeta.relative_to(RAIZ)}")
            continue
        try:
            resultado = servicio.indexar(rutas, tipo)
        except (FormatoDocumentoNoSoportadoError, DocumentoVacioError) as error:
            print(f"❌ {error}")
            return 1
        print(f"✅ {tipo.value}: {resultado.documentos} documentos, {resultado.fragmentos} fragmentos")

    consulta = sys.argv[1] if len(sys.argv) > 1 else CONSULTA_POR_DEFECTO
    print(f"\n🔎 Prueba de recuperación: «{consulta}»")
    for fragmento in almacen.recuperar(consulta, limite=3):
        print(f"\n[{fragmento.tipo.value} · {fragmento.fuente}]\n{fragmento.texto[:300]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
