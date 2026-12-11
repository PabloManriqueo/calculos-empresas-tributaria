"""Ganadores y perdedores por sector: cuánto cambia el impuesto de renta de cada sector con las tres medidas
de la ponencia (2 dic. 2026) que tocan la renta de las sociedades:
  1. sobretasa de 5 puntos (art. 75): modelo por actividad de 04_sobretasa.py, AG 2024, con exclusiones;
  2. descuento del 50% del ICA y el 4x1000 (art. 74): se calcula en el artefacto con la misma fórmula que por cuantil;
  3. RUGE (arts. 917-922): parte de la renta de cada sector en empresas con ingresos >= monto mínimo de inversión.

Elegibilidad al RUGE por actividad: dentro de cada actividad los ingresos por empresa son lognormales con la media
observada (ingresos brutos / declarantes) y una dispersión sigma única, calibrada para que la renta elegible total
(umbral de 2027) sea la misma que da el cálculo por cuantiles (06_ruge.py). La renta es proporcional a los ingresos.
Las actividades de comercio, financiero, inmobiliario y administración pública no pueden entrar.

Salida: resultados/ganadores_sector_2024.json (miles de millones de pesos de 2024).
"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m = import_module("04_sobretasa")
r6 = import_module("06_ruge")
d5 = import_module("05_datos_artefacto")

Y = 2024
UVT = m.UVT[Y]
T_SOB = m.UMBRAL_UVT * UVT / 1e6
NOMBRES = dict(d5.NOMBRES)
NOMBRES[15] = "Administración pública y EPS"


def ncdf(x):
    return m.norm.cdf(x)


def main():
    a = pd.read_csv(f"{m.D}/act_eco.csv", dtype={"cod_act": str})
    a["cod_act"] = a.cod_act.str.strip()
    for c in ["cod_subsector", "cod_sector"]:
        a[c] = pd.to_numeric(a[c], errors="coerce").fillna(0).astype(int)
    for c in ["puntos_adic", "imp_adicionado", "ing_ordinarios", "total_imp_rlg"]:
        a[c] = a[c].fillna(0)
    g = a[(a.anio == Y) & a.cod_act.str.match(r"^\d")].copy()  # sin las notas al pie

    # sobretasa por actividad (igual que 04_sobretasa.py)
    s_act = d5.sigma_calibrado()[0]
    masa, cnt, _ = m.sobre_umbral(g.rlg, g.n_decl, T_SOB, m.P0, s_act)
    ext = g.cod_act.isin(m.EXTRACTIVAS)
    fin_base = np.where(g.cod_subsector == 11, g.puntos_adic / m.TASA, 0)
    g["sob"] = np.where(ext, 0, np.clip(masa - fin_base, 0, None)) * m.TASA
    g["imp"] = g.imp_neto - g.imp_adicionado  # sin la tasa mínima, como en la sección del RUGE

    # RUGE: sector del régimen por actividad
    g["sec"] = g.cod_act.map(lambda c: r6.sector_ruge(c.split("/")[0]))  # "6411 / 6412": actividades agrupadas
    sin = g.sec.isna()
    if sin.any():
        print("actividades sin sector RUGE (se tratan como 's3'):", g.loc[sin, ["cod_act", "nom_act"]].values.tolist()[:10])
        g.loc[sin, "sec"] = "s3"
    mu = (g.ing_brutos / g.n_decl.clip(lower=1)).values

    def eleg(sig, f):
        T = g.sec.map(lambda s: r6.UMBRAL_RUGE.get(s, np.nan) * f * UVT / 1e6).values
        sh = np.where(np.isnan(T) | (mu <= 0), 0, ncdf((np.log(np.maximum(mu, 1e-9) / np.nan_to_num(T, nan=1)) + sig * sig / 2) / sig))
        nn = np.where(np.isnan(T) | (mu <= 0), 0, ncdf((np.log(np.maximum(mu, 1e-9) / np.nan_to_num(T, nan=1)) - sig * sig / 2) / sig))
        return sh, nn

    js6 = json.load(open(f"{m.ROOT}/resultados/ruge_cuantiles_{Y}.json", encoding="utf-8"))
    Qc = js6["cuantiles"]
    obj_t = sum(r[3] * r[7] for r in Qc); obj_p = sum(r[3] * r[8] for r in Qc)
    sig = m.brentq(lambda s: (g.rlg.values * eleg(s, 0.5)[0]).sum() - obj_t, 0.3, 6)
    sh_t, n_t = eleg(sig, 0.5); sh_p, n_p = eleg(sig, 1.0)
    print(f"sigma ingresos = {sig:.2f}; RLG elegible t: {(g.rlg.values*sh_t).sum()/1e6:.1f} (obj {obj_t/1e6:.1f}) "
          f"p: {(g.rlg.values*sh_p).sum()/1e6:.1f} (obj {obj_p/1e6:.1f}) billones; empresas t {(g.n_decl.values*n_t).sum():.0f}")
    g["el_t"] = g.rlg * sh_t; g["el_p"] = g.rlg * sh_p
    g["n_t"] = g.n_decl * n_t; g["n_p"] = g.n_decl * n_p
    g["nombre"] = g.cod_subsector.map(NOMBRES).fillna("Otros servicios")

    s = g.groupby("nombre").agg(n=("n_decl", "sum"), rlg=("rlg", "sum"), imp=("imp", "sum"), tir=("total_imp_rlg", "sum"),
                                sob=("sob", "sum"), io=("ing_ordinarios", "sum"), el_t=("el_t", "sum"), el_p=("el_p", "sum"),
                                n_t=("n_t", "sum"), n_p=("n_p", "sum"), pa=("puntos_adic", "sum")).reset_index()
    s = s[s.rlg > 0].sort_values("imp", ascending=False)
    rows = [[r.nombre, int(r.n), round(r.rlg / 1e3, 1), round(r.imp / 1e3, 1), round(r.tir / 1e3, 1), round(r.sob / 1e3, 1),
             round(r.io / 1e3, 1), round(r.el_t / r.rlg, 3), round(r.el_p / r.rlg, 3), int(round(r.n_t)), int(round(r.n_p))]
            for r in s.itertuples()]
    pd.set_option("display.width", 220)
    v = s.copy()
    for c in ["rlg", "imp", "tir", "sob", "io", "pa"]:
        v[c] = (v[c] / 1e3).round(0)
    v["elt"] = (s.el_t / s.rlg).round(3); v["elp"] = (s.el_p / s.rlg).round(3); v["tasa"] = (s.imp / s.rlg).round(3)
    print(v.drop(columns=["el_t", "el_p"]).round(1).to_string(index=False))
    print("totales: sob", round(s.sob.sum() / 1e3), "cuantiles sob", round(sum(r[6] for r in Qc)))
    out = dict(meta=dict(anio=Y, sigma_ingresos=round(sig, 2), sigma_renta=round(s_act, 2),
                         campos="nombre, declarantes, rlg, imp (sin tasa mínima), tir (impuesto sobre la renta antes de descuentos), "
                                "sobretasa, ingresos ordinarios, parte de la RLG elegible al RUGE (umbral 2027, pleno), empresas elegibles (2027, pleno)",
                         unidad="miles de millones de pesos de 2024"), sectores=rows)
    with open(f"{m.ROOT}/resultados/ganadores_sector_{Y}.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False)


if __name__ == "__main__":
    main()
