"""Errores propios de EmpleoFácil.

Están en el dominio para que cualquier capa pueda reconocerlos sin saber qué servicio
externo los ha provocado (Adzuna, Hunter, Gmail, OpenRouter...).
"""


class ErrorEmpleoFacil(Exception):
    """Base de todos los errores conocidos de la aplicación."""


# --- Fuentes externas ----------------------------------------------------------


class ErrorFuenteOfertas(ErrorEmpleoFacil):
    """Una fuente de ofertas externa no ha respondido correctamente."""


class ErrorBusquedaContacto(ErrorEmpleoFacil):
    """La fuente de contactos no ha podido responder (clave inválida, cuota agotada, red...)."""


class ErrorCreacionBorrador(ErrorEmpleoFacil):
    """El servicio de correo no ha podido crear el borrador de la candidatura."""


class CurriculumsNoValidosError(ErrorEmpleoFacil):
    """Se han subido más CV de los permitidos, ninguno, o dos con el mismo nombre de archivo."""


class ErrorSeleccionCurriculum(ErrorEmpleoFacil):
    """El modelo de lenguaje no ha podido decidir qué CV encaja mejor con una oferta."""


# --- Problemas que cortan un turno de la conversación con el agente --------------


class ErrorTurnoAgente(ErrorEmpleoFacil):
    """El agente ha tenido que detenerse a mitad de un turno. La interfaz avisa al candidato."""


class PresupuestoAgotadoError(ErrorTurnoAgente):
    def __init__(self, gasto: float, presupuesto: float) -> None:
        self.gasto = gasto
        self.presupuesto = presupuesto
        super().__init__(f"Presupuesto agotado: {gasto:.4f} $ gastados de {presupuesto:.2f} $.")


class DemasiadosPasosError(ErrorTurnoAgente):
    def __init__(self, pasos_maximos: int) -> None:
        self.pasos_maximos = pasos_maximos
        super().__init__(f"El agente ha superado {pasos_maximos} pasos en este turno.")


class ModeloSinRespuestaError(ErrorTurnoAgente):
    """El modelo de lenguaje no ha contestado a tiempo."""


class LimitePeticionesError(ErrorTurnoAgente):
    """El proveedor del modelo pide esperar porque se le han hecho demasiadas peticiones."""
