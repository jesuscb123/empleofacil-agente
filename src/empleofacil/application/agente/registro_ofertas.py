"""Ofertas encontradas durante la conversación, para consultarlas después por identificador."""

from empleofacil.domain.modelos import OfertaEmpleo


class RegistroOfertas:
    """Adzuna no permite pedir una oferta suelta, así que se recuerdan las ya encontradas."""

    def __init__(self) -> None:
        self._ofertas: dict[str, OfertaEmpleo] = {}

    def recordar(self, ofertas: list[OfertaEmpleo]) -> None:
        self._ofertas.update({oferta.identificador: oferta for oferta in ofertas})

    def obtener(self, identificador: str) -> OfertaEmpleo | None:
        return self._ofertas.get(identificador)
