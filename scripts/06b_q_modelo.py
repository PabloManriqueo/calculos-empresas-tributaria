"""Base del modelo por cuantiles (datos/q_modelo.json), que leen scripts/15, 16, 17 y 21.

Una fila por cuantil de ingresos (DIAN, AG 2024, millones de pesos de 2024):
  [cuantil, declarantes, ingreso medio, renta líquida gravable, impuesto neto, impuesto sobre la RLG, sobretasa,
   parte elegible al RUGE con el umbral de 2027, parte elegible con el umbral pleno, ingresos ordinarios, costos y gastos]
Las diez primeras columnas son las de resultados/ruge_cuantiles_2024.json (scripts/06_ruge.py); la última sale de
datos/cuantiles.csv. Los ingresos ordinarios reparten el ICA y los costos y gastos, el 4x1000.
"""
import json, os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def main():
    Q = json.load(open(f"{ROOT}/resultados/ruge_cuantiles_2024.json", encoding="utf-8"))["cuantiles"]
    c = pd.read_csv(f"{ROOT}/datos/cuantiles.csv")
    c = c[c.anio == 2024].set_index("cuantil")
    out = [r + [round(float(c.costos_gastos.get(r[0], 0) or 0), 1)] for r in Q]
    json.dump(out, open(f"{ROOT}/datos/q_modelo.json", "w"))
    print(len(out), "cuantiles")


if __name__ == "__main__":
    main()
