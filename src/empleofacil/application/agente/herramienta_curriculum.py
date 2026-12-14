"""Decisión del agente: qué CV del candidato se usa para una oferta (carta y adjunto)."""

from langchain_core.tools import BaseTool, tool

from empleofacil.application.agente.formato import (
    formatear_eleccion_curriculum,
    mensaje_oferta_desconocida,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.eleccion_curriculum import ServicioEleccionCurriculum

NOMBRE_HERRAMIENTA_ELEGIR_CV = "elegir_cv"
DESCRIPCION_HERRAMIENTA_ELEGIR_CV = (
    "Elige cuál de los CV del candidato encaja mejor con una oferta y explica por qué. "
    "Úsala en cuanto el candidato elija una oferta, antes de redactar la carta. "
    "El candidato solo puede cambiar el CV desde la tarjeta de aprobación, no por chat."
)


class HerramientaEleccionCurriculum:
    """Expone al agente la elección del CV; la decisión la toma ServicioEleccionCurriculum."""

    def __init__(self, eleccion: ServicioEleccionCurriculum, registro_ofertas: RegistroOfertas) -> None:
        self._eleccion = eleccion
        self._registro_ofertas = registro_ofertas

    def elegir_cv(self, identificador_oferta: str) -> str:
        oferta = self._registro_ofertas.obtener(identificador_oferta)
        if oferta is None:
            return mensaje_oferta_desconocida(identificador_oferta)
        eleccion = self._eleccion.eleccion_para(oferta)
        return formatear_eleccion_curriculum(eleccion, self._eleccion.curriculums.todos())

    def como_herramienta_langchain(self) -> BaseTool:
        return tool(NOMBRE_HERRAMIENTA_ELEGIR_CV, description=DESCRIPCION_HERRAMIENTA_ELEGIR_CV)(
            self.elegir_cv
        )
