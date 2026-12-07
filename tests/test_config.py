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
