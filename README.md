# EmpleoFácil · Agente de candidaturas

Agente que busca ofertas de empleo, redacta una carta de presentación adaptada con el CV del candidato (RAG) y deja un borrador en Gmail con el CV adjunto. El candidato revisa y envía.

Diseño completo: documento de diseño v1.0 del proyecto.

## Estructura

```
src/empleofacil/
  domain/          Entidades y puertos (interfaces). Sin dependencias externas.
  application/     Casos de uso y agente (DeepAgents). Solo conoce los puertos.
  infrastructure/  Implementaciones: OpenRouter, Adzuna, Gmail, vector store, Langfuse.
  presentation/    Interfaz Gradio.
  config.py        Configuración desde variables de entorno.
scripts/           Utilidades (p. ej. probar la conexión con OpenRouter).
tests/             Tests unitarios.
```

## Puesta en marcha

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # y rellena tus claves
python scripts/probar_openrouter.py
pytest
```
