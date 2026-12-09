"""Corta las llamadas al modelo en cuanto se supera el presupuesto de la sesión."""

from typing import Any, Protocol

from langchain_core.callbacks import BaseCallbackHandler


class PresupuestoAgotadoError(Exception):
    def __init__(self, gasto: float, presupuesto: float) -> None:
        self.gasto = gasto
        self.presupuesto = presupuesto
        super().__init__(f"Presupuesto agotado: {gasto:.4f} $ gastados de {presupuesto:.2f} $.")


class MedidorGasto(Protocol):
    def gasto_desde_inicio(self) -> float: ...


class GuardianPresupuesto(BaseCallbackHandler):
    """Se ejecuta antes de CADA llamada al modelo (también en los subagentes)."""

    raise_error = True  # Sin esto LangChain solo registraría la excepción y seguiría llamando.

    def __init__(self, medidor: MedidorGasto, presupuesto_usd: float) -> None:
        self._medidor = medidor
        self._presupuesto_usd = presupuesto_usd

    def comprobar(self) -> float:
        gasto = self._medidor.gasto_desde_inicio()
        if gasto >= self._presupuesto_usd:
            raise PresupuestoAgotadoError(gasto, self._presupuesto_usd)
        return gasto

    def on_chat_model_start(self, serialized: dict, messages: list, **kwargs: Any) -> None:
        self.comprobar()
