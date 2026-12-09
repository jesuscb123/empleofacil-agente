import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from empleofacil.infrastructure.llm.presupuesto import GuardianPresupuesto, PresupuestoAgotadoError


class MedidorFijo:
    def __init__(self, gasto: float) -> None:
        self.gasto = gasto

    def gasto_desde_inicio(self) -> float:
        return self.gasto


def test_deja_llamar_al_modelo_mientras_queda_presupuesto():
    modelo = FakeListChatModel(responses=["hola"])
    guardian = GuardianPresupuesto(MedidorFijo(0.10), presupuesto_usd=0.50)

    assert modelo.invoke("x", {"callbacks": [guardian]}).content == "hola"


def test_corta_la_llamada_al_modelo_al_agotar_el_presupuesto():
    modelo = FakeListChatModel(responses=["no debería llegar"])
    guardian = GuardianPresupuesto(MedidorFijo(0.50), presupuesto_usd=0.50)

    with pytest.raises(PresupuestoAgotadoError):
        modelo.invoke("x", {"callbacks": [guardian]})


import httpx  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402

from empleofacil.infrastructure.llm.presupuesto import (  # noqa: E402
    ContadorCostePorLlamada,
    MedidorGastoConservador,
    extraer_coste,
)


def crear_modelo_openrouter_simulado(coste: float) -> ChatOpenAI:
    respuesta = {
        "id": "gen-1",
        "object": "chat.completion",
        "created": 0,
        "model": "anthropic/claude-haiku-5.5",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": "hola"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12, "cost": coste},
    }
    cliente = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=respuesta)))
    return ChatOpenAI(model="anthropic/claude-haiku-5.5", api_key="x", base_url="https://openrouter.ai/api/v1", http_client=cliente)


def test_el_contador_suma_el_coste_que_devuelve_openrouter_en_cada_respuesta():
    contador = ContadorCostePorLlamada()
    modelo = crear_modelo_openrouter_simulado(coste=0.0021)

    modelo.invoke("a", {"callbacks": [contador]})
    modelo.invoke("b", {"callbacks": [contador]})

    assert contador.gasto_desde_inicio() == pytest.approx(0.0042)


def test_con_clave_byok_se_usa_el_coste_del_proveedor():
    assert extraer_coste({"cost": 0, "cost_details": {"upstream_inference_cost": 0.003}}) == 0.003


def test_el_medidor_conservador_usa_el_mayor_gasto():
    assert MedidorGastoConservador([MedidorFijo(0.01), MedidorFijo(0.30)]).gasto_desde_inicio() == 0.30
