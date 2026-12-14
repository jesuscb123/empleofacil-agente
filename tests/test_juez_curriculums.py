from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from empleofacil.domain.errores import ErrorSeleccionCurriculum
from empleofacil.domain.modelos import Curriculum
from empleofacil.infrastructure.llm.juez_curriculums import (
    CARACTERES_MAXIMOS_POR_CV,
    JuezCurriculumsLLM,
    construir_mensajes,
)
from dobles import OFERTA, ModeloGuionizado, crear_curriculums, llamada_herramienta

CURRICULUMS = crear_curriculums("cv_backend.pdf", "cv_android.pdf").todos()


def respuesta_del_modelo() -> AIMessage:
    return llamada_herramienta(
        "RespuestaDelJuez",
        {
            "identificador_cv_elegido": "cv-1",
            "motivo": "Pide FastAPI; solo el CV de backend lo tiene.",
            "valoraciones": [
                {"identificador_cv": "cv-1", "puntuacion": 8, "habilidades_coincidentes": ["FastAPI"]},
                {"identificador_cv": "cv-2", "puntuacion": 3, "habilidades_coincidentes": []},
            ],
        },
    )


def test_convierte_la_respuesta_estructurada_en_un_veredicto():
    juez = JuezCurriculumsLLM(ModeloGuionizado(responses=[respuesta_del_modelo()]))

    veredicto = juez.valorar(OFERTA, CURRICULUMS)

    assert veredicto.identificador_cv_elegido == "cv-1"
    assert veredicto.valoraciones[0].puntuacion == 8
    assert veredicto.valoraciones[0].habilidades_coincidentes == ("FastAPI",)


def test_una_respuesta_sin_eleccion_es_un_error_de_seleccion():
    juez = JuezCurriculumsLLM(ModeloGuionizado(responses=[AIMessage(content="No sé")]))

    with pytest.raises(ErrorSeleccionCurriculum):
        juez.valorar(OFERTA, CURRICULUMS)


def test_una_nota_fuera_de_rango_es_un_error_de_seleccion():
    respuesta = respuesta_del_modelo()
    respuesta.tool_calls[0]["args"]["valoraciones"][0]["puntuacion"] = 15
    juez = JuezCurriculumsLLM(ModeloGuionizado(responses=[respuesta]))

    with pytest.raises(ErrorSeleccionCurriculum):
        juez.valorar(OFERTA, CURRICULUMS)


def test_el_mensaje_incluye_la_oferta_y_cada_cv_recortado():
    largo = Curriculum("cv-1", Path("largo.pdf"), "x" * (CARACTERES_MAXIMOS_POR_CV + 500))

    _, mensaje = construir_mensajes(OFERTA, [largo, CURRICULUMS[1]])

    assert "Backend Junior" in mensaje.content and "CV cv-2 (cv_android.pdf)" in mensaje.content
    assert "x" * (CARACTERES_MAXIMOS_POR_CV + 1) not in mensaje.content
