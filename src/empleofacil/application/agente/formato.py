"""Textos que reciben el agente y sus subagentes al usar las herramientas.

El modelo de lenguaje solo lee texto, así que aquí se decide cómo se le presentan las
ofertas y los fragmentos del CV. Separarlo de las herramientas permite cambiar el formato
sin tocar la lógica de búsqueda.
"""

from empleofacil.domain.modelos import FragmentoConocimiento, OfertaEmpleo

# Basta para puntuar el encaje sin abrir cada oferta.
LONGITUD_EXTRACTO_DESCRIPCION = 300
TEXTO_SIN_CORREO = "correo no publicado"
TEXTO_SIN_FRAGMENTOS = "No se ha encontrado información relacionada."
TEXTO_SIN_OFERTAS = "No hay ofertas para esa búsqueda. Prueba con términos más generales."


def formatear_resumen_oferta(oferta: OfertaEmpleo) -> str:
    contacto = oferta.correo_contacto or TEXTO_SIN_CORREO
    return f"[{oferta.identificador}] {oferta.titulo} · {oferta.empresa} · {oferta.ubicacion} · {contacto}"


def formatear_extracto(descripcion: str) -> str:
    """Junta la descripción en una sola línea y la corta sin partir palabras."""
    texto_en_una_linea = " ".join(descripcion.split())
    if len(texto_en_una_linea) <= LONGITUD_EXTRACTO_DESCRIPCION:
        return texto_en_una_linea
    recortado = texto_en_una_linea[:LONGITUD_EXTRACTO_DESCRIPCION]
    return recortado.rsplit(" ", 1)[0] + "…"


def formatear_oferta_listada(oferta: OfertaEmpleo) -> str:
    return f"{formatear_resumen_oferta(oferta)}\n  {formatear_extracto(oferta.descripcion)}"


def formatear_lista_ofertas(ofertas: list[OfertaEmpleo]) -> str:
    if not ofertas:
        return TEXTO_SIN_OFERTAS
    return "\n".join(formatear_oferta_listada(oferta) for oferta in ofertas)


def formatear_oferta_completa(oferta: OfertaEmpleo) -> str:
    return (
        f"{formatear_resumen_oferta(oferta)}\n"
        f"URL: {oferta.url}\n"
        f"Descripción: {oferta.descripcion}"
    )


def formatear_fragmentos(fragmentos: list[FragmentoConocimiento]) -> str:
    if not fragmentos:
        return TEXTO_SIN_FRAGMENTOS
    return "\n\n".join(f"(fuente: {fragmento.fuente})\n{fragmento.texto}" for fragmento in fragmentos)


def mensaje_oferta_desconocida(identificador: str) -> str:
    return f"No conozco la oferta {identificador}. Búscala antes con buscar_ofertas."
