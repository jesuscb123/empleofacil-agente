"""Autoriza a EmpleoFácil a crear borradores en tu cuenta de Gmail de pruebas (solo una vez).

Necesita data/privado/credentials.json (cliente OAuth de tipo "Desktop app" de Google Cloud).
Abre el navegador para que aceptes el permiso y guarda el token en data/privado/token_gmail.json.
Uso: python scripts/autorizar_gmail.py
"""

import sys
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from empleofacil.config import NOMBRE_TOKEN_GMAIL
from empleofacil.infrastructure.correo.gmail import PERMISOS_GMAIL

CARPETA_PRIVADA = RAIZ / "data" / "privado"
RUTA_CREDENCIALES = CARPETA_PRIVADA / "credentials.json"


def main() -> int:
    if not RUTA_CREDENCIALES.exists():
        print(f"❌ No encuentro {RUTA_CREDENCIALES.relative_to(RAIZ)}. Descárgalo de Google Cloud (cliente OAuth de escritorio).")
        return 1

    flujo = InstalledAppFlow.from_client_secrets_file(str(RUTA_CREDENCIALES), PERMISOS_GMAIL)
    credenciales = flujo.run_local_server(port=0)

    ruta_token = CARPETA_PRIVADA / NOMBRE_TOKEN_GMAIL
    ruta_token.write_text(credenciales.to_json(), encoding="utf-8")
    print(f"✅ Token guardado en {ruta_token.relative_to(RAIZ)} (no se sube a GitHub).")
    print("   Para el Space de Hugging Face, copia su contenido en el secreto GMAIL_TOKEN_JSON.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
