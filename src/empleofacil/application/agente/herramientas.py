"""Herramientas que el agente puede invocar. Solo dependen de puertos del dominio."""

from langchain_core.tools import BaseTool, tool

from empleofacil.domain.modelos import FragmentoConocimiento, OfertaEmpleo, TipoConocimiento
from empleofacil.domain.puertos import RecuperadorConocimiento, RepositorioOfertas

FRAGMENTOS_POR_CONSULTA = 4


def formatear_resumen_oferta(oferta: OfertaEmpleo) -> str:
    contacto = oferta.correo_contacto or "sin correo de contacto"
    return f"[{oferta.identificador}] {oferta.titulo} · {oferta.empresa} · {oferta.ubicacion} · {contacto}"


def formatear_oferta_completa(oferta: OfertaEmpleo) -> str:
    return (
        f"{formatear_resumen_oferta(oferta)}\n"
        f"URL: {oferta.url}\n"
        f"Descripción: {oferta.descripcion}"
    )


def formatear_fragmentos(fragmentos: list[FragmentoConocimiento]) -> str:
    if not fragmentos:
        return "No se ha encontrado información relacionada."
    return "\n\n".join(f"(fuente: {f.fuente})\n{f.texto}" for f in fragmentos)


class HerramientasCandidaturas:
    """Construye las herramientas del agente a partir de los puertos inyectados.

    Guarda las ofertas ya encontradas para que el agente pueda pedir el detalle por
    identificador: Adzuna no permite consultar una oferta suelta.
    """

    def __init__(
        self, repositorio_ofertas: RepositorioOfertas, recuperador: RecuperadorConocimiento
    ) -> None:
        self._repositorio_ofertas = repositorio_ofertas
        self._recuperador = recuperador
        self._ofertas_encontradas: dict[str, OfertaEmpleo] = {}

    def buscar_ofertas(self, consulta: str, ubicacion: str | None = None) -> str:
        ofertas = self._repositorio_ofertas.buscar(consulta, ubicacion)
        if not ofertas:
            return "No hay ofertas para esa búsqueda. Prueba con términos más generales."
        self._ofertas_encontradas.update({o.identificador: o for o in ofertas})
        return "\n".join(formatear_resumen_oferta(oferta) for oferta in ofertas)

    def obtener_oferta(self, identificador: str) -> str:
        oferta = self._ofertas_encontradas.get(identificador)
        if oferta is None:
            return f"No conozco la oferta {identificador}. Búscala antes con buscar_ofertas."
        return formatear_oferta_completa(oferta)

    def recuperar_datos_candidato(self, consulta: str) -> str:
        return self._recuperar(consulta, TipoConocimiento.CANDIDATO)

    def consultar_guia_cartas(self, consulta: str) -> str:
        return self._recuperar(consulta, TipoConocimiento.EMPRESA)

    def _recuperar(self, consulta: str, tipo: TipoConocimiento) -> str:
        fragmentos = self._recuperador.recuperar(consulta, FRAGMENTOS_POR_CONSULTA, tipo)
        return formatear_fragmentos(fragmentos)

    def como_herramientas_langchain(self) -> dict[str, BaseTool]:
        return {
            "buscar_ofertas": tool(
                "buscar_ofertas",
                description=(
                    "Busca ofertas de empleo. 'consulta' son palabras clave del puesto o tecnología "
                    "(p. ej. 'python backend'); 'ubicacion' es opcional (p. ej. 'Madrid')."
                ),
            )(self.buscar_ofertas),
            "obtener_oferta": tool(
                "obtener_oferta",
                description="Devuelve la descripción completa de una oferta ya encontrada, por su identificador.",
            )(self.obtener_oferta),
            "recuperar_datos_candidato": tool(
                "recuperar_datos_candidato",
                description=(
                    "Busca en el CV y los proyectos del candidato la información relacionada con la "
                    "consulta. Úsala antes de afirmar cualquier dato sobre el candidato."
                ),
            )(self.recuperar_datos_candidato),
            "consultar_guia_cartas": tool(
                "consultar_guia_cartas",
                description="Consulta la guía de estilo de cartas de presentación de EmpleoFácil.",
            )(self.consultar_guia_cartas),
        }
