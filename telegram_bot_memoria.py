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

# El agente (herramientas, instrucciones y bucle) es el mismo del dashboard: agente_core.py
import agente_core
from memoria import listar_hechos
from alertas import iniciar_sistema_alertas
from tools_core import inicializar_db  # SQLite de respaldo que usa alertas.py si no hay Supabase
from alertas_ventas import iniciar_sistema_alertas_ventas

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
    """Envía el mensaje al agente (agente_core) y regresa (texto, adjuntos)."""
    historial = agente_core.recortar_historial(
        obtener_historial(user_id) + [{"role": "user", "content": mensaje_texto}], MAX_HISTORIAL)

    r = agente_core.responder(
        historial, canal="telegram",
        al_usar_herramienta=lambda n: logger.info(f"🔧 Usuario {user_id} usando: {n}"))
    conversaciones[user_id] = r["mensajes"]

    texto = r["texto"] if not r["error"] else f"❌ {r['texto']}"
    if r["herramientas"]:
        tools_text = " | ".join(f"🔧{t}" for t in dict.fromkeys(r["herramientas"]))
        texto = f"{texto}\n\n───────────\n{tools_text}"
    return texto, r["adjuntos"]


async def enviar_respuesta(update: Update, texto, adjuntos):
    """Manda el texto (en partes si pasa el límite de Telegram) y los archivos generados."""
    for i in range(0, len(texto) or 1, 4000):
        await update.message.reply_text(texto[i:i + 4000] or "(sin respuesta)")
    for adj in adjuntos:
        ruta = Path(adj["ruta"])
        try:
            with open(ruta, "rb") as f:
                if adj["tipo"] == "imagen":
                    await update.message.reply_photo(photo=f, caption="📈 Gráfica generada")
                else:
                    await update.message.reply_document(document=f, filename=ruta.name)
        except Exception as e:
            logger.error(f"Error enviando {ruta.name}: {e}")


# =============================================================
# HANDLERS DE TELEGRAM
# =============================================================

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start - Bienvenida."""
    user = update.effective_user
    bienvenida = (
        f"👋 ¡Hola {user.first_name}! Soy tu **Agente Pro**.\n\n"
        f"Soy el mismo agente de tu dashboard: 26 herramientas\n"
        f"(ventas DSS, tareas, web, PDF, Excel, gráficas, clima, memoria).\n"
        f"Lo que me digas aquí también lo recuerdo en el dashboard.\n\n"
        f"Comandos:\n"
        f"/start - Ver este mensaje\n"
        f"/memoria - Ver qué recuerdo de ti\n"
        f"/limpiar - Borrar historial de sesión\n"
        f"/herramientas - Ver herramientas\n"
        f"/estado - Ver estado del agente\n"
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
    lineas = []
    for grupo, items in agente_core.GRUPOS:
        lineas.append(f"\n{grupo.upper()}")
        for etiqueta, var in items:
            activa = (var is None) or bool(os.getenv(var))
            lineas.append(f"{'✅' if activa else '⚠️'} {etiqueta}" + ("" if activa else f" (falta {var})"))
    texto = f"🛠️ {len(agente_core.HERRAMIENTAS)} herramientas\n" + "\n".join(lineas)
    # Sin parse_mode: los nombres de variables llevan guion bajo y rompen el Markdown de Telegram
    await update.message.reply_text(texto)


async def cmd_estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /estado - Estado del agente."""
    user_id = update.effective_user.id
    historial = obtener_historial(user_id)
    n_mensajes = len([m for m in historial if m["role"] == "user"])

    email_ok = "✅" if os.getenv("EMAIL_ADDRESS") else "❌"
    clima_ok = "✅" if os.getenv("OPENWEATHER_API_KEY") else "❌"

    texto = (
        f"📊 **Estado del Agente Pro**\n\n"
        f"🤖 Modelo: {agente_core.MODELO}\n"
        f"💬 Mensajes en sesión: {n_mensajes}\n"
        f"🔧 Herramientas: {len(agente_core.HERRAMIENTAS)}\n"
        f"🧠 Memoria: compartida con el dashboard\n\n"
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
    respuesta, adjuntos = procesar_con_claude(user_id, mensaje)
    await enviar_respuesta(update, respuesta, adjuntos)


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

    respuesta, adjuntos = procesar_con_claude(update.effective_user.id, mensaje)
    await enviar_respuesta(update, respuesta, adjuntos)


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
