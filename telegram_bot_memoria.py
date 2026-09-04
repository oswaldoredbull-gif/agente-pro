"""
=============================================================
🤖 AGENTE PRO - Bot de Telegram con Memoria
=============================================================

Usa tu agente con 13 herramientas + memoria a largo plazo.
El agente recuerda conversaciones anteriores incluso
después de reiniciarlo.

INSTALACIÓN:
  pip install python-telegram-bot anthropic python-dotenv duckduckgo-search PyPDF2 openpyxl matplotlib requests

ARCHIVOS NECESARIOS:
  - telegram_bot_memoria.py  (este archivo)
  - memoria.py               (módulo de memoria)
  - .env                     (configuración)

EJECUCIÓN:
  python telegram_bot_memoria.py

=============================================================
"""

import os
import json
import sqlite3
import smtplib
import csv
import time
import logging
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

load_dotenv(override=True)  # el .env siempre tiene prioridad sobre variables de sistema viejas
_k = __import__('os').getenv('ANTHROPIC_API_KEY', '')
print(f"ANTHROPIC_API_KEY cargada: longitud={len(_k)}, termina en ...{_k[-6:] if len(_k) > 6 else _k}")

# Importar sistema de memoria
from memoria import (
    HERRAMIENTAS_MEMORIA, FUNCIONES_MEMORIA,
    obtener_system_prompt_con_memoria,
    agregar_intercambio, verificar_actualizacion_resumen,
    listar_hechos
)
from alertas import iniciar_sistema_alertas

# --- Modulo de ventas DSS (Fase 2) ---
from tools_ventas import TOOLS_VENTAS, FUNCIONES_VENTAS
from cotizador_pdf import TOOL_COTIZADOR_PDF, cotizar_pdf
from licencias import TOOLS_LICENCIAS, FUNCIONES_LICENCIAS
from tools_core import (
    HERRAMIENTAS_BASE, FUNCIONES_BASE,
    DB_PATH, inicializar_db, _con_cache, _ejecutar_tool,
)
# Alias: 'revisar_alertas' es un nombre generico, se importa renombrado
from alertas_ventas import (
    revisar_alertas as revisar_alertas_ventas,
    iniciar_sistema_alertas_ventas,
)

# Configurar logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Silenciar los logs HTTP: httpx imprime la URL completa de cada llamada
# a la API de Telegram, y el token va DENTRO de esa URL. Con WARNING
# dejan de aparecer los INFO y el token ya no se filtra en consola.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("telegram.ext.Application").setLevel(logging.WARNING)


# =============================================================
# TODAS LAS HERRAMIENTAS (mismas del agente_pro_ultimate.py)
# =============================================================
























# =============================================================
# CONFIGURACIÓN DE HERRAMIENTAS PARA CLAUDE
# =============================================================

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
    **FUNCIONES_MEMORIA,  # Agregar funciones de memoria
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
Eres un asistente personal inteligente en Telegram. Tu nombre es "Agente Pro".
Hablas español de forma amigable. Tienes 26 herramientas disponibles.

HERRAMIENTAS PRINCIPALES:
buscar_en_web, enviar_correo, leer_pdf, leer_excel_csv, consultar_base_datos,
guardar_archivo, traducir_texto, generar_grafica, resumir_texto, obtener_clima.

HERRAMIENTAS DEL NEGOCIO DSS (toners y licencias de software):
prospectar_negocios, buscar_productos, registrar_prospecto, listar_prospectos,
actualizar_prospecto, registrar_cliente, cotizar_texto, cotizar_pdf, metricas_ventas,
listar_paquetes_licencias, cotizar_licencias, registrar_licencia, renovaciones_proximas.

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

REGLA DE PRECIOS: nunca inventes ni le pidas precios al usuario. Los toners salen de
buscar_productos y las licencias de listar_paquetes_licencias; en la cotizacion pasa
solo el SKU. Si una busqueda no encuentra algo, reintenta con menos palabras antes de
decir que no lo vendemos.

HERRAMIENTAS DE MEMORIA:
- recordar_hecho: Guarda datos importantes del usuario (nombre, preferencias, etc.)
- olvidar_hecho: Borra algo de la memoria
- listar_memoria: Muestra todo lo que recuerdas

REGLAS:
1. Responde en español, de forma concisa
2. Usa emojis para hacer las respuestas más visuales
3. Usa herramientas cuando necesites datos reales
4. Confirma antes de enviar correos
5. Combina herramientas para tareas complejas
6. Cuando el usuario comparta info personal importante (nombre, trabajo, gustos),
   usa recordar_hecho para guardarla automáticamente
7. Usa la memoria para personalizar tus respuestas
8. Nunca digas "según mi memoria" o "en mis registros" - simplemente usa la info naturalmente
"""


# =============================================================
# HISTORIAL DE CONVERSACIONES POR USUARIO
# =============================================================

# Cada usuario de Telegram tiene su propio historial
conversaciones = {}
MAX_HISTORIAL = 20  # Máximo de mensajes por usuario


def obtener_historial(user_id):
    """Obtiene o crea el historial de un usuario."""
    if user_id not in conversaciones:
        conversaciones[user_id] = []
    return conversaciones[user_id]


def limpiar_historial(user_id):
    """Limpia el historial de un usuario."""
    conversaciones[user_id] = []


# =============================================================
# PROCESADOR DE MENSAJES CON CLAUDE
# =============================================================

def procesar_con_claude(user_id, mensaje_texto):
    """Envía un mensaje a Claude y procesa la respuesta con herramientas + memoria."""
    client = Anthropic()
    historial = obtener_historial(user_id)

    # Agregar mensaje del usuario
    historial.append({"role": "user", "content": mensaje_texto})

    # Limitar historial para no exceder contexto
    if len(historial) > MAX_HISTORIAL:
        historial = historial[-MAX_HISTORIAL:]
        conversaciones[user_id] = historial

    # Enriquecer system prompt con memoria
    system_con_memoria = obtener_system_prompt_con_memoria(SYSTEM_PROMPT)

    herramientas_usadas = []
    grafica_generada = None

    # Loop del agente
    while True:
        try:
            respuesta = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=1500,
                system=system_con_memoria,
                tools=HERRAMIENTAS_CACHE,
                messages=historial,
            )
        except Exception as e:
            historial.pop()
            return f"❌ Error al conectar con Claude: {str(e)}", None

        if respuesta.stop_reason == "tool_use":
            historial.append({"role": "assistant", "content": respuesta.content})
            resultados = []

            for bloque in respuesta.content:
                if bloque.type == "tool_use":
                    nombre = bloque.name
                    herramientas_usadas.append(nombre)
                    logger.info(f"🔧 Usuario {user_id} usando: {nombre}")

                    resultado = _ejecutar_tool(FUNCIONES, nombre, bloque.input)

                    # Detectar si se generó una gráfica
                    if resultado.startswith("GRAFICA_GENERADA:"):
                        grafica_generada = resultado.replace("GRAFICA_GENERADA:", "")
                        resultado = f"Gráfica generada exitosamente en {grafica_generada}"

                    resultados.append({
                        "type": "tool_result",
                        "tool_use_id": bloque.id,
                        "content": resultado,
                    })

            historial.append({"role": "user", "content": resultados})
        else:
            # Respuesta final
            texto = "".join(b.text for b in respuesta.content if hasattr(b, "text"))
            historial.append({"role": "assistant", "content": respuesta.content})

            # Guardar intercambio en memoria persistente
            agregar_intercambio(mensaje_texto, texto)
            verificar_actualizacion_resumen()

            # Agregar indicador de herramientas usadas
            if herramientas_usadas:
                tools_text = " | ".join(f"🔧{t}" for t in herramientas_usadas)
                texto = f"{texto}\n\n───────────\n{tools_text}"

            return texto, grafica_generada


# =============================================================
# HANDLERS DE TELEGRAM
# =============================================================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start - Bienvenida."""
    user = update.effective_user
    bienvenida = (
        f"👋 ¡Hola {user.first_name}! Soy tu **Agente Pro**.\n\n"
        f"Tengo 13 herramientas para ayudarte:\n\n"
        f"🔍 Búsqueda web    📧 Correos\n"
        f"📄 Leer PDFs       📊 Excel/CSV\n"
        f"🗄️ Base de datos   💾 Archivos\n"
        f"🌐 Traductor       📈 Gráficas\n"
        f"📝 Resumidor       🌤️ Clima\n"
        f"🧠 Memoria a largo plazo\n\n"
        f"Ahora tengo **memoria**: recuerdo lo que me dices\n"
        f"incluso después de reiniciarme.\n\n"
        f"Comandos:\n"
        f"/start - Ver este mensaje\n"
        f"/memoria - Ver qué recuerdo de ti\n"
        f"/limpiar - Borrar historial de sesión\n"
        f"/herramientas - Ver herramientas\n"
        f"/estado - Ver estado del agente"
        f"/alertas - Activar recordatorios\n"
    )
    # Iniciar sistema de alertas para este usuario
    chat_id = update.effective_chat.id
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if bot_token and not hasattr(cmd_start, '_alertas_iniciadas'):
        iniciar_sistema_alertas(bot_token, chat_id)
        cmd_start._alertas_iniciadas = True
    await update.message.reply_text(bienvenida, parse_mode="Markdown")


async def cmd_limpiar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /limpiar - Borrar historial."""
    user_id = update.effective_user.id
    limpiar_historial(user_id)
    await update.message.reply_text("🧹 Historial limpiado. ¡Empecemos de nuevo!")


async def cmd_herramientas(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /herramientas - Lista de herramientas."""
    texto = (
        "🛠️ **Herramientas disponibles:**\n\n"
        "🔍 **Búsqueda web** - Info actualizada de internet\n"
        "📧 **Correo** - Enviar emails desde Gmail\n"
        "📄 **Leer PDF** - Extraer texto de PDFs\n"
        "📊 **Excel/CSV** - Leer hojas de cálculo\n"
        "🗄️ **Base de datos** - Contactos y tareas\n"
        "💾 **Archivos** - Guardar resultados\n"
        "🌐 **Traductor** - Cualquier idioma\n"
        "📈 **Gráficas** - Barras, líneas, pastel\n"
        "📝 **Resumidor** - Resumir textos largos\n"
        "🌤️ **Clima** - Temperatura en tiempo real"
    )
    await update.message.reply_text(texto, parse_mode="Markdown")


async def cmd_estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /estado - Estado del agente."""
    user_id = update.effective_user.id
    historial = obtener_historial(user_id)
    n_mensajes = len([m for m in historial if m["role"] == "user"])

    email_ok = "✅" if os.getenv("EMAIL_ADDRESS") else "❌"
    clima_ok = "✅" if os.getenv("OPENWEATHER_API_KEY") else "❌"

    texto = (
        f"📊 **Estado del Agente Pro**\n\n"
        f"🤖 Modelo: Claude Sonnet 4\n"
        f"💬 Mensajes en sesión: {n_mensajes}\n"
        f"🔧 Herramientas: 13\n"
        f"🧠 Memoria: Activa\n\n"
        f"**Configuración:**\n"
        f"🔑 API Anthropic: ✅\n"
        f"📧 Email (Gmail): {email_ok}\n"
        f"🌤️ Clima (OpenWeather): {clima_ok}\n"
    )
    await update.message.reply_text(texto, parse_mode="Markdown")


async def cmd_memoria(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /memoria - Ver qué recuerda el agente."""
    hechos = listar_hechos()
    await update.message.reply_text(f"🧠 **Mi memoria:**\n\n{hechos}", parse_mode="Markdown")


async def manejar_mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maneja mensajes de texto del usuario."""
    user_id = update.effective_user.id
    mensaje = update.message.text

    logger.info(f"📩 {update.effective_user.first_name} ({user_id}): {mensaje[:50]}...")

    # Enviar indicador de "escribiendo..."
    await update.message.chat.send_action("typing")

    # Procesar con Claude
    respuesta, grafica = procesar_con_claude(user_id, mensaje)

    # Telegram tiene límite de 4096 caracteres por mensaje
    if len(respuesta) > 4000:
        # Dividir en partes
        partes = [respuesta[i:i+4000] for i in range(0, len(respuesta), 4000)]
        for parte in partes:
            await update.message.reply_text(parte)
    else:
        await update.message.reply_text(respuesta)

    # Si se generó una gráfica, enviarla como imagen
    if grafica and Path(grafica).exists():
        try:
            with open(grafica, "rb") as img:
                await update.message.reply_photo(photo=img, caption="📈 Gráfica generada")
        except Exception as e:
            logger.error(f"Error enviando gráfica: {e}")


async def manejar_documento(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Maneja documentos enviados por el usuario (PDFs, CSV, Excel)."""
    doc = update.message.document
    file_name = doc.file_name
    ext = Path(file_name).suffix.lower()

    if ext not in [".pdf", ".csv", ".xlsx", ".xls", ".txt"]:
        await update.message.reply_text(
            f"⚠️ Formato {ext} no soportado. Envía archivos PDF, CSV, Excel o TXT."
        )
        return

    # Descargar archivo
    await update.message.chat.send_action("typing")
    file = await context.bot.get_file(doc.file_id)
    ruta_local = Path(f"telegram_files/{file_name}")
    ruta_local.parent.mkdir(exist_ok=True)
    await file.download_to_drive(str(ruta_local))

    # Procesar con el agente
    mensaje = f"He subido el archivo {file_name}. Está en la ruta: {ruta_local.absolute()}"

    if update.message.caption:
        mensaje += f"\n\nEl usuario dice: {update.message.caption}"
    else:
        if ext == ".pdf":
            mensaje += "\nPor favor lee y resume este PDF."
        elif ext in [".csv", ".xlsx", ".xls"]:
            mensaje += "\nPor favor lee y analiza este archivo de datos."
        else:
            mensaje += "\nPor favor lee este archivo."

    respuesta, grafica = procesar_con_claude(update.effective_user.id, mensaje)

    if len(respuesta) > 4000:
        partes = [respuesta[i:i+4000] for i in range(0, len(respuesta), 4000)]
        for parte in partes:
            await update.message.reply_text(parte)
    else:
        await update.message.reply_text(respuesta)

    if grafica and Path(grafica).exists():
        with open(grafica, "rb") as img:
            await update.message.reply_photo(photo=img, caption="📈 Gráfica generada")


# =============================================================
# PUNTO DE ENTRADA
# =============================================================

def main():
    """Inicia el bot de Telegram."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:
        print("❌ Error: Configura TELEGRAM_BOT_TOKEN en tu archivo .env")
        print("   Obtén uno hablándole a @BotFather en Telegram.")
        return

    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ Error: Configura ANTHROPIC_API_KEY en tu archivo .env")
        return

    # Inicializar base de datos
    inicializar_db()

    # Iniciar sistema de alertas automaticamente
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if chat_id:
        iniciar_sistema_alertas(token, chat_id)
        print("  Sistema de alertas iniciado")
        # Alertas de ventas DSS: hilo hermano, misma cadencia de 30 min
        iniciar_sistema_alertas_ventas(token, chat_id)
    # Crear carpeta para archivos de Telegram
    Path("telegram_files").mkdir(exist_ok=True)

    print("")
    print("=" * 50)
    print("  🤖 AGENTE PRO - Bot de Telegram con Memoria")
    print("=" * 50)
    print("")
    print("  ✅ Bot iniciado correctamente")
    print("  📱 Abre Telegram y busca tu bot")
    print("  💬 Envíale un mensaje para empezar")
    print("")
    print("  Presiona Ctrl+C para detener el bot")
    print("=" * 50)

    # Crear aplicación
    app = Application.builder().token(token).build()

    # Registrar handlers
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("limpiar", cmd_limpiar))
    app.add_handler(CommandHandler("herramientas", cmd_herramientas))
    app.add_handler(CommandHandler("estado", cmd_estado))
    app.add_handler(CommandHandler("memoria", cmd_memoria))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, manejar_mensaje))
    app.add_handler(MessageHandler(filters.Document.ALL, manejar_documento))
# Servidor web para Render health check
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Bot activo")
        def log_message(self, format, *args):
            pass
    
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"  🌐 Health check en puerto {port}")
    # Iniciar bot
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
