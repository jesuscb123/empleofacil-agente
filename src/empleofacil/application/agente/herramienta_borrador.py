"""Acción autónoma del agente: dejar la candidatura como borrador de correo con el CV adjunto."""

from pathlib import Path

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.domain.modelos import BorradorCreado, CartaPresentacion, OfertaEmpleo
from empleofacil.domain.puertos import ServicioBorradores

NOMBRE_HERRAMIENTA_BORRADOR = "crear_borrador_gmail"


class HerramientaBorrador:
    def __init__(
        self,
        servicio_borradores: ServicioBorradores,
        registro: RegistroOfertas,
        contactos: ServicioContactoOfertas,
        ruta_cv: Path,
    ) -> None:
        self._servicio_borradores = servicio_borradores
        self._registro = registro
        self._contactos = contactos
        self._ruta_cv = ruta_cv

    def crear_borrador(self, identificador_oferta: str, asunto: str, cuerpo: str) -> str:
        oferta = self._registro.obtener(identificador_oferta)
        if oferta is None:
            return f"No conozco la oferta {identificador_oferta}. Búscala antes con buscar_ofertas."
        oferta = self._contactos.completar(oferta)

        carta = CartaPresentacion(oferta=oferta, asunto=asunto, cuerpo=cuerpo)
        borrador = self._servicio_borradores.crear_borrador(carta, self._ruta_cv, oferta.correo_contacto)
        return self._describir_resultado(borrador, oferta)

    def _describir_resultado(self, borrador: BorradorCreado, oferta: OfertaEmpleo) -> str:
        if borrador.destinatario:
            return (
                f"Borrador creado en Gmail para {borrador.destinatario} con el CV adjunto "
                f"({self._ruta_cv.name}). El candidato debe revisarlo y enviarlo él mismo."
            )
        return (
            f"Borrador creado en Gmail SIN destinatario, con el CV adjunto ({self._ruta_cv.name}): "
            "no se ha encontrado un correo de contacto de la empresa. Dile al candidato que añada "
            f"el destinatario en Gmail o que se postule desde {oferta.url}."
        )

    def como_herramienta_langchain(self) -> BaseTool:
        return tool(
            NOMBRE_HERRAMIENTA_BORRADOR,
            description=(
                "Crea en Gmail un borrador de candidatura (NO lo envía) con la carta y el CV adjunto. "
                "Úsala solo con una carta ya verificada. El candidato tendrá que aprobarla."
            ),
        )(self.crear_borrador)
