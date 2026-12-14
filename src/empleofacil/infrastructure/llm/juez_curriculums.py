"""Juez de CV con un modelo de lenguaje (vía OpenRouter): implementa el puerto JuezCurriculums.

Se le pide una respuesta estructurada (una llamada a función con un esquema fijo), así la
elección, las notas y las habilidades llegan como datos y no como texto libre que haya que
interpretar. La llamada aparece en Langfuse como "juez-cv" dentro del turno del agente.
"""

import openai
from langchain_core.exceptions import OutputParserException
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field, ValidationError

from empleofacil.domain.errores import ErrorSeleccionCurriculum
from empleofacil.domain.modelos import (
    Curriculum,
    OfertaEmpleo,
    ValoracionCurriculum,
    VeredictoJuezCurriculum,
)

NOMBRE_EJECUCION = "juez-cv"
# Un CV de 2 páginas ronda los 5.000 caracteres; el límite evita pagar por PDF enormes.
CARACTERES_MAXIMOS_POR_CV = 6000

INSTRUCCIONES_JUEZ = """\
Eres un técnico de selección de EmpleoFácil. El candidato ha subido varios CV, cada uno centrado \
en un perfil distinto. Decide cuál encaja mejor con la oferta.

Para cada CV:
- Identifica las habilidades, tecnologías y requisitos que pide la oferta.
- Indica cuáles aparecen de forma explícita en ese CV (no supongas nada que no esté escrito).
- Pon una nota de 0 a 10 según cuántos requisitos importantes cubre y cuánto se centra en ellos.

Elige el CV con mejor nota. El motivo debe tener una o dos frases, en español, y mencionar las \
habilidades que inclinan la balanza (p. ej. "La oferta pide Kotlin y Firebase; el CV de Android \
tiene las dos y el de backend ninguna").
"""


class ValoracionDelJuez(BaseModel):
    identificador_cv: str = Field(description="Identificador del CV, p. ej. 'cv-1'")
    puntuacion: int = Field(ge=0, le=10, description="Encaje con la oferta, de 0 a 10")
    habilidades_coincidentes: list[str] = Field(
        description="Habilidades que pide la oferta y aparecen en este CV"
    )


class RespuestaDelJuez(BaseModel):
    """Elección del CV que mejor encaja con la oferta."""

    identificador_cv_elegido: str = Field(description="Identificador del CV elegido")
    motivo: str = Field(description="Una o dos frases explicando la elección")
    valoraciones: list[ValoracionDelJuez] = Field(description="Una valoración por cada CV")

    def como_veredicto(self) -> VeredictoJuezCurriculum:
        return VeredictoJuezCurriculum(
            identificador_cv_elegido=self.identificador_cv_elegido,
            motivo=self.motivo,
            valoraciones=tuple(
                ValoracionCurriculum(
                    identificador_cv=valoracion.identificador_cv,
                    puntuacion=valoracion.puntuacion,
                    habilidades_coincidentes=tuple(valoracion.habilidades_coincidentes),
                )
                for valoracion in self.valoraciones
            ),
        )


def describir_oferta(oferta: OfertaEmpleo) -> str:
    return f"OFERTA {oferta.identificador}: {oferta.titulo} · {oferta.empresa}\n{oferta.descripcion}"


def describir_curriculum(curriculum: Curriculum) -> str:
    return f"CV {curriculum.identificador} ({curriculum.nombre}):\n{curriculum.texto[:CARACTERES_MAXIMOS_POR_CV]}"


def construir_mensajes(oferta: OfertaEmpleo, curriculums: list[Curriculum]) -> list:
    secciones = [describir_oferta(oferta), *(describir_curriculum(cv) for cv in curriculums)]
    return [SystemMessage(INSTRUCCIONES_JUEZ), HumanMessage("\n\n---\n\n".join(secciones))]


class JuezCurriculumsLLM:
    """El modelo llega inyectado: puede ser el del agente u otro más barato (MODELO_SELECTOR_CV)."""

    def __init__(self, modelo: BaseChatModel) -> None:
        self._modelo_estructurado = modelo.with_structured_output(
            RespuestaDelJuez, method="function_calling"
        ).with_config(run_name=NOMBRE_EJECUCION)

    def valorar(self, oferta: OfertaEmpleo, curriculums: list[Curriculum]) -> VeredictoJuezCurriculum:
        try:
            respuesta = self._modelo_estructurado.invoke(construir_mensajes(oferta, curriculums))
        except (openai.APIError, OutputParserException, ValidationError) as error:
            raise ErrorSeleccionCurriculum(f"{type(error).__name__}: {error}") from error
        if not isinstance(respuesta, RespuestaDelJuez):
            raise ErrorSeleccionCurriculum("el modelo no ha devuelto una elección")
        return respuesta.como_veredicto()
