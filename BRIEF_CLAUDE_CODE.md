# BRIEF — Integración módulo de ventas DSS

Documento de contexto para Claude Code.
Proyecto: `C:\Users\omurillo\.gemini\antigravity\scratch\claude_agent\`

---

## Contexto del proyecto

Agente de IA en Python sobre la API de Anthropic (modelo `claude-sonnet-4-6`), con 13 tools ya funcionando. Componentes actuales:

| Archivo | Qué es |
|---|---|
| `agente_pro_ultimate.py` | Agente de consola/CLI |
| `interfaz_web.py` | App Streamlit (puerto 8510) |
| `telegram_bot_memoria.py` | Bot de Telegram desplegado en Render, con loop de alertas cada 30 min |
| `alertas.py` | Sistema de alertas existente |
| `db_supabase.py` | Conexión a Supabase PostgreSQL |
| `memoria.py` | Memoria persistente del agente |

Convenciones del proyecto:
- Entorno virtual: ejecutar siempre con `venv\Scripts\python.exe`
- Todos los scripts usan `load_dotenv(override=True)`
- Terminal: PowerShell en VS Code
- Windows — cuidado con `UnicodeDecodeError`, usar `encoding="utf-8"` al leer archivos
- Repo GitHub: `oswaldoredbull-gif/agente-pro` (Render redespliega al push)

---

## Archivos nuevos a integrar

Ya están descargados. Verificar que estén en la raíz del proyecto:

| Archivo | Contenido | Exporta |
|---|---|---|
| `tools_ventas.py` | Prospector Google Places, CRM, cotizador texto, métricas | `TOOLS_VENTAS`, `FUNCIONES_VENTAS` |
| `cotizador_pdf.py` | Generador de cotizaciones PDF con reportlab | `TOOL_COTIZADOR_PDF`, `cotizar_pdf` |
| `licencias.py` | Paquetes de licencias y cálculo de margen | `TOOLS_LICENCIAS`, `FUNCIONES_LICENCIAS` |
| `alertas_ventas.py` | 6 alertas de ventas para Telegram | `revisar_alertas` |

Archivos de referencia (NO van al proyecto): `schema_ventas.sql`, `schema_licencias.sql`, `INSTALACION.md`, `INSTALACION_2.md`.

---

## FASE 1 — Preparación del entorno

### 1.1 Dependencias

```powershell
venv\Scripts\python.exe -m pip install supabase requests python-dotenv reportlab
```

### 1.2 Variable de entorno

Agregar a `.env` (la key la consigo yo en console.cloud.google.com):

```
GOOGLE_PLACES_KEY=
```

Verificar que ya existan: `SUPABASE_URL`, `SUPABASE_KEY`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.

**Importante:** `alertas_ventas.py` usa `TELEGRAM_TOKEN` y `TELEGRAM_CHAT_ID`. Si en el proyecto se llaman distinto (hubo un conflicto histórico entre `TELEGRAM_TOKEN` y `TELEGRAM_BOT_TOKEN`), ajustar el nombre en `alertas_ventas.py`, no en el `.env`.

### 1.3 Base de datos

El SQL lo ejecuto yo manualmente en el editor de Supabase (`schema_ventas.sql` y luego `schema_licencias.sql`).

Tablas resultantes: `prospectos`, `clientes`, `impresoras`, `productos`, `cotizaciones`, `cotizacion_items`, `contratos`, `entregas`, `actividad`, `licencias_activas`.
Vistas: `embudo`, `metricas_semana`, `renovaciones`, `ingreso_recurrente`.

### 1.4 Verificación

```powershell
venv\Scripts\python.exe tools_ventas.py
venv\Scripts\python.exe cotizador_pdf.py
```

Esperado: el primero imprime "Supabase OK" y el embudo; el segundo genera un PDF en `cotizaciones\`.

Si fallan, depurar antes de pasar a la Fase 2.

---

## FASE 2 — Integración

### 2.1 Agente de consola y Streamlit

En `agente_pro_ultimate.py` **y** en `interfaz_web.py`, siguiendo el patrón que ya existe en cada archivo (no imponer uno nuevo):

```python
from tools_ventas import TOOLS_VENTAS, FUNCIONES_VENTAS
from cotizador_pdf import TOOL_COTIZADOR_PDF, cotizar_pdf
from licencias import TOOLS_LICENCIAS, FUNCIONES_LICENCIAS
```

Agregar a la lista de tools que se manda a la API:

```python
TOOLS_VENTAS + [TOOL_COTIZADOR_PDF] + TOOLS_LICENCIAS
```

Agregar al despachador de funciones:

```python
{**FUNCIONES_VENTAS, **FUNCIONES_LICENCIAS, "cotizar_pdf": cotizar_pdf}
```

Total esperado tras la integración: 13 tools existentes + 12 nuevas = **25 tools**.

### 2.2 Bot de Telegram

En `telegram_bot_memoria.py`, dentro del loop que ya ejecuta las alertas cada 30 minutos, agregar la llamada a `revisar_alertas()` de `alertas_ventas.py` junto a la de `alertas.py`. Importarlo con alias para no colisionar con la función homónima existente.

### 2.3 Alerta de renovaciones (opcional)

En `alertas_ventas.py`, agregar función que llame a `renovaciones_proximas(45)` de `licencias.py` y la envíe si hay resultados. Registrarla en `JOBS` los lunes a las 8:30.

---

## Verificaciones obligatorias

1. **Imports circulares.** `cotizador_pdf.py` importa de `tools_ventas` dentro de la función `cotizar_pdf` (no a nivel de módulo), y `licencias.py` importa `cotizador_pdf` dentro de `cotizar_licencias`. Confirmar que sigue así y que no se rompió al integrar.
2. **Colisión de nombres de tools.** Verificar que ninguna de las 12 nuevas choque con las 13 existentes. Si hay conflicto, renombrar la nueva.
3. **`revisar_alertas`** existe con ese nombre tanto en `alertas.py` como en `alertas_ventas.py`. Usar alias.
4. **Arranque limpio:** `venv\Scripts\python.exe agente_pro_ultimate.py` y el dashboard en 8510 deben levantar sin errores.

---

## Reglas de trabajo

- Mostrar el diff antes de aplicar cualquier cambio.
- No modificar la lógica de las 13 tools existentes ni de `memoria.py`, `db_supabase.py`, `alertas.py`.
- No tocar `.env` ni pedir credenciales; esos valores los capturo yo.
- No hacer push a GitHub sin autorización explícita.
- Un commit por fase, no uno por archivo.

---

## Al terminar

Reportar:
1. Conteo final de tools cargadas en cada interfaz.
2. Resultado de los dos scripts de verificación.
3. Archivos modificados y qué se cambió en cada uno.
4. Cualquier ajuste que haya sido necesario respecto a este brief.
