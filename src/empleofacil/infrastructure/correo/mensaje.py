"""Construcción del correo de candidatura (MIME) con el CV adjunto."""

import mimetypes
from email.message import EmailMessage
from pathlib import Path

from empleofacil.domain.modelos import CartaPresentacion


def construir_correo_candidatura(
    carta: CartaPresentacion, ruta_cv: Path, destinatario: str | None
) -> EmailMessage:
    correo = EmailMessage()
    if destinatario:
        correo["To"] = destinatario
    correo["Subject"] = carta.asunto
    correo.set_content(carta.cuerpo)

    tipo_mime = mimetypes.guess_type(ruta_cv.name)[0] or "application/octet-stream"
    tipo_principal, subtipo = tipo_mime.split("/", 1)
    correo.add_attachment(
        ruta_cv.read_bytes(), maintype=tipo_principal, subtype=subtipo, filename=ruta_cv.name
    )
    return correo
