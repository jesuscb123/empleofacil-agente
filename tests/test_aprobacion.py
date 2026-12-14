from empleofacil.presentation.aprobacion import decidir_acciones
from dobles import crear_curriculum

ACCIONES = [
    {"name": "crear_borrador_gmail", "args": {"identificador_oferta": "ef-001", "asunto": "A", "cuerpo": "C"}}
]


def responder_con(*respuestas):
    pendientes = iter(respuestas)
    return lambda _pregunta: next(pendientes)


def test_aprueba_el_borrador_si_el_candidato_dice_que_si():
    decision = decidir_acciones(ACCIONES, responder_con("sí"), mostrar=lambda _texto: None)

    assert decision == [{"type": "approve"}]


def test_rechaza_con_el_motivo_que_da_el_candidato():
    decision = decidir_acciones(ACCIONES, responder_con("n", "Menciona mi TFG"), mostrar=lambda _texto: None)

    assert decision == [{"type": "reject", "message": "Menciona mi TFG"}]


from empleofacil.presentation.aprobacion import (  # noqa: E402
    DatosBorrador,
    decision_cambiar_curriculum,
    decision_rechazar,
    describir_borrador,
)


def test_datos_borrador_se_leen_de_los_argumentos_de_la_accion():
    accion = {"args": {"identificador_oferta": "ef-001", "identificador_cv": "cv-2", "asunto": "Candidatura", "cuerpo": "Hola"}}

    borrador = DatosBorrador.desde_accion(accion)

    assert borrador == DatosBorrador("ef-001", "Candidatura", "Hola", "cv-2")
    assert "Asunto: Candidatura" in describir_borrador(borrador)
    assert "CV adjunto: cv-2" in describir_borrador(borrador)


def test_cambiar_de_cv_rechaza_la_carta_y_pide_rehacerla_con_ese_cv():
    decision = decision_cambiar_curriculum(crear_curriculum("cv-2", "cv_android.pdf"))

    assert decision["type"] == "reject"
    assert "identificador_cv_candidato=cv-2" in decision["message"] and "cv_android.pdf" in decision["message"]


def test_rechazar_sin_motivo_usa_uno_por_defecto():
    assert decision_rechazar("  ") == {"type": "reject", "message": "El candidato no aprueba la carta."}
