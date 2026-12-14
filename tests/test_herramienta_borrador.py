from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.domain.errores import ErrorCreacionBorrador
from empleofacil.domain.modelos import ContactoEmpresa
from dobles import (
    OFERTA,
    OFERTA_SIN_CORREO,
    BuscadorContactoFijo,
    SelectorUltimoCurriculum,
    ServicioBorradoresEspia,
    crear_contactos,
    crear_curriculums,
    crear_eleccion_curriculum,
    crear_registro_con,
)

CURRICULUMS = crear_curriculums("cv_backend.pdf", "cv_android.pdf")


def crear_herramienta(servicio, registro, contactos=None, eleccion=None) -> HerramientaBorrador:
    return HerramientaBorrador(
        servicio, registro, contactos or crear_contactos(), eleccion or crear_eleccion_curriculum(curriculums=CURRICULUMS)
    )


def test_con_correo_de_contacto_el_borrador_va_dirigido_a_la_empresa():
    servicio = ServicioBorradoresEspia()

    resultado = crear_herramienta(servicio, crear_registro_con(OFERTA)).crear_borrador("ef-001", "Candidatura", "Hola")

    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]
    assert "rrhh@nubalia.example" in resultado


def test_sin_correo_de_contacto_el_borrador_se_crea_sin_destinatario_y_con_el_enlace():
    servicio = ServicioBorradoresEspia()

    resultado = crear_herramienta(servicio, crear_registro_con(OFERTA_SIN_CORREO)).crear_borrador("adzuna-1", "A", "C")

    assert servicio.borradores == [("A", None)]
    assert "SIN destinatario" in resultado and "https://oferta" in resultado


def test_el_borrador_usa_el_correo_que_encuentra_el_buscador_de_contactos():
    servicio = ServicioBorradoresEspia()
    buscador = BuscadorContactoFijo([ContactoEmpresa("rrhh@nubalia.es", "hr", 90)])

    crear_herramienta(servicio, crear_registro_con(OFERTA_SIN_CORREO), crear_contactos(buscador)).crear_borrador(
        "adzuna-1", "A", "C"
    )

    assert servicio.borradores == [("A", "rrhh@nubalia.es")]


def test_una_oferta_desconocida_no_crea_borrador():
    servicio = ServicioBorradoresEspia()

    resultado = crear_herramienta(servicio, RegistroOfertas()).crear_borrador("no-existe", "A", "C")

    assert servicio.borradores == [] and "Búscala antes" in resultado


def test_si_el_correo_falla_se_explica_al_agente_sin_cortar_la_conversacion():
    class ServicioQueFalla:
        def crear_borrador(self, carta, ruta_cv, destinatario):
            raise ErrorCreacionBorrador("Gmail no responde")

    resultado = crear_herramienta(ServicioQueFalla(), crear_registro_con(OFERTA)).crear_borrador("ef-001", "A", "C")

    assert "No se ha podido crear el borrador" in resultado and "Gmail no responde" in resultado


def test_adjunta_el_cv_registrado_para_la_oferta_aunque_el_selector_prefiera_otro():
    servicio, registro, selector = ServicioBorradoresEspia(), RegistroEleccionesCurriculum(), SelectorUltimoCurriculum()
    registro.cambiar_por_candidato("ef-001", CURRICULUMS.obtener("cv-1"))
    eleccion = crear_eleccion_curriculum(selector, registro, CURRICULUMS)

    resultado = crear_herramienta(servicio, crear_registro_con(OFERTA), eleccion=eleccion).crear_borrador(
        "ef-001", "A", "C"
    )

    assert servicio.adjuntos == ["cv_backend.pdf"] and "cv_backend.pdf" in resultado
    assert selector.ofertas_consultadas == []


def test_sin_cv_elegido_todavia_lo_elige_antes_de_adjuntarlo():
    servicio, registro = ServicioBorradoresEspia(), RegistroEleccionesCurriculum()
    eleccion = crear_eleccion_curriculum(registro=registro, curriculums=CURRICULUMS)

    crear_herramienta(servicio, crear_registro_con(OFERTA), eleccion=eleccion).crear_borrador("ef-001", "A", "C")

    assert servicio.adjuntos == ["cv_android.pdf"]
    assert registro.obtener("ef-001").curriculum.nombre == "cv_android.pdf"
