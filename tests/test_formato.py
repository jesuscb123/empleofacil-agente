from empleofacil.application.agente.formato import (
    LONGITUD_EXTRACTO_DESCRIPCION,
    TEXTO_SIN_CORREO,
    TEXTO_SIN_FRAGMENTOS,
    formatear_extracto,
    formatear_fragmentos,
    formatear_oferta_completa,
    formatear_oferta_listada,
    formatear_resumen_oferta,
)
from empleofacil.domain.modelos import FragmentoConocimiento, OfertaEmpleo, TipoConocimiento
from dobles import OFERTA, OFERTA_SIN_CORREO


def test_el_resumen_incluye_identificador_empresa_y_correo():
    assert formatear_resumen_oferta(OFERTA) == (
        "[ef-001] Backend Junior · Nubalia · Madrid · rrhh@nubalia.example"
    )


def test_sin_correo_el_resumen_lo_indica():
    assert TEXTO_SIN_CORREO in formatear_resumen_oferta(OFERTA_SIN_CORREO)


def test_el_extracto_corto_se_deja_entero_en_una_linea():
    assert formatear_extracto("Python\n  y   Django") == "Python y Django"


def test_el_extracto_largo_se_recorta_sin_partir_palabras():
    oferta = OfertaEmpleo("a", "T", "E", "U", "palabra " * 200, "https://x")

    extracto = formatear_oferta_listada(oferta).split("\n")[1].strip()

    assert extracto.endswith("…") and len(extracto) <= LONGITUD_EXTRACTO_DESCRIPCION + 1
    assert extracto.removesuffix("…").split(" ")[-1] == "palabra"


def test_la_oferta_completa_incluye_url_y_descripcion():
    texto = formatear_oferta_completa(OFERTA)

    assert "URL: https://x" in texto and "Descripción: APIs con FastAPI" in texto


def test_los_fragmentos_muestran_su_fuente():
    fragmentos = [FragmentoConocimiento("Sé Python", "cv.pdf", TipoConocimiento.CANDIDATO)]

    assert formatear_fragmentos(fragmentos) == "(fuente: cv.pdf)\nSé Python"
    assert formatear_fragmentos([]) == TEXTO_SIN_FRAGMENTOS
