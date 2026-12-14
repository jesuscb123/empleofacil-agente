"""Los CV que sube el candidato (hasta MAXIMO_CURRICULUMS), cada uno centrado en un perfil distinto."""

from pathlib import Path

from empleofacil.domain.errores import CurriculumsNoValidosError
from empleofacil.domain.modelos import MAXIMO_CURRICULUMS, Curriculum, TipoConocimiento
from empleofacil.domain.puertos import CargadorDocumentos

PREFIJO_IDENTIFICADOR = "cv-"


def describir_problema_curriculums(rutas: list[Path]) -> str | None:
    """Explica por qué no se aceptan esos archivos, o devuelve None si son válidos.

    Los nombres deben ser distintos porque la búsqueda en el CV elegido filtra por nombre de archivo.
    """
    if not rutas:
        return "Sube al menos un CV."
    if len(rutas) > MAXIMO_CURRICULUMS:
        return f"Puedes subir como máximo {MAXIMO_CURRICULUMS} CV (has subido {len(rutas)})."
    nombres = [ruta.name for ruta in rutas]
    if len(set(nombres)) != len(nombres):
        return "Dos de los CV tienen el mismo nombre de archivo. Renombra uno para distinguirlos."
    return None


class CurriculumsCandidato:
    """Los CV de una sesión, consultables por su identificador ("cv-1", "cv-2"...)."""

    def __init__(self, curriculums: list[Curriculum]) -> None:
        problema = describir_problema_curriculums([curriculum.ruta for curriculum in curriculums])
        if problema:
            raise CurriculumsNoValidosError(problema)
        self._curriculums = curriculums

    @classmethod
    def cargar(cls, rutas: list[Path], cargador: CargadorDocumentos) -> "CurriculumsCandidato":
        """Lee el texto de cada CV y les asigna identificadores en el orden en que llegan."""
        return cls([
            Curriculum(
                identificador=f"{PREFIJO_IDENTIFICADOR}{posicion}",
                ruta=ruta,
                texto=cargador.cargar(ruta, TipoConocimiento.CANDIDATO).texto,
            )
            for posicion, ruta in enumerate(rutas, start=1)
        ])

    def todos(self) -> list[Curriculum]:
        return list(self._curriculums)

    def obtener(self, identificador: str) -> Curriculum | None:
        return next((cv for cv in self._curriculums if cv.identificador == identificador), None)

    def principal(self) -> Curriculum:
        """El primero que se subió: el que se usa si no se puede decidir otro."""
        return self._curriculums[0]

    def rutas(self) -> list[Path]:
        return [curriculum.ruta for curriculum in self._curriculums]
