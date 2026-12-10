"""Completa el correo de contacto de las ofertas que no lo publican (p. ej. las de Adzuna)."""

import logging
from dataclasses import replace

from empleofacil.domain.modelos import EMPRESA_NO_INDICADA, ContactoEmpresa, OfertaEmpleo
from empleofacil.domain.puertos import BuscadorContactoEmpresa, ErrorBusquedaContacto

registro_eventos = logging.getLogger(__name__)

# Buzones donde una candidatura espontánea tiene sentido, por orden de preferencia.
PREFIJOS_RECURSOS_HUMANOS = (
    "rrhh", "empleo", "trabajo", "seleccion", "talento", "jobs", "careers", "hr", "recruiting", "talent",
)
PREFIJOS_CONTACTO_GENERAL = ("info", "contacto", "contact", "hola", "hello")


def elegir_correo_candidatura(contactos: list[ContactoEmpresa]) -> str | None:
    """Prefiere RR. HH. (por prefijo o departamento); si no hay, un buzón de contacto general."""
    por_confianza = sorted(contactos, key=lambda contacto: contacto.confianza, reverse=True)
    criterios = (
        lambda contacto: _prefijo(contacto) in PREFIJOS_RECURSOS_HUMANOS,
        lambda contacto: contacto.departamento == "hr",
        lambda contacto: _prefijo(contacto) in PREFIJOS_CONTACTO_GENERAL,
    )
    for cumple_criterio in criterios:
        elegido = next((contacto for contacto in por_confianza if cumple_criterio(contacto)), None)
        if elegido:
            return elegido.correo
    return None


def _prefijo(contacto: ContactoEmpresa) -> str:
    return contacto.correo.split("@", 1)[0].lower()


class ServicioContactoOfertas:
    """Busca una sola vez por empresa: cada búsqueda en Hunter gasta créditos del plan gratuito."""

    def __init__(self, buscador: BuscadorContactoEmpresa) -> None:
        self._buscador = buscador
        self._correos_por_empresa: dict[str, str | None] = {}

    def completar(self, oferta: OfertaEmpleo) -> OfertaEmpleo:
        if oferta.correo_contacto or not self._tiene_empresa(oferta):
            return oferta
        return replace(oferta, correo_contacto=self._correo_de(oferta.empresa))

    def _correo_de(self, empresa: str) -> str | None:
        clave = empresa.strip().lower()
        if clave not in self._correos_por_empresa:
            try:
                self._correos_por_empresa[clave] = elegir_correo_candidatura(
                    self._buscador.buscar_contactos(empresa)
                )
            except ErrorBusquedaContacto as error:
                # Sin correo el borrador sigue siendo útil; no se guarda en caché por si el fallo es pasajero.
                registro_eventos.warning("%s El borrador quedará sin destinatario.", error)
                return None
        return self._correos_por_empresa[clave]

    @staticmethod
    def _tiene_empresa(oferta: OfertaEmpleo) -> bool:
        return bool(oferta.empresa.strip()) and oferta.empresa != EMPRESA_NO_INDICADA
