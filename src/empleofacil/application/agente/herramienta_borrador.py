"""Acción autónoma del agente: dejar la candidatura como borrador de correo con el CV adjunto."""

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.formato import (
    mensaje_curriculum_desconocido,
    mensaje_oferta_desconocida,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.domain.errores import ErrorCreacionBorrador
from empleofacil.domain.modelos import BorradorCreado, CartaPresentacion, Curriculum, OfertaEmpleo
from empleofacil.domain.puertos import ServicioBorradores

NOMBRE_HERRAMIENTA_BORRADOR = "crear_borrador_gmail"
DESCRIPCION_HERRAMIENTA_BORRADOR = (
    "Crea en Gmail un borrador de candidatura (NO lo envía) con la carta y el CV adjunto. "
    "'identificador_cv' es el CV que devolvió elegir_cv para esta oferta. "
    "Úsala solo con una carta ya verificada. El candidato tendrá que aprobarla."
)


class HerramientaBorrador:
    """Crea el borrador a través del puerto ServicioBorradores, sin saber que detrás está Gmail."""

    def __init__(
        self,
        servicio_borradores: ServicioBorradores,
        registro: RegistroOfertas,
        contactos: ServicioContactoOfertas,
        curriculums: CurriculumsCandidato,
    ) -> None:
        self._servicio_borradores = servicio_borradores
        self._registro = registro
        self._contactos = contactos
        self._curriculums = curriculums

    def crear_borrador(self, identificador_oferta: str, identificador_cv: str, asunto: str, cuerpo: str) -> str:
        """Devuelve siempre un texto para el agente, también cuando algo falla."""
        oferta = self._registro.obtener(identificador_oferta)
        if oferta is None:
            return mensaje_oferta_desconocida(identificador_oferta)
        curriculum = self._curriculums.obtener(identificador_cv)
        if curriculum is None:
            return mensaje_curriculum_desconocido(identificador_cv)
        oferta_con_contacto = self._contactos.completar(oferta)
        carta = CartaPresentacion(oferta=oferta_con_contacto, asunto=asunto, cuerpo=cuerpo)
        try:
            borrador = self._servicio_borradores.crear_borrador(
                carta, curriculum.ruta, oferta_con_contacto.correo_contacto
            )
        except ErrorCreacionBorrador as error:
            # El agente lo explica al candidato en vez de cortar la conversación.
            return f"No se ha podido crear el borrador: {error}. Muestra la carta al candidato."
        return self._describir_resultado(borrador, oferta_con_contacto, curriculum)

    def como_herramienta_langchain(self) -> BaseTool:
        return tool(NOMBRE_HERRAMIENTA_BORRADOR, description=DESCRIPCION_HERRAMIENTA_BORRADOR)(
            self.crear_borrador
        )

    @staticmethod
    def _describir_resultado(borrador: BorradorCreado, oferta: OfertaEmpleo, curriculum: Curriculum) -> str:
        if borrador.destinatario:
            return (
                f"Borrador creado en Gmail para {borrador.destinatario} con el CV adjunto "
                f"({curriculum.nombre}). El candidato debe revisarlo y enviarlo él mismo."
            )
        return (
            f"Borrador creado en Gmail SIN destinatario, con el CV adjunto ({curriculum.nombre}): "
            "no se ha encontrado un correo de contacto de la empresa. Dile al candidato que añada "
            f"el destinatario en Gmail o que se postule desde {oferta.url}."
        )
