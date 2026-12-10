"""Herramientas que el agente puede invocar. Solo dependen de puertos del dominio."""

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.domain.modelos import FragmentoConocimiento, OfertaEmpleo, TipoConocimiento
from empleofacil.domain.puertos import RecuperadorConocimiento, RepositorioOfertas

FRAGMENTOS_POR_CONSULTA = 4
# Basta para puntuar el encaje sin abrir cada oferta (abrirla gasta una búsqueda de contacto).
LONGITUD_EXTRACTO_DESCRIPCION = 300


def formatear_resumen_oferta(oferta: OfertaEmpleo) -> str:
    contacto = oferta.correo_contacto or "correo no publicado"
    return f"[{oferta.identificador}] {oferta.titulo} · {oferta.empresa} · {oferta.ubicacion} · {contacto}"


def formatear_extracto(descripcion: str) -> str:
    texto = " ".join(descripcion.split())
    if len(texto) <= LONGITUD_EXTRACTO_DESCRIPCION:
        return texto
    return texto[:LONGITUD_EXTRACTO_DESCRIPCION].rsplit(" ", 1)[0] + "…"


def formatear_oferta_listada(oferta: OfertaEmpleo) -> str:
    return f"{formatear_resumen_oferta(oferta)}\n  {formatear_extracto(oferta.descripcion)}"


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
    """Construye las herramientas de búsqueda y consulta a partir de los puertos inyectados."""

    def __init__(
        self,
        repositorio_ofertas: RepositorioOfertas,
        recuperador: RecuperadorConocimiento,
        registro: RegistroOfertas,
        contactos: ServicioContactoOfertas,
    ) -> None:
        self._repositorio_ofertas = repositorio_ofertas
        self._recuperador = recuperador
        self._registro = registro
        self._contactos = contactos

    def buscar_ofertas(self, consulta: str, ubicacion: str | None = None) -> str:
        ofertas = self._repositorio_ofertas.buscar(consulta, ubicacion)
        if not ofertas:
            return "No hay ofertas para esa búsqueda. Prueba con términos más generales."
        self._registro.recordar(ofertas)
        return "\n".join(formatear_oferta_listada(oferta) for oferta in ofertas)

    def obtener_oferta(self, identificador: str) -> str:
        oferta = self._registro.obtener(identificador)
        if oferta is None:
            return f"No conozco la oferta {identificador}. Búscala antes con buscar_ofertas."
        # Se busca el correo aquí y no al listar, para gastar una consulta solo por oferta elegida.
        oferta = self._contactos.completar(oferta)
        self._registro.recordar([oferta])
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
