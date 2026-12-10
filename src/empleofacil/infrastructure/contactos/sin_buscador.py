"""Sustituto cuando no hay clave de Hunter: nunca encuentra contactos."""

from empleofacil.domain.modelos import ContactoEmpresa


class BuscadorContactoNulo:
    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        return []
