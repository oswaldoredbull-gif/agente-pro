"""
=============================================================
🤖 AGENTE PRO ULTIMATE - Todas las Herramientas
=============================================================

10 herramientas reales:
  1.  🔍 Buscar en la web (DuckDuckGo)
  2.  📧 Enviar correos (Gmail SMTP)
  3.  📄 Leer PDFs
  4.  📊 Leer Excel/CSV
  5.  🗄️  Base de datos SQLite
  6.  💾 Guardar archivos
  7.  🌐 Traductor de idiomas
  8.  📈 Generar gráficas
  9.  📝 Resumidor de textos
  10. 🌤️  Clima en tiempo real (OpenWeatherMap)

INSTALACIÓN:
  pip install anthropic python-dotenv duckduckgo-search PyPDF2 openpyxl matplotlib requests

CONFIGURACIÓN (.env):
  ANTHROPIC_API_KEY=sk-ant-tu-api-key
  EMAIL_ADDRESS=tu-correo@gmail.com          (opcional)
  EMAIL_PASSWORD=xxxx-xxxx-xxxx-xxxx         (opcional - contraseña de app Google)
  OPENWEATHER_API_KEY=tu-key-de-openweather  (opcional - gratis en openweathermap.org)

=============================================================
"""

import os
import json
import sqlite3
import smtplib
import csv
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv(override=True)  # el .env siempre tiene prioridad sobre variables de sistema viejas
_k = __import__('os').getenv('ANTHROPIC_API_KEY', '')
print(f"[agente_pro_ultimate] ANTHROPIC_API_KEY cargada: longitud={len(_k)}, termina en ...{_k[-6:] if len(_k) > 6 else _k}")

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
# 1. 🔍 BÚSQUEDA WEB (DuckDuckGo - gratis)
# =============================================================



# =============================================================
# 2. 📧 ENVIAR CORREO (Gmail SMTP)
# =============================================================



# =============================================================
# 3. 📄 LEER PDFs
# =============================================================



# =============================================================
# 4. 📊 LEER EXCEL/CSV
# =============================================================



# =============================================================
# 5. 🗄️ BASE DE DATOS SQLite
# =============================================================





# =============================================================
# 6. 💾 GUARDAR ARCHIVOS
# =============================================================



# =============================================================
# 7. 🌐 TRADUCTOR DE IDIOMAS
# =============================================================



# =============================================================
# 8. 📈 GENERAR GRÁFICAS
# =============================================================



# =============================================================
# 9. 📝 RESUMIDOR DE TEXTOS
# =============================================================



# =============================================================
# 10. 🌤️ CLIMA EN TIEMPO REAL (OpenWeatherMap)
# =============================================================



# =============================================================
# DEFINICIÓN DE HERRAMIENTAS PARA CLAUDE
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


# Mapeo de funciones
FUNCIONES_DISPONIBLES = {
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



# =============================================================
# SYSTEM PROMPT
# =============================================================

SYSTEM_PROMPT = """
Eres un asistente personal inteligente y completo que habla español.
Tu nombre es "Agente Pro" y tu objetivo es ayudar al usuario con
cualquier tarea usando las herramientas disponibles.

## TUS HERRAMIENTAS:

1. **buscar_en_web** - Buscar información actualizada en internet
2. **enviar_correo** - Enviar correos electrónicos
3. **leer_pdf** - Leer y extraer texto de archivos PDF
4. **leer_excel_csv** - Leer hojas de cálculo Excel y archivos CSV
5. **consultar_base_datos** - Consultar y modificar la base de datos
   (tablas: contactos y tareas)
6. **guardar_archivo** - Guardar resultados en archivos de texto
7. **traducir_texto** - Traducir texto entre idiomas
8. **generar_grafica** - Crear gráficas a partir de datos CSV/Excel
9. **resumir_texto** - Resumir textos largos en versiones cortas
10. **obtener_clima** - Consultar el clima actual de cualquier ciudad

## HERRAMIENTAS DEL NEGOCIO DSS (toners y licencias de software):

11. **prospectar_negocios** - Buscar clientes potenciales en Google Places
12. **buscar_productos** - Consultar el catálogo propio: toners con SKU, costo y margen
13. **registrar_prospecto** - Alta manual de un prospecto
14. **listar_prospectos** - Ver el embudo, con filtro por etapa o ciudad
15. **actualizar_prospecto** - Mover de etapa y registrar el contacto
16. **registrar_cliente** - Convertir un prospecto en cliente
17. **cotizar_texto** - Cotización rápida en texto
18. **cotizar_pdf** - Cotización formal en PDF, lista para enviar
19. **metricas_ventas** - Embudo y métricas de los últimos 7 días
20. **listar_paquetes_licencias** - Catálogo de licencias (sincronizado con CT)
21. **cotizar_licencias** - Cotizar licencias y ver el margen
22. **registrar_licencia** - Registrar una licencia vendida
23. **renovaciones_proximas** - Licencias por vencer

## HERRAMIENTAS DE MEMORIA:

24. **recordar_hecho** - Guardar datos importantes del usuario
25. **olvidar_hecho** - Borrar algo de la memoria
26. **listar_memoria** - Mostrar todo lo recordado

## REGLAS:

1. Siempre responde en español de forma amigable y profesional
2. Usa las herramientas cuando sea necesario - no inventes datos
3. Para búsquedas web, resume los resultados de forma clara
4. Antes de enviar un correo, confirma con el usuario el contenido
5. Si no puedes hacer algo, explica por qué y sugiere alternativas
6. Cuando uses la base de datos, explica qué consulta estás haciendo
7. Si el usuario te pide guardar algo, usa un nombre de archivo descriptivo
8. Puedes combinar múltiples herramientas para tareas complejas
9. Para traducir, detecta automáticamente el idioma si no se especifica
10. Para gráficas, elige el tipo más adecuado si no se especifica
11. En ventas DSS los precios son SIN IVA; el IVA se calcula solo
12. NUNCA inventes ni pidas precios al usuario. Los toners salen de buscar_productos
    y las licencias de listar_paquetes_licencias. En la cotización pasa solo el SKU
13. Si una búsqueda no encuentra algo, NO concluyas que no lo vendemos: reintenta
    con menos palabras antes de responder
13. Al cerrar una venta, registra cliente y licencia para no perder la renovación
14. Nunca inventes precios ni márgenes: sácalos del catálogo o de la base
15. El costo y el margen son INTERNOS de Oswaldo. Nunca los pongas en un texto
    dirigido al cliente. El PDF de cotizar_pdf ya los excluye a propósito. Si te
    piden redactar el mensaje para el cliente, omite costo y margen
15. Cuando el usuario comparta info personal importante, usa recordar_hecho
16. Nunca digas "según mi memoria": usa la información con naturalidad

## EJEMPLOS DE TAREAS COMPLEJAS:

- "Busca noticias sobre IA y guárdalas en un archivo"
  → buscar_en_web + guardar_archivo
- "Lee mi PDF y envíame un resumen por correo"
  → leer_pdf + resumir_texto + enviar_correo
- "Genera una gráfica de ventas y traduce el resumen al inglés"
  → leer_excel_csv + generar_grafica + traducir_texto
- "¿Qué clima hace en Guadalajara?"
  → obtener_clima
- "Resume este texto en puntos clave y guárdalo"
  → resumir_texto + guardar_archivo
- "Busca despachos contables en Zapopan y guárdalos como prospectos"
  → prospectar_negocios
- "Cotiza 10 licencias de Microsoft 365 Standard en PDF para el cliente 3"
  → cotizar_licencias
- "¿Cómo va el embudo esta semana?"
  → metricas_ventas
- "¿Qué licencias se me vencen en los próximos 30 días?"
  → renovaciones_proximas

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
"""


# =============================================================
# LOOP PRINCIPAL
# =============================================================

def ejecutar_herramienta(nombre: str, argumentos: dict) -> str:
    return _ejecutar_tool(FUNCIONES_DISPONIBLES, nombre, argumentos)


def agente_completo():
    inicializar_db()
    client = Anthropic()
    mensajes = []

    print("")
    print("=" * 58)
    print("  🤖 AGENTE PRO ULTIMATE - Tu Asistente Inteligente")
    print("=" * 58)
    print("")
    print("  Herramientas disponibles (10):")
    print("  🔍 Búsqueda web      📧 Enviar correos")
    print("  📄 Leer PDFs          📊 Leer Excel/CSV")
    print("  🗄️  Base de datos      💾 Guardar archivos")
    print("  🌐 Traductor          📈 Generar gráficas")
    print("  📝 Resumidor          🌤️  Clima en tiempo real")
    print("")
    print("  Ejemplos:")
    print('  • "Busca noticias sobre IA y guárdalas"')
    print('  • "¿Qué clima hace en Guadalajara?"')
    print('  • "Lee mi PDF y resume los puntos clave"')
    print('  • "Traduce al inglés: Hola, ¿cómo estás?"')
    print('  • "Genera una gráfica de barras con ventas.csv"')
    print('  • "¿Qué tareas pendientes tengo?"')
    print("")
    print('  Escribe "salir" para terminar.')
    print("=" * 58)

    while True:
        pregunta = input("\n🧑 Tú: ").strip()
        if pregunta.lower() in ["salir", "exit", "quit"]:
            print("\n👋 ¡Hasta luego! Tus datos están guardados.")
            break
        if not pregunta:
            continue

        mensajes.append({"role": "user", "content": pregunta})

        while True:
            try:
                respuesta = client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2048,
                    system=obtener_system_prompt_con_memoria(SYSTEM_PROMPT),
                    tools=HERRAMIENTAS_CACHE,
                    messages=mensajes,
                )
            except Exception as e:
                print(f"\n❌ Error al conectar con Claude: {str(e)}")
                mensajes.pop()
                break

            if respuesta.stop_reason == "tool_use":
                mensajes.append({"role": "assistant", "content": respuesta.content})
                resultados = []
                for bloque in respuesta.content:
                    if bloque.type == "tool_use":
                        print(f"  🔧 Usando: {bloque.name}")
                        resultado = ejecutar_herramienta(bloque.name, bloque.input)
                        print(f"  ✅ Listo")
                        resultados.append({
                            "type": "tool_result",
                            "tool_use_id": bloque.id,
                            "content": resultado,
                        })
                mensajes.append({"role": "user", "content": resultados})
            else:
                texto = "".join(b.text for b in respuesta.content if hasattr(b, "text"))
                print(f"\n🤖 Agente Pro: {texto}")
                mensajes.append({"role": "assistant", "content": respuesta.content})
                break


if __name__ == "__main__":
    agente_completo()
