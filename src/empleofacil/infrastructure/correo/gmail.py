"""Creación de borradores en Gmail. Solo usa el permiso gmail.compose: no lee ni envía correos."""

import base64
import json
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from empleofacil.domain.modelos import BorradorCreado, CartaPresentacion
from empleofacil.infrastructure.correo.mensaje import construir_correo_candidatura

PERMISOS_GMAIL = ["https://www.googleapis.com/auth/gmail.compose"]


class ErrorGmail(Exception):
    """Gmail rechazó la operación o las credenciales no son válidas."""


class ServicioBorradoresGmail:
    def __init__(self, cliente_gmail: Any) -> None:
        """cliente_gmail: recurso de googleapiclient para la API de Gmail v1."""
        self._cliente_gmail = cliente_gmail

    def crear_borrador(
        self, carta: CartaPresentacion, ruta_cv: Path, destinatario: str | None
    ) -> BorradorCreado:
        correo = construir_correo_candidatura(carta, ruta_cv, destinatario)
        contenido = base64.urlsafe_b64encode(correo.as_bytes()).decode("ascii")
        try:
            borrador = (
                self._cliente_gmail.users()
                .drafts()
                .create(userId="me", body={"message": {"raw": contenido}})
                .execute()
            )
        except HttpError as error:
            raise ErrorGmail(f"Gmail no ha podido crear el borrador: {error}") from error
        return BorradorCreado(identificador=borrador["id"], destinatario=destinatario)


def crear_cliente_gmail(token_json: str) -> Any:
    """Crea el cliente a partir del token generado por scripts/autorizar_gmail.py."""
    try:
        credenciales = Credentials.from_authorized_user_info(json.loads(token_json), PERMISOS_GMAIL)
    except (json.JSONDecodeError, ValueError) as error:
        raise ErrorGmail(
            "El token de Gmail no tiene el formato esperado: copia el contenido COMPLETO de "
            f"data/privado/token_gmail.json ({error})."
        ) from error
    if not credenciales.valid:
        if not (credenciales.expired and credenciales.refresh_token):
            raise ErrorGmail("El token de Gmail no es válido. Ejecuta scripts/autorizar_gmail.py.")
        credenciales.refresh(Request())
    return build("gmail", "v1", credentials=credenciales, cache_discovery=False)
