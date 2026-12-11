import pytest

from empleofacil.config import ConfiguracionIncompletaError, cargar_configuracion_openrouter


def test_carga_configuracion_completa():
    configuracion = cargar_configuracion_openrouter(
        {"OPENROUTER_API_KEY": "clave", "OPENROUTER_MODEL": "proveedor/modelo"}
    )

    assert configuracion.api_key == "clave"
    assert configuracion.modelo == "proveedor/modelo"


def test_falla_indicando_las_variables_que_faltan():
    with pytest.raises(ConfiguracionIncompletaError) as error:
        cargar_configuracion_openrouter({"OPENROUTER_API_KEY": "  "})

    assert error.value.variables_faltantes == ["OPENROUTER_API_KEY", "OPENROUTER_MODEL"]


from empleofacil.config import ConfiguracionInvalidaError, cargar_limites_gasto  # noqa: E402


def test_limites_de_gasto_tienen_valores_por_defecto():
    limites = cargar_limites_gasto({})

    assert (limites.presupuesto_sesion_usd, limites.pasos_maximos_agente) == (0.50, 40)


def test_limites_de_gasto_se_leen_del_entorno():
    limites = cargar_limites_gasto({"PRESUPUESTO_SESION_USD": "1.5", "PASOS_MAXIMOS_AGENTE": "20"})

    assert (limites.presupuesto_sesion_usd, limites.pasos_maximos_agente) == (1.5, 20)


@pytest.mark.parametrize("valor", ["mucho", "0", "-1"])
def test_limites_de_gasto_rechazan_valores_no_validos(valor):
    with pytest.raises(ConfiguracionInvalidaError):
        cargar_limites_gasto({"PRESUPUESTO_SESION_USD": valor})


# --- Lectura de valores sueltos -------------------------------------------------------

from pathlib import Path  # noqa: E402

from empleofacil.config import (  # noqa: E402
    ConfiguracionSpace,
    buscar_ruta_cv,
    cargar_configuracion_gmail,
    cargar_configuracion_space,
    cargar_token_gmail,
    leer_booleano,
    leer_lista,
)


@pytest.mark.parametrize("valor, esperado", [("true", True), ("Sí", True), ("1", True), ("false", False), ("no", False)])
def test_leer_booleano_entiende_si_y_no(valor, esperado):
    assert leer_booleano({"X": valor}, "X", por_defecto=not esperado) is esperado


def test_leer_booleano_usa_el_valor_por_defecto_si_falta():
    assert leer_booleano({}, "X", por_defecto=True) is True


def test_leer_lista_descarta_los_trozos_vacios():
    assert leer_lista({"X": "Jesús;; Calle Mayor ;"}, "X", ";") == ["Jesús", " Calle Mayor "]


def test_configuracion_space_sin_clave_queda_abierta_y_con_presupuesto_por_defecto():
    assert cargar_configuracion_space({}) == ConfiguracionSpace(clave_acceso=None, presupuesto_total_usd=5.0)


# --- Gmail ---------------------------------------------------------------------------


def test_el_token_del_entorno_tiene_prioridad_sobre_el_archivo(tmp_path: Path):
    (tmp_path / "token_gmail.json").write_text("del-archivo", encoding="utf-8")

    assert cargar_token_gmail(tmp_path, {"GMAIL_TOKEN_JSON": "del-entorno"}) == "del-entorno"
    assert cargar_token_gmail(tmp_path, {}) == "del-archivo"


def test_sin_token_no_hay_token(tmp_path: Path):
    assert cargar_token_gmail(tmp_path, {}) is None


def test_el_cv_es_el_primer_pdf_de_la_carpeta_privada(tmp_path: Path):
    (tmp_path / "b.pdf").write_bytes(b"%PDF")
    (tmp_path / "a.pdf").write_bytes(b"%PDF")

    assert buscar_ruta_cv(tmp_path, {}) == tmp_path / "a.pdf"


def test_cv_ruta_que_no_existe_se_ignora(tmp_path: Path):
    assert buscar_ruta_cv(tmp_path, {"CV_RUTA": str(tmp_path / "no-existe.pdf")}) is None


def test_gmail_solo_se_configura_con_token_y_cv(tmp_path: Path):
    entorno = {"GMAIL_TOKEN_JSON": "{}"}
    assert cargar_configuracion_gmail(tmp_path, entorno) is None

    (tmp_path / "cv.pdf").write_bytes(b"%PDF")
    configuracion = cargar_configuracion_gmail(tmp_path, entorno)
    assert configuracion.token_json == "{}" and configuracion.ruta_cv.name == "cv.pdf"
