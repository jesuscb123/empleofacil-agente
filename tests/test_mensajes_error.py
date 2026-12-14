import openai
import httpx
import pytest

from empleofacil.domain.errores import (
    DemasiadosPasosError,
    ErrorTurnoAgente,
    LimitePeticionesError,
    ModeloSinRespuestaError,
    PresupuestoAgotadoError,
)
from empleofacil.infrastructure.llm.openrouter import traducir_error_openrouter
from empleofacil.presentation.mensajes_error import describir_error_inesperado, describir_error_turno


@pytest.mark.parametrize(
    "error, texto_esperado",
    [
        (PresupuestoAgotadoError(1, 0.5), "límite de gasto"),
        (DemasiadosPasosError(40), "demasiados pasos"),
        (ModeloSinRespuestaError(), "no ha respondido a tiempo"),
        (LimitePeticionesError(), "Demasiadas peticiones"),
    ],
)
def test_cada_error_del_turno_tiene_su_mensaje(error, texto_esperado):
    assert texto_esperado in describir_error_turno(error)


def test_un_error_del_turno_sin_mensaje_propio_usa_el_generico():
    assert "se ha detenido: algo raro" in describir_error_turno(ErrorTurnoAgente("algo raro"))


def test_el_error_inesperado_indica_su_tipo():
    assert describir_error_inesperado(ValueError("roto")) == "❌ Error inesperado (ValueError): roto"


PETICION = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")


def test_openrouter_traduce_el_tiempo_agotado():
    assert isinstance(traducir_error_openrouter(openai.APITimeoutError(PETICION)), ModeloSinRespuestaError)


def test_openrouter_traduce_el_limite_de_peticiones():
    respuesta = httpx.Response(429, request=PETICION)
    error = openai.RateLimitError("demasiadas", response=respuesta, body=None)

    assert isinstance(traducir_error_openrouter(error), LimitePeticionesError)


def test_openrouter_deja_igual_los_errores_que_no_conoce():
    error = ValueError("otro")

    assert traducir_error_openrouter(error) is error
