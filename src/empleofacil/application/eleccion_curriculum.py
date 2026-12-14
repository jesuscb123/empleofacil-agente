"""Caso de uso: elegir, para cada oferta, el CV del candidato que mejor encaja.

El selector no sabe qué modelo de lenguaje hay detrás: solo habla con el puerto JuezCurriculums.
Su responsabilidad es aplicar las reglas que no dependen del modelo: no gastar una llamada si
solo hay un CV, desconfiar de una respuesta que nombra un CV inexistente y seguir adelante con
el primer CV si el juez falla.
"""

import logging

from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.puertos import JuezCurriculums, SelectorCurriculum
from empleofacil.domain.errores import ErrorSeleccionCurriculum
from empleofacil.domain.modelos import (
    Curriculum,
    EleccionCurriculum,
    MetodoEleccionCurriculum,
    OfertaEmpleo,
    ValoracionCurriculum,
    VeredictoJuezCurriculum,
)

registro_eventos = logging.getLogger(__name__)

MOTIVO_UNICO = "Es el único CV que has subido."
MOTIVO_ELEGIDO_POR_CANDIDATO = "Lo has elegido tú al revisar la carta."


def motivo_respaldo(error: Exception) -> str:
    return f"No se ha podido consultar al modelo ({error}); se usa el primer CV que subiste."


class SelectorCurriculumConJuez:
    """Implementa el puerto SelectorCurriculum delegando la comparación en un JuezCurriculums."""

    def __init__(self, juez: JuezCurriculums) -> None:
        self._juez = juez

    def elegir(self, oferta: OfertaEmpleo, curriculums: list[Curriculum]) -> EleccionCurriculum:
        if len(curriculums) == 1:
            return self._eleccion(oferta, curriculums[0], MOTIVO_UNICO, MetodoEleccionCurriculum.UNICO)
        try:
            veredicto = self._juez.valorar(oferta, curriculums)
            return self._eleccion_del_juez(oferta, curriculums, veredicto)
        except ErrorSeleccionCurriculum as error:
            registro_eventos.warning("Selección de CV por respaldo: %s", error)
            return self._eleccion(
                oferta, curriculums[0], motivo_respaldo(error), MetodoEleccionCurriculum.RESPALDO
            )

    def _eleccion_del_juez(
        self, oferta: OfertaEmpleo, curriculums: list[Curriculum], veredicto: VeredictoJuezCurriculum
    ) -> EleccionCurriculum:
        elegido = next(
            (cv for cv in curriculums if cv.identificador == veredicto.identificador_cv_elegido), None
        )
        if elegido is None:
            raise ErrorSeleccionCurriculum(
                f"el modelo ha elegido un CV que no existe ({veredicto.identificador_cv_elegido})"
            )
        return self._eleccion(
            oferta, elegido, veredicto.motivo, MetodoEleccionCurriculum.JUEZ_LLM, veredicto.valoraciones
        )

    @staticmethod
    def _eleccion(
        oferta: OfertaEmpleo,
        curriculum: Curriculum,
        motivo: str,
        metodo: MetodoEleccionCurriculum,
        valoraciones: tuple[ValoracionCurriculum, ...] = (),
    ) -> EleccionCurriculum:
        return EleccionCurriculum(
            identificador_oferta=oferta.identificador,
            curriculum=curriculum,
            motivo=motivo,
            metodo=metodo,
            valoraciones=valoraciones,
        )


class RegistroEleccionesCurriculum:
    """CV elegido para cada oferta de la sesión.

    Lo comparten la herramienta que elige el CV, la búsqueda en el CV (que se limita al elegido)
    y la interfaz, que lo muestra al aprobar y permite al candidato cambiarlo.
    """

    def __init__(self) -> None:
        self._por_oferta: dict[str, EleccionCurriculum] = {}

    def registrar(self, eleccion: EleccionCurriculum) -> None:
        self._por_oferta[eleccion.identificador_oferta] = eleccion

    def obtener(self, identificador_oferta: str) -> EleccionCurriculum | None:
        return self._por_oferta.get(identificador_oferta)

    def cambiar_por_candidato(self, identificador_oferta: str, curriculum: Curriculum) -> EleccionCurriculum:
        """La decisión humana manda: se guarda conservando las notas del modelo para comparar."""
        anterior = self.obtener(identificador_oferta)
        eleccion = EleccionCurriculum(
            identificador_oferta=identificador_oferta,
            curriculum=curriculum,
            motivo=MOTIVO_ELEGIDO_POR_CANDIDATO,
            metodo=MetodoEleccionCurriculum.CANDIDATO,
            valoraciones=anterior.valoraciones if anterior else (),
        )
        self.registrar(eleccion)
        return eleccion


class ServicioEleccionCurriculum:
    """Única fuente de verdad del CV de cada oferta.

    La herramienta que elige el CV y la que crea el borrador pasan por aquí, así que el agente
    no puede adjuntar un CV distinto del elegido: el modelo de lenguaje nunca decide el adjunto.
    """

    def __init__(
        self,
        selector: SelectorCurriculum,
        registro: RegistroEleccionesCurriculum,
        curriculums: CurriculumsCandidato,
    ) -> None:
        self._selector = selector
        self._registro = registro
        self._curriculums = curriculums

    @property
    def curriculums(self) -> CurriculumsCandidato:
        return self._curriculums

    def eleccion_para(self, oferta: OfertaEmpleo) -> EleccionCurriculum:
        """La ya registrada (p. ej. la que cambió el candidato) o, si no hay, una nueva del selector."""
        eleccion = self._registro.obtener(oferta.identificador)
        if eleccion is None:
            eleccion = self._selector.elegir(oferta, self._curriculums.todos())
            self._registro.registrar(eleccion)
        return eleccion
