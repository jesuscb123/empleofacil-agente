"""Busca ofertas en el catálogo de ejemplo y, si está configurado, en Adzuna.

Uso: python scripts/buscar_ofertas.py "python" [ubicación]
"""

import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from empleofacil.arranque import construir_repositorio_ofertas
from empleofacil.config import cargar_credenciales_adzuna
from empleofacil.domain.modelos import OfertaEmpleo


def mostrar_oferta(oferta: OfertaEmpleo) -> None:
    contacto = oferta.correo_contacto or "sin correo (candidatura por URL)"
    print(f"- [{oferta.identificador}] {oferta.titulo} · {oferta.empresa} · {oferta.ubicacion}")
    print(f"  {contacto} · {oferta.url}")


def main() -> int:
    load_dotenv()
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    consulta = sys.argv[1]
    ubicacion = sys.argv[2] if len(sys.argv) > 2 else None

    if cargar_credenciales_adzuna() is None:
        print("ℹ️  Adzuna no configurado: solo se busca en el catálogo de ejemplo.")
    # Mismo montaje que usa el agente: si Adzuna falla o no encuentra nada, salen las del catálogo.
    with httpx.Client(timeout=20) as cliente_http:
        ofertas = construir_repositorio_ofertas(cliente_http).buscar(consulta, ubicacion)

    print(f"🔎 {len(ofertas)} ofertas para «{consulta}»\n")
    for oferta in ofertas:
        mostrar_oferta(oferta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
