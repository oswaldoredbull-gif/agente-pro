# Agente Pro Ultimate — estado tras la sesión del 30 agosto 2026

Carpeta: `C:\Users\oswal\OneDrive\Escritorio\Claude\KAM pro`
Modelo: `claude-sonnet-4-6` · SDK anthropic 0.122.0 · 26 herramientas

## Arquitectura, en corto

Tres interfaces comparten las mismas herramientas y el mismo catálogo:

| Archivo | Qué es |
|---|---|
| `interfaz_web.py` | Streamlit, puerto 8510 |
| `agente_pro_ultimate.py` | consola |
| `telegram_bot_memoria.py` | bot, desplegado en Render |

**El catálogo de productos NO viene del sitio web.** Vive en la tabla `productos` del proyecto Supabase **`Agente-pro`** (`ovfuahmjvnlpmxsospsx`). Filas en pares `-E` (Elite) y `-V` (Caja VDE), con precio de venta **sin IVA**. Se mantiene a mano; se desincroniza sola del sitio.

## Lo que se arregló

**1. Bug de despacho de `cotizar_pdf`** — era la causa raíz de "el agente no puede generar el PDF".

El despachador llama `FUNCIONES[nombre](bloque.input)` con **un solo argumento posicional**. Todas las funciones de `tools_ventas` están envueltas en un lambda que desempaqueta el dict; `cotizar_pdf` estaba registrada cruda. Como su firma empieza con `items`, el dict `{"cotizacion_id": 9}` entraba como `items` y tomaba la rama de *crear cotización nueva*.

Por eso `diag_pdf.py` sí funcionaba: llama con parámetro nombrado.

> **Regla para el futuro:** cualquier función cuya firma tenga parámetros nombrados debe registrarse con lambda desempaquetador. Nunca cruda.

**2. Prompt caching** — `cache_control` en el último tool cachea los ~5,620 tokens de definiciones. Ahorro ~71% en esa porción. El system prompt **no** se cachea a propósito: cambia con la memoria y rompería el caché.

Verificación: el sidebar muestra `Cache: N tokens releídos · ahorro ~$X`.

**3. Ejecución protegida de herramientas** (`_ejecutar_tool`) — antes una excepción en una tool tumbaba el proceso (era el `ERR_CONNECTION_REFUSED`). Ahora devuelve el error al modelo y lo registra con traceback completo en **`errores_agente.log`**.

**4. `CARPETA_PDF` absoluta** — `Path(__file__).parent / "cotizaciones"`. Antes era relativa y dependía del directorio de arranque.

**5. Manejo de archivo bloqueado** — si el PDF destino está tomado, escribe `COT-xxx (2).pdf` en vez de reventar.

**6. System prompt** — tres reglas nuevas en las tres interfaces:
- Costo y margen: **a Oswaldo siempre**, al cliente nunca. Antes decía solo "es información interna" y el agente los ocultaba a todos.
- Mensajes de WhatsApp en **texto plano**, sin markdown.
- Errores de herramientas: reproducirlos **tal cual**, sin llamarlos "un problema temporal" ni pedir datos que la herramienta ya tiene.

## Trampa del entorno: OneDrive

El proyecto vive dentro de OneDrive con **Files On-Demand**. OneDrive deshidrata archivos poco usados y los deja como placeholder (atributo `ReparsePoint`). Al escribirlos, Python recibe **`PermissionError`** aunque `IsReadOnly` sea `False`.

Ya se fijó la carpeta con "Conservar siempre en este dispositivo". Si reaparece:

```powershell
attrib +P -U "$env:USERPROFILE\OneDrive\Escritorio\Claude\KAM pro\*" /S
```

## Procedimiento de reinicio

Cambiar un `.py` **no basta con recargar la página ni dar Rerun**: Python conserva los módulos importados al arrancar.

```powershell
# 1. liberar el puerto (Ctrl+C a veces no mata el proceso)
Get-NetTCPConnection -LocalPort 8510 -State Listen |
  ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }

# 2. confirmar que quedó libre (no debe devolver nada)
Get-NetTCPConnection -LocalPort 8510 -State Listen -ErrorAction SilentlyContinue

# 3. relanzar
.\Agente_Pro_Web.bat
```

No usar `Stop-Process -Name python*`: tumba también el dashboard (8888) y el multi-agente (8520).

Borrar `__pycache__` **no hace falta** — Python invalida por fecha de modificación.

## Cómo diagnosticar sin gastar créditos

```powershell
.\venv\Scripts\python.exe diag_pdf.py 9
```

No llama al modelo. Prueba escritura, `construir_pdf` y `cotizar_pdf` completa, e imprime el traceback.

Y desde la sesión del 30 de agosto, cualquier fallo de herramienta queda en `errores_agente.log`.

## Pendientes

1. **Render no tiene ninguno de estos arreglos.** Esta carpeta **no es un repositorio git**; el repo `oswaldoredbull-gif/agente-pro` está en otro lado y desincronizado. Hay que copiar `telegram_bot_memoria.py` y `cotizador_pdf.py` al clon, revisar el diff, hacer push y redesplegar. Un "Deploy latest commit" ahora subiría código viejo.
2. `render.yaml` declara el bot como `type: worker`, pero estaba anotado como Web Service que se duerme. Confirmar cuál es: un worker no necesita pinger.
3. Al **CF258A le falta la variante `-E`** en la tabla `productos`. Solo tiene `-V`.
4. Los 20 modelos nuevos del sitio no están en el catálogo del agente.
5. `agente_completo_v2.py`, `multi_agente.py` y `telegram_bot.py` son **código muerto** — nadie los importa. Sus tools no se cargan ni cuestan tokens. Borrarlos ordena, no ahorra.

## Respaldos

`_backup_cache/` — sufijos `.bak`, `.pre_lambda`, `.pre_try`, `.pre_prompt` (uno por etapa).
