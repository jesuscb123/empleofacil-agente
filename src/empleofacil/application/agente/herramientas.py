"""Herramientas de consulta que el agente puede usar: buscar ofertas y leer el CV o la guía.

Solo dependen de puertos del dominio: no saben si las ofertas vienen de Adzuna o del
catálogo de ejemplo, ni si el CV está guardado en Chroma o en otro sitio.
"""

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.formato import (
    formatear_fragmentos,
    formatear_lista_ofertas,
    formatear_oferta_completa,
    mensaje_oferta_desconocida,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.domain.modelos import OfertaEmpleo, TipoConocimiento
from empleofacil.domain.puertos import RecuperadorConocimiento, RepositorioOfertas

FRAGMENTOS_POR_CONSULTA = 4

# Nombres con los que el modelo ve cada herramienta. La fábrica del agente los usa para
# repartir las herramientas entre el orquestador y los subagentes.
BUSCAR_OFERTAS = "buscar_ofertas"
OBTENER_OFERTA = "obtener_oferta"
RECUPERAR_DATOS_CANDIDATO = "recuperar_datos_candidato"
CONSULTAR_GUIA_CARTAS = "consultar_guia_cartas"

DESCRIPCIONES_HERRAMIENTAS = {
    BUSCAR_OFERTAS: (
        "Busca ofertas de empleo. 'consulta' son palabras clave del puesto o tecnología "
        "(p. ej. 'python backend'); 'ubicacion' es opcional (p. ej. 'Madrid')."
    ),
    OBTENER_OFERTA: "Devuelve la descripción completa de una oferta ya encontrada, por su identificador.",
    RECUPERAR_DATOS_CANDIDATO: (
        "Busca en los CV y los proyectos del candidato la información relacionada con la "
        "consulta. Úsala antes de afirmar cualquier dato sobre el candidato. Si trabajas en una "
        "oferta concreta, pasa su 'identificador_oferta' para buscar solo en el CV elegido para ella."
    ),
    CONSULTAR_GUIA_CARTAS: "Consulta la guía de estilo de cartas de presentación de EmpleoFácil.",
}


class HerramientasCandidaturas:
    """Agrupa las herramientas de consulta. Las dependencias llegan ya creadas por el constructor."""

    def __init__(
        self,
        repositorio_ofertas: RepositorioOfertas,
        recuperador: RecuperadorConocimiento,
        registro: RegistroOfertas,
        contactos: ServicioContactoOfertas,
        elecciones_curriculum: RegistroEleccionesCurriculum,
    ) -> None:
        self._repositorio_ofertas = repositorio_ofertas
        self._recuperador = recuperador
        self._registro = registro
        self._contactos = contactos
        self._elecciones_curriculum = elecciones_curriculum

    def buscar_ofertas(self, consulta: str, ubicacion: str | None = None) -> str:
        ofertas = self._buscar_con_contacto(consulta, ubicacion)
        self._registro.recordar(ofertas)
        return formatear_lista_ofertas(ofertas)

    def obtener_oferta(self, identificador: str) -> str:
        oferta = self._registro.obtener(identificador)
        if oferta is None:
            return mensaje_oferta_desconocida(identificador)
        return formatear_oferta_completa(oferta)

    def recuperar_datos_candidato(self, consulta: str, identificador_oferta: str | None = None) -> str:
        return self._recuperar(
            consulta, TipoConocimiento.CANDIDATO, self._fuente_curriculum_elegido(identificador_oferta)
        )

    def consultar_guia_cartas(self, consulta: str) -> str:
        return self._recuperar(consulta, TipoConocimiento.EMPRESA)

    def como_herramientas_langchain(self) -> dict[str, BaseTool]:
        """Convierte cada método en una herramienta que el modelo puede invocar, indexada por nombre."""
        metodos_por_nombre = {
            BUSCAR_OFERTAS: self.buscar_ofertas,
            OBTENER_OFERTA: self.obtener_oferta,
            RECUPERAR_DATOS_CANDIDATO: self.recuperar_datos_candidato,
            CONSULTAR_GUIA_CARTAS: self.consultar_guia_cartas,
        }
        return {
            nombre: tool(nombre, description=DESCRIPCIONES_HERRAMIENTAS[nombre])(metodo)
            for nombre, metodo in metodos_por_nombre.items()
        }

    def _buscar_con_contacto(self, consulta: str, ubicacion: str | None) -> list[OfertaEmpleo]:
        """Busca ofertas y completa el correo de las que no lo publican."""
        ofertas = self._repositorio_ofertas.buscar(consulta, ubicacion)
        return [self._contactos.completar(oferta) for oferta in ofertas]

    def _fuente_curriculum_elegido(self, identificador_oferta: str | None) -> str | None:
        """Sin oferta o sin CV elegido todavía (p. ej. al puntuar la tabla) se busca en todos los CV."""
        if identificador_oferta is None:
            return None
        eleccion = self._elecciones_curriculum.obtener(identificador_oferta)
        return eleccion.curriculum.nombre if eleccion else None

    def _recuperar(self, consulta: str, tipo: TipoConocimiento, fuente: str | None = None) -> str:
        fragmentos = self._recuperador.recuperar(consulta, FRAGMENTOS_POR_CONSULTA, tipo, fuente)
        return formatear_fragmentos(fragmentos)
