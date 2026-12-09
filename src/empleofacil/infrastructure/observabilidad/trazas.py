"""Trazas de cada turno del agente en Langfuse, con datos personales anonimizados."""

from contextlib import AbstractContextManager, contextmanager, nullcontext
from typing import Iterator, Protocol

import logging

import httpx
from langchain_core.callbacks import BaseCallbackHandler
from langfuse import Langfuse, propagate_attributes
from langfuse.api.core.api_error import ApiError
from langfuse.langchain import CallbackHandler


registro = logging.getLogger(__name__)


class Trazador(Protocol):
    def callbacks(self) -> list[BaseCallbackHandler]: ...

    def turno(self, id_sesion: str, mensaje: str) -> AbstractContextManager[None]: ...

    def url_ultima_traza(self) -> str | None: ...

    def cerrar(self) -> None: ...


class TrazadorNulo:
    """Se usa cuando Langfuse no está configurado: el agente funciona igual, sin trazas."""

    def callbacks(self) -> list[BaseCallbackHandler]:
        return []

    def turno(self, id_sesion: str, mensaje: str) -> AbstractContextManager[None]:
        return nullcontext()

    def url_ultima_traza(self) -> str | None:
        return None

    def cerrar(self) -> None:
        pass


class TrazadorLangfuse:
    """Una traza por turno, agrupadas por sesión. Las llamadas a LLM, herramientas y
    subagentes cuelgan de ella gracias al CallbackHandler de LangChain."""

    NOMBRE_TRAZA = "turno-agente-candidaturas"

    def __init__(self, cliente: Langfuse, trazas_publicas: bool) -> None:
        self._cliente = cliente
        self._trazas_publicas = trazas_publicas
        self._manejador = CallbackHandler()
        self._id_ultima_traza: str | None = None

    def callbacks(self) -> list[BaseCallbackHandler]:
        return [self._manejador]

    @contextmanager
    def turno(self, id_sesion: str, mensaje: str) -> Iterator[None]:
        with self._cliente.start_as_current_observation(
            name=self.NOMBRE_TRAZA, as_type="agent", input=mensaje
        ) as observacion:
            with propagate_attributes(session_id=id_sesion, tags=["empleofacil"]):
                if self._trazas_publicas:
                    observacion.set_trace_as_public()
                yield
            self._id_ultima_traza = observacion.trace_id

    def url_ultima_traza(self) -> str | None:
        if self._id_ultima_traza is None:
            return None
        try:
            # Langfuse consulta el proyecto por red para montar la URL; si falla, el chat sigue.
            return self._cliente.get_trace_url(trace_id=self._id_ultima_traza)
        except (httpx.HTTPError, ApiError) as error:
            registro.warning("No se pudo obtener la URL de la traza de Langfuse: %s", error)
            return None

    def cerrar(self) -> None:
        self._cliente.flush()
