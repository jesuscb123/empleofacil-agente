"""Textos que reciben el agente y sus subagentes al usar las herramientas.

El modelo de lenguaje solo lee texto, así que aquí se decide cómo se le presentan las
ofertas y los fragmentos del CV. Separarlo de las herramientas permite cambiar el formato
sin tocar la lógica de búsqueda.
"""

from empleofacil.domain.modelos import (
    Curriculum,
    EleccionCurriculum,
    FragmentoConocimiento,
    OfertaEmpleo,
    ValoracionCurriculum,
)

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


def mensaje_curriculum_desconocido(identificador_cv: str) -> str:
    return f"No existe el CV {identificador_cv}. Usa el identificador que devolvió elegir_cv."


def formatear_valoracion(valoracion: ValoracionCurriculum, curriculums: list[Curriculum]) -> str:
    nombres = {curriculum.identificador: curriculum.nombre for curriculum in curriculums}
    nombre = nombres.get(valoracion.identificador_cv, "CV desconocido")
    habilidades = ", ".join(valoracion.habilidades_coincidentes) or "ninguna destacada"
    return f"- {valoracion.identificador_cv} ({nombre}): {valoracion.puntuacion}/10 · coincide en: {habilidades}"


def formatear_eleccion_curriculum(eleccion: EleccionCurriculum, curriculums: list[Curriculum]) -> str:
    """Texto para el agente. También queda tal cual en la traza de Langfuse como explicación."""
    elegido = eleccion.curriculum
    lineas = [
        f"CV elegido para la oferta {eleccion.identificador_oferta}: {elegido.identificador} ({elegido.nombre})",
        f"Decidido por: {eleccion.metodo.value}",
        f"Motivo: {eleccion.motivo}",
    ]
    if eleccion.valoraciones:
        lineas.append("Valoraciones:")
        lineas.extend(formatear_valoracion(valoracion, curriculums) for valoracion in eleccion.valoraciones)
    lineas.append(f"Usa identificador_cv={elegido.identificador} al crear el borrador.")
    return "\n".join(lineas)
