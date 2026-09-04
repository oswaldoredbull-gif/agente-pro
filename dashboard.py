"""
=============================================================
🏠 DASHBOARD PERSONAL - Tu centro de comando diario
=============================================================

Se inicia automáticamente con tu computadora y muestra:
  - Tus tareas pendientes organizadas por prioridad
  - El clima actual de tu ciudad
  - Noticias del día sobre temas que te interesan
  - Tus contactos importantes
  - Chat rápido con el Agente Pro
  - Acciones rápidas con un click

EJECUCIÓN:
  streamlit run dashboard.py --server.port 8888

=============================================================
"""

import streamlit as st
import os
import time
import csv
import base64
import requests
from datetime import datetime, timezone, timedelta
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv(override=True)  # el .env siempre tiene prioridad sobre variables de sistema viejas

# Cargar secrets de Streamlit Cloud si existen
try:
    if "ANTHROPIC_API_KEY" in st.secrets:
        os.environ["ANTHROPIC_API_KEY"] = st.secrets["ANTHROPIC_API_KEY"]
    if "OPENWEATHER_API_KEY" in st.secrets:
        os.environ["OPENWEATHER_API_KEY"] = st.secrets["OPENWEATHER_API_KEY"]
    if "SUPABASE_URL" in st.secrets:
        os.environ["SUPABASE_URL"] = st.secrets["SUPABASE_URL"]
    if "SUPABASE_KEY" in st.secrets:
        os.environ["SUPABASE_KEY"] = st.secrets["SUPABASE_KEY"]
except Exception:
    pass

_k = os.getenv("ANTHROPIC_API_KEY", "")
print(f"[dashboard.py] ANTHROPIC_API_KEY cargada: longitud={len(_k)}, termina en ...{_k[-6:] if len(_k) > 6 else _k}")

st.set_page_config(
    page_title="Mi Dashboard",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&display=swap');
    .stApp {
        background: #ede9fe;
    }
    input, textarea, select, .stTextInput input, .stSelectbox select {
        color: #e2e8f0 !important;
        background: rgba(255,255,255,0.08) !important;
        border: 1px solid rgba(167,139,250,0.3) !important;
        border-radius: 8px !important;
    }
    .stTextInput label, .stSelectbox label {
        color: #c4b5fd !important;
    }

    .greeting {
        font-size: 32px;
        font-weight: 700;
        background: linear-gradient(135deg, #60a5fa, #a78bfa);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 4px;
    }
    .date-text {
        font-size: 15px;
        color: #64748b;
        margin-bottom: 28px;
    }

    .dash-card {
        background: rgba(255,255,255,0.04);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 16px;
        padding: 20px;
        margin-bottom: 12px;
        backdrop-filter: blur(10px);
    }
    .card-header {
        font-size: 14px;
        font-weight: 500;
        color: #94a3b8;
        margin-bottom: 14px;
        display: flex;
        align-items: center;
        gap: 8px;
    }

    .task-item {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 10px 14px;
        border-radius: 10px;
        margin: 6px 0;
        background: rgba(255,255,255,0.07);
        border: 1px solid rgba(255,255,255,0.10);
        transition: all 0.2s;
    }
    .task-item:hover { background: rgba(255,255,255,0.06); }
    .task-title { font-size: 14px; color: #1e0a3c; flex: 1; font-weight: 500; }
    .task-desc { font-size: 12px; color: #6d28d9; }
    .task-item.p-alta-bg { background: #fef2f2; border: 1px solid #fca5a5; }
    .task-item.p-alta-bg .task-title { color: #991b1b; }
    .task-item.p-alta-bg .task-desc { color: #dc2626; }
    .task-item.p-media-bg { background: #fffbeb; border: 1px solid #fcd34d; }
    .task-item.p-media-bg .task-title { color: #92400e; }
    .task-item.p-media-bg .task-desc { color: #d97706; }
    .task-item.p-baja-bg { background: #f0fdf4; border: 1px solid #86efac; }
    .task-item.p-baja-bg .task-title { color: #14532d; }
    .task-item.p-baja-bg .task-desc { color: #16a34a; }
    input, textarea, select, .stTextInput input, .stSelectbox select, .stTextInput > div > div > input, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {
        color: #3b0764 !important;
        background: #ffffff !important;
        border: 1px solid rgba(109,40,217,0.3) !important;
        border-radius: 8px !important;
    }
    .stTextInput label, .stSelectbox label, [data-testid="stTextInput"] label { color: #4c1d95 !important; }
    [data-baseweb="input"] { background: #ffffff !important; }
    [data-baseweb="input"] input { color: #3b0764 !important; }
    [data-baseweb="base-input"] { background: #ffffff !important; }
    [data-baseweb="base-input"] input { color: #3b0764 !important; font-weight: 500 !important; }
    ::placeholder { color: #6d28d9 !important; opacity: 0.6 !important; }
    ::-webkit-input-placeholder { color: #6d28d9 !important; }
    ::-moz-placeholder { color: #6d28d9 !important; }
    .priority-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        flex-shrink: 0;
    }
    .p-alta { background: #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.4); }
    .p-media { background: #f59e0b; box-shadow: 0 0 6px rgba(245,158,11,0.3); }
    .p-baja { background: #22c55e; box-shadow: 0 0 6px rgba(34,197,94,0.3); }

    .weather-big {
        font-size: 42px;
        font-weight: 700;
        color: #3b0764;
        line-height: 1;
    }
    .weather-city {
        font-size: 15px;
        color: #94a3b8;
        margin-top: 4px;
    }
    .weather-detail {
        font-size: 13px;
        color: #4c1d95;
        margin-top: 8px;
        line-height: 1.8;
    }

    .news-item {
        padding: 12px 0;
        border-bottom: 1px solid rgba(109,40,217,0.1);
    }
    .news-item:last-child { border-bottom: none; }
    .news-title {
        font-size: 14px;
        color: #3b0764;
        font-weight: 500;
        margin-bottom: 4px;
    }
    .news-source {
        font-size: 12px;
        color: #6d28d9;
    }

    .contact-chip {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        background: #ffffff;
        border: 0.5px solid rgba(109,40,217,0.2);
        border-radius: 24px;
        padding: 6px 14px 6px 6px;
        margin: 4px;
        font-size: 13px;
        color: #3b0764;
    }
    .contact-avatar {
        width: 28px;
        height: 28px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 11px;
        font-weight: 500;
        background: #ede9fe;
        color: #4c1d95;
    }

    .quick-btn {
        background: #6d28d9;
        border: none;
        border-radius: 12px;
        padding: 14px;
        text-align: center;
        color: #94a3b8;
        font-size: 13px;
        cursor: pointer;
        transition: all 0.2s;
        margin: 4px 0;
    }
    .quick-btn:hover {
        background: #4c1d95;
        color: #ffffff;
    }

    .chat-msg-user {
        background: linear-gradient(135deg, #2563eb, #1d4ed8);
        color: white;
        padding: 10px 16px;
        border-radius: 14px 14px 4px 14px;
        margin: 6px 0;
        font-size: 13px;
        max-width: 90%;
        margin-left: auto;
    }
    .chat-msg-agent {
        /* Antes era estilo de tema oscuro (texto #e2e8f0 sobre fondo casi
           transparente); sobre el fondo claro del dashboard quedaba ilegible. */
        background: #ffffff;
        color: #1e293b;
        padding: 12px 16px;
        border-radius: 14px 14px 14px 4px;
        margin: 6px 0;
        font-size: 13.5px;
        max-width: 90%;
        border: 1px solid #ddd6fe;
        box-shadow: 0 1px 3px rgba(76,29,149,0.06);
        line-height: 1.65;
    }
    /* El contenido del mensaje trae markdown: que herede el color oscuro
       en vez de tomar el del tema de Streamlit. */
    .chat-msg-agent p,
    .chat-msg-agent li,
    .chat-msg-agent span,
    .chat-msg-agent strong,
    .chat-msg-agent em { color: #1e293b !important; }
    .chat-msg-agent strong { color: #4c1d95 !important; font-weight: 600; }
    .chat-msg-agent code {
        background: #f1f5f9;
        color: #4c1d95 !important;
        padding: 1px 5px;
        border-radius: 4px;
        font-size: 12.5px;
    }
    .chat-msg-agent ul { margin: 6px 0 6px 18px; padding-left: 0; }

    .stat-mini {
        text-align: center;
        padding: 12px;
    }
    .stat-mini-num {
        font-size: 28px;
        font-weight: 700;
        color: #60a5fa;
    }
    .stat-mini-label {
        font-size: 11px;
        color: #475569;
        margin-top: 2px;
    }

    .stTextInput > div > div > input {
        background: rgba(255,255,255,0.06) !important;
        border: 1px solid rgba(255,255,255,0.1) !important;
        border-radius: 12px !important;
        color: #e2e8f0 !important;
        padding: 12px 16px !important;
        font-size: 14px !important;
    }
    .stTextInput > div > div > input:focus {
        border-color: rgba(96,165,250,0.5) !important;
    }
    .stTextInput > div > div > input::placeholder { color: #475569 !important; }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


# =============================================================
# BASE DE DATOS (Supabase - compartida en la nube)
# =============================================================

from db_supabase import get_tareas, get_contactos, add_tarea, complete_tarea, add_contacto, consultar_sql

# --- Modulo de ventas DSS ---
from tools_ventas import TOOLS_VENTAS, FUNCIONES_VENTAS
from cotizador_pdf import TOOL_COTIZADOR_PDF, cotizar_pdf
from licencias import TOOLS_LICENCIAS, FUNCIONES_LICENCIAS
from memoria import HERRAMIENTAS_MEMORIA, FUNCIONES_MEMORIA, obtener_system_prompt_con_memoria


# =============================================================
# FUNCIONES DE DATOS
# =============================================================

def get_clima(ciudad="Guadalajara"):
    ak = os.getenv("OPENWEATHER_API_KEY")
    if not ak:
        return {"temp": "--", "desc": "Configura OPENWEATHER_API_KEY", "city": "---", "humidity": "--", "wind": "--", "min": "--", "max": "--"}
    try:
        import requests
        r = requests.get("https://api.openweathermap.org/data/2.5/weather",
            params={"q": ciudad, "appid": ak, "units": "metric", "lang": "es"}, timeout=5)
        d = r.json()
        if r.status_code == 200:
            return {
                "temp": f"{d['main']['temp']:.0f}",
                "desc": d['weather'][0]['description'].capitalize(),
                "city": f"{d['name']}, {d['sys']['country']}",
                "humidity": f"{d['main']['humidity']}",
                "wind": f"{d['wind']['speed']:.1f}",
                "min": f"{d['main']['temp_min']:.0f}",
                "max": f"{d['main']['temp_max']:.0f}",
            }
    except Exception:
        pass
    return {"temp": "--", "desc": "Sin conexión", "city": "---", "humidity": "--", "wind": "--", "min": "--", "max": "--"}

def get_noticias(tema="tecnología inteligencia artificial México"):
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.news(tema, max_results=5))
        if results:
            return [{"title": r["title"], "source": r.get("source", ""), "body": r.get("body", "")[:100]} for r in results]
    except Exception:
        pass
    return [{"title": "Configura duckduckgo-search para ver noticias", "source": "pip install duckduckgo-search", "body": ""}]


# =============================================================
# CARGA DE ARCHIVOS (PDF, Excel/CSV, imágenes) DESDE EL CHAT RÁPIDO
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

def extraer_texto_pdf(ruta):
    try:
        from PyPDF2 import PdfReader
    except ImportError:
        return "Error: Instala PyPDF2 con: pip install PyPDF2"
    try:
        reader = PdfReader(str(ruta))
        texto = ""
        for i, p in enumerate(reader.pages, 1):
            t = p.extract_text()
            if t:
                texto += f"\n--- Página {i} ---\n{t}"
        if not texto.strip():
            return "El PDF no contiene texto extraíble (puede ser escaneado)."
        if len(texto) > 4000:
            texto = texto[:4000] + "\n\n[... texto truncado ...]"
        return texto
    except Exception as e:
        return f"Error al leer PDF: {str(e)}"

def extraer_texto_excel_csv(ruta, max_filas=20):
    try:
        ext = ruta.suffix.lower()
        if ext == ".csv":
            filas = []
            with open(ruta, "r", encoding="utf-8-sig") as f:
                for i, fila in enumerate(csv.reader(f)):
                    if i >= max_filas + 1:
                        break
                    filas.append(fila)
        elif ext in [".xlsx", ".xls"]:
            from openpyxl import load_workbook
            wb = load_workbook(str(ruta), read_only=True)
            ws = wb.active
            filas = [[str(c) if c else "" for c in r] for i, r in enumerate(ws.iter_rows(values_only=True)) if i < max_filas + 1]
            wb.close()
        else:
            return f"Formato no soportado: {ext}"
        if not filas:
            return "El archivo está vacío."
        encabezados, datos = filas[0], filas[1:]
        res = f"Columnas: {', '.join(encabezados)}\n\n"
        res += " | ".join(encabezados) + "\n" + "-" * 40 + "\n"
        for f in datos:
            res += " | ".join(f) + "\n"
        return res
    except Exception as e:
        return f"Error al leer archivo: {str(e)}"

def construir_contenido_mensaje(texto, archivos):
    """
    Combina el texto del usuario con los archivos adjuntos en el formato
    de contenido de Claude:
      - Imágenes -> bloque de imagen en base64 (Claude las analiza con visión).
      - PDF/Excel/CSV -> se extrae el texto/tabla y se agrega directo al mensaje
        (este chat no tiene tools de archivos registradas, así que se inyecta
        el contenido ya leído en vez de pedirle a Claude que llame una tool).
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
        elif ext == ".pdf":
            contenido = extraer_texto_pdf(ruta)
            notas_texto += f"\n\n[Contenido del PDF '{archivo.name}']:\n{contenido}"
        elif ext in [".xlsx", ".xls", ".csv"]:
            contenido = extraer_texto_excel_csv(ruta)
            notas_texto += f"\n\n[Contenido de '{archivo.name}']:\n{contenido}"

    contenido_final = [{"type": "text", "text": notas_texto.strip() or "Analiza el archivo adjunto."}]
    contenido_final.extend(bloques_imagen)
    return contenido_final


# =============================================================
# CHAT CON AGENTE
# =============================================================

HERRAMIENTAS_CHAT = [
    {"name":"consultar_base_datos","description":"SQL en tablas: contactos y tareas.","input_schema":{"type":"object","properties":{"consulta_sql":{"type":"string"}},"required":["consulta_sql"]}},
] + HERRAMIENTAS_MEMORIA + TOOLS_VENTAS + [TOOL_COTIZADOR_PDF] + TOOLS_LICENCIAS  # memoria + ventas DSS

FUNCIONES_CHAT = {
    "consultar_base_datos": lambda a: consultar_sql(a["consulta_sql"]),
    **FUNCIONES_MEMORIA,
    **FUNCIONES_VENTAS,
    **FUNCIONES_LICENCIAS,
    "cotizar_pdf": cotizar_pdf,
}

SYSTEM_CHAT = """Eres el asistente del tablero personal de Oswaldo. Hablas espanol y respondes corto.

Tienes acceso a:
- La base de tareas y contactos, via consultar_base_datos
  (contactos: id,nombre,email,telefono,notas | tareas: id,titulo,descripcion,estado,prioridad)
- El CRM y el catalogo de DSS: prospectos, clientes, cotizaciones, toners y licencias
- Tu memoria: recordar_hecho, olvidar_hecho, listar_memoria

REGLA DE CONFIDENCIALIDAD: el costo y el margen son informacion INTERNA de Oswaldo.
Nunca los incluyas en un texto dirigido al cliente. El PDF de cotizar_pdf ya los
excluye a proposito. Si te piden redactar el mensaje para el cliente, omitelos.

REGLA DE PRECIOS: nunca inventes ni pidas precios. Los toners salen de buscar_productos
y las licencias de listar_paquetes_licencias; en la cotizacion pasa solo el SKU.
Si una busqueda no encuentra algo, reintenta con menos palabras antes de decir que no se vende.

Si te preguntan por el embudo o las ventas, usa metricas_ventas, no consultar_base_datos."""

def chat_agente(mensaje):
    try:
        client = Anthropic()
        if "chat_msgs" not in st.session_state:
            st.session_state.chat_msgs = []
        st.session_state.chat_msgs.append({"role": "user", "content": mensaje})
        if len(st.session_state.chat_msgs) > 20:
            st.session_state.chat_msgs = st.session_state.chat_msgs[-20:]

        def ejecutar(nombre, argumentos):
            fn = FUNCIONES_CHAT.get(nombre)
            if fn is None:
                return f"Herramienta desconocida: {nombre}"
            try:
                return str(fn(argumentos))
            except Exception as e:
                return f"Error en {nombre}: {e}"

        msgs = list(st.session_state.chat_msgs)
        while True:
            resp = client.messages.create(
                model="claude-sonnet-4-6", max_tokens=2000,
                system=obtener_system_prompt_con_memoria(SYSTEM_CHAT),
                tools=HERRAMIENTAS_CHAT, messages=msgs)
            if resp.stop_reason == "tool_use":
                msgs.append({"role": "assistant", "content": resp.content})
                results = []
                for b in resp.content:
                    if b.type == "tool_use":
                        r = ejecutar(b.name, b.input)
                        results.append({"type": "tool_result", "tool_use_id": b.id, "content": r})
                msgs.append({"role": "user", "content": results})
            else:
                texto = "".join(b.text for b in resp.content if hasattr(b, "text"))
                st.session_state.chat_msgs.append({"role": "assistant", "content": texto})
                return texto
    except Exception as e:
        return f"Error: {str(e)}"


# =============================================================
# INTERFAZ PRINCIPAL
# =============================================================

if "chat_history_dash" not in st.session_state:
    st.session_state.chat_history_dash = []
if "chat_msgs" not in st.session_state:
    st.session_state.chat_msgs = []

# Saludo dinámico
mexico_tz = timezone(timedelta(hours=-6))
ahora = datetime.now(mexico_tz)
hora = ahora.hour
if hora < 12:
    saludo = "Buenos días"
elif hora < 18:
    saludo = "Buenas tardes"
else:
    saludo = "Buenas noches"

dias = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]
meses = ["enero","febrero","marzo","abril","mayo","junio","julio","agosto","septiembre","octubre","noviembre","diciembre"]
hoy = ahora
fecha_str = f"{dias[hoy.weekday()]} {hoy.day} de {meses[hoy.month-1]} de {hoy.year}"

st.markdown(f'<div class="greeting">{saludo}, Oswaldo</div>', unsafe_allow_html=True)
st.markdown(f'<div class="date-text">{fecha_str} — {hoy.strftime("%H:%M")}</div>', unsafe_allow_html=True)

# Layout principal: 2 columnas
col_left, col_right = st.columns([1.6, 1])

# === COLUMNA IZQUIERDA: TAREAS ===
with col_left:
    # Stats rápidos
    tareas_pendientes = get_tareas("pendiente")
    tareas_completadas = get_tareas("completada")
    contactos = get_contactos()

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(f'<div class="stat-mini"><div class="stat-mini-num">{len(tareas_pendientes)}</div><div class="stat-mini-label">Pendientes</div></div>', unsafe_allow_html=True)
    with c2:
        st.markdown(f'<div class="stat-mini"><div class="stat-mini-num" style="color:#34d399">{len(tareas_completadas)}</div><div class="stat-mini-label">Completadas</div></div>', unsafe_allow_html=True)
    with c3:
        st.markdown(f'<div class="stat-mini"><div class="stat-mini-num" style="color:#a78bfa">IA</div><div class="stat-mini-label">Chatea con IA</div></div>', unsafe_allow_html=True)

    # Tareas pendientes
    st.markdown('<div class="dash-card"><div class="card-header">📋 Tareas pendientes</div>', unsafe_allow_html=True)

    if tareas_pendientes:
        for t in tareas_pendientes:
            tid, titulo, desc, estado, prio = t
            dot_class = f"p-{prio}"
            col_task, col_btn = st.columns([5, 1])
            with col_task:
                st.markdown(
                    f'<div class="task-item p-{prio}-bg">'
                    f'<div class="priority-dot {dot_class}"></div>'
                    f'<div><div class="task-title">{titulo}</div>'
                    f'<div class="task-desc">{desc or ""}</div></div>'
                    f'</div>',
                    unsafe_allow_html=True
                )
            with col_btn:
                if st.button("✓", key=f"done_{tid}", help="Completar"):
                    complete_tarea(tid)
                    st.rerun()
    else:
        st.markdown('<div style="color:#64748b;font-size:14px;padding:8px">🎉 No tienes tareas pendientes</div>', unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)

    # Agregar tarea rápida
    st.markdown('<div class="dash-card"><div class="card-header">➕ Agregar tarea</div>', unsafe_allow_html=True)
    with st.form("add_task", clear_on_submit=True):
        task_title = st.text_input("Título", placeholder="Ej: Revisar propuesta", label_visibility="collapsed")
        tc1, tc2 = st.columns(2)
        with tc1:
            task_prio = st.selectbox("Prioridad", ["alta", "media", "baja"], index=1, label_visibility="collapsed")
        with tc2:
            submitted = st.form_submit_button("Agregar", use_container_width=True)
        if submitted and task_title:
            add_tarea(task_title, prioridad=task_prio)
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)


# === COLUMNA DERECHA: CLIMA + NOTICIAS + CONTACTOS + CHAT ===
with col_right:
    # Clima
    st.markdown('<div class="dash-card"><div class="card-header">🌤️ Clima ahora</div>', unsafe_allow_html=True)
    if "ciudad_clima" not in st.session_state:
        st.session_state.ciudad_clima = "Guadalajara"
    st.markdown('<style>div[data-testid="stTextInput"] input { color: #1e0a3c !important; background-color: #ffffff !important; font-weight: 600 !important; font-size: 15px !important; } div[data-testid="stTextInput"] input::placeholder { color: #7c3aed !important; }</style>', unsafe_allow_html=True)
    ciudad_input = st.text_input("Ciudad", value=st.session_state.ciudad_clima, placeholder="Ej: Monterrey, CDMX", label_visibility="collapsed")
    if st.button("Actualizar clima", use_container_width=True):
        st.session_state.ciudad_clima = ciudad_input
        st.rerun()
    with st.spinner("Cargando clima..."):
        clima = get_clima(st.session_state.ciudad_clima)
    st.markdown(
        f'<div class="weather-big">{clima["temp"]}°C</div>'
        f'<div class="weather-city">{clima["city"]}</div>'
        f'<div class="weather-detail">'
        f'☁️ {clima["desc"]}<br>'
        f'📊 Mín {clima["min"]}° / Máx {clima["max"]}°<br>'
        f'💧 Humedad: {clima["humidity"]}%<br>'
        f'💨 Viento: {clima["wind"]} m/s'
        f'</div>',
        unsafe_allow_html=True
    )
    st.markdown('</div>', unsafe_allow_html=True)

    # Noticias
    st.markdown('<div class="dash-card"><div class="card-header">📰 Noticias del día</div>', unsafe_allow_html=True)
    if "tema_noticias" not in st.session_state:
        st.session_state.tema_noticias = "tecnología inteligencia artificial México"
    st.markdown('<style>div[data-testid="stTextInput"] input { color: #1e0a3c !important; background-color: #ffffff !important; font-weight: 600 !important; font-size: 15px !important; } div[data-testid="stTextInput"] input::placeholder { color: #7c3aed !important; }</style>', unsafe_allow_html=True)
    tema_input = st.text_input("Tema", value=st.session_state.tema_noticias, placeholder="Ej: finanzas, deportes, política", label_visibility="collapsed")
    if st.button("Actualizar noticias", use_container_width=True):
        st.session_state.tema_noticias = tema_input
        st.rerun()
    with st.spinner("Cargando noticias..."):
        noticias = get_noticias(st.session_state.tema_noticias)
    for n in noticias[:4]:
        st.markdown(
            f'<div class="news-item">'
            f'<div class="news-title">{n["title"][:80]}</div>'
            f'<div class="news-source">{n["source"]}</div>'
            f'</div>',
            unsafe_allow_html=True
        )
    st.markdown('</div>', unsafe_allow_html=True)


# === CONTACTOS + CHAT (dentro de col_right) ===
    # Contactos
    st.markdown('<div class="dash-card"><div class="card-header">👥 Contactos</div>', unsafe_allow_html=True)

    colores_avatar = ["#2563eb", "#7c3aed", "#059669", "#d97706", "#dc2626", "#0891b2"]
    for i, c in enumerate(contactos):
        cid, nombre, email, tel, notas = c
        iniciales = "".join([p[0].upper() for p in nombre.split()[:2]])
        color = colores_avatar[i % len(colores_avatar)]
        st.markdown(
            f'<div class="contact-chip">'
            f'<div class="contact-avatar" style="background:{color}22;color:{color}">{iniciales}</div>'
            f'{nombre}'
            f'</div>',
            unsafe_allow_html=True
        )
    st.markdown('</div>', unsafe_allow_html=True)

    # Agregar contacto
    st.markdown('<div class="dash-card"><div class="card-header">➕ Agregar contacto</div>', unsafe_allow_html=True)
    with st.form("add_contact", clear_on_submit=True):
        ct_name = st.text_input("Nombre", placeholder="Juan Pérez", label_visibility="collapsed")
        ct_email = st.text_input("Email", placeholder="juan@email.com", label_visibility="collapsed")
        ct_phone = st.text_input("Teléfono", placeholder="33-1111-2222", label_visibility="collapsed")
        ct_submit = st.form_submit_button("Agregar", use_container_width=True)
        if ct_submit and ct_name:
            add_contacto(ct_name, ct_email, ct_phone)
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    # Chat rápido
    st.markdown('<div class="dash-card"><div class="card-header">💬 Chat rápido</div>', unsafe_allow_html=True)

    for msg in st.session_state.chat_history_dash[-6:]:
        if msg["role"] == "user":
            st.markdown(f'<div class="chat-msg-user">{msg["content"]}</div>', unsafe_allow_html=True)
        elif msg["role"] == "user_image":
            if Path(msg["content"]).exists():
                st.image(msg["content"], width=220)
        else:
            st.markdown(f'<div class="chat-msg-agent">{msg["content"]}</div>', unsafe_allow_html=True)

    chat_entrada = st.chat_input(
        "Pregúntale algo al agente...",
        key="dash_chat",
        accept_file="multiple",
        file_type=["pdf", "xlsx", "xls", "csv", "png", "jpg", "jpeg", "webp"],
    )
    if chat_entrada:
        texto_usuario = chat_entrada.text or ""
        archivos_usuario = chat_entrada.files

        texto_mostrado = texto_usuario
        rutas_img = []
        if archivos_usuario:
            nombres = ", ".join(a.name for a in archivos_usuario)
            separador = "\n" if texto_mostrado else ""
            texto_mostrado += f"{separador}📎 {nombres}"

        contenido_mensaje = construir_contenido_mensaje(texto_usuario, archivos_usuario)
        for archivo in archivos_usuario:
            ruta_archivo = UPLOADS_DIR / archivo.name
            if ruta_archivo.suffix.lower() in EXTENSIONES_IMAGEN and ruta_archivo.exists():
                rutas_img.append(str(ruta_archivo))

        st.session_state.chat_history_dash.append({"role": "user", "content": texto_mostrado})
        for ruta_img in rutas_img:
            st.session_state.chat_history_dash.append({"role": "user_image", "content": ruta_img})

        with st.spinner("🤖"):
            resp = chat_agente(contenido_mensaje)
        st.session_state.chat_history_dash.append({"role": "assistant", "content": resp})
        st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)


# Acciones rápidas en la parte inferior
st.markdown("---")
st.markdown('<div style="font-size:12px;color:#475569;text-transform:uppercase;letter-spacing:1px;margin-bottom:8px">Acciones rápidas</div>', unsafe_allow_html=True)

qc1, qc2, qc3, qc4 = st.columns(4)
with qc1:
    if st.button("🔍 Abrir Agente Pro", use_container_width=True):
        st.markdown('<script>window.open("http://localhost:8510","_blank")</script>', unsafe_allow_html=True)
with qc2:
    if st.button("🤖 Abrir Multi-Agente", use_container_width=True):
        st.markdown('<script>window.open("http://localhost:8520","_blank")</script>', unsafe_allow_html=True)
with qc3:
    if st.button("🔄 Actualizar datos", use_container_width=True):
        st.rerun()
with qc4:
    if st.button("🗑️ Limpiar chat", use_container_width=True):
        st.session_state.chat_history_dash = []
        st.session_state.chat_msgs = []
        st.rerun()

st.markdown('<div style="text-align:center;font-size:11px;color:#1e293b;margin-top:16px">Dashboard Personal — by Oswaldo Murillo</div>', unsafe_allow_html=True)
