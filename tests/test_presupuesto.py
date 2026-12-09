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
