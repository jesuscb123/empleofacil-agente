"""Oculta datos personales antes de enviar las trazas a Langfuse (serán públicas)."""

import re
from typing import Any

PATRON_CORREO = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Móviles y fijos españoles: 612 345 678, +34 612345678, 956-12-34-56...
PATRON_TELEFONO = re.compile(r"(?<!\d)(?:\+34[\s-]?)?[6789](?:[\s-]?\d){8}(?!\d)")
PATRON_DNI_NIE = re.compile(r"\b[XYZxyz]?\d{7,8}[\s-]?[A-Za-z]\b")

# Para cada letra sin tilde, las variantes que puede tener al escribirla.
VARIANTES_CON_TILDE = {"a": "aá", "e": "eé", "i": "ií", "o": "oó", "u": "uúü", "n": "nñ"}
QUITAR_TILDES = str.maketrans("áéíóúüñ", "aeiouun")
# Lo que puede haber entre dos palabras de un nombre: espacios, guiones bajos, guiones o puntos.
SEPARADORES_ENTRE_PALABRAS = r"[\s_\-.]+"

TEXTO_DATO_PRIVADO = "[DATO_PRIVADO]"
TEXTO_EMAIL = "[EMAIL]"
TEXTO_TELEFONO = "[TELEFONO]"
TEXTO_DNI = "[DNI]"


def _patron_palabra_sin_tildes(palabra: str) -> str:
    """«Jesús» → «j[eé]s[uúü]s»: encaja con o sin tilde."""
    sin_tildes = palabra.lower().translate(QUITAR_TILDES)
    return "".join(
        f"[{VARIANTES_CON_TILDE[letra]}]" if letra in VARIANTES_CON_TILDE else re.escape(letra)
        for letra in sin_tildes
    )


def _patron_flexible(termino: str) -> re.Pattern:
    """«Jesús Conde» también encuentra «jesus_conde», «JESÚS-CONDE» o «Jesus.Conde»."""
    palabras = [_patron_palabra_sin_tildes(palabra) for palabra in termino.split()]
    return re.compile(SEPARADORES_ENTRE_PALABRAS.join(palabras), re.IGNORECASE)


class AnonimizadorDatosPersonales:
    """Función de enmascarado compatible con el parámetro `mask` del cliente de Langfuse."""

    def __init__(self, terminos_privados: list[str]) -> None:
        # Los términos más largos primero: «Jesús Conde Barba» antes que «Conde».
        terminos_limpios = {termino.strip() for termino in terminos_privados if termino.strip()}
        ordenados = sorted(terminos_limpios, key=len, reverse=True)
        self._patrones_terminos = [_patron_flexible(termino) for termino in ordenados]

    def __call__(self, *, data: Any, **kwargs: Any) -> Any:
        # Langfuse llama al enmascarador con el argumento "data"; el resto no se usa.
        return self.anonimizar(data)

    def anonimizar(self, dato: Any) -> Any:
        """Recorre textos, diccionarios y listas (también anidados) y oculta los datos personales."""
        if isinstance(dato, str):
            return self._anonimizar_texto(dato)
        if isinstance(dato, dict):
            return {clave: self.anonimizar(valor) for clave, valor in dato.items()}
        if isinstance(dato, (list, tuple)):
            return [self.anonimizar(elemento) for elemento in dato]
        return dato

    def _anonimizar_texto(self, texto: str) -> str:
        for patron in self._patrones_terminos:
            texto = patron.sub(TEXTO_DATO_PRIVADO, texto)
        texto = PATRON_CORREO.sub(TEXTO_EMAIL, texto)
        texto = PATRON_TELEFONO.sub(TEXTO_TELEFONO, texto)
        return PATRON_DNI_NIE.sub(TEXTO_DNI, texto)
