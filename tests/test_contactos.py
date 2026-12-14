import httpx
import pytest

from empleofacil.application.contactos import ServicioContactoOfertas, elegir_correo_candidatura
from empleofacil.config import cargar_clave_hunter
from empleofacil.domain.modelos import EMPRESA_NO_INDICADA, ContactoEmpresa, OfertaEmpleo
from empleofacil.domain.errores import ErrorBusquedaContacto
from empleofacil.infrastructure.contactos.hunter import BuscadorContactoHunter
from dobles import BuscadorContactoFijo


def crear_oferta(empresa: str = "Nubalia", correo: str | None = None) -> OfertaEmpleo:
    return OfertaEmpleo("adzuna-1", "Backend", empresa, "Madrid", "D", "https://oferta", correo)


# --- Elección del correo ------------------------------------------------------

def test_prefiere_un_buzon_de_rrhh_aunque_tenga_menos_confianza():
    contactos = [ContactoEmpresa("info@nubalia.es", confianza=99), ContactoEmpresa("rrhh@nubalia.es", confianza=60)]

    assert elegir_correo_candidatura(contactos) == "rrhh@nubalia.es"


def test_despues_prefiere_el_departamento_de_rrhh():
    contactos = [ContactoEmpresa("info@nubalia.es"), ContactoEmpresa("personas@nubalia.es", "hr")]

    assert elegir_correo_candidatura(contactos) == "personas@nubalia.es"


def test_si_no_hay_rrhh_usa_un_buzon_de_contacto_general():
    assert elegir_correo_candidatura([ContactoEmpresa("contacto@nubalia.es")]) == "contacto@nubalia.es"


def test_descarta_buzones_que_no_sirven_para_candidaturas():
    assert elegir_correo_candidatura([ContactoEmpresa("prensa@nubalia.es"), ContactoEmpresa("privacy@nubalia.es")]) is None


# --- Servicio -----------------------------------------------------------------

def test_no_busca_si_la_oferta_ya_tiene_correo_o_no_indica_empresa():
    buscador = BuscadorContactoFijo([ContactoEmpresa("rrhh@x.es")])
    servicio = ServicioContactoOfertas(buscador)

    servicio.completar(crear_oferta(correo="rrhh@nubalia.example"))
    servicio.completar(crear_oferta(empresa=EMPRESA_NO_INDICADA))

    assert buscador.empresas_consultadas == []


def test_busca_una_sola_vez_por_empresa():
    buscador = BuscadorContactoFijo([ContactoEmpresa("rrhh@nubalia.es")])
    servicio = ServicioContactoOfertas(buscador)

    primera = servicio.completar(crear_oferta("Nubalia"))
    segunda = servicio.completar(crear_oferta("nubalia "))

    assert primera.correo_contacto == segunda.correo_contacto == "rrhh@nubalia.es"
    assert buscador.empresas_consultadas == ["Nubalia"]


class BuscadorQueFalla:
    def buscar_contactos(self, empresa: str) -> list[ContactoEmpresa]:
        raise ErrorBusquedaContacto("Hunter no ha respondido: se han agotado los créditos del mes.")


def test_si_la_fuente_falla_la_oferta_queda_sin_correo():
    assert ServicioContactoOfertas(BuscadorQueFalla()).completar(crear_oferta()).correo_contacto is None


# --- Adaptador Hunter ---------------------------------------------------------

def crear_hunter(responder) -> tuple[BuscadorContactoHunter, list[httpx.Request]]:
    peticiones: list[httpx.Request] = []

    def manejar(peticion: httpx.Request) -> httpx.Response:
        peticiones.append(peticion)
        return responder(peticion)

    cliente = httpx.Client(transport=httpx.MockTransport(manejar))
    return BuscadorContactoHunter("clave-falsa", cliente), peticiones


def test_hunter_pide_solo_correos_genericos_por_nombre_de_empresa():
    respuesta = {
        "data": {
            "emails": [
                {"value": "rrhh@nubalia.es", "type": "generic", "confidence": 91, "department": "hr"},
                {"value": "ana.lopez@nubalia.es", "type": "personal", "confidence": 99},
            ]
        }
    }
    hunter, peticiones = crear_hunter(lambda _peticion: httpx.Response(200, json=respuesta))

    contactos = hunter.buscar_contactos("Nubalia")

    assert contactos == [ContactoEmpresa("rrhh@nubalia.es", "hr", 91)]
    parametros = peticiones[0].url.params
    assert parametros["company"] == "Nubalia" and parametros["type"] == "generic"


@pytest.mark.parametrize("codigo, motivo", [(401, "no es válida"), (429, "créditos")])
def test_hunter_traduce_los_errores_http(codigo, motivo):
    hunter, _ = crear_hunter(lambda _peticion: httpx.Response(codigo, json={"errors": []}))

    with pytest.raises(ErrorBusquedaContacto, match=motivo):
        hunter.buscar_contactos("Nubalia")


def test_la_clave_de_hunter_es_opcional():
    assert cargar_clave_hunter({}) is None
    assert cargar_clave_hunter({"HUNTER_API_KEY": " abc "}) == "abc"
