"""
Diagnostico del cotizador PDF.
Toma la ultima cotizacion guardada e intenta regenerar su PDF,
mostrando el error completo si falla.

    venv\\Scripts\\python.exe diag_pdf.py
    venv\\Scripts\\python.exe diag_pdf.py 42     (una cotizacion especifica)
"""

import os
import sys
import traceback
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

import tools_ventas as tv
import cotizador_pdf as cp

print("=" * 70)
print("DIAGNOSTICO DEL COTIZADOR PDF")
print("=" * 70)

print(f"\nCarpeta actual : {Path.cwd()}")
print(f"Carpeta destino: {cp.CARPETA_PDF.resolve()}")
print(f"Existe         : {cp.CARPETA_PDF.exists()}")

# Prueba de escritura, por si es un tema de permisos u OneDrive
try:
    cp.CARPETA_PDF.mkdir(parents=True, exist_ok=True)
    prueba = cp.CARPETA_PDF / "_prueba_escritura.tmp"
    prueba.write_text("ok", encoding="utf-8")
    prueba.unlink()
    print("Escritura      : OK")
except Exception as e:
    print(f"Escritura      : FALLA -> {type(e).__name__}: {e}")
    print("\nEse es el problema: no se puede escribir en la carpeta.")
    raise SystemExit(1)

import reportlab
print(f"reportlab      : {reportlab.Version}")

# -------------------------------------------------------------
if len(sys.argv) > 1:
    cot_id = sys.argv[1]
else:
    ok, datos = tv._sb_get("cotizaciones", "select=id,folio&order=id.desc&limit=1")
    if not ok or not datos:
        print(f"\nNo pude leer la ultima cotizacion: {datos}")
        raise SystemExit(1)
    cot_id = datos[0]["id"]
    print(f"\nUltima cotizacion: id {cot_id}, folio {datos[0].get('folio')}")

print("\n" + "-" * 70)
print("1. Leyendo la cotizacion de Supabase")
print("-" * 70)
ok, cot = tv.obtener_cotizacion(cot_id)
if not ok:
    print(f"FALLA: {cot}")
    raise SystemExit(1)

print(f"   folio     : {cot.get('folio')}")
print(f"   cliente   : {(cot.get('cliente') or {}).get('nombre')}")
print(f"   items     : {len(cot.get('items', []))}")
print(f"   subtotal  : {cot.get('subtotal')}  iva: {cot.get('iva')}  total: {cot.get('total')}")

for i, it in enumerate(cot.get("items", []), 1):
    d = str(it.get("descripcion", ""))
    raros = [c for c in ("&", "<", ">") if c in d]
    print(f"   item {i}: cant={it.get('cantidad')!r} precio={it.get('precio_unitario')!r} "
          f"importe={it.get('importe')!r}")
    print(f"           descripcion={d[:70]!r}")
    if raros:
        print(f"           OJO: contiene {raros} (rompe reportlab sin escapar)")

print("\n" + "-" * 70)
print("2. Construyendo el PDF")
print("-" * 70)
try:
    ruta = cp.construir_pdf(cot)
    p = Path(ruta).resolve()
    print(f"   OK -> {p}")
    print(f"   Existe: {p.exists()}  Tamano: {p.stat().st_size if p.exists() else 0} bytes")
except Exception:
    print("   FALLA. Traceback completo:\n")
    traceback.print_exc()
    raise SystemExit(1)

print("\n" + "-" * 70)
print("3. Probando la tool completa (cotizar_pdf)")
print("-" * 70)
salida = cp.cotizar_pdf(cotizacion_id=cot_id)
print("   " + str(salida).replace("\n", "\n   "))

print("\n" + "=" * 70)
print("Si los pasos 2 y 3 dieron OK, el cotizador funciona y el problema")
print("estaba en el proceso viejo que seguia cargado en memoria.")
print("=" * 70)
