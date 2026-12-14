import pytest
from langchain_core.messages import AIMessage, ToolMessage

from empleofacil.application.conversacion import extraer_mensajes
from empleofacil.presentation.progreso import describir_mensaje


def test_describe_las_llamadas_a_herramientas_y_sus_resultados():
    llamada = AIMessage(content="", tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "1"}])
    resultado = ToolMessage(content="[ef-001] Backend\nJunior", name="buscar_ofertas", tool_call_id="1")

    lineas = [*describir_mensaje(llamada, False), *describir_mensaje(resultado, True)]

    assert lineas == [
        "  · 🔧 buscar_ofertas(consulta='python')",
        "    ↳ ✅ buscar_ofertas: [ef-001] Backend Junior",
    ]


def test_extrae_mensajes_ignorando_nodos_sin_mensajes():
    mensaje = AIMessage(content="hola")

    assert extraer_mensajes({"model": {"messages": [mensaje]}, "middleware": None}) == [mensaje]


import httpx  # noqa: E402

from empleofacil.config import ConfiguracionOpenRouter  # noqa: E402
from empleofacil.infrastructure.llm.openrouter import MedidorGastoOpenRouter  # noqa: E402


def test_medidor_de_gasto_resta_el_uso_inicial_de_la_clave():
    usos = iter([1.20, 1.35])
    cliente = httpx.Client(
        transport=httpx.MockTransport(lambda _peticion: httpx.Response(200, json={"data": {"usage": next(usos)}}))
    )
    medidor = MedidorGastoOpenRouter(ConfiguracionOpenRouter("clave", "modelo"), cliente)

    assert medidor.gasto_desde_inicio() == pytest.approx(0.15)


def test_avisa_si_la_respuesta_se_corta_por_el_limite_de_tokens():
    cortada = AIMessage(content="", response_metadata={"finish_reason": "length"})

    lineas = list(describir_mensaje(cortada, True))

    assert "límite de tokens" in lineas[0]
    assert lineas[1].endswith("0 caracteres: ''")
