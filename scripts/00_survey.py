"""Inspecciona la estructura de los archivos DIAN (hojas, fila de encabezado, columnas clave)."""
import glob, os, re, sys
import openpyxl

BASE = os.path.join(os.path.dirname(__file__), "..", "datos_dian")
KEYS = ["declarantes", "Total ingresos brutos", "Renta líquida gravable", "Impuesto neto de renta",
        "Total impuesto a cargo", "Puntos adicionales", "sector", "Cuantil", "Descuentos tributarios",
        "Sobretasa", "Renta líquida", "patrimonio líquido"]


def files():
    out = []
    for y in range(2012, 2026):
        c = glob.glob(f"{BASE}/raw/Salida_agregados_renta_juridicos_AG_{y}.xlsx") + \
            glob.glob(f"{BASE}/unz/Salida_agregados_renta_juridicos_AG_{y}/*.xlsx")
        out += [("act", y, c[0])] if c else []
    for f in sorted(glob.glob(f"{BASE}/unz/Clasificacion-mil-Cuantiles-Total-Ingresos-brutos-PJ*/**/*.xlsx", recursive=True)):
        out.append(("cuant", None, f))
    return out


for kind, y, f in files():
    wb = openpyxl.load_workbook(f, read_only=True)
    print("=" * 80, "\n", kind, y, os.path.basename(f), [ws.title for ws in wb.worksheets])
    for ws in wb.worksheets:
        t = ws.title.lower()
        if not (("act" in t and "eco" in t) or "cuantil" in t):
            continue
        rows = list(ws.iter_rows(values_only=True, max_row=25))
        for i, r in enumerate(rows):
            vals = [str(c) for c in r if c is not None]
            if any(("declarantes" in v) for v in vals):
                print("  hoja", ws.title, "fila encabezado", i, "ncols", len(vals))
                for j, c in enumerate(r):
                    if c is not None and any(k.lower() in str(c).lower() for k in KEYS):
                        print("    ", j, repr(str(c))[:110])
                print("    primera fila datos:", [c for c in rows[i + 1][:9]] if i + 1 < len(rows) else None)
                break
