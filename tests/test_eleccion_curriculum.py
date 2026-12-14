from empleofacil.application.eleccion_curriculum import (
    MOTIVO_ELEGIDO_POR_CANDIDATO,
    RegistroEleccionesCurriculum,
    SelectorCurriculumConJuez,
)
from empleofacil.domain.modelos import MetodoEleccionCurriculum
from dobles import OFERTA, JuezFijo, JuezQueFalla, crear_curriculums, veredicto_para

CURRICULUMS = crear_curriculums("cv_backend.pdf", "cv_android.pdf").todos()


def test_con_un_solo_cv_no_se_consulta_al_juez():
    juez = JuezFijo(veredicto_para("cv-1"))

    eleccion = SelectorCurriculumConJuez(juez).elegir(OFERTA, CURRICULUMS[:1])

    assert juez.llamadas == []
    assert eleccion.curriculum.identificador == "cv-1" and eleccion.metodo is MetodoEleccionCurriculum.UNICO


def test_con_varios_cv_decide_el_juez_y_se_conserva_su_explicacion():
    juez = JuezFijo(veredicto_para("cv-2"))

    eleccion = SelectorCurriculumConJuez(juez).elegir(OFERTA, CURRICULUMS)

    assert juez.llamadas == [("ef-001", ["cv-1", "cv-2"])]
    assert eleccion.curriculum.nombre == "cv_android.pdf"
    assert eleccion.metodo is MetodoEleccionCurriculum.JUEZ_LLM
    assert eleccion.motivo == "Pide FastAPI y este CV lo tiene."
    assert eleccion.valoraciones[1].habilidades_coincidentes == ("FastAPI", "Python")


def test_si_el_juez_falla_se_usa_el_primer_cv_y_se_explica():
    eleccion = SelectorCurriculumConJuez(JuezQueFalla()).elegir(OFERTA, CURRICULUMS)

    assert eleccion.curriculum.identificador == "cv-1"
    assert eleccion.metodo is MetodoEleccionCurriculum.RESPALDO
    assert "OpenRouter no responde" in eleccion.motivo


def test_si_el_juez_elige_un_cv_que_no_existe_se_usa_el_primero():
    eleccion = SelectorCurriculumConJuez(JuezFijo(veredicto_para("cv-7"))).elegir(OFERTA, CURRICULUMS)

    assert eleccion.curriculum.identificador == "cv-1"
    assert eleccion.metodo is MetodoEleccionCurriculum.RESPALDO and "cv-7" in eleccion.motivo


def test_el_cambio_del_candidato_manda_y_conserva_las_notas_del_juez():
    registro = RegistroEleccionesCurriculum()
    registro.registrar(SelectorCurriculumConJuez(JuezFijo(veredicto_para("cv-2"))).elegir(OFERTA, CURRICULUMS))

    registro.cambiar_por_candidato("ef-001", CURRICULUMS[0])

    eleccion = registro.obtener("ef-001")
    assert eleccion.curriculum.identificador == "cv-1"
    assert eleccion.metodo is MetodoEleccionCurriculum.CANDIDATO and eleccion.motivo == MOTIVO_ELEGIDO_POR_CANDIDATO
    assert len(eleccion.valoraciones) == 2


def test_una_oferta_sin_eleccion_no_tiene_cv():
    assert RegistroEleccionesCurriculum().obtener("ef-001") is None
