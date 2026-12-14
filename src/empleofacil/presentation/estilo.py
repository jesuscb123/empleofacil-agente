"""Aspecto visual de la interfaz web: colores, tipografía y estilos CSS.

Está separado de interfaz_gradio.py para poder cambiar el diseño sin tocar el funcionamiento.
En Gradio 6 el tema y el CSS se pasan al arrancar la app (demo.launch), no al crear la página.
"""

import gradio as gr

CSS = """
/* --- Contenedor general ------------------------------------------------------- */
.gradio-container { max-width: 1280px !important; margin: 0 auto !important; }
footer { display: none !important; }

/* --- Cabecera con degradado --------------------------------------------------- */
.cabecera {
  background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 55%, #db2777 100%);
  border-radius: 20px;
  padding: 28px 32px;
  color: #ffffff;
  box-shadow: 0 12px 32px -12px rgba(79, 70, 229, 0.55);
  margin-bottom: 8px;
}
.cabecera h1 { color: #ffffff !important; font-size: 2rem; font-weight: 800; margin: 0 0 6px 0; }
.cabecera p { color: rgba(255, 255, 255, 0.9) !important; font-size: 1.05rem; margin: 0; }
.cabecera .etiqueta {
  display: inline-block;
  background: rgba(255, 255, 255, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.35);
  border-radius: 999px;
  padding: 2px 12px;
  font-size: 0.8rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  margin-bottom: 10px;
}
.cabecera .pasos { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px; }
.cabecera .paso {
  background: rgba(255, 255, 255, 0.14);
  border-radius: 12px;
  padding: 8px 14px;
  font-size: 0.92rem;
  backdrop-filter: blur(4px);
}

/* --- Tarjetas de la columna lateral ------------------------------------------- */
.tarjeta {
  border: 1px solid var(--border-color-primary) !important;
  border-radius: 16px !important;
  padding: 16px !important;
  background: var(--background-fill-primary) !important;
  box-shadow: 0 4px 16px -8px rgba(15, 23, 42, 0.15);
}
.tarjeta h3 { margin-top: 0 !important; font-size: 1.02rem !important; }
.tarjeta .block, .panel-aprobacion .block { background: transparent !important; border: none !important; box-shadow: none !important; }
.estado-cv { font-size: 0.92rem; }
.nota-privacidad { font-size: 0.85rem; opacity: 0.8; }

/* --- Chat ------------------------------------------------------------------------ */
.chat { border-radius: 16px !important; }
/* Las tablas de ofertas se ajustan al ancho del chat en vez de necesitar barra horizontal. */
.chat .message, .chat .bot, .chat .message-content { max-width: 100% !important; }
.chat table {
  width: 100% !important;
  table-layout: auto !important;
  font-size: 0.84rem;
  line-height: 1.35;
}
.chat .table-wrap, .chat .md { overflow-x: visible !important; }
.chat th, .chat td {
  padding: 6px 8px !important;
  white-space: normal !important;
  word-break: normal !important;
  overflow-wrap: break-word !important;
  vertical-align: top;
}
/* Los correos y enlaces largos se pueden partir por cualquier letra; las palabras normales no. */
.chat td a, .chat td code { overflow-wrap: anywhere !important; word-break: break-all !important; }
.caja-mensaje textarea { border-radius: 12px !important; font-size: 1rem !important; }
.boton-enviar { border-radius: 12px !important; min-height: 44px; }

/* --- Panel para aprobar la carta ------------------------------------------------- */
.panel-aprobacion {
  border: 2px solid #7c3aed !important;
  border-radius: 16px !important;
  padding: 18px !important;
  background: linear-gradient(180deg, rgba(124, 58, 237, 0.07), transparent) !important;
}
.panel-aprobacion .borrador-carta {
  background: var(--background-fill-primary) !important;
  border-radius: 12px !important;
  padding: 14px 18px !important;
  border: 1px solid var(--border-color-primary) !important;
}
.panel-aprobacion .titulo-panel h3 { color: #7c3aed !important; margin: 0 0 4px 0 !important; }

/* --- Barra inferior con el gasto y la traza ------------------------------------------ */
.pie { font-size: 0.88rem; opacity: 0.85; text-align: right; }
"""


def crear_tema() -> gr.themes.Base:
    """Tema claro y moderno con tonos índigo y violeta."""
    return gr.themes.Soft(
        primary_hue="indigo",
        secondary_hue="violet",
        neutral_hue="slate",
        radius_size="lg",
        font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui", "sans-serif"],
    )


def opciones_de_aspecto() -> dict:
    """Argumentos de aspecto para demo.launch(...)."""
    return {"theme": crear_tema(), "css": CSS}
