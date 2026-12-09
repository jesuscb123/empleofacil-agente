from langfuse import Langfuse

from empleofacil.arranque import construir_trazador
from empleofacil.config import ConfiguracionTrazas, cargar_configuracion_trazas
from empleofacil.infrastructure.observabilidad.trazas import TrazadorLangfuse, TrazadorNulo


def test_sin_claves_de_langfuse_se_usa_el_trazador_nulo():
    trazador = construir_trazador(cargar_configuracion_trazas({}))

    assert isinstance(trazador, TrazadorNulo)
    with trazador.turno("sesion", "hola"):
        pass
    assert trazador.callbacks() == [] and trazador.url_ultima_traza() is None


def test_lee_los_datos_privados_separados_por_punto_y_coma():
    configuracion = cargar_configuracion_trazas(
        {"LANGFUSE_PUBLIC_KEY": "pk", "LANGFUSE_SECRET_KEY": "sk", "DATOS_PRIVADOS_TRAZAS": "Laura Pérez; Calle Ancha 12 ;"}
    )

    assert configuracion.terminos_privados == ["Laura Pérez", " Calle Ancha 12 "]
    assert configuracion.trazas_publicas is True


def test_el_trazador_de_langfuse_abre_una_traza_por_turno_sin_romper_si_no_hay_servidor():
    cliente = Langfuse(public_key="pk-prueba", secret_key="sk-prueba", tracing_enabled=False)
    trazador = TrazadorLangfuse(cliente, trazas_publicas=True)

    with trazador.turno("sesion-1", "Busco trabajo de Python"):
        pass

    assert len(trazador.callbacks()) == 1
    trazador.cerrar()


def test_el_cliente_de_langfuse_recibe_el_anonimizador():
    trazador = construir_trazador(
        ConfiguracionTrazas("pk", "sk", "https://cloud.langfuse.com", True, ["Laura Pérez"])
    )

    assert isinstance(trazador, TrazadorLangfuse)
    trazador.cerrar()


def test_si_langfuse_rechaza_las_credenciales_el_turno_sigue_sin_enlace(monkeypatch):
    from langfuse.api.commons.errors.unauthorized_error import UnauthorizedError

    def rechazar(**_):
        raise UnauthorizedError(body={"message": "Invalid credentials"})

    cliente = Langfuse(public_key="pk-prueba", secret_key="sk-prueba", tracing_enabled=False)
    monkeypatch.setattr(cliente, "get_trace_url", rechazar)
    trazador = TrazadorLangfuse(cliente, trazas_publicas=True)

    with trazador.turno("sesion-1", "hola"):
        pass

    assert trazador.url_ultima_traza() is None
