"""Completa el correo de contacto de las ofertas que no lo publican (p. ej. las de Adzuna)."""

import logging
from dataclasses import replace
from typing import Callable

from empleofacil.domain.errores import ErrorBusquedaContacto
from empleofacil.domain.modelos import (
    EMPRESA_NO_INDICADA,
    ContactoEmpresa,
    OfertaEmpleo,
)
from empleofacil.domain.puertos import BuscadorContactoEmpresa

registro_eventos = logging.getLogger(__name__)

# Buzones donde una candidatura espontánea tiene sentido, por orden de preferencia.
PREFIJOS_RECURSOS_HUMANOS = (
    "rrhh", "empleo", "trabajo", "seleccion", "talento", "jobs", "careers", "hr", "recruiting", "talent",
)
PREFIJOS_CONTACTO_GENERAL = ("info", "contacto", "contact", "hola", "hello")
DEPARTAMENTO_RECURSOS_HUMANOS = "hr"


def prefijo_correo(contacto: ContactoEmpresa) -> str:
    """La parte anterior a la @, en minúsculas: «RRHH@empresa.es» → «rrhh»."""
    return contacto.correo.split("@", 1)[0].lower()


def es_buzon_recursos_humanos(contacto: ContactoEmpresa) -> bool:
    return prefijo_correo(contacto) in PREFIJOS_RECURSOS_HUMANOS


def es_departamento_recursos_humanos(contacto: ContactoEmpresa) -> bool:
    return contacto.departamento == DEPARTAMENTO_RECURSOS_HUMANOS


def es_buzon_contacto_general(contacto: ContactoEmpresa) -> bool:
    return prefijo_correo(contacto) in PREFIJOS_CONTACTO_GENERAL


# Se prueba cada criterio en orden; gana el primero que encuentre algún buzón.
CRITERIOS_POR_PREFERENCIA: tuple[Callable[[ContactoEmpresa], bool], ...] = (
    es_buzon_recursos_humanos,
    es_departamento_recursos_humanos,
    es_buzon_contacto_general,
)


def elegir_correo_candidatura(contactos: list[ContactoEmpresa]) -> str | None:
    """Prefiere RR. HH. (por prefijo o departamento); si no hay, un buzón de contacto general.

    Dentro de cada criterio gana el contacto con más confianza.
    """
    contactos_por_confianza = sorted(contactos, key=lambda contacto: contacto.confianza, reverse=True)
    for cumple_criterio in CRITERIOS_POR_PREFERENCIA:
        for contacto in contactos_por_confianza:
            if cumple_criterio(contacto):
                return contacto.correo
    return None


def oferta_indica_empresa(oferta: OfertaEmpleo) -> bool:
    return bool(oferta.empresa.strip()) and oferta.empresa != EMPRESA_NO_INDICADA


class ServicioContactoOfertas:
    """Busca una sola vez por empresa: cada búsqueda en Hunter gasta créditos del plan gratuito."""

    def __init__(self, buscador: BuscadorContactoEmpresa) -> None:
        self._buscador = buscador
        self._correos_por_empresa: dict[str, str | None] = {}

    def completar(self, oferta: OfertaEmpleo) -> OfertaEmpleo:
        """Devuelve la oferta con correo de contacto si se encuentra; si no, la deja como estaba."""
        if oferta.correo_contacto or not oferta_indica_empresa(oferta):
            return oferta
        return replace(oferta, correo_contacto=self._correo_de_empresa(oferta.empresa))

    def _correo_de_empresa(self, empresa: str) -> str | None:
        clave_cache = empresa.strip().lower()
        if clave_cache in self._correos_por_empresa:
            return self._correos_por_empresa[clave_cache]
        try:
            correo = elegir_correo_candidatura(self._buscador.buscar_contactos(empresa))
        except ErrorBusquedaContacto as error:
            # Sin correo el borrador sigue siendo útil. No se guarda en caché por si el fallo es pasajero.
            registro_eventos.warning("%s El borrador quedará sin destinatario.", error)
            return None
        self._correos_por_empresa[clave_cache] = correo
        return correo
