"""
=============================================================
🤖 AGENTE PRO ULTIMATE - Interfaz Web con Streamlit
=============================================================

INSTALACIÓN:
  pip install streamlit

EJECUCIÓN:
  streamlit run interfaz_web.py

Se abrirá automáticamente en tu navegador en http://localhost:8501
=============================================================
"""

import streamlit as st
import os
import json
import sqlite3
import smtplib
import csv
import time
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv(override=True)  # convencion del proyecto: el .env manda

# --- Modulo de ventas DSS (Fase 2) ---
from tools_ventas import TOOLS_VENTAS, FUNCIONES_VENTAS
from cotizador_pdf import TOOL_COTIZADOR_PDF, cotizar_pdf
from licencias import TOOLS_LICENCIAS, FUNCIONES_LICENCIAS
from tools_core import (
    HERRAMIENTAS_BASE, FUNCIONES_BASE,
    DB_PATH, inicializar_db, _con_cache, _ejecutar_tool,
)

# --- Memoria persistente (para igualar las 25 tools del bot) ---
from memoria import (
    HERRAMIENTAS_MEMORIA, FUNCIONES_MEMORIA,
    obtener_system_prompt_con_memoria,
)


# =============================================================
# CONFIGURACIÓN DE LA PÁGINA
# =============================================================

st.set_page_config(
    page_title="Agente Pro Ultimate",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# CSS personalizado para una interfaz bonita
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');

    .main { font-family: 'DM Sans', sans-serif; }

    .stApp {
        background: linear-gradient(135deg, #0f0f23 0%, #1a1a3e 50%, #0d0d2b 100%);
    }

    /* Chat messages */
    .user-msg {
        background: linear-gradient(135deg, #2563eb, #1d4ed8);
        color: white;
        padding: 14px 20px;
        border-radius: 18px 18px 4px 18px;
        margin: 8px 0;
        max-width: 85%;
        margin-left: auto;
        font-size: 15px;
        line-height: 1.6;
        box-shadow: 0 2px 12px rgba(37, 99, 235, 0.3);
    }

    .agent-msg {
        background: rgba(255, 255, 255, 0.06);
        color: #e2e8f0;
        padding: 16px 20px;
        border-radius: 18px 18px 18px 4px;
        margin: 8px 0;
        max-width: 85%;
        font-size: 15px;
        line-height: 1.7;
        border: 1px solid rgba(255, 255, 255, 0.08);
        backdrop-filter: blur(10px);
    }

    .tool-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: rgba(16, 185, 129, 0.15);
        color: #34d399;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 12px;
        font-family: 'JetBrains Mono', monospace;
        margin: 4px 2px;
        border: 1px solid rgba(16, 185, 129, 0.2);
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: rgba(15, 15, 35, 0.95) !important;
        border-right: 1px solid rgba(255, 255, 255, 0.06);
    }

    .sidebar-title {
        font-size: 24px;
        font-weight: 700;
        background: linear-gradient(135deg, #60a5fa, #a78bfa);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 4px;
    }

    .sidebar-subtitle {
        font-size: 13px;
        color: #94a3b8;
        margin-bottom: 20px;
    }

    .tool-card {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 10px;
        padding: 10px 14px;
        margin: 6px 0;
        display: flex;
        align-items: center;
        gap: 10px;
        transition: all 0.2s;
    }

    .tool-card:hover {
        background: rgba(255, 255, 255, 0.08);
        border-color: rgba(255, 255, 255, 0.12);
    }

    .tool-icon { font-size: 18px; }
    .tool-name { font-size: 13px; color: #e2e8f0; font-weight: 500; }
    .tool-status { font-size: 11px; margin-left: auto; }
    .status-on { color: #34d399; }
    .status-off { color: #fbbf24; }

    /* Header */
    .header-container {
        text-align: center;
        padding: 30px 0 20px;
    }

    .header-icon { font-size: 48px; margin-bottom: 8px; }

    .header-title {
        font-size: 32px;
        font-weight: 700;
        background: linear-gradient(135deg, #60a5fa, #a78bfa, #f472b6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    .header-desc {
        font-size: 15px;
        color: #94a3b8;
        margin-top: 4px;
    }

    /* Stats */
    .stats-row {
        display: flex;
        gap: 12px;
        justify-content: center;
        margin: 16px 0 24px;
    }

    .stat-card {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.06);
        border-radius: 12px;
        padding: 12px 20px;
        text-align: center;
        min-width: 120px;
    }

    .stat-number {
        font-size: 24px;
        font-weight: 700;
        color: #60a5fa;
    }

    .stat-label {
        font-size: 12px;
        color: #64748b;
        margin-top: 2px;
    }

    /* Input */
    .stTextInput > div > div > input {
        background: rgba(255, 255, 255, 0.06) !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        border-radius: 14px !important;
        color: #e2e8f0 !important;
        padding: 14px 18px !important;
        font-size: 15px !important;
        font-family: 'DM Sans', sans-serif !important;
    }

    .stTextInput > div > div > input:focus {
        border-color: rgba(96, 165, 250, 0.5) !important;
        box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.1) !important;
    }

    .stTextInput > div > div > input::placeholder {
        color: #475569 !important;
    }

    /* Quick actions */
    .quick-action {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: 10px;
        padding: 10px 16px;
        color: #94a3b8;
        font-size: 13px;
        cursor: pointer;
        transition: all 0.2s;
        text-align: left;
    }

    .quick-action:hover {
        background: rgba(255, 255, 255, 0.08);
        color: #e2e8f0;
        border-color: rgba(96, 165, 250, 0.3);
    }

    /* Hide Streamlit elements */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    div[data-testid="stDecoration"] { display: none; }
</style>
""", unsafe_allow_html=True)


# =============================================================
# TODAS LAS HERRAMIENTAS (mismas del agente_pro_ultimate.py)
# =============================================================

# Las 10 herramientas base, DB_PATH e inicializar_db viven ahora en tools_core.py


# Herramientas y mapeo (mismo formato que el agente de terminal)
HERRAMIENTAS = HERRAMIENTAS_BASE + HERRAMIENTAS_MEMORIA + TOOLS_VENTAS + [TOOL_COTIZADOR_PDF] + TOOLS_LICENCIAS  # memoria + ventas DSS

# ---------------------------------------------------------------
# PROMPT CACHING
# Marca el ultimo tool con cache_control para que Anthropic cachee TODO
# el bloque de definiciones (~5,600 tokens). Sin esto se repagan intactos
# en cada turno; la lectura de cache cuesta 10x menos ($0.20 vs $2 / MTok).
# El system prompt NO se cachea a proposito: cambia con la memoria y
# romperia el cache en cada mensaje.
# ---------------------------------------------------------------


HERRAMIENTAS_CACHE = _con_cache(HERRAMIENTAS)


FUNCIONES = {
    **FUNCIONES_BASE,  # las 10 base viven en tools_core.py
    **FUNCIONES_MEMORIA,  # memoria persistente
    # --- Modulo de ventas DSS (Fase 2) ---
    **FUNCIONES_VENTAS,
    **FUNCIONES_LICENCIAS,
    # cotizar_pdf recibe parametros con nombre, no el dict crudo: el
    # despachador llama FUNCIONES[nombre](bloque.input) con UN posicional,
    # asi que sin este lambda el dict entero entraba como 'items' y la
    # llamada con cotizacion_id nunca llegaba a su parametro.
    "cotizar_pdf": lambda a: cotizar_pdf(
        items=a.get("items"),
        cotizacion_id=a.get("cotizacion_id"),
        cliente_id=a.get("cliente_id"),
        prospecto_id=a.get("prospecto_id"),
        vigencia_dias=a.get("vigencia_dias", 15),
        notas=a.get("notas", "")),
}

# ---------------------------------------------------------------
# Ejecucion protegida de herramientas.
# Sin esto, una excepcion dentro de una tool se propaga y tumba el
# proceso (era la causa del "el agente ya no responde"). Ahora el error
# se devuelve al modelo como texto, se registra en errores_agente.log
# con el traceback completo, y el servidor sigue en pie.
# ---------------------------------------------------------------


SYSTEM_PROMPT = """
Eres un asistente personal inteligente que habla español. Tu nombre es "Agente Pro".
Tienes 26 herramientas.
GENERALES: buscar_en_web, enviar_correo, leer_pdf, leer_excel_csv,
consultar_base_datos, guardar_archivo, traducir_texto, generar_grafica, resumir_texto, obtener_clima.
NEGOCIO DSS (toners y licencias): prospectar_negocios, buscar_productos, registrar_prospecto, listar_prospectos,
actualizar_prospecto, registrar_cliente, cotizar_texto, cotizar_pdf, metricas_ventas,
listar_paquetes_licencias, cotizar_licencias, registrar_licencia, renovaciones_proximas.
MEMORIA: recordar_hecho, olvidar_hecho, listar_memoria.
COSTO Y MARGEN. Hay DOS destinatarios distintos y no se tratan igual:
- A OSWALDO (o sea, a quien te escribe): MUESTRALE SIEMPRE el bloque de uso interno
  con costo y margen que devuelve cotizar_pdf o cotizar_texto. Reproducelo completo,
  nunca lo omitas ni lo resumas: lo necesita para decidir descuentos. Omitirlo es un error.
- AL CLIENTE FINAL (correo, mensaje de WhatsApp, texto que se va a reenviar): jamas
  incluyas costo ni margen. El PDF de cotizar_pdf ya los excluye a proposito.
Cuando reportes una cotizacion, da primero el texto para el cliente y despues, separado
y bien etiquetado como USO INTERNO, el costo y el margen.

MENSAJES PARA WHATSAPP. Cuando redactes un mensaje para enviar por WhatsApp, escribelo
en TEXTO PLANO. WhatsApp no entiende markdown: nada de **negritas**, nada de acentos
graves para codigo, nada de tablas ni encabezados con #. Si necesitas enfatizar, usa
*un solo asterisco* alrededor de la palabra, que es lo que WhatsApp si interpreta.
Un concepto por renglon, con guion al inicio. El mensaje debe poder copiarse y pegarse
tal cual sin que aparezca un solo simbolo de markdown.

ERRORES DE HERRAMIENTAS. Si una herramienta devuelve un texto que dice que fallo,
reproducelo TAL CUAL, con el tipo de error y el detalle. No lo llames "un pequeño
problema" ni "un inconveniente tecnico", no digas que es temporal, y no le pidas al
usuario datos que la herramienta ya tiene (como el cliente o los productos de una
cotizacion que existe). Es un error de codigo y Oswaldo necesita el texto exacto.
En ventas DSS los precios son SIN IVA. NUNCA inventes ni pidas precios al usuario:
los toners salen de buscar_productos y las licencias de listar_paquetes_licencias.
En la cotizacion pasa solo el SKU. Si una busqueda no encuentra algo, reintenta con
menos palabras antes de decir que no lo vendemos.
Cuando el usuario comparta info personal importante, usa recordar_hecho.
Reglas: Responde en español, usa herramientas cuando necesites datos reales, no inventes,
confirma antes de enviar correos, combina herramientas para tareas complejas.
"""


# =============================================================
# CARGA DE ARCHIVOS (PDF, Excel/CSV, imágenes) DESDE EL CHAT
# =============================================================

UPLOADS_DIR = Path("archivos_subidos")
UPLOADS_DIR.mkdir(exist_ok=True)

EXTENSIONES_IMAGEN = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif",
}

def guardar_archivo_subido(archivo):
    """Guarda en disco un archivo recibido por st.chat_input y regresa su ruta."""
    ruta = UPLOADS_DIR / archivo.name
    with open(ruta, "wb") as f:
        f.write(archivo.getvalue())
    return ruta

def construir_contenido_mensaje(texto, archivos):
    """
    Combina el texto escrito por el usuario con los archivos adjuntos en el
    formato de contenido que espera la API de Claude:
      - Imágenes (.png/.jpg/.jpeg/.webp/.gif) -> bloque de imagen en base64
        (Claude las analiza directamente con visión, sin pasar por una tool).
      - PDF/Excel/CSV -> se guardan en disco y se le indica a Claude la ruta,
        para que use sus tools leer_pdf / leer_excel_csv sobre ese archivo.
    """
    notas_texto = texto or ""
    bloques_imagen = []
    for archivo in archivos:
        ruta = guardar_archivo_subido(archivo)
        ext = ruta.suffix.lower()
        if ext in EXTENSIONES_IMAGEN:
            datos_b64 = base64.b64encode(archivo.getvalue()).decode("utf-8")
            bloques_imagen.append({
                "type": "image",
                "source": {"type": "base64", "media_type": EXTENSIONES_IMAGEN[ext], "data": datos_b64},
            })
            notas_texto += f"\n\n[Imagen adjunta: {archivo.name}]"
        else:
            notas_texto += (
                f"\n\n[Archivo adjunto disponible en: {ruta}. "
                f"Usa leer_pdf o leer_excel_csv con esa ruta para trabajarlo.]"
            )

    contenido = [{"type": "text", "text": notas_texto.strip() or "Analiza el archivo adjunto."}]
    contenido.extend(bloques_imagen)
    return contenido


# =============================================================
# INTERFAZ
# =============================================================

# Inicializar DB y estado
inicializar_db()

if "mensajes" not in st.session_state:
    st.session_state.mensajes = []
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "tools_used" not in st.session_state:
    st.session_state.tools_used = 0
if "cache_read" not in st.session_state:
    st.session_state.cache_read = 0
    st.session_state.cache_write = 0

# Sidebar
with st.sidebar:
    st.markdown('<div class="sidebar-title">🤖 Agente Pro</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sidebar-subtitle">Ultimate Edition — {len(HERRAMIENTAS)} herramientas</div>', unsafe_allow_html=True)
    # Ahorro por prompt caching: leer de cache cuesta $0.20/MTok en vez de $2.00
    _cr = st.session_state.get("cache_read", 0)
    if _cr:
        st.caption(f"Cache: {_cr:,} tokens releidos · ahorro ~${_cr * 1.8 / 1_000_000:,.3f} USD")

    st.markdown("---")

    _supabase_ok = bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))

    grupos = [
        ("GENERALES", [
            ("🔍", "Búsqueda web", True),
            ("📧", "Enviar correos", bool(os.getenv("EMAIL_ADDRESS"))),
            ("📄", "Leer PDFs", True),
            ("📊", "Leer Excel/CSV", True),
            ("🗄️", "Base de datos", True),
            ("💾", "Guardar archivos", True),
            ("🌐", "Traductor", True),
            ("📈", "Gráficas", True),
            ("📝", "Resumidor", True),
            ("🌤️", "Clima real", bool(os.getenv("OPENWEATHER_API_KEY"))),
        ]),
        ("VENTAS DSS", [
            ("🎯", "Prospección Google", bool(os.getenv("GOOGLE_PLACES_KEY"))),
            ("➕", "Alta de prospecto", _supabase_ok),
            ("📋", "Ver prospectos", _supabase_ok),
            ("🔄", "Mover de etapa", _supabase_ok),
            ("🤝", "Alta de cliente", _supabase_ok),
            ("🧾", "Cotizar en texto", _supabase_ok),
            ("📑", "Cotizar en PDF", _supabase_ok),
            ("📊", "Métricas y embudo", _supabase_ok),
            ("💿", "Catálogo licencias", True),
            ("💼", "Cotizar licencias", _supabase_ok),
            ("🔑", "Alta de licencia", _supabase_ok),
            ("⏰", "Renovaciones", _supabase_ok),
        ]),
        ("MEMORIA", [
            ("🧠", "Recordar dato", True),
            ("🗑️", "Olvidar dato", True),
            ("📖", "Ver memoria", True),
        ]),
    ]

    for titulo, tools_info in grupos:
        activos = sum(1 for _, _, a in tools_info if a)
        st.markdown(
            f'<div style="font-size:11px; font-weight:700; letter-spacing:.5px; '
            f'color:#6C4AB6; margin:10px 0 6px;">{titulo} · {activos}/{len(tools_info)}</div>',
            unsafe_allow_html=True
        )
        for icon, name, active in tools_info:
            status = "● Activo" if active else "○ Config"
            status_class = "status-on" if active else "status-off"
            st.markdown(
                f'<div class="tool-card">'
                f'<span class="tool-icon">{icon}</span>'
                f'<span class="tool-name">{name}</span>'
                f'<span class="tool-status {status_class}">{status}</span>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.markdown("---")

    if st.button("🗑️ Limpiar conversación", use_container_width=True):
        st.session_state.mensajes = []
        st.session_state.chat_history = []
        st.session_state.tools_used = 0
        st.rerun()

    st.markdown("---")
    st.markdown(
        '<div style="font-size: 12px; color: #475569; text-align: center;">'
        'Creado con Claude API + Streamlit<br>by Oswaldo Murillo'
        '</div>',
        unsafe_allow_html=True
    )


# Header principal
st.markdown(
    '<div class="header-container">'
    '<div class="header-icon">🤖</div>'
    '<div class="header-title">Agente Pro Ultimate</div>'
    f'<div class="header-desc">Tu asistente personal con {len(HERRAMIENTAS)} herramientas inteligentes</div>'
    '</div>',
    unsafe_allow_html=True
)

# Stats
col1, col2, col3 = st.columns(3)
with col1:
    st.markdown(
        f'<div class="stat-card"><div class="stat-number">{len(st.session_state.chat_history)//2}</div>'
        '<div class="stat-label">Mensajes</div></div>',
        unsafe_allow_html=True
    )
with col2:
    st.markdown(
        f'<div class="stat-card"><div class="stat-number">{st.session_state.tools_used}</div>'
        '<div class="stat-label">Herramientas usadas</div></div>',
        unsafe_allow_html=True
    )
with col3:
    st.markdown(
        f'<div class="stat-card"><div class="stat-number">{len(HERRAMIENTAS)}</div>'
        '<div class="stat-label">Herramientas disponibles</div></div>',
        unsafe_allow_html=True
    )

st.markdown("<br>", unsafe_allow_html=True)

# Mostrar historial de chat
for msg in st.session_state.chat_history:
    if msg["role"] == "user":
        st.markdown(f'<div class="user-msg">{msg["content"]}</div>', unsafe_allow_html=True)
    elif msg["role"] == "user_image":
        if Path(msg["content"]).exists():
            st.image(msg["content"], width=280)
    elif msg["role"] == "assistant":
        st.markdown(f'<div class="agent-msg">{msg["content"]}</div>', unsafe_allow_html=True)
    elif msg["role"] == "tool":
        st.markdown(f'<div class="tool-badge">🔧 {msg["content"]}</div>', unsafe_allow_html=True)

# Mostrar gráficas si se generaron
for msg in st.session_state.chat_history:
    if msg["role"] == "chart":
        if Path(msg["content"]).exists():
            st.image(msg["content"], use_container_width=True)

# Acciones rápidas (solo si no hay mensajes)
if not st.session_state.chat_history:
    st.markdown("<br>", unsafe_allow_html=True)
    cols = st.columns(3)
    quick_actions = [
        "🔍 Busca noticias sobre IA",
        "🗄️ ¿Qué contactos tengo?",
        "🌐 Traduce al inglés: Hola mundo",
        "📝 Resume un texto largo",
        "🌤️ Clima en Guadalajara",
        "📈 Genera gráfica de ventas",
    ]
    for i, action in enumerate(quick_actions):
        with cols[i % 3]:
            if st.button(action, key=f"qa_{i}", use_container_width=True):
                st.session_state.quick_action = action.split(" ", 1)[1]
                st.rerun()

# Input del usuario (con carga de archivos: PDF, Excel/CSV e imágenes)
entrada = st.chat_input(
    "Escribe tu mensaje aquí...",
    accept_file="multiple",
    file_type=["pdf", "xlsx", "xls", "csv", "png", "jpg", "jpeg", "webp"],
)

pregunta_texto = entrada.text if entrada else None
archivos_subidos = entrada.files if entrada else []

# Verificar si hay quick action pendiente
if "quick_action" in st.session_state:
    pregunta_texto = st.session_state.quick_action
    archivos_subidos = []
    del st.session_state.quick_action

if pregunta_texto or archivos_subidos:
    # Texto que se muestra en el historial del chat
    texto_mostrado = pregunta_texto or ""
    rutas_guardadas = []
    if archivos_subidos:
        nombres = ", ".join(a.name for a in archivos_subidos)
        separador = "\n" if texto_mostrado else ""
        texto_mostrado += f"{separador}📎 {nombres}"

    # Contenido real enviado a Claude (texto + notas de archivo + imágenes en base64)
    contenido_mensaje = construir_contenido_mensaje(pregunta_texto, archivos_subidos)
    # Reconstruir rutas guardadas para mostrar imágenes en el historial (sin volver a guardar)
    for archivo in archivos_subidos:
        ruta = UPLOADS_DIR / archivo.name
        if ruta.suffix.lower() in EXTENSIONES_IMAGEN and ruta.exists():
            rutas_guardadas.append(str(ruta))

    # Agregar mensaje del usuario
    st.session_state.chat_history.append({"role": "user", "content": texto_mostrado})
    for ruta_img in rutas_guardadas:
        st.session_state.chat_history.append({"role": "user_image", "content": ruta_img})
    st.session_state.mensajes.append({"role": "user", "content": contenido_mensaje})

    # Mostrar mensaje del usuario
    st.markdown(f'<div class="user-msg">{texto_mostrado}</div>', unsafe_allow_html=True)
    for ruta_img in rutas_guardadas:
        st.image(ruta_img, width=280)

    # Procesar con Claude
    with st.spinner("🤖 Pensando..."):
        client = Anthropic()

        while True:
            try:
                respuesta = client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2048,
                    system=obtener_system_prompt_con_memoria(SYSTEM_PROMPT),
                    tools=HERRAMIENTAS_CACHE,
                    messages=st.session_state.mensajes,
                )
                _u = getattr(respuesta, "usage", None)
                if _u is not None:
                    st.session_state.cache_read += getattr(_u, "cache_read_input_tokens", 0) or 0
                    st.session_state.cache_write += getattr(_u, "cache_creation_input_tokens", 0) or 0
            except Exception as e:
                st.error(f"Error: {str(e)}")
                st.session_state.mensajes.pop()
                break

            if respuesta.stop_reason == "tool_use":
                st.session_state.mensajes.append({"role": "assistant", "content": respuesta.content})
                resultados = []

                for bloque in respuesta.content:
                    if bloque.type == "tool_use":
                        st.session_state.tools_used += 1
                        st.session_state.chat_history.append({"role": "tool", "content": bloque.name})
                        st.markdown(f'<div class="tool-badge">🔧 Usando: {bloque.name}</div>', unsafe_allow_html=True)

                        resultado = _ejecutar_tool(FUNCIONES, bloque.name, bloque.input)

                        # Si es gráfica, mostrar imagen
                        if bloque.name == "generar_grafica":
                            archivo = bloque.input.get("nombre_archivo", "grafica.png")
                            if Path(archivo).exists():
                                st.session_state.chat_history.append({"role": "chart", "content": archivo})
                                st.image(archivo, use_container_width=True)

                        resultados.append({
                            "type": "tool_result",
                            "tool_use_id": bloque.id,
                            "content": resultado,
                        })

                st.session_state.mensajes.append({"role": "user", "content": resultados})
            else:
                texto = "".join(b.text for b in respuesta.content if hasattr(b, "text"))
                st.session_state.chat_history.append({"role": "assistant", "content": texto})
                st.session_state.mensajes.append({"role": "assistant", "content": respuesta.content})
                st.markdown(f'<div class="agent-msg">{texto}</div>', unsafe_allow_html=True)
                break

    st.rerun()
