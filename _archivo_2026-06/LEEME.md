# Archivo — versiones de junio 2026

Movidos aqui el 2026-09-03 al deduplicar las herramientas en `tools_core.py`.
No los lanzaba ningun .bat, no los importaba ningun .py, y render.yaml
corre `telegram_bot_memoria.py`, no `telegram_bot.py`.

## Sin nada que rescatar (0 definiciones unicas)

- `telegram_bot.py` — 21 defs, todas superadas por telegram_bot_memoria.py
- `agente_completo_v2.py` — 11 defs, todas superadas por agente_pro_ultimate.py

## Con algo que rescatar

- `multi_agente.py` — sistema Coordinador / Investigador / Escritor.
  Lo unico que no existe en ningun archivo activo:
    * `class Agente` (58 lineas) — loop generico de tool_use;
      recibe system_prompt + herramientas + funciones y ejecuta.
    * `class SistemaMultiAgente` (100 lineas) — orquesta investigador
      y escritor; el coordinador devuelve un plan en JSON.
  Sus 4 herramientas son copias viejas: al retomarlo, usar `tools_core`.

- `multi_agente_web.py` — la misma orquestacion en Streamlit
  (`ejecutar_agente`, `planificar`). Puerto 8520.

`traducir_texto_simple` aparece en ambos pero es una version pobre de
`traducir_texto`; no rescatarla.
