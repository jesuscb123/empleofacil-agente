"""Busca ofertas en el catálogo de ejemplo y, si está configurado, en Adzuna.

Uso: python scripts/buscar_ofertas.py "python" [ubicación]
"""

import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from empleofacil.config import cargar_credenciales_adzuna
from empleofacil.domain.puertos import RepositorioOfertas
from empleofacil.infrastructure.ofertas.adzuna import ErrorAdzuna, RepositorioOfertasAdzuna
from empleofacil.infrastructure.ofertas.catalogo_local import RepositorioOfertasCatalogo
from empleofacil.infrastructure.ofertas.combinado import RepositorioOfertasCombinado

RUTA_CATALOGO = RAIZ / "data" / "ofertas" / "catalogo_ejemplo.json"


def main() -> int:
    load_dotenv()
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    consulta = sys.argv[1]
    ubicacion = sys.argv[2] if len(sys.argv) > 2 else None

    fuentes: list[RepositorioOfertas] = [RepositorioOfertasCatalogo.desde_json(RUTA_CATALOGO)]
    credenciales = cargar_credenciales_adzuna()
    with httpx.Client(timeout=20) as cliente_http:
        if credenciales:
            fuentes.append(RepositorioOfertasAdzuna(credenciales, cliente_http))
        else:
            print("ℹ️  Adzuna no configurado: solo se busca en el catálogo de ejemplo.")

        try:
            ofertas = RepositorioOfertasCombinado(fuentes).buscar(consulta, ubicacion)
        except ErrorAdzuna as error:
            print(f"❌ {error}")
            return 1

    print(f"🔎 {len(ofertas)} ofertas para «{consulta}»\n")
    for oferta in ofertas:
        contacto = oferta.correo_contacto or "sin correo (candidatura por URL)"
        print(f"- [{oferta.identificador}] {oferta.titulo} · {oferta.empresa} · {oferta.ubicacion}")
        print(f"  {contacto} · {oferta.url}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
