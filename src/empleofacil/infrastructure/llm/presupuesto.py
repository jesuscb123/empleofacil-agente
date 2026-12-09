"""Control del gasto: mide lo consumido y corta las llamadas al modelo al superar el presupuesto."""

import threading
from typing import Any, Protocol

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult


class PresupuestoAgotadoError(Exception):
    def __init__(self, gasto: float, presupuesto: float) -> None:
        self.gasto = gasto
        self.presupuesto = presupuesto
        super().__init__(f"Presupuesto agotado: {gasto:.4f} $ gastados de {presupuesto:.2f} $.")


class MedidorGasto(Protocol):
    def gasto_desde_inicio(self) -> float: ...


def extraer_coste(uso: dict) -> float:
    """Coste en USD que OpenRouter incluye en el campo "usage" de cada respuesta.

    Con claves BYOK (clave propia del proveedor) "cost" es solo la comisión de OpenRouter y el
    coste real va en cost_details.upstream_inference_cost.
    """
    coste = float(uso.get("cost") or 0)
    coste_proveedor = float((uso.get("cost_details") or {}).get("upstream_inference_cost") or 0)
    return coste if coste > 0 else coste_proveedor


class ContadorCostePorLlamada(BaseCallbackHandler):
    """Suma el coste que devuelve cada respuesta del modelo. Es inmediato.

    Una instancia por sesión mide esa sesión; una compartida por todas mide el gasto total del Space.
    """

    def __init__(self) -> None:
        self._gasto = 0.0
        self._cerrojo = threading.Lock()  # En el Space varias sesiones suman a la vez.

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        uso = (response.llm_output or {}).get("token_usage") or {}
        with self._cerrojo:
            self._gasto += extraer_coste(uso)

    def gasto_desde_inicio(self) -> float:
        return self._gasto


class MedidorGastoConservador:
    """Combina varios medidores y se queda con el mayor: ante la duda, cortar antes."""

    def __init__(self, medidores: list[MedidorGasto]) -> None:
        self._medidores = medidores

    def gasto_desde_inicio(self) -> float:
        return max(medidor.gasto_desde_inicio() for medidor in self._medidores)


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
