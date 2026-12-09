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
    assert [(a.get_filename(), a.get_content_type()) for a in adjuntos] == [("cv.pdf", "application/pdf")]
    assert adjuntos[0].get_payload(decode=True) == b"%PDF-1.4 contenido"
