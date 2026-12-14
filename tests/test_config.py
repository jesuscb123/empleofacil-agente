import pytest

from empleofacil.config import ConfiguracionIncompletaError, cargar_configuracion_openrouter


def test_carga_configuracion_completa():
    configuracion = cargar_configuracion_openrouter(
        {"OPENROUTER_API_KEY": "clave", "OPENROUTER_MODEL": "proveedor/modelo"}
    )

    assert configuracion.api_key == "clave"
    assert configuracion.modelo == "proveedor/modelo"


def test_sin_modelo_selector_de_cv_se_usa_el_del_agente():
    entorno = {"OPENROUTER_API_KEY": "clave", "OPENROUTER_MODEL": "proveedor/modelo"}

    assert cargar_configuracion_openrouter(entorno).modelo_eleccion_cv == "proveedor/modelo"
    entorno["MODELO_SELECTOR_CV"] = "proveedor/gratis:free"
    assert cargar_configuracion_openrouter(entorno).modelo_eleccion_cv == "proveedor/gratis:free"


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
    buscar_rutas_cv,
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


def test_los_cv_son_los_pdf_de_la_carpeta_privada_hasta_tres(tmp_path: Path):
    for nombre in ("d.pdf", "b.pdf", "a.pdf", "c.pdf"):
        (tmp_path / nombre).write_bytes(b"%PDF")

    assert buscar_rutas_cv(tmp_path, {}) == [tmp_path / "a.pdf", tmp_path / "b.pdf", tmp_path / "c.pdf"]


def test_cv_ruta_admite_varios_separados_por_punto_y_coma(tmp_path: Path):
    (tmp_path / "x.pdf").write_bytes(b"%PDF")
    (tmp_path / "y.pdf").write_bytes(b"%PDF")

    entorno = {"CV_RUTA": f"{tmp_path / 'y.pdf'}; {tmp_path / 'x.pdf'}"}

    assert buscar_rutas_cv(tmp_path, entorno) == [tmp_path / "y.pdf", tmp_path / "x.pdf"]


def test_cv_ruta_que_no_existe_se_ignora(tmp_path: Path):
    assert buscar_rutas_cv(tmp_path, {"CV_RUTA": str(tmp_path / "no-existe.pdf")}) == []
