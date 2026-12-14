import base64
from email import message_from_bytes, policy
from pathlib import Path

from empleofacil.domain.modelos import CartaPresentacion, OfertaEmpleo
from empleofacil.infrastructure.correo.gmail import ServicioBorradoresGmail

CARTA = CartaPresentacion(
    oferta=OfertaEmpleo("ef-001", "Backend", "Nubalia", "Madrid", "D", "https://x", "rrhh@nubalia.example"),
    asunto="Candidatura – Backend – Jesús",
    cuerpo="Estimado equipo de selección de Nubalia:",
)


class ClienteGmailFalso:
    """Imita la cadena users().drafts().create(...).execute() de googleapiclient."""

    def __init__(self) -> None:
        self.cuerpo_recibido: dict | None = None

    def users(self):
        return self

    def drafts(self):
        return self

    def create(self, userId: str, body: dict):
        assert userId == "me"
        self.cuerpo_recibido = body
        return self

    def execute(self):
        return {"id": "borrador-123"}


def test_crea_borrador_con_destinatario_asunto_cuerpo_y_cv_adjunto(tmp_path: Path):
    ruta_cv = tmp_path / "cv.pdf"
    ruta_cv.write_bytes(b"%PDF-1.4 contenido")
    cliente = ClienteGmailFalso()

    borrador = ServicioBorradoresGmail(cliente).crear_borrador(CARTA, ruta_cv, "rrhh@nubalia.example")

    assert borrador.identificador == "borrador-123"
    correo = message_from_bytes(base64.urlsafe_b64decode(cliente.cuerpo_recibido["message"]["raw"]), policy=policy.default)
    assert correo["To"] == "rrhh@nubalia.example"
    assert correo["Subject"] == "Candidatura – Backend – Jesús"
    adjuntos = [parte for parte in correo.walk() if parte.get_filename()]
    assert [(adjunto.get_filename(), adjunto.get_content_type()) for adjunto in adjuntos] == [("cv.pdf", "application/pdf")]
    assert adjuntos[0].get_payload(decode=True) == b"%PDF-1.4 contenido"


def test_sin_destinatario_el_borrador_no_lleva_campo_para(tmp_path: Path):
    ruta_cv = tmp_path / "cv.pdf"
    ruta_cv.write_bytes(b"%PDF-1.4")
    cliente = ClienteGmailFalso()

    borrador = ServicioBorradoresGmail(cliente).crear_borrador(CARTA, ruta_cv, None)

    correo = message_from_bytes(base64.urlsafe_b64decode(cliente.cuerpo_recibido["message"]["raw"]), policy=policy.default)
    assert borrador.destinatario is None and correo["To"] is None


import pytest  # noqa: E402

from empleofacil.arranque import construir_servicio_borradores  # noqa: E402


@pytest.mark.parametrize("token", ['{"token": "solo-el-acceso"}', "esto no es json"])
def test_un_token_de_gmail_roto_no_tumba_la_app(token):
    servicio, aviso = construir_servicio_borradores(token)

    assert servicio is None
    assert "token_gmail.json" in aviso


def test_sin_token_se_explica_que_falta_el_secreto():
    servicio, aviso = construir_servicio_borradores(None)

    assert servicio is None and "GMAIL_TOKEN_JSON" in aviso


def test_los_errores_de_gmail_son_errores_de_creacion_de_borrador():
    from empleofacil.domain.errores import ErrorCreacionBorrador
    from empleofacil.infrastructure.correo.gmail import ErrorGmail

    assert issubclass(ErrorGmail, ErrorCreacionBorrador)
