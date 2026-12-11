"""Sustituto cuando no hay clave de Hunter: nunca encuentra contactos."""

from empleofacil.domain.modelos import ContactoEmpresa


class BuscadorContactoNulo:
    """Cumple el puerto BuscadorContactoEmpresa sin hacer nada, para no llenar el código de «if hay_hunter»."""

    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        return []
