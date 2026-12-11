"""Ejecuta un generador en un hilo propio y entrega sus elementos a medida que llegan.

Gradio puede reanudar un generador en hilos distintos, y el contexto de la traza de Langfuse
(OpenTelemetry) vive en el hilo. Ejecutando todo el turno en un único hilo, la traza queda completa.
"""

import queue
import threading
from typing import Callable, Iterator, TypeVar

Elemento = TypeVar("Elemento")
_FIN = object()  # Marca que el hilo ya no producirá más elementos.


class _ErrorEnHilo:
    """Envuelve un error del hilo de trabajo para relanzarlo en el hilo que consume."""

    def __init__(self, error: BaseException) -> None:
        self.error = error


def iterar_en_segundo_plano(producir: Callable[[], Iterator[Elemento]]) -> Iterator[Elemento]:
    cola: queue.Queue = queue.Queue()

    def trabajar() -> None:
        try:
            for elemento in producir():
                cola.put(elemento)
        except BaseException as error:  # se relanza en el hilo que consume
            cola.put(_ErrorEnHilo(error))
        finally:
            cola.put(_FIN)

    threading.Thread(target=trabajar, daemon=True).start()
    while (elemento := cola.get()) is not _FIN:
        if isinstance(elemento, _ErrorEnHilo):
            raise elemento.error
        yield elemento
