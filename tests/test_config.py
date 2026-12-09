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
