"""
=============================================================
SISTEMA MULTI-AGENTE - Coordinador / Investigador / Escritor
=============================================================

Rescatado de _archivo_2026-06/multi_agente.py (junio 2026).
Las clases y los prompts son los originales, sin cambios.

Lo unico que cambio: las herramientas ya no son copias locales,
se toman de tools_core.py. Cada rol recibe un subconjunto de las
10 base, con los esquemas y funciones buenos.

Para ampliar lo que puede hacer un rol, agrega el nombre de la
herramienta a TOOLS_POR_ROL. Nombres disponibles:
  buscar_en_web, enviar_correo, leer_pdf, leer_excel_csv,
  consultar_base_datos, guardar_archivo, traducir_texto,
  generar_grafica, resumir_texto, obtener_clima

EJECUCION:
  venv\Scripts\python.exe multiagente_core.py
=============================================================
"""

import os
import json
from datetime import datetime

from dotenv import load_dotenv
from anthropic import Anthropic

load_dotenv(override=True)

from tools_core import HERRAMIENTAS_BASE, FUNCIONES_BASE

# Mismos roles y mismas herramientas que tenia multi_agente.py en junio.
TOOLS_POR_ROL = {
    "investigador": ["buscar_en_web", "leer_pdf", "leer_excel_csv"],
    "escritor":     ["guardar_archivo", "traducir_texto"],
}


def _esquemas(nombres):
    """Saca de tools_core los esquemas de las herramientas pedidas."""
    porname = {h["name"]: h for h in HERRAMIENTAS_BASE}
    faltan = [n for n in nombres if n not in porname]
    if faltan:
        raise ValueError("herramientas inexistentes en tools_core: %s" % faltan)
    return [porname[n] for n in nombres]


def _funciones(nombres):
    return {n: FUNCIONES_BASE[n] for n in nombres}


HERRAMIENTAS_INVESTIGADOR = _esquemas(TOOLS_POR_ROL["investigador"])
FUNCIONES_INVESTIGADOR    = _funciones(TOOLS_POR_ROL["investigador"])
HERRAMIENTAS_ESCRITOR     = _esquemas(TOOLS_POR_ROL["escritor"])
FUNCIONES_ESCRITOR        = _funciones(TOOLS_POR_ROL["escritor"])


# --- prompts (originales) ---
PROMPT_INVESTIGADOR = """
Eres un agente investigador experto. Tu trabajo es buscar, recopilar y
organizar información de forma exhaustiva y precisa.

REGLAS:
1. Siempre busca en múltiples fuentes cuando sea posible
2. Organiza los hallazgos por temas o categorías
3. Incluye datos específicos: números, fechas, nombres, estadísticas
4. Distingue hechos de opiniones
5. Cita las fuentes cuando sea posible
6. Si no encuentras información suficiente, dilo claramente
7. Responde en español

FORMATO DE SALIDA:
Organiza tu investigación así:
- HALLAZGOS PRINCIPALES: Los datos más importantes
- DATOS Y ESTADÍSTICAS: Números relevantes
- FUENTES: De dónde obtuviste la información
- CONTEXTO ADICIONAL: Información de fondo útil
"""

PROMPT_ESCRITOR = """
Eres un agente escritor profesional. Tu trabajo es tomar datos e información
en bruto y transformarlos en documentos bien escritos, claros y atractivos.

REGLAS:
1. Escribe en español de forma profesional pero accesible
2. Usa una estructura clara con secciones y subtítulos
3. Transforma datos crudos en narrativas coherentes
4. Agrega contexto y conexiones entre los datos
5. Usa un tono apropiado al tipo de documento solicitado
6. Incluye una introducción y conclusión
7. Si te piden guardar, usa la herramienta guardar_archivo

TIPOS DE DOCUMENTOS QUE PUEDES CREAR:
- Artículos informativos
- Reportes ejecutivos
- Resúmenes de investigación
- Publicaciones para blog
- Documentos técnicos
- Emails profesionales
- Presentaciones (en texto)
"""

PROMPT_COORDINADOR = """
Eres el agente coordinador de un sistema multi-agente. Tu trabajo es analizar
la solicitud del usuario y crear un plan de trabajo.

AGENTES DISPONIBLES:
1. INVESTIGADOR: Busca información en web, lee PDFs y archivos Excel/CSV.
   Úsalo para: noticias, datos, estadísticas, investigación.
2. ESCRITOR: Redacta documentos profesionales y los guarda en archivos.
   Úsalo para: artículos, reportes, resúmenes, emails.

REGLAS:
1. Analiza la solicitud y decide qué agentes necesitas
2. Responde SOLO con un JSON válido (sin texto adicional, sin backticks)
3. Si solo necesitas investigar, usa solo el investigador
4. Si solo necesitas escribir algo creativo (sin investigación), usa solo el escritor
5. Para tareas complejas, usa ambos: primero investigador, luego escritor

FORMATO DE RESPUESTA (solo JSON, nada más):
{
  "plan": "descripción breve del plan",
  "pasos": [
    {
      "agente": "investigador",
      "tarea": "descripción detallada de lo que debe hacer"
    },
    {
      "agente": "escritor",
      "tarea": "descripción detallada de lo que debe escribir"
    }
  ]
}
"""


# --- clases (originales) ---
class Agente:
    """Clase base para todos los agentes."""

    def __init__(self, nombre, emoji, system_prompt, herramientas, funciones):
        self.nombre = nombre
        self.emoji = emoji
        self.system_prompt = system_prompt
        self.herramientas = herramientas
        self.funciones = funciones
        self.client = Anthropic()

    def ejecutar(self, tarea, contexto=""):
        """Ejecuta una tarea y devuelve el resultado."""
        print(f"\n  {self.emoji} {self.nombre} trabajando...")

        prompt = tarea
        if contexto:
            prompt = f"CONTEXTO PREVIO (datos de otros agentes):\n{contexto}\n\nTAREA:\n{tarea}"

        mensajes = [{"role": "user", "content": prompt}]

        while True:
            try:
                respuesta = self.client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2048,
                    system=self.system_prompt,
                    tools=self.herramientas,
                    messages=mensajes,
                )
            except Exception as e:
                return f"Error en {self.nombre}: {str(e)}"

            if respuesta.stop_reason == "tool_use":
                mensajes.append({"role": "assistant", "content": respuesta.content})
                resultados = []

                for bloque in respuesta.content:
                    if bloque.type == "tool_use":
                        nombre_tool = bloque.name
                        print(f"    🔧 {nombre_tool}")

                        if nombre_tool in self.funciones:
                            resultado = self.funciones[nombre_tool](bloque.input)
                        else:
                            resultado = f"Herramienta '{nombre_tool}' no disponible."

                        resultados.append({
                            "type": "tool_result",
                            "tool_use_id": bloque.id,
                            "content": resultado,
                        })

                mensajes.append({"role": "user", "content": resultados})
            else:
                texto = "".join(b.text for b in respuesta.content if hasattr(b, "text"))
                print(f"  ✅ {self.nombre} terminó")
                return texto


class SistemaMultiAgente:
    """Orquesta la colaboración entre agentes."""

    def __init__(self):
        self.client = Anthropic()

        self.investigador = Agente(
            nombre="Investigador",
            emoji="🔍",
            system_prompt=PROMPT_INVESTIGADOR,
            herramientas=HERRAMIENTAS_INVESTIGADOR,
            funciones=FUNCIONES_INVESTIGADOR,
        )

        self.escritor = Agente(
            nombre="Escritor",
            emoji="✍️",
            system_prompt=PROMPT_ESCRITOR,
            herramientas=HERRAMIENTAS_ESCRITOR,
            funciones=FUNCIONES_ESCRITOR,
        )

    def planificar(self, solicitud):
        """El coordinador analiza la solicitud y crea un plan."""
        print("\n  🎯 Coordinador analizando solicitud...")

        try:
            respuesta = self.client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=500,
                system=PROMPT_COORDINADOR,
                messages=[{"role": "user", "content": solicitud}],
            )

            texto = "".join(b.text for b in respuesta.content if hasattr(b, "text"))

            # Limpiar posibles backticks
            texto = texto.strip()
            if texto.startswith("```"):
                texto = texto.split("\n", 1)[1] if "\n" in texto else texto[3:]
            if texto.endswith("```"):
                texto = texto[:-3]
            texto = texto.strip()

            plan = json.loads(texto)
            print(f"  📋 Plan: {plan['plan']}")
            print(f"  📊 Pasos: {len(plan['pasos'])}")
            return plan

        except json.JSONDecodeError as e:
            print(f"  ⚠️ Error parseando plan, usando modo directo")
            # Fallback: si no puede parsear, envía todo al investigador + escritor
            return {
                "plan": "Investigar y escribir sobre el tema",
                "pasos": [
                    {"agente": "investigador", "tarea": f"Investiga sobre: {solicitud}"},
                    {"agente": "escritor", "tarea": f"Con la investigación anterior, escribe un documento sobre: {solicitud}"}
                ]
            }
        except Exception as e:
            print(f"  ❌ Error: {str(e)}")
            return None

    def ejecutar(self, solicitud):
        """Ejecuta el flujo completo: planificar → investigar → escribir."""

        # Paso 1: Planificar
        plan = self.planificar(solicitud)
        if not plan:
            return "Error al crear el plan de trabajo."

        # Paso 2: Ejecutar cada paso del plan
        contexto_acumulado = ""
        resultado_final = ""

        for i, paso in enumerate(plan["pasos"], 1):
            agente_nombre = paso["agente"].lower()
            tarea = paso["tarea"]

            print(f"\n  {'─' * 40}")
            print(f"  Paso {i}/{len(plan['pasos'])}: {agente_nombre.upper()}")
            print(f"  Tarea: {tarea[:80]}...")

            if agente_nombre == "investigador":
                resultado = self.investigador.ejecutar(tarea, contexto_acumulado)
                contexto_acumulado += f"\n\nRESULTADOS DEL INVESTIGADOR:\n{resultado}"

            elif agente_nombre == "escritor":
                resultado = self.escritor.ejecutar(tarea, contexto_acumulado)
                resultado_final = resultado

            else:
                print(f"  ⚠️ Agente '{agente_nombre}' no reconocido, saltando...")
                continue

        # Si no hubo escritor, el resultado es lo que recopiló el investigador
        if not resultado_final:
            resultado_final = contexto_acumulado

        return resultado_final


def main():
    sistema = SistemaMultiAgente()

    print("")
    print("=" * 58)
    print("  🤖 SISTEMA MULTI-AGENTE")
    print("  Investigador + Escritor colaborando")
    print("=" * 58)
    print("")
    print("  Agentes disponibles:")
    print("  🔍 Investigador — busca y analiza datos")
    print("  ✍️  Escritor — redacta documentos profesionales")
    print("  🎯 Coordinador — orquesta la colaboración")
    print("")
    print("  Ejemplos de tareas:")
    print('  • "Investiga sobre IA en México y escribe un artículo"')
    print('  • "Busca las últimas noticias de tecnología y')
    print('     hazme un resumen ejecutivo"')
    print('  • "Investiga sobre energía solar y escribe un')
    print('     reporte guardándolo en energia_solar.md"')
    print('  • "Escribe un email profesional presentando mi')
    print('     empresa de software"')
    print("")
    print('  Escribe "salir" para terminar.')
    print("=" * 58)

    while True:
        solicitud = input("\n🧑 Tú: ").strip()
        if solicitud.lower() in ["salir", "exit", "quit"]:
            print("\n👋 ¡Hasta luego!")
            break
        if not solicitud:
            continue

        print("\n" + "=" * 50)
        print("  🚀 Iniciando sistema multi-agente...")
        print("=" * 50)

        resultado = sistema.ejecutar(solicitud)

        print(f"\n{'=' * 50}")
        print("  📄 RESULTADO FINAL")
        print(f"{'=' * 50}")
        print(f"\n{resultado}")


if __name__ == "__main__":
    main()
