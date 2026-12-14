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

# EmpleoFácil: agente de candidaturas

Proyecto 1 de la asignatura de Modelos de Lenguaje.

**EmpleoFácil** es un portal de empleo español ficticio, centrado en perfiles junior y tecnológicos. Este repositorio contiene su **asistente de candidaturas**: un agente que busca ofertas de trabajo, elige el CV del candidato que mejor encaja con cada una, redacta una carta de presentación adaptada con información real del CV (RAG) y deja la candidatura como **borrador en Gmail** con el CV adjunto. El agente **nunca envía nada**: el candidato aprueba la carta antes de que se cree el borrador y es él quien decide enviarlo desde Gmail.

- Demo: Space de Hugging Face [`jesuscb123/empleo-facil`](https://huggingface.co/spaces/jesuscb123/empleo-facil) (protegido con contraseña).
- Diseño: documento de diseño v1.0 del proyecto (flujo, decisiones humanas y diagrama por capas).

## Índice

1. [Opción elegida y qué cumple del enunciado](#opción-elegida-y-qué-cumple-del-enunciado)
2. [Cómo funciona](#cómo-funciona)
3. [Arquitectura y estructura del proyecto](#arquitectura-y-estructura-del-proyecto)
4. [Instalación y puesta en marcha](#instalación-y-puesta-en-marcha)
5. [Variables de entorno](#variables-de-entorno)
6. [Uso](#uso)
7. [Despliegue en Hugging Face Spaces](#despliegue-en-hugging-face-spaces)
8. [Tests](#tests)
9. [Decisiones de diseño y limitaciones](#decisiones-de-diseño-y-limitaciones)

## Opción elegida y qué cumple del enunciado

El enunciado ofrecía dos opciones:

- **Opción A (elegida):** un agente para una empresa con RAG, una acción real, observabilidad con Langfuse e interfaz Gradio desplegada en un Space de Hugging Face.
- Opción B: bucles de agentes con DeepAgents. No se eligió, aunque el agente de la Opción A también está construido con DeepAgents.

| Requisito de la Opción A | Cómo se cumple |
| --- | --- |
| Empresa ficticia con un caso de uso real | EmpleoFácil, portal de empleo; el agente prepara candidaturas para sus usuarios. |
| **RAG** | Chroma + embeddings `intfloat/multilingual-e5-small` sobre los CV del candidato y la guía de estilo de cartas de EmpleoFácil (`data/conocimiento/`). El redactor solo puede usar datos recuperados del CV elegido. |
| **Agente** | DeepAgents: un orquestador con herramientas y dos subagentes (`redactor-cartas` y `verificador-cartas`). Modelo vía OpenRouter. |
| **Acción real** | Crea un borrador en Gmail (Gmail API, permiso `gmail.compose`) con la carta y el CV adjunto. Pasa siempre por aprobación humana (*human-in-the-loop*). |
| **Herramientas externas** | Ofertas de Adzuna (con catálogo de ejemplo de respaldo) y Hunter.io para encontrar el correo genérico de RR. HH. de la empresa. |
| **Observabilidad con Langfuse** | Una traza por turno, agrupadas por sesión, con llamadas al modelo, herramientas, subagentes y el juez de CV. Los datos personales se anonimizan antes de enviarse. |
| **Interfaz Gradio en un Space** | Interfaz con subida de hasta 3 CV, chat, tarjeta de aprobación y contraseña de acceso. Desplegada en `jesuscb123/empleo-facil`. |

Además del mínimo pedido:

- **Selector de CV con LLM:** con varios CV, un juez LLM puntúa cada uno frente a la oferta y explica su elección.
- **Control de gasto:** topes por sesión y totales, tokens por respuesta y pasos por turno.
- **Arquitectura por capas** con SOLID, inyección de dependencias y 27 ficheros de tests unitarios que no necesitan red ni claves.

## Cómo funciona

```mermaid
flowchart TD
    A[Candidato sube hasta 3 CV] --> B[Indexación RAG<br/>Chroma + e5-small]
    B --> C[Candidato pide ofertas<br/>p. ej. Python en Madrid]
    C --> D[buscar_ofertas<br/>Adzuna o catálogo de ejemplo]
    D --> E[Hunter.io busca el correo<br/>genérico de RR. HH.]
    E --> F[Orquestador puntúa el encaje<br/>y muestra la lista]
    F --> G{Candidato elige oferta}
    G --> H[elegir_cv<br/>juez LLM puntúa cada CV]
    H --> I[Subagente redactor-cartas<br/>RAG: CV elegido + guía de cartas]
    I --> J[Subagente verificador-cartas<br/>comprueba que no inventa datos]
    J --> K{Aprobación humana<br/>carta + CV + motivo}
    K -- Pedir cambios --> I
    K -- Cambiar CV --> I
    K -- Crear borrador --> L[crear_borrador_gmail<br/>borrador con CV adjunto]
    L --> M[El candidato revisa y envía desde Gmail]
    F -.-> N[(Langfuse<br/>trazas anonimizadas)]
    H -.-> N
    I -.-> N
    L -.-> N
```

Las tres decisiones las toma siempre el candidato: **a qué ofertas postular**, **aprobar o pedir cambios en la carta** (incluido cambiar de CV) y **enviar** el borrador desde Gmail.

### Herramientas del agente

| Herramienta | Qué hace |
| --- | --- |
| `buscar_ofertas` | Busca ofertas por palabras clave y ubicación, y añade el correo de contacto de la empresa. |
| `obtener_oferta` | Devuelve la oferta completa por su identificador. |
| `elegir_cv` | Elige el CV más adecuado para la oferta y registra la elección. |
| `recuperar_datos_candidato` | RAG sobre el CV elegido para esa oferta. |
| `consultar_guia_cartas` | RAG sobre la guía de estilo de cartas de EmpleoFácil. |
| `crear_borrador_gmail` | Crea el borrador. Interrumpe el agente hasta que el candidato aprueba o rechaza. |

## Arquitectura y estructura del proyecto

El código sigue una **arquitectura por capas**. Cada capa solo conoce las **interfaces** (puertos, definidos con `typing.Protocol`) de la capa inferior, nunca sus implementaciones. Por ejemplo, el agente sabe que existe "un repositorio de ofertas", pero no si detrás está Adzuna o el catálogo de ejemplo. Las implementaciones concretas solo se eligen en las raíces de composición (`arranque.py` y `sesiones.py`).

Dependencias entre capas:

- `presentation` (Gradio, terminal) depende de `application`.
- `application` (agente, casos de uso) depende de `domain`.
- `infrastructure` (OpenRouter, Chroma, Gmail...) implementa los puertos de `domain`.

```
app.py                 Punto de entrada del Space (Gradio).
src/empleofacil/
  domain/              Negocio puro, sin librerías externas.
  application/         Casos de uso y agente. Solo conoce puertos.
  infrastructure/      Implementaciones reales de los puertos.
  presentation/        Interfaz Gradio y chat de terminal.
  arranque.py          Raíz de composición (terminal y piezas comunes).
  sesiones.py          Raíz de composición del Space: una sesión aislada por visitante.
  config.py            Lectura y validación de variables de entorno.
data/
  conocimiento/        Guía de estilo de cartas (se indexa en el RAG).
  ofertas/             catalogo_ejemplo.json: 24 ofertas ficticias.
  privado/             CV, credenciales y token de Gmail. Fuera de Git.
scripts/               Utilidades de línea de comandos.
tests/                 Tests unitarios; tests/dobles.py tiene los sustitutos de piezas externas.
```

### `domain/` · el negocio

No depende de ninguna librería externa.

- `modelos.py`: entidades inmutables del dominio: `OfertaEmpleo`, `ContactoEmpresa`, `Documento`, `FragmentoConocimiento`, `CartaPresentacion`, `BorradorCreado`, `Curriculum`, `ValoracionCurriculum`, `EleccionCurriculum` y `MetodoEleccionCurriculum` (juez LLM, único CV o respaldo).
- `puertos.py`: interfaces que implementa la infraestructura: `RepositorioOfertas`, `BuscadorContactoEmpresa`, `CargadorDocumentos`, `Troceador`, `IndexadorFragmentos`, `RecuperadorConocimiento`, `GeneradorEmbeddings`, `ServicioBorradores` y `MedidorGasto`.
- `errores.py`: jerarquía de errores con nombre a partir de `ErrorEmpleoFacil`: `ErrorFuenteOfertas`, `ErrorBusquedaContacto`, `ErrorCreacionBorrador`, `CurriculumsNoValidosError`, `ErrorSeleccionCurriculum` y los errores de turno (`PresupuestoAgotadoError`, `DemasiadosPasosError`, `ModeloSinRespuestaError`, `LimitePeticionesError`), que la interfaz traduce a mensajes para el candidato.

### `application/` · casos de uso y agente

- `agente/fabrica.py`: monta el agente DeepAgents. `crear_agente_candidaturas` crea el orquestador con `interrupt_on` sobre `crear_borrador_gmail` (HITL); `crear_subagente_redactor` y `crear_subagente_verificador` definen los subagentes con solo las herramientas que necesitan; `aplicar_perfil_sin_archivos` quita las herramientas de archivos y el subagente genérico que DeepAgents añade por defecto.
- `agente/herramientas.py`: `HerramientasCandidaturas` expone `buscar_ofertas`, `obtener_oferta`, `recuperar_datos_candidato` y `consultar_guia_cartas` como herramientas LangChain.
- `agente/herramienta_curriculum.py` y `agente/herramienta_borrador.py`: herramientas `elegir_cv` y `crear_borrador_gmail`. El adjunto del borrador sale de la elección registrada, nunca de un argumento del modelo.
- `agente/instrucciones.py` y `agente/formato.py`: prompts del orquestador y subagentes, y formato de los textos que reciben.
- `agente/registro_ofertas.py`: `RegistroOfertas` recuerda las ofertas mostradas para que el agente las pida por identificador.
- `eleccion_curriculum.py`: `SelectorCurriculumConJuez` (juez LLM con respaldo al primer CV), `RegistroEleccionesCurriculum` y `ServicioEleccionCurriculum` (qué CV se eligió para cada oferta y cambio manual desde la interfaz).
- `curriculums.py`: `CurriculumsCandidato` aplica las reglas de los CV (máximo 3, formato válido).
- `contactos.py`: `ServicioContactoOfertas` y `elegir_correo_candidatura` priorizan buzones de RR. HH. (`rrhh@`, `empleo@`, `jobs@`...) frente a `info@` o `contacto@`.
- `indexacion.py`: `ServicioIndexacion` carga, trocea e indexa documentos usando solo puertos.
- `conversacion.py`: `ConversacionCandidatura` convierte el flujo del agente en eventos sencillos (`EventoMensaje`, `EventoRespuesta`, `EventoAprobacionPendiente`) para cualquier interfaz.
- `sesion.py`: `SesionCandidato` y el puerto `ProveedorSesiones`.
- `puertos.py`: interfaces de aplicación: `AgenteConversacional`, `Trazador`, `JuezCurriculums` y `SelectorCurriculum`.

### `infrastructure/` · implementaciones

| Carpeta | Clases principales | Implementa |
| --- | --- | --- |
| `llm/` | `crear_modelo_chat`, `traducir_error_openrouter`, `MedidorGastoOpenRouter` | Modelo vía OpenRouter y traducción de errores (timeout, 429) a errores del dominio. |
| `llm/presupuesto.py` | `ContadorCostePorLlamada`, `MedidorGastoConservador`, `GuardianPresupuesto` | Corta el agente antes de cada llamada si se supera el presupuesto. |
| `llm/juez_curriculums.py` | `JuezCurriculumsLLM` | Juez de CV con salida estructurada (Pydantic). |
| `rag/` | `AlmacenConocimientoChroma`, `GeneradorEmbeddingsE5` | Índice vectorial (en disco o en memoria por sesión) y embeddings e5. |
| `documentos/` | `CargadorDocumentosLocal`, `TroceadorTexto` | Lectura de PDF, .md y .txt, y troceado. |
| `ofertas/` | `RepositorioOfertasAdzuna`, `RepositorioOfertasCatalogo`, `RepositorioOfertasConRespaldo` | Adzuna, catálogo local y combinación con respaldo. |
| `contactos/` | `BuscadorContactoHunter`, `BuscadorContactoNulo` | Hunter.io o nada si no hay clave. |
| `correo/` | `ServicioBorradoresGmail`, `construir_correo_candidatura` | Borrador en Gmail con el CV adjunto. |
| `observabilidad/` | `TrazadorLangfuse`, `TrazadorNulo`, `AnonimizadorDatosPersonales` | Trazas en Langfuse con datos personales ocultos. |

### `presentation/` · interfaz

- `interfaz_gradio.py`: `InterfazCandidaturas` construye la página (subida de CV, chat, tarjeta de aprobación con selector de CV, pie con el enlace a la traza).
- `aprobacion.py`: `DatosBorrador` y las decisiones de aprobar, rechazar con comentarios o cambiar de CV.
- `chat_terminal.py`: `ChatTerminal`, la misma conversación en consola.
- `mensajes_error.py`, `progreso.py`, `segundo_plano.py`, `estilo.py`: mensajes de error para el candidato, progreso del agente en vivo, ejecución en segundo plano y tema visual.

### Principios aplicados

- **Inyección de dependencias por constructor:** ninguna clase crea sus dependencias. Por eso los tests usan dobles sin red ni claves.
- **Abierto/cerrado:** cambiar Adzuna por otra fuente, Gmail por otro correo o el juez de CV por otro criterio es añadir una clase que cumpla el puerto, sin tocar el agente.
- **Errores tipados:** los fallos técnicos se traducen a errores del dominio antes de llegar a la interfaz.
- **Validación en los bordes:** la configuración se valida al arrancar (`config.py`), no a mitad de una conversación.

## Instalación y puesta en marcha

Requisitos: Python 3.12 y Git.

**Windows (PowerShell):**

```powershell
git clone https://github.com/jesuscb123/empleofacil-agente.git
cd empleofacil-agente
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python scripts\probar_openrouter.py
```

Si PowerShell no deja activar el entorno porque la ejecución de scripts está deshabilitada, ejecuta una vez:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

**Linux / macOS (bash):**

```bash
git clone https://github.com/jesuscb123/empleofacil-agente.git
cd empleofacil-agente
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/probar_openrouter.py
```

`requirements.txt` instala PyTorch solo para CPU, así la instalación pesa mucho menos. La primera indexación descarga el modelo de embeddings (unos 470 MB).

### Autorizar Gmail (solo para crear borradores)

1. En Google Cloud, habilita la Gmail API, configura la pantalla de consentimiento (External, con tu cuenta como usuario de prueba) y crea un cliente OAuth de tipo **Desktop app**.
2. Guarda el JSON como `data/privado/credentials.json`.
3. Ejecuta el script de autorización y acepta el permiso:

```powershell
python scripts\autorizar_gmail.py
```

Se guarda `data/privado/token_gmail.json`. El permiso pedido es solo `gmail.compose`: puede crear borradores, no leer el correo.

## Variables de entorno

Se copian de `.env.example` a `.env` (que nunca se sube a Git). En el Space se configuran como secretos. Aquí solo van los nombres.

| Variable | Obligatoria | Para qué |
| --- | --- | --- |
| `OPENROUTER_API_KEY` | Sí | Clave de OpenRouter. |
| `OPENROUTER_MODEL` | Sí | Modelo del agente (`proveedor/modelo`). |
| `MODELO_SELECTOR_CV` | No | Modelo del juez de CV. Si está vacío, se usa `OPENROUTER_MODEL`. |
| `OPENROUTER_MAX_TOKENS` | No | Tokens máximos por respuesta (4000). |
| `PRESUPUESTO_SESION_USD` | No | Gasto máximo por sesión (0,50 $). |
| `PRESUPUESTO_TOTAL_USD` | No | Gasto máximo sumando todas las sesiones del Space (5 $). |
| `PASOS_MAXIMOS_AGENTE` | No | Pasos máximos del agente por turno (40). |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | No | Ofertas reales de Adzuna. Sin ellas, solo catálogo de ejemplo. |
| `HUNTER_API_KEY` | No | Correo genérico de RR. HH. de las empresas. |
| `GMAIL_TOKEN_JSON` | No | Contenido del token de Gmail (en el Space). En local se usa `data/privado/token_gmail.json`. |
| `CV_RUTA` | No | Chat de terminal: hasta 3 rutas de CV separadas por `;`. Por defecto, los PDF de `data/privado/`. |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | No | Trazas en Langfuse. Sin ellas no se traza. |
| `TRAZAS_PUBLICAS` | No | Marca las trazas como públicas para la entrega (`true`). |
| `DATOS_PRIVADOS_TRAZAS` | No | Textos extra que se ocultan en las trazas, separados por `;`. |
| `CLAVE_ACCESO` | No | Contraseña de la interfaz web. |

## Uso

**Interfaz web (local):**

```powershell
python app.py
```

Se abre en http://127.0.0.1:7860. Sube hasta 3 CV, pide ofertas en el chat ("busca ofertas de Python en Madrid"), elige una y revisa la carta en la tarjeta de aprobación: puedes cambiar el CV, pedir cambios o crear el borrador.

**Chat de terminal** (primero hay que indexar los CV de `data/privado/`):

```powershell
python scripts\indexar_conocimiento.py "experiencia con Python"
python scripts\chat_agente.py
python scripts\chat_agente.py --modelo anthropic/claude-sonnet-5.5
```

**Otros scripts:**

| Script | Qué hace |
| --- | --- |
| `probar_openrouter.py` | Comprueba la clave y el modelo de OpenRouter. |
| `indexar_conocimiento.py` | Indexa `data/privado/` y `data/conocimiento/` y muestra los 3 fragmentos más parecidos a una consulta. Reindexar no duplica. |
| `buscar_ofertas.py` | Prueba la búsqueda de ofertas, p. ej. `python scripts\buscar_ofertas.py "python" "Madrid"`. |
| `autorizar_gmail.py` | Genera el token de Gmail. |
| `chat_agente.py` | Chat completo con el agente en consola. |

## Despliegue en Hugging Face Spaces

El Space `jesuscb123/empleo-facil` usa la cabecera YAML de este README (SDK Gradio, Python 3.12, `app_file: app.py`). Para desplegar:

1. Crea un Space con SDK **Gradio** (hardware CPU gratuito es suficiente).
2. Sube el contenido del repositorio (sin `.env` ni `data/privado/`).
3. En **Settings > Variables and secrets**, añade como secretos las variables de la tabla anterior. Como mínimo `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` y `CLAVE_ACCESO`; para la acción real, `GMAIL_TOKEN_JSON`; para la observabilidad, las de Langfuse.

En el Space, cada visitante tiene una sesión aislada (`FabricaSesiones`): sus CV se indexan solo en memoria, separados de los de otros visitantes.

## Tests

```powershell
pytest
```

Hay 27 ficheros de tests unitarios (unos 165 tests) que cubren dominio, aplicación, infraestructura y presentación. No necesitan red ni claves: las piezas externas (modelo, Gmail, Adzuna, Hunter, Langfuse) se sustituyen por dobles de `tests/dobles.py` gracias a la inyección de dependencias.

## Decisiones de diseño y limitaciones

- **Nunca envía correos.** La acción es un borrador y el permiso de Gmail es solo `gmail.compose`. Antes de crearlo hay aprobación humana obligatoria.
- **RGPD.** Hunter solo se consulta para correos genéricos (`type=generic`), nunca de personas. Las trazas de Langfuse son públicas para la entrega, así que antes de enviarlas se ocultan correos, teléfonos, DNI/NIE y los textos de `DATOS_PRIVADOS_TRAZAS`. Los CV y credenciales nunca se suben a Git, y en el Space el índice de cada visitante vive solo en memoria.
- **El agente no puede inventar ni cambiar el CV.** El verificador revisa que la carta no inventa datos, y el adjunto sale de la elección registrada, no de lo que diga el modelo. Solo el candidato puede cambiar el CV.
- **Modelos gratuitos y error 429.** Los modelos `:free` de OpenRouter son lentos con un prompt largo y muchas herramientas, y devuelven a menudo 429 (demasiadas peticiones). Ese error se traduce a `LimitePeticionesError` y la interfaz avisa al candidato en vez de romperse. Para la demo se recomienda un modelo de pago barato con buen soporte de herramientas; el juez de CV sí puede ser gratuito (`MODELO_SELECTOR_CV`), porque si falla se usa el primer CV.
- **Control de gasto.** El gasto se mide sumando el coste que devuelve cada respuesta y con el uso de la clave en `/key` (que va con retraso), y se usa el mayor. Se comprueba antes de cada llamada, también las de los subagentes.
- **Adzuna aparcado para la demo.** Adzuna funciona, pero no publica correos y sus ofertas cambian; para una demo reproducible se usa el catálogo de 24 ofertas ficticias, con correos en dominios `.example` que no existen. Con Adzuna configurado, el catálogo solo se usa si Adzuna falla o no encuentra nada.
- **DeepAgents añade herramientas de archivos y un subagente genérico** que confunden al modelo en esta tarea. Se desactivan con un perfil propio (`aplicar_perfil_sin_archivos`).
- **Limitaciones:** el Space gratuito no tiene GPU, así que la primera indexación y las respuestas tardan unos segundos; un token de Gmail de una app en modo pruebas caduca cada 7 días y hay que regenerarlo; sin Hunter, los borradores de ofertas de Adzuna se crean sin destinatario y el agente da el enlace de la oferta.
