from pathlib import Path

import httpx
import pytest

from empleofacil.config import CredencialesAdzuna, cargar_credenciales_adzuna
from empleofacil.domain.modelos import OfertaEmpleo
from empleofacil.infrastructure.ofertas.adzuna import ErrorAdzuna, RepositorioOfertasAdzuna
from empleofacil.infrastructure.ofertas.catalogo_local import RepositorioOfertasCatalogo
from empleofacil.infrastructure.ofertas.con_respaldo import RepositorioOfertasConRespaldo

RUTA_CATALOGO_REAL = Path(__file__).resolve().parents[1] / "data" / "ofertas" / "catalogo_ejemplo.json"


def crear_oferta(identificador: str, titulo: str, ubicacion: str = "Madrid") -> OfertaEmpleo:
    return OfertaEmpleo(identificador, titulo, "Empresa", ubicacion, "Descripción", "https://x")


# --- Catálogo -----------------------------------------------------------------

def test_catalogo_busca_sin_distinguir_tildes_ni_mayusculas():
    catalogo = RepositorioOfertasCatalogo([crear_oferta("1", "Técnico de Programación")])

    assert [oferta.identificador for oferta in catalogo.buscar("PROGRAMACION")] == ["1"]


def test_catalogo_filtra_por_ubicacion():
    catalogo = RepositorioOfertasCatalogo(
        [crear_oferta("1", "Python", "Madrid"), crear_oferta("2", "Python", "Cádiz")]
    )

    assert [oferta.identificador for oferta in catalogo.buscar("python", "cadiz")] == ["2"]


def test_el_catalogo_de_ejemplo_se_carga_y_tiene_ofertas_con_correo():
    ofertas = RepositorioOfertasCatalogo.desde_json(RUTA_CATALOGO_REAL).buscar("python")

    assert ofertas
    assert any(oferta.correo_contacto for oferta in ofertas)


# --- Adzuna -------------------------------------------------------------------

RESPUESTA_ADZUNA = {
    "results": [
        {
            "id": "123",
            "title": "Python Developer",
            "company": {"display_name": "ACME"},
            "location": {"display_name": "Madrid"},
            "description": "APIs con FastAPI",
            "redirect_url": "https://adzuna.es/123",
        }
    ]
}


def crear_cliente_simulado(estado: int, cuerpo: dict, peticiones: list[httpx.Request]) -> httpx.Client:
    def responder(peticion: httpx.Request) -> httpx.Response:
        peticiones.append(peticion)
        return httpx.Response(estado, json=cuerpo)

    return httpx.Client(transport=httpx.MockTransport(responder))


def test_adzuna_convierte_resultados_en_ofertas_y_envia_los_parametros():
    peticiones: list[httpx.Request] = []
    cliente = crear_cliente_simulado(200, RESPUESTA_ADZUNA, peticiones)
    repositorio = RepositorioOfertasAdzuna(CredencialesAdzuna("id", "clave"), cliente)

    ofertas = repositorio.buscar("python", "Madrid")

    assert ofertas == [
        OfertaEmpleo("adzuna-123", "Python Developer", "ACME", "Madrid", "APIs con FastAPI", "https://adzuna.es/123")
    ]
    parametros = peticiones[0].url.params
    assert (parametros["what"], parametros["where"], parametros["app_id"]) == ("python", "Madrid", "id")


def test_adzuna_lanza_error_tipado_si_la_api_falla():
    cliente = crear_cliente_simulado(401, {"error": "unauthorized"}, [])
    repositorio = RepositorioOfertasAdzuna(CredencialesAdzuna("id", "mala"), cliente)

    with pytest.raises(ErrorAdzuna):
        repositorio.buscar("python")


def test_credenciales_adzuna_son_opcionales():
    assert cargar_credenciales_adzuna({}) is None
    assert cargar_credenciales_adzuna({"ADZUNA_APP_ID": "a", "ADZUNA_APP_KEY": "b"}) == CredencialesAdzuna("a", "b")


# --- Con respaldo ------------------------------------------------------------

class FuenteFija:
    def __init__(self, ofertas: list[OfertaEmpleo]) -> None:
        self._ofertas = ofertas

    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        return self._ofertas


class FuenteQueFalla:
    def buscar(self, consulta: str, ubicacion: str | None = None) -> list[OfertaEmpleo]:
        raise ErrorAdzuna("Adzuna caído")


RESPALDO = FuenteFija([crear_oferta("ejemplo", "Ejemplo")])


def identificadores(repositorio) -> list[str]:
    return [oferta.identificador for oferta in repositorio.buscar("x")]


def test_si_la_fuente_principal_tiene_ofertas_no_se_muestran_las_de_ejemplo():
    repositorio = RepositorioOfertasConRespaldo(FuenteFija([crear_oferta("real", "Real")]), RESPALDO)

    assert identificadores(repositorio) == ["real"]


def test_si_la_fuente_principal_no_encuentra_nada_se_usa_el_respaldo():
    assert identificadores(RepositorioOfertasConRespaldo(FuenteFija([]), RESPALDO)) == ["ejemplo"]


def test_si_la_fuente_principal_falla_se_usa_el_respaldo():
    assert identificadores(RepositorioOfertasConRespaldo(FuenteQueFalla(), RESPALDO)) == ["ejemplo"]
