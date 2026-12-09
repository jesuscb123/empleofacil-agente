"""Oculta datos personales antes de enviar las trazas a Langfuse (serán públicas)."""

import re
from typing import Any

PATRON_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Móviles y fijos españoles: 612 345 678, +34 612345678, 956-12-34-56...
PATRON_TELEFONO = re.compile(r"(?<!\d)(?:\+34[\s-]?)?[6789](?:[\s-]?\d){8}(?!\d)")
PATRON_DNI_NIE = re.compile(r"\b[XYZxyz]?\d{7,8}[\s-]?[A-Za-z]\b")

VOCALES_CON_TILDE = {"a": "aá", "e": "eé", "i": "ií", "o": "oó", "u": "uúü", "n": "nñ"}


def _patron_flexible(termino: str) -> re.Pattern:
    """«Jesús Conde» también encuentra «jesus_conde», «JESÚS-CONDE» o «Jesus.Conde»."""

    def palabra_sin_tildes(palabra: str) -> str:
        sin_tilde = palabra.lower().translate(str.maketrans("áéíóúüñ", "aeiouun"))
        return "".join(
            f"[{VOCALES_CON_TILDE[letra]}]" if letra in VOCALES_CON_TILDE else re.escape(letra)
            for letra in sin_tilde
        )

    palabras = [palabra_sin_tildes(p) for p in termino.split() if p]
    return re.compile(r"[\s_\-.]+".join(palabras), re.IGNORECASE)


class AnonimizadorDatosPersonales:
    """Función de enmascarado compatible con el parámetro `mask` del cliente de Langfuse."""

    def __init__(self, terminos_privados: list[str]) -> None:
        # Los términos más largos primero: «Jesús Conde Barba» antes que «Conde».
        ordenados = sorted({t.strip() for t in terminos_privados if t.strip()}, key=len, reverse=True)
        self._patrones_terminos = [_patron_flexible(termino) for termino in ordenados]

    def __call__(self, *, data: Any, **kwargs: Any) -> Any:
        return self.anonimizar(data)

    def anonimizar(self, dato: Any) -> Any:
        if isinstance(dato, str):
            return self._anonimizar_texto(dato)
        if isinstance(dato, dict):
            return {clave: self.anonimizar(valor) for clave, valor in dato.items()}
        if isinstance(dato, (list, tuple)):
            return [self.anonimizar(elemento) for elemento in dato]
        return dato

    def _anonimizar_texto(self, texto: str) -> str:
        for patron in self._patrones_terminos:
            texto = patron.sub("[DATO_PRIVADO]", texto)
        texto = PATRON_CORREO.sub("[EMAIL]", texto)
        texto = PATRON_TELEFONO.sub("[TELEFONO]", texto)
        return PATRON_DNI_NIE.sub("[DNI]", texto)
