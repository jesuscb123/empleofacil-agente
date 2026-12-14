"""Sesión de un candidato en la interfaz web y la interfaz que la crea.

La presentación (Gradio) solo conoce estas definiciones. No sabe cómo se monta una sesión
(Chroma, Gmail, Langfuse...): eso lo decide la raíz de composición (empleofacil/sesiones.py).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from empleofacil.application.conversacion import ConversacionCandidatura
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.application.indexacion import ResultadoIndexacion
from empleofacil.application.puertos import Trazador
from empleofacil.domain.puertos import MedidorGasto


@dataclass(frozen=True)
class SesionCandidato:
    conversacion: ConversacionCandidatura
    medidor_gasto: MedidorGasto  # Lo gastado solo en esta sesión.
    indexacion: ResultadoIndexacion  # Cuánto se ha indexado de los CV subidos.
    puede_crear_borradores: bool
    curriculums: CurriculumsCandidato
    elecciones_curriculum: RegistroEleccionesCurriculum  # CV elegido para cada oferta.


class ProveedorSesiones(Protocol):
    """Crea una sesión aislada cada vez que el candidato sube sus CV."""

    @property
    def trazador(self) -> Trazador: ...

    @property
    def aviso_gmail(self) -> str | None:
        """Por qué no se pueden crear borradores, o None si sí se puede."""
        ...

    def crear_sesion(self, rutas_cv: list[Path]) -> SesionCandidato:
        """Lanza CurriculumsNoValidosError si los archivos no cumplen las reglas (máximo 3...)."""
        ...
