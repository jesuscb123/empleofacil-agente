"""Ofertas encontradas durante la conversación, para consultarlas después por identificador."""

from empleofacil.domain.modelos import OfertaEmpleo


class RegistroOfertas:
    """Memoria de las ofertas ya mostradas al candidato.

    Hace falta porque Adzuna no permite pedir una oferta suelta: cuando el candidato elige
    una, se recupera de aquí.
    """

    def __init__(self) -> None:
        self._ofertas_por_identificador: dict[str, OfertaEmpleo] = {}

    def recordar(self, ofertas: list[OfertaEmpleo]) -> None:
        self._ofertas_por_identificador.update({oferta.identificador: oferta for oferta in ofertas})

    def obtener(self, identificador: str) -> OfertaEmpleo | None:
        return self._ofertas_por_identificador.get(identificador)
