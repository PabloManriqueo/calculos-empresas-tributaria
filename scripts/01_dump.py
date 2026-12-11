"""Vuelca las primeras filas de la hoja indicada (para entender encabezados)."""
import sys, openpyxl
f, sheet, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
ws = openpyxl.load_workbook(f, read_only=True).worksheets[sheet]
for i, r in enumerate(ws.iter_rows(values_only=True, max_row=n)):
    v = [(j, str(c)[:60]) for j, c in enumerate(r) if c is not None]
    if v: print(i, v[:40])
