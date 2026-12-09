from empleofacil.presentation.aprobacion import decidir_acciones

SOLICITUD = {
    "action_requests": [
        {"name": "crear_borrador_gmail", "args": {"identificador_oferta": "ef-001", "asunto": "A", "cuerpo": "C"}}
    ]
}


def responder_con(*respuestas):
    pendientes = iter(respuestas)
    return lambda _pregunta: next(pendientes)


def test_aprueba_el_borrador_si_el_candidato_dice_que_si():
    decision = decidir_acciones(SOLICITUD, responder_con("sí"), mostrar=lambda _: None)

    assert decision == {"decisions": [{"type": "approve"}]}


def test_rechaza_con_el_motivo_que_da_el_candidato():
    decision = decidir_acciones(SOLICITUD, responder_con("n", "Menciona mi TFG"), mostrar=lambda _: None)

    assert decision == {"decisions": [{"type": "reject", "message": "Menciona mi TFG"}]}
