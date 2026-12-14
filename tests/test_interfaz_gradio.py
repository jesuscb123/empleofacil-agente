from pathlib import Path

from langchain_core.messages import AIMessage

from empleofacil.presentation.interfaz_gradio import TITULO_ACTIVIDAD, InterfazCandidaturas
from dobles import ModeloGuionizado, ServicioBorradoresEspia, crear_cv
from test_sesiones import crear_fabrica


def ultima_pantalla(generador):
    *_, ultima = generador
    return ultima


def test_sin_cv_pide_subirlo_antes_de_conversar(tmp_path: Path):
    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, []))

    historial, *_ = ultima_pantalla(interfaz.enviar("hola", [], None))

    assert historial[-1]["content"] == "Primero sube tu CV en PDF."


def test_muestra_la_actividad_y_la_respuesta(tmp_path: Path):
    respuestas = [
        AIMessage(content="", tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "1"}]),
        AIMessage(content="He encontrado 1 oferta."),
    ]
    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, respuestas))
    sesion, _, _ = interfaz.cargar_cv(str(crear_cv(tmp_path)))

    historial, panel, _, pie = ultima_pantalla(interfaz.enviar("python", [], sesion))

    actividad = historial[1]
    assert actividad["metadata"] == {"title": TITULO_ACTIVIDAD, "status": "done"}
    assert "buscar_ofertas" in actividad["content"]
    assert historial[-1]["content"] == "He encontrado 1 oferta."
    assert panel["visible"] is False and "Gasto" in pie


def test_el_panel_de_aprobacion_aparece_y_al_aprobar_se_crea_el_borrador(tmp_path: Path):
    servicio = ServicioBorradoresEspia()
    respuestas = [
        AIMessage(content="", tool_calls=[{"name": "buscar_ofertas", "args": {"consulta": "python"}, "id": "1"}]),
        AIMessage(content="", tool_calls=[{
            "name": "crear_borrador_gmail",
            "args": {"identificador_oferta": "ef-001", "asunto": "Candidatura", "cuerpo": "Estimado equipo"},
            "id": "2",
        }]),
        AIMessage(content="Borrador creado en Gmail."),
    ]
    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, respuestas, servicio))
    sesion, _, _ = interfaz.cargar_cv(str(crear_cv(tmp_path)))

    historial, panel, borrador, _ = ultima_pantalla(interfaz.enviar("python", [], sesion))
    assert panel["visible"] is True and "Estimado equipo" in borrador

    historial, panel, _, _ = ultima_pantalla(interfaz.aprobar(historial, sesion))
    assert panel["visible"] is False
    assert historial[-1]["content"] == "Borrador creado en Gmail."
    assert servicio.borradores == [("Candidatura", "rrhh@nubalia.example")]


def test_un_fallo_inesperado_se_muestra_en_el_chat_en_vez_de_un_error_generico(tmp_path: Path):
    class ModeloQueFalla(ModeloGuionizado):
        def _generate(self, *args, **kwargs):
            raise PermissionError("clave de OpenRouter no válida")

    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, [], modelo=ModeloQueFalla(responses=[])))
    sesion, _, _ = interfaz.cargar_cv(str(crear_cv(tmp_path)))

    pantallas = list(interfaz.enviar("kotlin", [], sesion))

    assert pantallas[0][0][0]["content"] == "kotlin"
    assert "PermissionError" in pantallas[-1][0][-1]["content"]
    assert "clave de OpenRouter no válida" in pantallas[-1][0][-1]["content"]


def test_un_error_conocido_del_turno_se_explica_con_un_mensaje_claro(tmp_path: Path):
    from empleofacil.domain.errores import ModeloSinRespuestaError

    class ModeloLento(ModeloGuionizado):
        def _generate(self, *args, **kwargs):
            raise ModeloSinRespuestaError("lento")

    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, [], modelo=ModeloLento(responses=[])))
    sesion, _, _ = interfaz.cargar_cv(str(crear_cv(tmp_path)))

    historial, *_ = ultima_pantalla(interfaz.enviar("kotlin", [], sesion))

    assert "no ha respondido a tiempo" in historial[-1]["content"]


def test_al_cargar_el_cv_sin_gmail_avisa_de_que_solo_habra_cartas(tmp_path: Path):
    interfaz = InterfazCandidaturas(crear_fabrica(tmp_path, []))

    sesion, estado, historial = interfaz.cargar_cv(str(crear_cv(tmp_path)))

    assert sesion is not None and historial == []
    assert "1 fragmentos indexados" in estado and "Solo se prepararán cartas" in estado


def test_sin_archivo_pide_subir_el_cv(tmp_path: Path):
    sesion, estado, _ = InterfazCandidaturas(crear_fabrica(tmp_path, [])).cargar_cv(None)

    assert sesion is None and "Sube tu CV" in estado
