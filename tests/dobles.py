"""Dobles de prueba compartidos por varios tests.

Son sustitutos sencillos de las piezas reales (Adzuna, Hunter, Gmail, Chroma, el modelo de
lenguaje...). Cumplen los mismos puertos, así que el código bajo prueba no nota la diferencia
y los tests no necesitan red ni claves.
"""

from pathlib import Path

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from empleofacil.application.agente.registro_ofertas import RegistroOfertas
from empleofacil.application.contactos import ServicioContactoOfertas
from empleofacil.application.curriculums import CurriculumsCandidato
from empleofacil.application.eleccion_curriculum import (
    RegistroEleccionesCurriculum,
    ServicioEleccionCurriculum,
)
from empleofacil.domain.errores import ErrorSeleccionCurriculum
from empleofacil.domain.modelos import (
    BorradorCreado,
    ContactoEmpresa,
    Curriculum,
    EleccionCurriculum,
    FragmentoConocimiento,
    MetodoEleccionCurriculum,
    OfertaEmpleo,
    TipoConocimiento,
    ValoracionCurriculum,
    VeredictoJuezCurriculum,
)

OFERTA = OfertaEmpleo(
    "ef-001", "Backend Junior", "Nubalia", "Madrid", "APIs con FastAPI", "https://x", "rrhh@nubalia.example"
)
OFERTA_SIN_CORREO = OfertaEmpleo("adzuna-1", "Backend", "Nubalia", "Madrid", "D", "https://oferta")
VOCABULARIO = ["python", "cartas", "breve", "django"]


# --- Puertos del dominio ---------------------------------------------------------------


class RepositorioOfertasFijo:
    """Siempre devuelve las mismas ofertas y apunta qué se le ha pedido."""

    def __init__(self, ofertas: list[OfertaEmpleo] | None = None) -> None:
        self._ofertas = ofertas if ofertas is not None else [OFERTA]
        self.consultas: list[tuple[str, str | None]] = []

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        self.consultas.append((consulta, ubicacion))
        return self._ofertas


class RecuperadorEspia:
    def __init__(self) -> None:
        self.tipos_pedidos: list[TipoConocimiento | None] = []
        self.fuentes_pedidas: list[str | None] = []

    def recuperar(self, consulta, limite=5, tipo=None, fuente=None):
        self.tipos_pedidos.append(tipo)
        self.fuentes_pedidas.append(fuente)
        return [FragmentoConocimiento("Prácticas con FastAPI", "cv.pdf", TipoConocimiento.CANDIDATO)]


class BuscadorContactoFijo:
    def __init__(self, contactos: list[ContactoEmpresa] | None = None) -> None:
        self._contactos = contactos or []
        self.empresas_consultadas: list[str] = []

    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        self.empresas_consultadas.append(empresa)
        return self._contactos


class ServicioBorradoresEspia:
    def __init__(self) -> None:
        self.borradores: list[tuple[str, str | None]] = []
        self.adjuntos: list[str] = []  # Nombre del CV adjunto en cada borrador.

    def crear_borrador(self, carta, ruta_cv, destinatario):
        self.borradores.append((carta.asunto, destinatario))
        self.adjuntos.append(ruta_cv.name)
        return BorradorCreado("borrador-1", destinatario)


class EmbeddingsPorPalabrasClave:
    """Vectoriza contando palabras clave: suficiente para probar el almacén sin descargar modelos."""

    def embeber_documentos(self, textos: list[str]) -> list[list[float]]:
        return [self.embeber_consulta(texto) for texto in textos]

    def embeber_consulta(self, texto: str) -> list[float]:
        texto_minusculas = texto.lower()
        return [float(texto_minusculas.count(palabra)) + 0.01 for palabra in VOCABULARIO]


class MedidorFijo:
    def __init__(self, gasto: float) -> None:
        self.gasto = gasto

    def gasto_desde_inicio(self) -> float:
        return self.gasto


# --- Elección del CV --------------------------------------------------------------------


class JuezFijo:
    """Juez que siempre da el mismo veredicto y apunta con qué CV se le ha llamado."""

    def __init__(self, veredicto: VeredictoJuezCurriculum) -> None:
        self._veredicto = veredicto
        self.llamadas: list[tuple[str, list[str]]] = []

    def valorar(self, oferta, curriculums):
        self.llamadas.append((oferta.identificador, [cv.identificador for cv in curriculums]))
        return self._veredicto


class JuezQueFalla:
    def valorar(self, oferta, curriculums):
        raise ErrorSeleccionCurriculum("OpenRouter no responde")


class SelectorUltimoCurriculum:
    """Selector predecible para los tests del agente: elige siempre el último CV."""

    def __init__(self) -> None:
        self.ofertas_consultadas: list[str] = []

    def elegir(self, oferta, curriculums):
        self.ofertas_consultadas.append(oferta.identificador)
        return EleccionCurriculum(
            identificador_oferta=oferta.identificador,
            curriculum=curriculums[-1],
            motivo="Encaja mejor con la oferta.",
            metodo=MetodoEleccionCurriculum.JUEZ_LLM,
            valoraciones=tuple(
                ValoracionCurriculum(cv.identificador, puntuacion, ("Python",))
                for puntuacion, cv in enumerate(curriculums, start=5)
            ),
        )


def veredicto_para(identificador_cv: str) -> VeredictoJuezCurriculum:
    return VeredictoJuezCurriculum(
        identificador_cv_elegido=identificador_cv,
        motivo="Pide FastAPI y este CV lo tiene.",
        valoraciones=(
            ValoracionCurriculum("cv-1", 4, ()),
            ValoracionCurriculum("cv-2", 9, ("FastAPI", "Python")),
        ),
    )


def crear_curriculum(identificador: str, nombre: str) -> Curriculum:
    return Curriculum(identificador, Path(nombre), f"Texto de {nombre}")


def crear_curriculums(*nombres: str) -> CurriculumsCandidato:
    nombres = nombres or ("cv_backend.pdf", "cv_android.pdf")
    return CurriculumsCandidato(
        [crear_curriculum(f"cv-{posicion}", nombre) for posicion, nombre in enumerate(nombres, start=1)]
    )


def crear_eleccion_curriculum(
    selector=None, registro: RegistroEleccionesCurriculum | None = None, curriculums: CurriculumsCandidato | None = None
) -> ServicioEleccionCurriculum:
    return ServicioEleccionCurriculum(
        selector or SelectorUltimoCurriculum(),
        registro if registro is not None else RegistroEleccionesCurriculum(),
        curriculums or crear_curriculums(),
    )


# --- Modelo de lenguaje ------------------------------------------------------------------


class ModeloGuionizado(FakeMessagesListChatModel):
    """Modelo falso que devuelve respuestas predefinidas y acepta herramientas."""

    def bind_tools(self, tools, **kwargs):
        return self


def llamada_herramienta(nombre: str, argumentos: dict, identificador: str = "1") -> AIMessage:
    """Respuesta del modelo que pide usar una herramienta."""
    return AIMessage(content="", tool_calls=[{"name": nombre, "args": argumentos, "id": identificador}])


# --- Ayudas para montar piezas de la aplicación -------------------------------------------


def crear_contactos(buscador: BuscadorContactoFijo | None = None) -> ServicioContactoOfertas:
    return ServicioContactoOfertas(buscador or BuscadorContactoFijo())


def crear_registro_con(oferta: OfertaEmpleo) -> RegistroOfertas:
    registro = RegistroOfertas()
    registro.recordar([oferta])
    return registro


def crear_cv(carpeta: Path, nombre: str = "cv.md") -> Path:
    ruta = carpeta / nombre
    ruta.write_text("Proyecto en Python con Django", encoding="utf-8")
    return ruta
