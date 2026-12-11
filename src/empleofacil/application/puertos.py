"""Interfaces que necesita la capa de aplicación para hablar con el agente y con las trazas.

No están en el dominio porque mencionan piezas de LangChain/LangGraph (callbacks, estado del
grafo), que son detalles de cómo está construido el agente, no reglas del negocio.
"""

from contextlib import AbstractContextManager
from typing import Any, Iterator, Protocol

from langchain_core.callbacks import BaseCallbackHandler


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
