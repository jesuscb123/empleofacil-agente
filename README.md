---
title: EmpleoFácil · Asistente de candidaturas
emoji: 💼
colorFrom: blue
colorTo: green
sdk: gradio
sdk_version: 6.33.0
python_version: "3.12"
app_file: app.py
pinned: false
short_description: Agente que busca ofertas y prepara borradores de candidatura
---

# EmpleoFácil · Agente de candidaturas

Agente que busca ofertas de empleo, redacta una carta de presentación adaptada con el CV del candidato (RAG) y deja un borrador en Gmail con el CV adjunto. El candidato revisa y envía.

Diseño completo: documento de diseño v1.0 del proyecto.

## Estructura

El código está dividido en capas. Cada capa solo habla con la de debajo **a través de interfaces**
(los "puertos"), nunca con una implementación concreta. Por ejemplo, el agente sabe que existe
"un repositorio de ofertas", pero no sabe si detrás está Adzuna o el catálogo de ejemplo.

```
src/empleofacil/
  domain/          Lo que es el negocio, sin librerías externas.
    modelos.py       Ofertas, cartas, contactos, fragmentos del CV...
    puertos.py       Interfaces: RepositorioOfertas, ServicioBorradores, MedidorGasto...
    errores.py       Errores propios (fuente de ofertas caída, presupuesto agotado...).
  application/     Casos de uso. Solo conoce los puertos del dominio.
    agente/          Agente DeepAgents: herramientas, formato de textos e instrucciones.
    conversacion.py  Convierte lo que hace el agente en eventos sencillos para la interfaz.
    sesion.py        Qué es una sesión de candidato y quién la crea (interfaz ProveedorSesiones).
    puertos.py       Interfaces ligadas al agente: AgenteConversacional y Trazador.
  infrastructure/  Implementaciones reales: OpenRouter, Adzuna, Hunter, Gmail, Chroma, Langfuse.
  presentation/    Interfaz Gradio y chat de terminal. Solo muestran y recogen datos.
  arranque.py      Raíz de composición: único sitio donde se eligen las implementaciones.
  sesiones.py      Raíz de composición del Space: una sesión aislada por visitante.
  config.py        Configuración desde variables de entorno (se valida al arrancar).
scripts/           Utilidades: indexar el CV, buscar ofertas, chat de terminal...
tests/             Tests unitarios. tests/dobles.py tiene los sustitutos de las piezas externas.
```

Reglas que sigue el código:

- **Inyección de dependencias**: cada clase recibe por el constructor lo que necesita; nadie crea
  sus propias dependencias. Por eso los tests pueden pasar sustitutos sin red ni claves.
- **Errores con nombre**: los fallos técnicos (p. ej. que OpenRouter tarde demasiado) se traducen
  a errores del dominio (`ModeloSinRespuestaError`) antes de llegar a la interfaz.
- **Validación en los bordes**: la configuración se comprueba al arrancar, no a mitad de una conversación.

## Puesta en marcha

Después de copiar `.env.example` a `.env`, abre `.env` y rellena tus claves.

**Linux / macOS (bash):**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/probar_openrouter.py
pytest            # tests unitarios: no necesitan red ni claves
```

**Windows (cmd):**

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python scripts\probar_openrouter.py
pytest
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python scripts\probar_openrouter.py
pytest
```

Si PowerShell no deja activar el entorno porque la ejecución de scripts está deshabilitada, ejecuta una vez
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Base de conocimiento (RAG)

- `data/privado/`: CV y proyectos del candidato (PDF, .md o .txt). **No se sube a GitHub.**
- `data/conocimiento/`: documentación de EmpleoFácil, como la guía de estilo de cartas.

```bash
python scripts/indexar_conocimiento.py "experiencia con Python"
```

Indexa ambas carpetas en `data/indice/` (Chroma, también fuera de Git) con embeddings `intfloat/multilingual-e5-small` y muestra los 3 fragmentos más parecidos a la consulta. La primera vez descarga el modelo (~470 MB). Reindexar no duplica fragmentos.

## Ofertas de empleo

- `data/ofertas/catalogo_ejemplo.json`: ofertas ficticias de EmpleoFácil con correo de contacto (dominios `.example`, que no existen) para la demo del borrador en Gmail.
- Adzuna (opcional): ofertas reales de España. Rellena `ADZUNA_APP_ID` y `ADZUNA_APP_KEY` en `.env`. Con Adzuna configurado, el catálogo de ejemplo solo se usa si Adzuna falla o no encuentra nada.
- Hunter.io (opcional): Adzuna no publica correos, así que, al listar las ofertas, se busca el buzón genérico de la empresa por su nombre (`HUNTER_API_KEY` en `.env`). Solo se piden correos genéricos (`type=generic`), nunca de personas (RGPD), con preferencia por RR. HH. (`rrhh@`, `empleo@`, `jobs@`, `careers@`...) y, si no hay, `info@` o `contacto@`. Se hace una consulta por empresa y se recuerda. Sin clave, o si no encuentra nada, el borrador se crea sin destinatario y el agente da el enlace de la oferta.

```bash
python scripts/buscar_ofertas.py "python" "Madrid"
```

## Agente (DeepAgents)

- Orquestador: busca ofertas, puntúa el encaje con el CV y pregunta a qué ofertas postular.
- Subagente `redactor-cartas`: redacta la carta de una oferta siguiendo la guía de EmpleoFácil.
- Subagente `verificador-cartas`: comprueba que la carta no inventa datos del candidato.
- `src/empleofacil/arranque.py` es la raíz de composición: el único sitio donde se eligen implementaciones concretas.

Prueba en terminal (requiere haber indexado antes el CV):

```bash
python scripts/chat_agente.py
python scripts/chat_agente.py --modelo anthropic/claude-sonnet-5.5   # comparar otro modelo
```

### Límites de gasto

Configurables en `.env` (ver `.env.example`):

- `PRESUPUESTO_SESION_USD` (0,50 $ por defecto): antes de **cada** llamada al modelo, incluidas las de los subagentes, se corta la sesión si se ha superado. El gasto se mide de dos formas y se usa la mayor: sumando el coste que OpenRouter devuelve en cada respuesta (inmediato) y con el uso de la clave en `/key` (que puede ir con retraso e incluye a otros usuarios de la misma clave).
- `OPENROUTER_MAX_TOKENS` (4000): tokens máximos por respuesta (incluye el razonamiento interno de algunos modelos).
- `PASOS_MAXIMOS_AGENTE` (40): pasos máximos del agente por turno.

## Borrador en Gmail (acción autónoma)

El agente crea la candidatura como **borrador** en Gmail (carta + CV adjunto). Nunca envía: el permiso que pide es solo `gmail.compose`. Antes de crearlo, el candidato ve la carta y la aprueba o la rechaza con comentarios (*human-in-the-loop* de DeepAgents).

1. En Google Cloud: habilita la Gmail API, configura la pantalla de consentimiento (External, con tu cuenta de pruebas como test user) y crea un cliente OAuth de tipo **Desktop app**.
2. Guarda el JSON como `data/privado/credentials.json`.
3. Ejecuta `python scripts/autorizar_gmail.py` y acepta el permiso. Se guarda `data/privado/token_gmail.json`.
4. El CV adjunto es el primer PDF de `data/privado/` (o el de `CV_RUTA` en `.env`).

En el Space de Hugging Face, el token se pasa como secreto `GMAIL_TOKEN_JSON`.

## Trazas en Langfuse

Cada turno del chat genera una traza en Langfuse (agrupadas por sesión) con las llamadas al modelo, las herramientas y los subagentes. Las trazas se marcan como **públicas** para la entrega, por eso antes de enviarlas se anonimizan:

- Siempre: correos (`[EMAIL]`), teléfonos (`[TELEFONO]`) y DNI/NIE (`[DNI]`).
- Lo que indiques en `DATOS_PRIVADOS_TRAZAS` (por ejemplo, tu nombre completo y tu dirección), sin importar tildes, mayúsculas o si aparecen como `Nombre_Apellido` en un nombre de archivo → `[DATO_PRIVADO]`.

El chat muestra el enlace a la traza de cada turno.

## Interfaz web y Space de Hugging Face

`python app.py` abre la interfaz Gradio en local (http://127.0.0.1:7860). Cada visitante sube su CV, que se indexa solo en memoria para su sesión, y conversa con el agente. Antes de crear el borrador, la carta aparece con los botones **Crear borrador** y **Pedir cambios**.

### Secretos del Space (Settings → Variables and secrets)

| Secreto | Para qué |
| --- | --- |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Modelo de lenguaje |
| `CLAVE_ACCESO` | Contraseña de la demo (cualquier usuario) |
| `PRESUPUESTO_TOTAL_USD` | Tope de gasto sumando todas las sesiones (5 $ por defecto) |
| `PRESUPUESTO_SESION_USD` | Tope por sesión (0,50 $ por defecto) |
| `GMAIL_TOKEN_JSON` | Contenido de `data/privado/token_gmail.json` |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `DATOS_PRIVADOS_TRAZAS` | Trazas anonimizadas |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | Opcional: ofertas reales |
| `HUNTER_API_KEY` | Opcional: correo de RR. HH. de las empresas de Adzuna |
