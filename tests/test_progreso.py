from langchain_core.messages import AIMessage, ToolMessage

from empleofacil.presentation.progreso import describir_mensaje, extraer_mensajes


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
