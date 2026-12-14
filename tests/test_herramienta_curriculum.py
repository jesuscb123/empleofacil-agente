from empleofacil.application.agente.herramienta_curriculum import HerramientaEleccionCurriculum
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.domain.modelos import MetodoEleccionCurriculum
from dobles import OFERTA, SelectorUltimoCurriculum, crear_curriculums, crear_registro_con


def crear_herramienta(selector=None, elecciones=None, registro=None):
    return HerramientaEleccionCurriculum(
        selector or SelectorUltimoCurriculum(),
        registro or crear_registro_con(OFERTA),
        elecciones or RegistroEleccionesCurriculum(),
        crear_curriculums("cv_backend.pdf", "cv_android.pdf"),
    )


def test_elige_el_cv_lo_registra_y_explica_el_motivo_y_las_notas():
    elecciones = RegistroEleccionesCurriculum()

    resultado = crear_herramienta(elecciones=elecciones).elegir_cv("ef-001")

    assert elecciones.obtener("ef-001").curriculum.identificador == "cv-2"
    assert "cv-2 (cv_android.pdf)" in resultado and "Encaja mejor con la oferta." in resultado
    assert "cv-1 (cv_backend.pdf): 5/10 · coincide en: Python" in resultado
    assert "identificador_cv=cv-2" in resultado


def test_no_vuelve_a_consultar_si_la_oferta_ya_tiene_cv():
    selector = SelectorUltimoCurriculum()
    herramienta = crear_herramienta(selector=selector)

    herramienta.elegir_cv("ef-001")
    herramienta.elegir_cv("ef-001")

    assert selector.ofertas_consultadas == ["ef-001"]


def test_respeta_el_cv_que_pide_el_candidato_sin_consultar_al_selector():
    selector, elecciones = SelectorUltimoCurriculum(), RegistroEleccionesCurriculum()

    resultado = crear_herramienta(selector, elecciones).elegir_cv("ef-001", identificador_cv_candidato="cv-1")

    assert selector.ofertas_consultadas == []
    assert elecciones.obtener("ef-001").metodo is MetodoEleccionCurriculum.CANDIDATO
    assert "identificador_cv=cv-1" in resultado


def test_un_cv_pedido_que_no_existe_se_explica_al_agente():
    assert "No existe el CV cv-5" in crear_herramienta().elegir_cv("ef-001", identificador_cv_candidato="cv-5")


def test_una_oferta_desconocida_no_consulta_al_selector():
    selector = SelectorUltimoCurriculum()

    resultado = crear_herramienta(selector=selector, registro=RegistroOfertas()).elegir_cv("ef-001")

    assert selector.ofertas_consultadas == [] and "Búscala antes" in resultado
