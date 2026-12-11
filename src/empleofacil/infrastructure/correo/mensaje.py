"""Construcción del correo de candidatura (MIME) con el CV adjunto."""

import mimetypes
from email.message import EmailMessage
from pathlib import Path

from empleofacil.domain.modelos import CartaPresentacion


def construir_correo_candidatura(
    carta: CartaPresentacion, ruta_cv: Path, destinatario: str | None
) -> EmailMessage:
    """Correo con la carta como texto y el CV como archivo adjunto. Sin destinatario no lleva «Para»."""
    correo = EmailMessage()
    if destinatario:
        correo["To"] = destinatario
    correo["Subject"] = carta.asunto
    correo.set_content(carta.cuerpo)
    adjuntar_archivo(correo, ruta_cv)
    return correo


def adjuntar_archivo(correo: EmailMessage, ruta_archivo: Path) -> None:
    tipo_mime = mimetypes.guess_type(ruta_archivo.name)[0] or "application/octet-stream"
    tipo_principal, subtipo = tipo_mime.split("/", 1)
    correo.add_attachment(
        ruta_archivo.read_bytes(), maintype=tipo_principal, subtype=subtipo, filename=ruta_archivo.name
    )
