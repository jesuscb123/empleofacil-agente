"""Interfaces que necesita la capa de aplicación: el agente, las trazas y la elección del CV.

Las del agente y las trazas no están en el dominio porque mencionan piezas de LangChain/LangGraph
(callbacks, estado del grafo), que son detalles de cómo está construido el agente.
"""

from contextlib import AbstractContextManager
from typing import Any, Iterator, Protocol

from langchain_core.callbacks import BaseCallbackHandler

from empleofacil.domain.modelos import (
    Curriculum,
    EleccionCurriculum,
    OfertaEmpleo,
    VeredictoJuezCurriculum,
)


class AgenteConversacional(Protocol):
    """Lo mínimo que la conversación necesita de un agente de LangGraph ya construido."""

    def stream(self, entrada: Any, configuracion: dict, **opciones: Any) -> Iterator[Any]: ...

    def get_state(self, configuracion: dict) -> Any: ...


class Trazador(Protocol):
    """Registra cada turno de la conversación en una herramienta de observabilidad (p. ej. Langfuse)."""

    def callbacks(self) -> list[BaseCallbackHandler]: ...

    def turno(self, id_sesion: str, mensaje: str) -> AbstractContextManager[None]: ...

    def url_ultima_traza(self) -> str | None: ...

    def cerrar(self) -> None: ...


class JuezCurriculums(Protocol):
    """Compara los CV con una oferta (p. ej. un modelo de lenguaje vía OpenRouter)."""

    def valorar(self, oferta: OfertaEmpleo, curriculums: list[Curriculum]) -> VeredictoJuezCurriculum:
        """Lanza ErrorSeleccionCurriculum si no consigue una respuesta válida."""
        ...


class SelectorCurriculum(Protocol):
    """Decide qué CV encaja mejor con una oferta y explica por qué."""

    def elegir(self, oferta: OfertaEmpleo, curriculums: list[Curriculum]) -> EleccionCurriculum: ...
