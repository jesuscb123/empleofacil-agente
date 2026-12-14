from pathlib import Path

import pytest

from empleofacil.application.curriculums import CurriculumsCandidato, describir_problema_curriculums
from empleofacil.domain.errores import CurriculumsNoValidosError
from empleofacil.infrastructure.documentos.cargador_local import CargadorDocumentosLocal
from dobles import crear_curriculums, crear_cv


def test_hasta_tres_cv_con_nombres_distintos_son_validos():
    assert describir_problema_curriculums([Path("a.pdf"), Path("b.pdf"), Path("c.pdf")]) is None


@pytest.mark.parametrize(
    "rutas, fragmento_esperado",
    [
        ([], "al menos un CV"),
        ([Path(f"{letra}.pdf") for letra in "abcd"], "como máximo 3"),
        ([Path("uno/cv.pdf"), Path("dos/cv.pdf")], "mismo nombre"),
    ],
)
def test_explica_por_que_no_acepta_los_cv(rutas, fragmento_esperado):
    assert fragmento_esperado in describir_problema_curriculums(rutas)


def test_no_se_pueden_crear_con_cv_no_validos():
    with pytest.raises(CurriculumsNoValidosError):
        CurriculumsCandidato([])


def test_al_cargar_lee_el_texto_y_numera_los_cv_en_orden(tmp_path: Path):
    rutas = [crear_cv(tmp_path, "backend.md"), crear_cv(tmp_path, "android.md")]

    curriculums = CurriculumsCandidato.cargar(rutas, CargadorDocumentosLocal())

    assert [cv.identificador for cv in curriculums.todos()] == ["cv-1", "cv-2"]
    assert "Django" in curriculums.obtener("cv-2").texto
    assert curriculums.principal().nombre == "backend.md"


def test_un_identificador_desconocido_no_devuelve_ningun_cv():
    assert crear_curriculums().obtener("cv-9") is None
