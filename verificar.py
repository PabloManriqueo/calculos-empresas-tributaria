"""Verifica que las cifras clave salgan iguales a las publicadas. Se corre solo al final de correr_todo.py, o a mano:
    python verificar.py

Cada línea compara un resultado con el valor de referencia (el que dio el cálculo original, diciembre de 2026) con una
tolerancia mínima de redondeo. Si todo cuadra, termina con "TODO CUADRA". Además, si el proyecto es un repositorio de
git, `git status` no debería mostrar cambios en datos/, resultados/ ni insumos/ después de correr todo.
"""
import os, sys
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{ROOT}/scripts")
from importlib import import_module

fallas = []


def chequea(nombre, valor, ref, tol):
    ok = abs(valor - ref) <= tol
    print(f"{'ok   ' if ok else 'FALLA'} {nombre}: {valor:,.4f} (referencia {ref:,.4f})")
    if not ok:
        fallas.append(nombre)


def main():
    # 1. Todo el país: modelo por mil cuantiles de la DIAN (AG 2024)
    q = import_module("15_quien_pone").modelo()
    T = q[["n", "rlg", "imp_hoy", "sobretasa", "descuento", "ruge_bajo"]].sum()
    chequea("sociedades declarantes", T.n, 643330, 0)
    chequea("tasa efectiva hoy (%)", 100 * T.imp_hoy / T.rlg, 32.219, 0.001)
    chequea("tasa efectiva con la reforma (%)", 100 * (T.imp_hoy + T.sobretasa - T.descuento - T.ruge_bajo) / T.rlg, 32.484, 0.001)
    chequea("sobretasa (billones de 2024)", T.sobretasa / 1e6, 7.3144, 0.0001)
    chequea("descuento ICA y 4x1000 (billones)", T.descuento / 1e6, 3.9042, 0.0001)
    chequea("RUGE escenario bajo (billones)", T.ruge_bajo / 1e6, 2.8485, 0.0001)
    s = pd.read_csv(f"{ROOT}/resultados/sobretasa_resumen.csv").set_index("anio")
    chequea("sobretasa, recaudo central 2027 (billones)", s.loc[2024, "recaudo_central_2027"] / 1e6, 8.6538, 0.0001)

    # 2. Tres grupos de tamaño (scripts/15b_grupos_tamano.py)
    g = pd.read_csv(f"{ROOT}/resultados/tres_grupos_2024.csv")
    for i, ref in enumerate([-0.7, 1.9, -1.1]):
        chequea(f"cambio en puntos, {g.Grupo[i]}", g["Cambio (puntos)"][i], ref, 0)

    # 3. Empresa por empresa (Supersociedades 2024), con las fórmulas de la hoja Empresas del Excel (scripts/21_excel.py)
    x = import_module("21_excel")
    rI, rG = x.tasas_sector()
    d = x.empresas()
    c = x.calcula_python(d, rI, rG)
    chequea("sociedades en Supersociedades", len(d), 29348, 0)
    pct = lambda nit: round(100 * float(c.cambio[d.nit == nit].iloc[0] / c.hoy[d.nit == nit].iloc[0]))
    chequea("Repsol, cambio del impuesto (%)", pct(830083619), -44, 0)
    chequea("Frisby, cambio del impuesto (%)", pct(891408584), -23, 0)
    chequea("Olímpica, cambio del impuesto (%)", pct(890107487), -28, 0)
    # sin holdings, con utilidad y con ventas de al menos $10 millones de 2026; cambio en puntos redondeado a 2 decimales
    k26 = 52374 / 47065
    ok = (d.holding == 0) & (d.gai > 0) & (d.ventas * k26 >= 10)
    pp = (100 * c.cambio[ok] / d.gai[ok]).round(2)
    chequea("empresas a las que les baja", int((pp < -0.05).sum()), 15013, 0)
    chequea("empresas a las que les sube", int((pp > 0.05).sum()), 5908, 0)

    print("\nTODO CUADRA" if not fallas else f"\n{len(fallas)} cifras no cuadran: {', '.join(fallas)}")
    sys.exit(1 if fallas else 0)


if __name__ == "__main__":
    main()
