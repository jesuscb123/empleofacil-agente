"""Decisión del agente: qué CV del candidato se usa para una oferta (carta y adjunto)."""

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.formato import (
    formatear_eleccion_curriculum,
    mensaje_curriculum_desconocido,
    mensaje_oferta_desconocida,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.application.puertos import SelectorCurriculum
from empleofacil.domain.modelos import EleccionCurriculum, OfertaEmpleo

NOMBRE_HERRAMIENTA_ELEGIR_CV = "elegir_cv"
DESCRIPCION_HERRAMIENTA_ELEGIR_CV = (
    "Elige cuál de los CV del candidato encaja mejor con una oferta y explica por qué. "
    "Úsala en cuanto el candidato elija una oferta, antes de redactar la carta. Si el candidato "
    "pide expresamente otro CV, pásalo en 'identificador_cv_candidato' (p. ej. 'cv-2')."
)


class HerramientaEleccionCurriculum:
    """Pide la decisión al SelectorCurriculum y la deja apuntada para el resto de la sesión."""

    def __init__(
        self,
        selector: SelectorCurriculum,
        registro_ofertas: RegistroOfertas,
        elecciones: RegistroEleccionesCurriculum,
        curriculums: CurriculumsCandidato,
    ) -> None:
        self._selector = selector
        self._registro_ofertas = registro_ofertas
        self._elecciones = elecciones
        self._curriculums = curriculums

    def elegir_cv(self, identificador_oferta: str, identificador_cv_candidato: str | None = None) -> str:
        oferta = self._registro_ofertas.obtener(identificador_oferta)
        if oferta is None:
            return mensaje_oferta_desconocida(identificador_oferta)
        if identificador_cv_candidato:
            return self._aplicar_eleccion_del_candidato(identificador_oferta, identificador_cv_candidato)
        return formatear_eleccion_curriculum(self._eleccion_para(oferta), self._curriculums.todos())

    def _eleccion_para(self, oferta: OfertaEmpleo) -> EleccionCurriculum:
        """Si ya hay elección (p. ej. la cambió el candidato), se respeta y no se gasta otra llamada."""
        eleccion = self._elecciones.obtener(oferta.identificador)
        if eleccion is None:
            eleccion = self._selector.elegir(oferta, self._curriculums.todos())
            self._elecciones.registrar(eleccion)
        return eleccion

    def _aplicar_eleccion_del_candidato(self, identificador_oferta: str, identificador_cv: str) -> str:
        curriculum = self._curriculums.obtener(identificador_cv)
        if curriculum is None:
            return mensaje_curriculum_desconocido(identificador_cv)
        eleccion = self._elecciones.cambiar_por_candidato(identificador_oferta, curriculum)
        return formatear_eleccion_curriculum(eleccion, self._curriculums.todos())

    def como_herramienta_langchain(self) -> BaseTool:
        return tool(NOMBRE_HERRAMIENTA_ELEGIR_CV, description=DESCRIPCION_HERRAMIENTA_ELEGIR_CV)(
            self.elegir_cv
        )
