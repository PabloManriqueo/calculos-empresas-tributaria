"""Datos por subsector (AG 2025) para el artefacto: tasa efectiva actual, sobretasa y bases para el descuento ICA/GMF.

- tasa efectiva = impuesto neto de renta / renta líquida gravable (RLG)
- sobretasa: modelo lognormal por actividad (p=0.8, sigma calibrado con los cuantiles de 2024 = ver 04_sobretasa.py),
  umbral 38.000 UVT de 2025, excluye financieras con sobretasa (par. 2) y carbón/petróleo (par. 3)
- base de reparto del ICA y del GMF = ingresos brutos de actividades ordinarias (sin ingresos financieros,
  que inflarían al sector financiero por sus intereses brutos). El artefacto reparte los totales nacionales
  de ICA y GMF con esa proporción.
"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m = import_module("04_sobretasa")

ROOT = m.ROOT
Y = 2025
T = m.UMBRAL_UVT * m.UVT[Y] / 1e6

NOMBRES = {1: "Agro", 2: "Minas y petróleo", 3: "Manufactura", 4: "Electricidad y gas", 5: "Agua y saneamiento",
           6: "Construcción", 7: "Comercio", 8: "Transporte", 9: "Hoteles y restaurantes",
           10: "Información y comunicaciones", 11: "Financiero y seguros", 12: "Inmobiliario",
           13: "Servicios profesionales", 14: "Servicios administrativos", 15: "Administración pública",
           16: "Educación", 17: "Salud", 18: "Arte y entretenimiento", 19: "Otros servicios",
           20: "Otros servicios", 21: "Otros servicios"}


def sigma_calibrado():
    """sigma por actividad que reproduce, en 2024, la RLG sobre el umbral estimada con cuantiles (escenario central)."""
    a = pd.read_csv(f"{m.D}/act_eco.csv", dtype={"cod_act": str})
    q = pd.read_csv(f"{m.D}/cuantiles.csv")
    T24 = m.UMBRAL_UVT * m.UVT[2024] / 1e6
    g24, q24 = a[a.anio == 2024], q[q.anio == 2024]
    obj = m.sobre_umbral(q24.rlg, q24.n_decl, T24, m.P0, m.S0)[0].sum()
    return m.brentq(lambda s: m.sobre_umbral(g24.rlg, g24.n_decl, T24, m.P0, s)[0].sum() - obj, 0.3, 6), a


def main():
    s_act, a = sigma_calibrado()
    a["cod_act"] = a["cod_act"].str.strip()
    for c in ["cod_subsector", "cod_sector"]:
        a[c] = pd.to_numeric(a[c], errors="coerce").fillna(0).astype(int)
    for c in ["puntos_adic", "imp_adicionado", "ing_ordinarios", "ing_financieros", "costos_gastos"]:
        a[c] = a[c].fillna(0)
    g = a[a.anio == Y].copy()
    masa, cnt, _ = m.sobre_umbral(g.rlg, g.n_decl, T, m.P0, s_act)
    ext = g.cod_act.isin(m.EXTRACTIVAS)
    fin_base = np.where(g.cod_subsector == 11, g.puntos_adic / m.TASA, 0)
    g["rlg_sobre"] = np.where(ext, 0, np.clip(masa - fin_base, 0, None))
    g["rlg_sobre_bruta"] = masa  # para la tasa marginal (40%) de quien supera el umbral
    g["emp_sobre"] = np.where(ext, 0, cnt)
    g["base_ica"] = g.ing_ordinarios
    g["base_gmf"] = g.ing_ordinarios
    g["nombre"] = g.cod_subsector.map(NOMBRES).fillna("Otros servicios")

    s = g.groupby("nombre").agg(declarantes=("n_decl", "sum"), ingresos=("ing_brutos", "sum"), rlg=("rlg", "sum"),
                                imp=("imp_neto", "sum"), puntos=("puntos_adic", "sum"), rlg_sobre=("rlg_sobre", "sum"),
                                rlg_sobre_bruta=("rlg_sobre_bruta", "sum"), emp_sobre=("emp_sobre", "sum"),
                                base_ica=("base_ica", "sum"), base_gmf=("base_gmf", "sum")).reset_index()
    s = s[s.rlg > 0].sort_values("imp", ascending=False)
    rows = [dict(n=r.nombre, decl=int(r.declarantes), ing=round(r.ingresos / 1e3, 1), rlg=round(r.rlg / 1e3, 1),
                 imp=round(r.imp / 1e3, 1), sob=round(r.rlg_sobre * m.TASA / 1e3, 1),
                 shSobre=round(r.rlg_sobre_bruta / r.rlg, 3), emp=int(round(r.emp_sobre)),
                 bIng=round(r.base_ica / 1e3, 1)) for r in s.itertuples()]
    meta = dict(anio=Y, umbral_millones=round(T), uvt=m.UVT[Y], sigma_act=round(s_act, 2),
                gmf_total_2025=16552.4, ica_total_2024=18100.0,
                nota="miles de millones de pesos corrientes de 2025")
    out = dict(meta=meta, sectores=rows)
    with open(f"{ROOT}/resultados/datos_artefacto_{Y}.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    df = pd.DataFrame(rows)
    df["tasa"] = df.imp / df.rlg
    df["tasa_con_sob"] = (df.imp + df.sob) / df.rlg
    pd.set_option("display.width", 200)
    print(meta)
    print(df.round(3).to_string(index=False))
    print("totales:", df[["decl", "rlg", "imp", "sob", "emp", "bIng"]].sum().round(1).to_dict(),
          "tasa", round(df.imp.sum() / df.rlg.sum(), 4))


if __name__ == "__main__":
    main()
