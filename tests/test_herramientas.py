from empleofacil.application.agente.herramientas import (
    BUSCAR_OFERTAS,
    CONSULTAR_GUIA_CARTAS,
    OBTENER_OFERTA,
    RECUPERAR_DATOS_CANDIDATO,
    HerramientasCandidaturas,
)
from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.eleccion_curriculum import RegistroEleccionesCurriculum
from empleofacil.domain.modelos import ContactoEmpresa, TipoConocimiento
from dobles import (
    OFERTA,
    OFERTA_SIN_CORREO,
    BuscadorContactoFijo,
    RecuperadorEspia,
    RepositorioOfertasFijo,
    SelectorUltimoCurriculum,
    crear_contactos,
    crear_curriculums,
)


def crear_herramientas(repositorio=None, recuperador=None, registro=None, contactos=None, elecciones=None):
    return HerramientasCandidaturas(
        repositorio or RepositorioOfertasFijo(),
        recuperador or RecuperadorEspia(),
        registro or RegistroOfertas(),
        contactos or crear_contactos(),
        elecciones or RegistroEleccionesCurriculum(),
    )


def test_buscar_ofertas_muestra_identificador_y_correo():
    resultado = crear_herramientas().buscar_ofertas("python")

    assert "[ef-001]" in resultado and "rrhh@nubalia.example" in resultado


def test_buscar_ofertas_pasa_la_consulta_y_la_ubicacion_al_repositorio():
    repositorio = RepositorioOfertasFijo()

    crear_herramientas(repositorio=repositorio).buscar_ofertas("android", "Cádiz")

    assert repositorio.consultas == [("android", "Cádiz")]


def test_sin_resultados_sugiere_terminos_mas_generales():
    herramientas = crear_herramientas(repositorio=RepositorioOfertasFijo(ofertas=[]))

    assert "términos más generales" in herramientas.buscar_ofertas("cobol")


def test_obtener_oferta_solo_funciona_con_ofertas_ya_encontradas():
    herramientas = crear_herramientas()

    assert "Búscala antes" in herramientas.obtener_oferta("ef-001")
    herramientas.buscar_ofertas("python")
    assert "APIs con FastAPI" in herramientas.obtener_oferta("ef-001")


def test_cada_herramienta_de_conocimiento_filtra_por_su_tipo():
    recuperador = RecuperadorEspia()
    herramientas = crear_herramientas(recuperador=recuperador)

    herramientas.recuperar_datos_candidato("python")
    herramientas.consultar_guia_cartas("saludo")

    assert recuperador.tipos_pedidos == [TipoConocimiento.CANDIDATO, TipoConocimiento.EMPRESA]


def test_buscar_ofertas_muestra_el_correo_encontrado_y_lo_recuerda():
    buscador = BuscadorContactoFijo([ContactoEmpresa("empleo@nubalia.es")])
    registro = RegistroOfertas()
    herramientas = crear_herramientas(
        repositorio=RepositorioOfertasFijo([OFERTA_SIN_CORREO]),
        registro=registro,
        contactos=crear_contactos(buscador),
    )

    assert "empleo@nubalia.es" in herramientas.buscar_ofertas("backend")
    assert registro.obtener("adzuna-1").correo_contacto == "empleo@nubalia.es"


def test_se_exponen_las_cuatro_herramientas_con_su_nombre():
    herramientas_langchain = crear_herramientas().como_herramientas_langchain()

    assert set(herramientas_langchain) == {
        BUSCAR_OFERTAS, OBTENER_OFERTA, RECUPERAR_DATOS_CANDIDATO, CONSULTAR_GUIA_CARTAS
    }
    assert all(herramienta.name == nombre for nombre, herramienta in herramientas_langchain.items())


def test_sin_oferta_recupera_datos_de_todos_los_cv():
    recuperador = RecuperadorEspia()

    crear_herramientas(recuperador=recuperador).recuperar_datos_candidato("python")

    assert recuperador.fuentes_pedidas == [None]


def test_con_oferta_y_cv_elegido_recupera_solo_de_ese_cv():
    recuperador, elecciones = RecuperadorEspia(), RegistroEleccionesCurriculum()
    elecciones.registrar(SelectorUltimoCurriculum().elegir(OFERTA, crear_curriculums().todos()))
    herramientas = crear_herramientas(recuperador=recuperador, elecciones=elecciones)

    herramientas.recuperar_datos_candidato("python", identificador_oferta="ef-001")

    assert recuperador.fuentes_pedidas == ["cv_android.pdf"]


def test_con_oferta_sin_cv_elegido_todavia_recupera_de_todos():
    recuperador = RecuperadorEspia()

    crear_herramientas(recuperador=recuperador).recuperar_datos_candidato("python", identificador_oferta="ef-001")

    assert recuperador.fuentes_pedidas == [None]
