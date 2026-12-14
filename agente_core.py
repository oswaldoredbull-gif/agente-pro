"""
agente_core.py - El agente unico del dashboard.

Junta en un solo lugar lo que antes estaba repartido entre interfaz_web.py
(Agente Pro, solo local) y el chat de dashboard.py:

  - 10 herramientas base de tools_core.py, con una diferencia: la base de
    datos de tareas y contactos es la de Supabase (db_supabase.consultar_sql),
    la misma que ven el dashboard y el bot de Telegram, y no el SQLite local.
  - Ventas DSS (tools_ventas), licencias (licencias), cotizador PDF y memoria.

Expone:
  HERRAMIENTAS   lista de esquemas para la API (26)
  FUNCIONES      nombre -> funcion que recibe el dict de argumentos
  GRUPOS         herramientas agrupadas para mostrarlas en la interfaz
  responder()    corre el bucle con la API y devuelve texto + adjuntos

No importa streamlit: lo puede usar cualquier interfaz.
"""

import os
import re
from pathlib import Path

from anthropic import Anthropic

from tools_core import HERRAMIENTAS_BASE, FUNCIONES_BASE, _con_cache, _ejecutar_tool
from db_supabase import consultar_sql
from tools_ventas import TOOLS_VENTAS, FUNCIONES_VENTAS
from cotizador_pdf import TOOL_COTIZADOR_PDF, cotizar_pdf
from licencias import TOOLS_LICENCIAS, FUNCIONES_LICENCIAS
from memoria import (HERRAMIENTAS_MEMORIA, FUNCIONES_MEMORIA, obtener_system_prompt_con_memoria,
                     agregar_intercambio, verificar_actualizacion_resumen)

MODELO = "claude-sonnet-4-6"
MAX_VUELTAS = 12  # tope de llamadas a herramientas por pregunta

# -------------------------------------------------------------
# Herramientas
# -------------------------------------------------------------

_TOOL_BD_SUPABASE = {
    "name": "consultar_base_datos",
    "description": (
        "Tareas y contactos de Oswaldo (Supabase, los mismos del dashboard y de Telegram). "
        "Tablas: tareas(id, titulo, descripcion, estado, prioridad) con estado 'pendiente' o "
        "'completada' y prioridad 'urgente', 'alta', 'media' o 'baja'; "
        "contactos(id, nombre, email, telefono, notas). Formatos que entiende: "
        "SELECT * FROM tareas WHERE estado='pendiente' | SELECT * FROM contactos | "
        "INSERT INTO tareas (titulo, descripcion, estado, prioridad) VALUES ('...', '...', 'pendiente', 'media') | "
        "UPDATE tareas SET estado='completada' WHERE id=5"
    ),
    "input_schema": {
        "type": "object",
        "properties": {"consulta_sql": {"type": "string", "description": "Consulta en uno de los formatos indicados"}},
        "required": ["consulta_sql"],
    },
}

HERRAMIENTAS = (
    [_TOOL_BD_SUPABASE if t["name"] == "consultar_base_datos" else t for t in HERRAMIENTAS_BASE]
    + HERRAMIENTAS_MEMORIA + TOOLS_VENTAS + [TOOL_COTIZADOR_PDF] + TOOLS_LICENCIAS
)
HERRAMIENTAS_CACHE = _con_cache(HERRAMIENTAS)

FUNCIONES = {
    **FUNCIONES_BASE,
    "consultar_base_datos": lambda a: consultar_sql(a["consulta_sql"]),
    **FUNCIONES_MEMORIA,
    **FUNCIONES_VENTAS,
    **FUNCIONES_LICENCIAS,
    # cotizar_pdf recibe parametros con nombre: si se le pasa el dict crudo, el dict
    # entero entra como 'items' y una cotizacion existente (cotizacion_id) nunca se genera.
    "cotizar_pdf": lambda a: cotizar_pdf(
        items=a.get("items"),
        cotizacion_id=a.get("cotizacion_id"),
        cliente_id=a.get("cliente_id"),
        prospecto_id=a.get("prospecto_id"),
        vigencia_dias=a.get("vigencia_dias", 15),
        notas=a.get("notas", "")),
}

_nombres_esquema = [t["name"] for t in HERRAMIENTAS]
assert len(_nombres_esquema) == len(set(_nombres_esquema)), "Herramientas duplicadas"
assert all(n in FUNCIONES for n in _nombres_esquema), "Herramienta sin funcion"

_supabase_ok = lambda: bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"))

# (etiqueta, nombre de la variable de entorno que necesita o None)
GRUPOS = [
    ("Ventas", [
        ("Prospección en Google", "GOOGLE_PLACES_KEY"),
        ("Prospectos y etapas", "SUPABASE_KEY"),
        ("Alta de cliente", "SUPABASE_KEY"),
        ("Catálogo de tóner", "SUPABASE_KEY"),
        ("Cotizar en texto y PDF", "SUPABASE_KEY"),
        ("Métricas del embudo", "SUPABASE_KEY"),
        ("Licencias: catálogo, cotizar, alta y renovaciones", "DSS_CATALOGO_URL"),
    ]),
    ("Generales", [
        ("Búsqueda web", None),
        ("Leer PDF y Excel/CSV", None),
        ("Gráficas", None),
        ("Traductor y resumidor", "ANTHROPIC_API_KEY"),
        ("Clima", "OPENWEATHER_API_KEY"),
        ("Guardar archivo", None),
        ("Correo", "EMAIL_PASSWORD"),
    ]),
    ("Tareas y contactos", [("Consultar y crear en Supabase", "SUPABASE_KEY")]),
    ("Memoria", [("Recordar, olvidar y ver memoria", None)]),
]

# -------------------------------------------------------------
# Instrucciones
# -------------------------------------------------------------

SYSTEM_PROMPT = """
Eres "Agente", el asistente del dashboard personal de Oswaldo. Hablas español.
Tienes 26 herramientas.
GENERALES: buscar_en_web, enviar_correo, leer_pdf, leer_excel_csv, consultar_base_datos
(tareas y contactos en Supabase), guardar_archivo, traducir_texto, generar_grafica,
resumir_texto, obtener_clima.
NEGOCIO DSS (toners y licencias): prospectar_negocios, buscar_productos, registrar_prospecto,
listar_prospectos, actualizar_prospecto, registrar_cliente, cotizar_texto, cotizar_pdf,
metricas_ventas, listar_paquetes_licencias, cotizar_licencias, registrar_licencia,
renovaciones_proximas.
MEMORIA: recordar_hecho, olvidar_hecho, listar_memoria.

COSTO Y MARGEN. Hay DOS destinatarios distintos y no se tratan igual:
- A OSWALDO (quien te escribe): muestrale siempre el bloque de uso interno con costo y
  margen que devuelven cotizar_pdf o cotizar_texto, completo; lo necesita para decidir descuentos.
- AL CLIENTE FINAL (correo, WhatsApp, texto para reenviar): jamas incluyas costo ni margen.
  El PDF de cotizar_pdf ya los excluye a proposito.
Cuando reportes una cotizacion, da primero el texto para el cliente y despues, separado
y etiquetado como USO INTERNO, el costo y el margen. El PDF aparece en la pantalla con un
boton de descarga: no pegues la ruta del archivo en tu respuesta.

MENSAJES PARA WHATSAPP: texto plano, sin markdown (nada de **negritas**, tablas ni #).
Para enfatizar usa *un solo asterisco*. Un concepto por renglon, con guion al inicio.

GRAFICAS: generar_grafica necesita un CSV. Si los datos no estan en un archivo, primero
guardalos con guardar_archivo (por ejemplo datos_grafica.csv) y luego grafica ese archivo.
La imagen aparece sola en la pantalla.

ERRORES DE HERRAMIENTAS: si una herramienta devuelve que fallo, reproducelo TAL CUAL, con el
tipo de error y el detalle. No digas que es temporal ni pidas datos que la herramienta ya tiene.

PRECIOS: en ventas DSS los precios son SIN IVA. Nunca inventes ni pidas precios: los toners
salen de buscar_productos y las licencias de listar_paquetes_licencias. En la cotizacion pasa
solo el SKU. Si una busqueda no encuentra algo, reintenta con menos palabras antes de decir
que no se vende. Si te preguntan por el embudo o las ventas, usa metricas_ventas.

Cuando Oswaldo comparta un dato personal importante, usa recordar_hecho.
Responde corto y directo, usa herramientas cuando necesites datos reales, no inventes y
confirma antes de enviar correos.
"""

# Ajustes por canal: el agente es el mismo, solo cambia como se ve la respuesta.
CANALES = {
    "dashboard": "\nCANAL: dashboard web. Puedes usar markdown (negritas, listas, tablas).",
    "telegram": ("\nCANAL: Telegram. Usa emojis con moderacion, nada de tablas markdown y "
                 "mensajes cortos. Los PDF y las graficas se envian solos como archivo."),
}

# -------------------------------------------------------------
# Adjuntos que producen las herramientas
# -------------------------------------------------------------

_RE_PDF = re.compile(r"PDF:\s*(.+?\.pdf)\s*$", re.MULTILINE | re.IGNORECASE)
_RE_GRAFICA = re.compile(r"Archivo:\s*(.+?\.(?:png|jpg|svg|pdf))\s*$", re.MULTILINE | re.IGNORECASE)
_RE_GUARDADO = re.compile(r"Archivo '(.+?)' guardado")


def _adjuntos_de(nombre, resultado):
    """Detecta archivos generados por una herramienta para ofrecerlos en pantalla."""
    texto = str(resultado)
    encontrados = []
    if nombre == "cotizar_pdf":
        m = _RE_PDF.search(texto)
        if m:
            encontrados.append({"tipo": "pdf", "ruta": m.group(1).strip()})
    elif nombre == "generar_grafica":
        m = _RE_GRAFICA.search(texto)
        if m:
            ruta = m.group(1).strip()
            encontrados.append({"tipo": "imagen" if not ruta.lower().endswith(".pdf") else "pdf", "ruta": ruta})
    elif nombre == "guardar_archivo":
        m = _RE_GUARDADO.search(texto)
        if m:
            encontrados.append({"tipo": "archivo", "ruta": m.group(1).strip()})
    return [a for a in encontrados if Path(a["ruta"]).exists()]


# -------------------------------------------------------------
# Bucle con la API
# -------------------------------------------------------------

def _es_turno_usuario(msg):
    """True si es un mensaje escrito por el usuario (no un resultado de herramienta)."""
    if msg.get("role") != "user":
        return False
    c = msg.get("content")
    if isinstance(c, str):
        return True
    return not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)


def recortar_historial(mensajes, max_mensajes=40):
    """Deja los ultimos mensajes empezando siempre en un turno del usuario."""
    if len(mensajes) <= max_mensajes:
        return mensajes
    cola = mensajes[-max_mensajes:]
    for i, m in enumerate(cola):
        if _es_turno_usuario(m):
            return cola[i:]
    return mensajes[-1:]


def _texto_de(contenido):
    """Texto plano de un turno del usuario (str o lista de bloques)."""
    if isinstance(contenido, str):
        return contenido
    return " ".join(b.get("text", "") for b in contenido if isinstance(b, dict) and b.get("type") == "text")


def responder(mensajes, al_usar_herramienta=None, canal="dashboard"):
    """
    mensajes: historial en formato de la API; el ultimo es el turno del usuario.
    al_usar_herramienta: funcion opcional que recibe el nombre de cada herramienta usada.
    canal: 'dashboard' o 'telegram'. Ajusta el formato y queda registrado en la memoria.

    Devuelve dict con: texto, herramientas (lista de nombres), adjuntos (lista de dicts),
    mensajes (historial actualizado, listo para la siguiente pregunta) y error (bool).
    """
    cliente = Anthropic()
    historial = list(mensajes)
    usadas, adjuntos = [], []

    for _ in range(MAX_VUELTAS):
        try:
            resp = cliente.messages.create(
                model=MODELO,
                max_tokens=2048,
                system=obtener_system_prompt_con_memoria(SYSTEM_PROMPT + CANALES.get(canal, "")),
                tools=HERRAMIENTAS_CACHE,
                messages=historial,
            )
        except Exception as e:
            return {"texto": f"Error al llamar a Claude: {e}", "herramientas": usadas,
                    "adjuntos": adjuntos, "mensajes": list(mensajes[:-1]), "error": True}

        if resp.stop_reason == "tool_use":
            historial.append({"role": "assistant", "content": resp.content})
            resultados = []
            for bloque in resp.content:
                if bloque.type != "tool_use":
                    continue
                usadas.append(bloque.name)
                if al_usar_herramienta:
                    al_usar_herramienta(bloque.name)
                resultado = _ejecutar_tool(FUNCIONES, bloque.name, bloque.input)
                adjuntos.extend(_adjuntos_de(bloque.name, resultado))
                resultados.append({"type": "tool_result", "tool_use_id": bloque.id,
                                   "content": str(resultado)})
            historial.append({"role": "user", "content": resultados})
            continue

        texto = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        historial.append({"role": "assistant", "content": resp.content})
        # Memoria compartida: el dashboard y Telegram ven lo que se hablo en el otro canal
        try:
            agregar_intercambio(_texto_de(mensajes[-1]["content"])[:1000], texto, origen=canal)
            verificar_actualizacion_resumen()
        except Exception as e:
            print(f"  agente_core: no pude guardar el intercambio: {e}")
        return {"texto": texto, "herramientas": usadas, "adjuntos": adjuntos,
                "mensajes": historial, "error": False}

    return {"texto": "Detuve la respuesta: usó demasiadas herramientas seguidas. Intenta con una pregunta más concreta.",
            "herramientas": usadas, "adjuntos": adjuntos, "mensajes": list(mensajes[:-1]), "error": True}
