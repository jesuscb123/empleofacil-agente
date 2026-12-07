"""Catálogo de ofertas de ejemplo de EmpleoFácil, leído de un JSON local."""

import json
import unicodedata
from pathlib import Path

from empleofacil.domain.modelos import OfertaEmpleo


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, para que «programación» encuentre «programacion»."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


class RepositorioOfertasCatalogo:
    def __init__(self, ofertas: list[OfertaEmpleo]) -> None:
        self._ofertas = ofertas

    @classmethod
    def desde_json(cls, ruta: Path) -> "RepositorioOfertasCatalogo":
        registros = json.loads(ruta.read_text(encoding="utf-8"))
        return cls([OfertaEmpleo(**registro) for registro in registros])

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        palabras = normalizar(consulta).split()
        return [
            oferta
            for oferta in self._ofertas
            if self._coincide_alguna_palabra(oferta, palabras)
            and self._coincide_ubicacion(oferta, ubicacion)
        ]

    @staticmethod
    def _coincide_alguna_palabra(oferta: OfertaEmpleo, palabras: list[str]) -> bool:
        texto = normalizar(f"{oferta.titulo} {oferta.descripcion}")
        return any(palabra in texto for palabra in palabras)

    @staticmethod
    def _coincide_ubicacion(oferta: OfertaEmpleo, ubicacion: str | None) -> bool:
        return ubicacion is None or normalizar(ubicacion) in normalizar(oferta.ubicacion)
