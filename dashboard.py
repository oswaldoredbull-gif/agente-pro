"""
=============================================================
DASHBOARD PERSONAL - Hoy + Agente
=============================================================

Dos paginas:
  - Hoy: indicadores del negocio, seguimiento de cotizaciones y prospectos,
    tareas, clientes, noticias y clima.
  - Agente: el chat completo con las 26 herramientas (agente_core.py).

Si existe la variable DASHBOARD_PASSWORD (en .env o en los Secrets de
Streamlit Cloud), la app pide esa contrasena antes de mostrar nada.

EJECUCION LOCAL:
  venv\\Scripts\\python.exe -m streamlit run dashboard.py --server.port 8888
=============================================================
"""

import streamlit as st
import os
import csv
import hmac
import html
import base64
from datetime import datetime, timezone, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)  # el .env siempre tiene prioridad sobre variables de sistema viejas

# Secrets de Streamlit Cloud -> variables de entorno. Va ANTES de importar los modulos
# que leen el entorno al cargarse (tools_ventas, licencias, db_supabase).
# setdefault: en local manda el .env; en la nube no hay .env y mandan los Secrets.
try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ.setdefault(_k, _v)
except Exception:
    pass

_k = os.getenv("ANTHROPIC_API_KEY", "")
print(f"[dashboard.py] ANTHROPIC_API_KEY cargada: longitud={len(_k)}, termina en ...{_k[-6:] if len(_k) > 6 else _k}")

st.set_page_config(page_title="Dashboard", page_icon=":material/space_dashboard:", layout="wide")

st.markdown("""
<style>
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stAppDeployButton"] { display: none; }
    .block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1320px; }

    /* Tarjetas: contenedores con key que empieza en card_ */
    [class*="st-key-card_"] {
        background: #FFFFFF; border: 1px solid #E4DEF2; border-radius: 14px;
        padding: 18px 20px; box-shadow: 0 1px 2px rgba(28,21,48,.04);
    }
    [class*="st-key-fila_"] {
        border: 1px solid #ECE8F5; border-radius: 10px; padding: 8px 12px; background: #FFFFFF;
    }

    .k-h1 { font-size: 28px !important; font-weight: 700; color: #1C1530; line-height: 1.2; margin: 0; }
    .k-fecha { font-size: 14px !important; color: #5E5873; margin-top: 4px; }
    .k-h2 { font-size: 17px !important; font-weight: 600; color: #1C1530; margin: 0; display: flex; align-items: center; gap: 8px; }
    .k-sub { font-size: 12px !important; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #5E5873; margin: 6px 0 2px; }
    .k-muted { font-size: 13px; color: #5E5873; }
    .k-badge { font-size: 12px; font-weight: 600; color: #4C1D95; background: #EDE7FB; border-radius: 999px; padding: 2px 9px; }
    .k-titulo { font-size: 15px; font-weight: 600; color: #1C1530; line-height: 1.3; }
    .k-trunc { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .k-monto { font-size: 15px; font-weight: 700; color: #1C1530; text-align: right; }

    .k-kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin: 4px 0 8px; }
    .k-kpi { background: #FFFFFF; border: 1px solid #E4DEF2; border-radius: 14px; padding: 18px 20px; display: flex; justify-content: space-between; gap: 12px; }
    .k-kpi-l { font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #5E5873; }
    .k-kpi-n { font-size: 32px; font-weight: 700; color: #1C1530; line-height: 1; margin: 8px 0 6px; }
    .k-kpi-s { font-size: 13px; color: #5E5873; }
    .k-kpi-i { width: 40px; height: 40px; border-radius: 10px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }

    .k-pill { display: inline-block; width: 64px; text-align: center; font-size: 12px; font-weight: 600; border-radius: 6px; padding: 3px 0; margin-right: 10px; }
    .p-urgente, .p-alta { color: #991B1B; background: #FEE2E2; }
    .p-media { color: #92400E; background: #FEF3C7; }
    .p-baja { color: #166534; background: #DCFCE7; }

    .k-ok { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-radius: 10px; background: #F0FDF4; border: 1px solid #BBF7D0; color: #14532D; font-size: 14px; }
    .k-persona { display: flex; align-items: center; gap: 12px; padding: 6px 0; }
    .k-avatar { width: 36px; height: 36px; border-radius: 50%; background: #EDE7FB; color: #4C1D95; font-size: 13px; font-weight: 600; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
    .k-nota { display: block; padding: 10px 0; border-bottom: 1px solid #F0EDF7; text-decoration: none; }
    .k-nota:last-child { border-bottom: none; }
    .k-nota-t { font-size: 14px; font-weight: 600; color: #1C1530; }
    .k-nota-f { font-size: 12px; color: #5E5873; margin-top: 2px; }
    .k-chip { display: inline-block; font-size: 12px; font-weight: 500; color: #4C1D95; background: #EDE7FB; border-radius: 999px; padding: 4px 10px; }

    .k-grupo { font-size: 12px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #4C1D95; margin: 14px 0 6px; }
    .k-tool { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #1C1530; padding: 3px 0; }
    .k-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
    .k-tool-off { color: #92400E; }
</style>
""", unsafe_allow_html=True)


# =============================================================
# CONTRASENA
# =============================================================

CLAVE_APP = os.getenv("DASHBOARD_PASSWORD", "")


def acceso_permitido():
    """Pide la contrasena si DASHBOARD_PASSWORD esta configurada."""
    if not CLAVE_APP or st.session_state.get("autenticado"):
        return True
    _, centro, _ = st.columns([1, 1.2, 1])
    with centro:
        with st.container(key="card_login"):
            st.markdown('<div class="k-h2">Dashboard personal</div>', unsafe_allow_html=True)
            with st.form("login", border=False):
                clave = st.text_input("Contraseña", type="password")
                if st.form_submit_button("Entrar", type="primary", use_container_width=True):
                    if hmac.compare_digest(clave, CLAVE_APP):
                        st.session_state.autenticado = True
                        st.rerun()
                    st.error("Contraseña incorrecta.")
    return False


if not acceso_permitido():
    st.stop()


# =============================================================
# MODULOS DEL PROYECTO (despues de cargar el entorno)
# =============================================================

from db_supabase import get_tareas, add_tarea, complete_tarea
from tools_ventas import _sb_get, _sb_patch, actualizar_prospecto
import agente_core


# =============================================================
# FUNCIONES DE DATOS
# =============================================================

MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def _fecha_corta(valor):
    try:
        d = datetime.fromisoformat(str(valor)[:10])
        return f"{d.day} {MESES_CORTOS[d.month - 1]}"
    except Exception:
        return ""


def _dinero(v):
    try:
        return f"${float(v):,.0f}"
    except (TypeError, ValueError):
        return "$0"


def _e(texto):
    return html.escape(str(texto or ""))


_ICONOS = {
    "seguimiento": '<path d="M3 12h4l3 8 4-16 3 8h4"/>',
    "chat": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
    "tareas": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3 6 1.5 1.5L7 5M3 12l1.5 1.5L7 11M3 18l1.5 1.5L7 17"/>',
    "clientes": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20a6.5 6.5 0 0 1 13 0"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14.5a6.5 6.5 0 0 1 3.5 5.5"/>',
    "noticias": '<path d="M4 5h13v14H6a2 2 0 0 1-2-2V5z"/><path d="M17 9h3v8a2 2 0 0 1-2 2"/><path d="M8 9h5M8 13h5"/>',
    "herramientas": '<path d="M14.7 6.3a4 4 0 0 0-5.4 5.4L3 18l3 3 6.3-6.3a4 4 0 0 0 5.4-5.4l-2.6 2.6-2.4-.6-.6-2.4z"/>',
    "objetivo": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "documento": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    "calendario": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
}


def _svg(nombre, color="#6D28D9", tam=20):
    return (f'<svg aria-hidden="true" width="{tam}" height="{tam}" viewBox="0 0 24 24" fill="none" '
            f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{_ICONOS[nombre]}</svg>')


def _titulo(icono, texto, extra=""):
    return f'<div class="k-h2">{_svg(icono)}{texto} {extra}</div>'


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


@st.cache_data(ttl=1800, show_spinner=False)
def get_clima_cache(ciudad):
    return get_clima(ciudad)


@st.cache_data(ttl=1800, show_spinner=False)
def get_noticias(tema="tecnología inteligencia artificial México"):
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.news(tema, max_results=5))
        if results:
            return [{"title": r["title"], "source": r.get("source", ""), "url": r.get("url", ""),
                     "date": r.get("date", "")} for r in results]
    except Exception:
        pass
    return []


@st.cache_data(ttl=120, show_spinner=False)
def datos_negocio():
    """Prospectos sin contactar, cotizaciones en borrador, clientes y renovaciones."""
    ok, pros = _sb_get("prospectos", "select=id,nombre,giro,ciudad,creado_en,actualizado_en"
                                     "&etapa=eq.nuevo&order=creado_en.asc")
    if not ok:
        return {"ok": False, "error": pros}
    ok, cots = _sb_get("cotizaciones", "select=id,folio,total,fecha,cliente_id,prospecto_id"
                                       "&estatus=eq.borrador&order=total.desc")
    if not ok:
        return {"ok": False, "error": cots}
    ok, clientes = _sb_get("clientes", "select=id,nombre,ciudad&activo=eq.true&order=nombre.asc")
    clientes = clientes if ok else []
    ok, renov = _sb_get("renovaciones", "select=id&dias_restantes=gte.0&dias_restantes=lte.45")
    renovaciones = len(renov) if ok else None

    # Nombre de quien recibe cada cotizacion (cliente o prospecto)
    nombres_cli = {c["id"]: c.get("nombre", "") for c in clientes}
    ids_pros = sorted({c["prospecto_id"] for c in cots if c.get("prospecto_id")})
    nombres_pros = {}
    if ids_pros:
        ok, filas = _sb_get("prospectos", f"select=id,nombre&id=in.({','.join(map(str, ids_pros))})")
        if ok:
            nombres_pros = {f["id"]: f.get("nombre", "") for f in filas}
    for c in cots:
        c["destino"] = (nombres_cli.get(c.get("cliente_id")) or nombres_pros.get(c.get("prospecto_id"))
                        or "Sin cliente asignado")

    por_cliente = {}
    for c in cots:
        if c.get("cliente_id"):
            n, m = por_cliente.get(c["cliente_id"], (0, 0.0))
            por_cliente[c["cliente_id"]] = (n + 1, m + float(c.get("total") or 0))

    ultimo_mov = max((p.get("actualizado_en") or p.get("creado_en") or "" for p in pros), default="")
    return {
        "ok": True, "error": "",
        "prospectos": pros, "ultimo_mov_prospectos": ultimo_mov,
        "cotizaciones": cots, "monto_borrador": sum(float(c.get("total") or 0) for c in cots),
        "clientes": clientes, "por_cliente": por_cliente,
        "renovaciones": renovaciones,
    }


@st.cache_data(ttl=60, show_spinner=False)
def datos_tareas():
    return {"pendientes": get_tareas("pendiente"), "completadas": len(get_tareas("completada"))}


def _refrescar():
    datos_negocio.clear()
    datos_tareas.clear()


# --- Acciones (se llaman desde on_click; Streamlit vuelve a correr la pagina despues) ---

ESTATUS_TEXTO = {"enviada": "enviada", "aceptada": "ganada", "rechazada": "perdida"}


def accion_cotizacion(cid, folio, estatus):
    ok, r = _sb_patch("cotizaciones", f"id=eq.{cid}", {"estatus": estatus})
    st.session_state.aviso = (f"Cotización {folio} marcada como {ESTATUS_TEXTO[estatus]}." if ok
                              else f"No se pudo actualizar {folio}: {r}")
    _refrescar()


def accion_contacto(pid, nombre):
    r = actualizar_prospecto(pid, etapa="contactado", notas="Contactado desde el dashboard",
                             tipo_actividad="llamada")
    st.session_state.aviso = (f"Contacto registrado: {nombre}." if not str(r).startswith("Error")
                              else str(r))
    _refrescar()


def accion_completar(tid, titulo):
    complete_tarea(tid)
    st.session_state.aviso = f"Tarea completada: {titulo}."
    _refrescar()


# =============================================================
# CARGA DE ARCHIVOS (PDF, Excel/CSV, imágenes) PARA EL CHAT
# =============================================================

UPLOADS_DIR = Path("archivos_subidos")
UPLOADS_DIR.mkdir(exist_ok=True)

EXTENSIONES_IMAGEN = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".webp": "image/webp", ".gif": "image/gif",
}
TIPOS_CHAT = ["pdf", "xlsx", "xls", "csv", "png", "jpg", "jpeg", "webp"]


class ArchivoMem:
    """Archivo ya leido en memoria (sobrevive al cambio de pagina en session_state)."""
    def __init__(self, name, data):
        self.name, self._data = name, data

    def getvalue(self):
        return self._data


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
      - PDF/Excel/CSV -> se extrae el texto/tabla y se agrega directo al mensaje.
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
            notas_texto += f"\n\n[Contenido del PDF '{archivo.name}' (guardado en {ruta})]:\n{contenido}"
        elif ext in [".xlsx", ".xls", ".csv"]:
            contenido = extraer_texto_excel_csv(ruta)
            notas_texto += f"\n\n[Contenido de '{archivo.name}' (guardado en {ruta})]:\n{contenido}"

    contenido_final = [{"type": "text", "text": notas_texto.strip() or "Analiza el archivo adjunto."}]
    contenido_final.extend(bloques_imagen)
    return contenido_final


# =============================================================
# ESTADO COMPARTIDO ENTRE PAGINAS
# =============================================================

for _clave, _valor in {"conversacion": [], "mensajes_api": [], "ciudad_clima": "Guadalajara",
                       "tema_noticias": "tecnología inteligencia artificial México"}.items():
    if _clave not in st.session_state:
        st.session_state[_clave] = _valor

SUGERENCIAS = ["¿Qué tengo pendiente?", "Métricas de ventas", "Cotiza un tóner HP 85A",
               "Prospecta despachos contables en Zapopan"]


def mandar_al_agente(texto, archivos=None):
    st.session_state.pendiente = {"texto": texto, "archivos": archivos or []}
    st.session_state.ir_a_agente = True


def _al_elegir_sugerencia(clave):
    valor = st.session_state.get(clave)
    if valor:
        mandar_al_agente(valor)
        st.session_state[clave] = None


def mostrar_aviso():
    aviso = st.session_state.pop("aviso", None)
    if aviso:
        st.toast(aviso)


# =============================================================
# PAGINA: HOY
# =============================================================

def encabezado():
    ahora = datetime.now(timezone(timedelta(hours=-6)))
    saludo = "Buenos días" if ahora.hour < 12 else ("Buenas tardes" if ahora.hour < 19 else "Buenas noches")
    dias = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "septiembre", "octubre", "noviembre", "diciembre"]
    fecha = f"{dias[ahora.weekday()]} {ahora.day} de {meses[ahora.month - 1]} de {ahora.year} · {ahora:%H:%M}"

    izq, der = st.columns([3, 1.4], vertical_alignment="center")
    with izq:
        st.markdown(f'<div class="k-h1">{saludo}, Oswaldo</div><div class="k-fecha">{fecha}</div>',
                    unsafe_allow_html=True)
    with der:
        clima = get_clima_cache(st.session_state.ciudad_clima)
        c1, c2 = st.columns([1.6, 1])
        with c1:
            with st.popover(f":material/partly_cloudy_day: {clima['temp']}° {st.session_state.ciudad_clima}",
                            use_container_width=True):
                st.markdown(f"**{clima['city']}** · {clima['desc']}  \n"
                            f"Mín {clima['min']}° / Máx {clima['max']}° · Humedad {clima['humidity']}% · "
                            f"Viento {clima['wind']} m/s")
                nueva = st.text_input("Cambiar ciudad", value=st.session_state.ciudad_clima)
                if st.button("Ver clima", use_container_width=True) and nueva.strip():
                    st.session_state.ciudad_clima = nueva.strip()
                    st.rerun()
        with c2:
            if st.button(":material/refresh: Actualizar", use_container_width=True):
                _refrescar()
                get_noticias.clear()
                get_clima_cache.clear()
                st.rerun()


def _kpi(etiqueta, numero, sub, fondo, icono, color):
    return (f'<div class="k-kpi"><div><div class="k-kpi-l">{etiqueta}</div>'
            f'<div class="k-kpi-n">{numero}</div><div class="k-kpi-s">{sub}</div></div>'
            f'<div class="k-kpi-i" style="background:{fondo}">{_svg(icono, color)}</div></div>')


def indicadores(d, t):
    if d["ok"]:
        n_pros = len(d["prospectos"])
        sub_pros = (f"Sin movimiento desde el {_fecha_corta(d['ultimo_mov_prospectos'])}"
                    if n_pros else "Todos contactados")
        n_cot = len(d["cotizaciones"])
        sub_cot = f"{_dinero(d['monto_borrador'])} sin enviar" if n_cot else "Nada pendiente de enviar"
        ren = d["renovaciones"]
        n_ren = ren if ren is not None else "—"
        sub_ren = "Sin licencias por vencer" if ren == 0 else ("Revisa la tabla de licencias" if ren is None else "Por vencer")
    else:
        n_pros = n_cot = n_ren = "—"
        sub_pros = sub_cot = sub_ren = "Sin conexión a Supabase"
    n_tar = len(t["pendientes"])
    altas = sum(1 for x in t["pendientes"] if x[4] in ("alta", "urgente"))
    sub_tar = "Todo al día" if not n_tar else (f"{altas} de prioridad alta" if altas else "Ninguna urgente")
    st.markdown(
        '<div class="k-kpis">'
        + _kpi("Prospectos sin contactar", n_pros, sub_pros, "#EDE7FB", "objetivo", "#6D28D9")
        + _kpi("Cotizaciones en borrador", n_cot, sub_cot, "#FEF3C7", "documento", "#92400E")
        + _kpi("Renovaciones · 45 días", n_ren, sub_ren, "#E0F2FE", "calendario", "#075985")
        + _kpi("Tareas pendientes", n_tar, sub_tar, "#DCFCE7", "check", "#166534")
        + '</div>', unsafe_allow_html=True)


def _fila_cotizacion(c):
    with st.container(key=f"fila_cot_{c['id']}"):
        a, b, e, g, p = st.columns([3, 1.2, 1.35, 1.35, 1.35], vertical_alignment="center")
        a.markdown(f'<div class="k-titulo">{_e(c["destino"])}</div>'
                   f'<div class="k-muted">{_e(c.get("folio"))} · {_fecha_corta(c.get("fecha"))}</div>',
                   unsafe_allow_html=True)
        b.markdown(f'<div class="k-monto">{_dinero(c.get("total"))}</div>', unsafe_allow_html=True)
        e.button("Enviada", key=f"env_{c['id']}", use_container_width=True,
                 on_click=accion_cotizacion, args=(c["id"], c.get("folio"), "enviada"))
        g.button("Ganada", key=f"gan_{c['id']}", use_container_width=True,
                 on_click=accion_cotizacion, args=(c["id"], c.get("folio"), "aceptada"))
        p.button("Perdida", key=f"per_{c['id']}", use_container_width=True,
                 on_click=accion_cotizacion, args=(c["id"], c.get("folio"), "rechazada"))


def _fila_prospecto(p):
    with st.container(key=f"fila_pros_{p['id']}"):
        a, b = st.columns([4, 1.6], vertical_alignment="center")
        detalle = " · ".join(x for x in [_e(p.get("giro")).capitalize(), _e(p.get("ciudad")),
                                         f"desde el {_fecha_corta(p.get('creado_en'))}"] if x)
        a.markdown(f'<div class="k-titulo k-trunc">{_e(p.get("nombre"))}</div>'
                   f'<div class="k-muted">{detalle}</div>', unsafe_allow_html=True)
        b.button(":material/call: Registrar contacto", key=f"con_{p['id']}", use_container_width=True,
                 on_click=accion_contacto, args=(p["id"], p.get("nombre", "")))


def tarjeta_seguimiento(d):
    with st.container(key="card_seguimiento"):
        st.markdown(_titulo('seguimiento', 'Seguimiento de hoy'), unsafe_allow_html=True)
        if not d["ok"]:
            st.info(f"No pude leer Supabase: {d['error']}")
            return

        cots = d["cotizaciones"]
        st.markdown(f'<div class="k-sub">Cotizaciones en borrador · mayor monto ({len(cots)})</div>',
                    unsafe_allow_html=True)
        if not cots:
            st.markdown('<div class="k-muted">No tienes cotizaciones sin enviar.</div>', unsafe_allow_html=True)
        for c in cots[:3]:
            _fila_cotizacion(c)
        if len(cots) > 3:
            with st.expander(f"Ver las {len(cots)}"):
                for c in cots[3:]:
                    _fila_cotizacion(c)

        pros = d["prospectos"]
        st.markdown(f'<div class="k-sub">Prospectos sin contactar · más antiguos ({len(pros)})</div>',
                    unsafe_allow_html=True)
        if not pros:
            st.markdown('<div class="k-muted">Todos tus prospectos ya tienen contacto.</div>',
                        unsafe_allow_html=True)
        for p in pros[:3]:
            _fila_prospecto(p)
        if len(pros) > 3:
            with st.expander(f"Ver los {len(pros)}"):
                for p in pros[3:]:
                    _fila_prospecto(p)


def tarjeta_pregunta_rapida():
    with st.container(key="card_pregunta"):
        st.markdown(_titulo('chat', 'Pregunta rápida al agente'), unsafe_allow_html=True)
        st.pills("Sugerencias", SUGERENCIAS, key="pills_hoy", label_visibility="collapsed",
                 on_change=_al_elegir_sugerencia, args=("pills_hoy",))
        entrada = st.chat_input("Pregúntale algo al agente…", key="chat_hoy",
                                accept_file="multiple", file_type=TIPOS_CHAT)
        if entrada:
            mandar_al_agente(entrada.text or "", [ArchivoMem(f.name, f.getvalue()) for f in entrada.files])
        st.page_link(PAGINA_AGENTE, label="La respuesta se abre en Agente · ir ahora", icon=":material/arrow_forward:")


def tarjeta_tareas(t):
    pend = t["pendientes"]
    with st.container(key="card_tareas"):
        st.markdown(_titulo('tareas', 'Tareas pendientes', f'<span class="k-badge">{len(pend)}</span>'),
                    unsafe_allow_html=True)
        if not pend:
            st.markdown(f'<div class="k-ok"><b>Estás al día.</b> {t["completadas"]} completadas en total.</div>',
                        unsafe_allow_html=True)
        for tid, titulo, desc, _estado, prio in pend:
            with st.container(key=f"fila_tarea_{tid}"):
                a, b = st.columns([5, 1], vertical_alignment="center")
                a.markdown(f'<span class="k-pill p-{_e(prio)}">{_e(prio).capitalize()}</span>'
                           f'<span class="k-titulo">{_e(titulo)}</span>'
                           + (f'<div class="k-muted">{_e(desc)}</div>' if desc else ""),
                           unsafe_allow_html=True)
                b.button("", key=f"done_{tid}", icon=":material/check:", help="Marcar como completada", use_container_width=True,
                         on_click=accion_completar, args=(tid, titulo))
        with st.form("nueva_tarea", clear_on_submit=True, border=False):
            titulo = st.text_input("Nueva tarea", placeholder="Ej: Llamar a PG Fiscal Group")
            c1, c2 = st.columns([1.4, 1], vertical_alignment="bottom")
            prio = c1.selectbox("Prioridad", ["media", "alta", "urgente", "baja"])
            if c2.form_submit_button("Agregar", type="primary", use_container_width=True) and titulo.strip():
                add_tarea(titulo.strip(), prioridad=prio)
                st.session_state.aviso = f"Tarea agregada: {titulo.strip()}."
                _refrescar()
                st.rerun()


def tarjeta_clientes(d):
    with st.container(key="card_clientes"):
        st.markdown(_titulo('clientes', 'Clientes'), unsafe_allow_html=True)
        if not d["ok"]:
            st.markdown('<div class="k-muted">Sin conexión a Supabase.</div>', unsafe_allow_html=True)
            return
        if not d["clientes"]:
            st.markdown('<div class="k-muted">Aún no tienes clientes registrados. Pídele al agente que '
                        'registre uno.</div>', unsafe_allow_html=True)
            return
        filas = []
        for c in d["clientes"][:6]:
            n, m = d["por_cliente"].get(c["id"], (0, 0))
            iniciales = "".join(p[0] for p in str(c.get("nombre", "?")).split()[:2]).upper()
            extra = f" · {n} cotizaciones en borrador · {_dinero(m)}" if n else ""
            filas.append(f'<div class="k-persona"><span class="k-avatar">{_e(iniciales)}</span><div>'
                         f'<div class="k-titulo">{_e(c.get("nombre"))}</div>'
                         f'<div class="k-muted">{_e(c.get("ciudad"))}{extra}</div></div></div>')
        st.markdown("".join(filas), unsafe_allow_html=True)


def tarjeta_noticias():
    with st.container(key="card_noticias"):
        a, b = st.columns([2, 1.3], vertical_alignment="center")
        a.markdown(_titulo('noticias', 'Noticias'), unsafe_allow_html=True)
        with b:
            with st.popover("Cambiar tema", use_container_width=True):
                tema = st.text_input("Tema", value=st.session_state.tema_noticias)
                if st.button("Buscar", use_container_width=True) and tema.strip():
                    st.session_state.tema_noticias = tema.strip()
                    st.rerun()
        st.markdown(f'<span class="k-chip">{_e(st.session_state.tema_noticias)}</span>', unsafe_allow_html=True)
        notas = get_noticias(st.session_state.tema_noticias)
        if not notas:
            st.markdown('<div class="k-muted">No encontré noticias de este tema por ahora.</div>',
                        unsafe_allow_html=True)
            return
        st.markdown("".join(
            f'<a class="k-nota" href="{_e(n["url"])}" target="_blank">'
            f'<div class="k-nota-t">{_e(n["title"])}</div>'
            f'<div class="k-nota-f">{_e(n["source"])}</div></a>' for n in notas[:4]),
            unsafe_allow_html=True)


def pagina_hoy():
    mostrar_aviso()
    if st.session_state.pop("ir_a_agente", False):
        st.switch_page(PAGINA_AGENTE)
    if not CLAVE_APP:
        st.warning("El dashboard no tiene contraseña. Agrega DASHBOARD_PASSWORD en los Secrets de "
                   "Streamlit Cloud (y en tu .env) para protegerlo.", icon=":material/lock_open:")
    encabezado()
    d = datos_negocio()
    t = datos_tareas()
    indicadores(d, t)
    izq, der = st.columns([1.75, 1], gap="large")
    with izq:
        tarjeta_seguimiento(d)
    with der:
        tarjeta_tareas(t)
        tarjeta_pregunta_rapida()
        tarjeta_clientes(d)
        tarjeta_noticias()
    if st.session_state.pop("ir_a_agente", False):
        st.switch_page(PAGINA_AGENTE)


# =============================================================
# PAGINA: AGENTE
# =============================================================

def tarjeta_herramientas():
    ventas = len(agente_core.TOOLS_VENTAS) + 1 + len(agente_core.TOOLS_LICENCIAS)
    memoria = len(agente_core.HERRAMIENTAS_MEMORIA)
    conteo = {"Ventas": ventas, "Generales": len(agente_core.HERRAMIENTAS) - ventas - memoria - 1,
              "Tareas y contactos": 1, "Memoria": memoria}
    partes = []
    for grupo, items in agente_core.GRUPOS:
        partes.append(f'<div class="k-grupo">{grupo} · {conteo[grupo]}</div>')
        for etiqueta, var in items:
            activa = (var is None) or bool(os.getenv(var))
            color = "#16A34A" if activa else "#D97706"
            texto = etiqueta if activa else f"{etiqueta}: falta configurar {var}"
            clase = "k-tool" if activa else "k-tool k-tool-off"
            partes.append(f'<div class="{clase}"><span class="k-dot" style="background:{color}"></span>{_e(texto)}</div>')
    with st.container(key="card_herramientas"):
        st.markdown(_titulo('herramientas', 'Herramientas', f'<span class="k-badge">{len(agente_core.HERRAMIENTAS)}</span>')
                    + "".join(partes), unsafe_allow_html=True)


def _mostrar_mensaje(i, m):
    es_usuario = m["rol"] == "user"
    with st.chat_message("user" if es_usuario else "assistant",
                         avatar=":material/person:" if es_usuario else ":material/smart_toy:"):
        if m.get("herramientas"):
            st.caption("Usó: " + ", ".join(dict.fromkeys(m["herramientas"])))
        if m.get("texto"):
            st.markdown(m["texto"])
        for ruta in m.get("imagenes", []):
            if Path(ruta).exists():
                st.image(ruta, width=260)
        for j, adj in enumerate(m.get("adjuntos", [])):
            ruta = Path(adj["ruta"])
            if not ruta.exists():
                st.caption(f"El archivo {ruta.name} ya no está en el servidor; pídeselo de nuevo al agente.")
            elif adj["tipo"] == "imagen":
                st.image(str(ruta), use_container_width=True)
            else:
                mime = "application/pdf" if ruta.suffix.lower() == ".pdf" else "application/octet-stream"
                st.download_button(f"Descargar {ruta.name}", ruta.read_bytes(), file_name=ruta.name,
                                   mime=mime, key=f"dl_{i}_{j}", icon=":material/download:")


def procesar_pregunta(pendiente, zona_chat):
    texto = pendiente.get("texto", "")
    archivos = pendiente.get("archivos", [])
    contenido = construir_contenido_mensaje(texto, archivos)

    mostrado = texto
    if archivos:
        mostrado += ("\n\n" if mostrado else "") + "📎 " + ", ".join(a.name for a in archivos)
    imagenes = [str(UPLOADS_DIR / a.name) for a in archivos
                if Path(a.name).suffix.lower() in EXTENSIONES_IMAGEN]
    st.session_state.conversacion.append({"rol": "user", "texto": mostrado, "imagenes": imagenes})

    mensajes = agente_core.recortar_historial(
        st.session_state.mensajes_api + [{"role": "user", "content": contenido}])
    with zona_chat:
        _mostrar_mensaje(len(st.session_state.conversacion) - 1, st.session_state.conversacion[-1])
        with st.chat_message("assistant", avatar=":material/smart_toy:"):
            with st.status("Pensando…") as estado:
                r = agente_core.responder(mensajes, al_usar_herramienta=lambda n: estado.write(f"Usando {n}"))
                estado.update(label="Listo", state="error" if r["error"] else "complete")

    st.session_state.mensajes_api = r["mensajes"]
    st.session_state.conversacion.append({"rol": "assistant", "texto": r["texto"],
                                          "herramientas": r["herramientas"], "adjuntos": r["adjuntos"]})
    st.rerun()


def pagina_agente():
    mostrar_aviso()
    a, b = st.columns([3, 1], vertical_alignment="center")
    a.markdown('<div class="k-h1">Agente</div><div class="k-fecha">Un solo agente con 26 herramientas: '
               'el mismo de la página Hoy</div>', unsafe_allow_html=True)
    if b.button(":material/add_comment: Nueva conversación", use_container_width=True):
        st.session_state.conversacion = []
        st.session_state.mensajes_api = []
        st.rerun()

    if not os.getenv("ANTHROPIC_API_KEY"):
        st.error("Falta ANTHROPIC_API_KEY: el agente no puede responder.")

    col_h, col_c = st.columns([1, 3], gap="large")
    with col_h:
        tarjeta_herramientas()
    with col_c:
        with st.container(key="card_conversacion"):
            zona_chat = st.container(height=560, border=False)
            with zona_chat:
                if not st.session_state.conversacion:
                    st.markdown('<div class="k-muted" style="padding:12px 4px">Pregunta por tus tareas, '
                                'tus clientes o pide una cotización. Puedes adjuntar PDF, Excel, CSV o '
                                'imágenes.</div>', unsafe_allow_html=True)
                    st.pills("Sugerencias", SUGERENCIAS, key="pills_agente", label_visibility="collapsed",
                             on_change=_al_elegir_sugerencia, args=("pills_agente",))
                for i, m in enumerate(st.session_state.conversacion):
                    _mostrar_mensaje(i, m)
            entrada = st.chat_input("Escribe o adjunta PDF, Excel, CSV o imágenes…", key="chat_agente",
                                    accept_file="multiple", file_type=TIPOS_CHAT)

    st.session_state.pop("ir_a_agente", None)
    pendiente = st.session_state.pop("pendiente", None)
    if entrada:
        pendiente = {"texto": entrada.text or "",
                     "archivos": [ArchivoMem(f.name, f.getvalue()) for f in entrada.files]}
    if pendiente:
        procesar_pregunta(pendiente, zona_chat)


# =============================================================
# NAVEGACION
# =============================================================

PAGINA_HOY = st.Page(pagina_hoy, title="Hoy", icon=":material/today:", url_path="hoy", default=True)
PAGINA_AGENTE = st.Page(pagina_agente, title="Agente", icon=":material/smart_toy:", url_path="agente")

st.navigation([PAGINA_HOY, PAGINA_AGENTE], position="top").run()
