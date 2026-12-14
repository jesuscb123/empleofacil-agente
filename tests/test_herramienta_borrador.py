from empleofacil.application.agente.herramienta_borrador import HerramientaBorrador
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.domain.errores import ErrorCreacionBorrador
from empleofacil.domain.modelos import ContactoEmpresa
from dobles import (
    OFERTA,
    OFERTA_SIN_CORREO,
    BuscadorContactoFijo,
    ServicioBorradoresEspia,
    crear_contactos,
    crear_curriculums,
    crear_registro_con,
)

CURRICULUMS = crear_curriculums("cv_backend.pdf", "cv_android.pdf")


def test_con_correo_de_contacto_el_borrador_va_dirigido_a_la_empresa():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(servicio, crear_registro_con(OFERTA), crear_contactos(), CURRICULUMS)

    resultado = herramienta.crear_borrador("ef-001", "cv-1", "Candidatura", "Hola")

    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]
    assert "rrhh@nubalia.example" in resultado and "cv_backend.pdf" in resultado


def test_sin_correo_de_contacto_el_borrador_se_crea_sin_destinatario_y_con_el_enlace():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(
        servicio, crear_registro_con(OFERTA_SIN_CORREO), crear_contactos(), CURRICULUMS
    )

    resultado = herramienta.crear_borrador("adzuna-1", "cv-1", "A", "C")

    assert servicio.borradores == [("A", None)]
    assert "SIN destinatario" in resultado and "https://oferta" in resultado


def test_el_borrador_usa_el_correo_que_encuentra_el_buscador_de_contactos():
    servicio = ServicioBorradoresEspia()
    buscador = BuscadorContactoFijo([ContactoEmpresa("rrhh@nubalia.es", "hr", 90)])
    herramienta = HerramientaBorrador(
        servicio, crear_registro_con(OFERTA_SIN_CORREO), crear_contactos(buscador), CURRICULUMS
    )

    herramienta.crear_borrador("adzuna-1", "cv-1", "A", "C")

    assert servicio.borradores == [("A", "rrhh@nubalia.es")]


def test_una_oferta_desconocida_no_crea_borrador():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(servicio, RegistroOfertas(), crear_contactos(), CURRICULUMS)

    resultado = herramienta.crear_borrador("no-existe", "cv-1", "A", "C")

    assert servicio.borradores == [] and "Búscala antes" in resultado


def test_si_el_correo_falla_se_explica_al_agente_sin_cortar_la_conversacion():
    class ServicioQueFalla:
        def crear_borrador(self, carta, ruta_cv, destinatario):
            raise ErrorCreacionBorrador("Gmail no responde")

    herramienta = HerramientaBorrador(ServicioQueFalla(), crear_registro_con(OFERTA), crear_contactos(), CURRICULUMS)

    resultado = herramienta.crear_borrador("ef-001", "cv-1", "A", "C")

    assert "No se ha podido crear el borrador" in resultado and "Gmail no responde" in resultado


def test_el_borrador_adjunta_el_cv_indicado():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(servicio, crear_registro_con(OFERTA), crear_contactos(), CURRICULUMS)

    resultado = herramienta.crear_borrador("ef-001", "cv-2", "Candidatura", "Hola")

    assert servicio.adjuntos == ["cv_android.pdf"] and "cv_android.pdf" in resultado


def test_un_cv_desconocido_no_crea_borrador():
    servicio = ServicioBorradoresEspia()
    herramienta = HerramientaBorrador(servicio, crear_registro_con(OFERTA), crear_contactos(), CURRICULUMS)

    resultado = herramienta.crear_borrador("ef-001", "cv-9", "Candidatura", "Hola")

    assert servicio.borradores == [] and "No existe el CV cv-9" in resultado
