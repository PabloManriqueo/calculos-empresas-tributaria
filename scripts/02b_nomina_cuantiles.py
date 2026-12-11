"""Nómina, seguridad social y parafiscales por cuantil de ingresos (DIAN, AG 2024), para scripts/14_parafiscales.py.

La hoja "Ag cuantiles ingreso bruto" del archivo de mil cuantiles de la DIAN trae, en sus columnas 2 a 6: cuantil,
declarantes, pagos por salarios (nómina), aportes al sistema de seguridad social y aportes al SENA, ICBF y cajas
(millones de pesos corrientes).
Salida: datos/nomina_cuantiles_2024.csv (rp = parafiscales / nómina, rs = seguridad social / nómina, g = grupo de tamaño).
"""
import os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
F = f"{ROOT}/datos_dian/unz/cuantiles_2024/Clasificacion-mil-Cuantiles-Total-Ingresos-brutos-PJ-2024.xlsx"


def main():
    d = pd.read_excel(F, sheet_name="Ag cuantiles ingreso bruto", header=None, skiprows=14).iloc[:, 1:6]
    d.columns = ["q", "n", "nom", "ss", "par"]
    d = d[pd.to_numeric(d.q, errors="coerce").notna()].astype(float)  # quita las filas de notas al pie
    d["rp"] = d.par / d.nom
    d["rs"] = d.ss / d.nom
    d["g"] = pd.cut(d.q, [0, 500, 800, 900, 950, 990, 999, 1000])
    d.to_csv(f"{ROOT}/datos/nomina_cuantiles_2024.csv", index=False)
    print(len(d), "cuantiles; nómina total", round(d.nom.sum() / 1e6, 1), "billones")


if __name__ == "__main__":
    main()
