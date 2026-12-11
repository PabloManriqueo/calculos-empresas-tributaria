"""Evolución del impuesto de renta de personas jurídicas 2012-2025 por sector y por tamaño (cuantiles de ingreso).

Medida de impuesto ("imp_total"): impuesto neto de renta (con impuesto adicionado desde 2023)
  + sobretasas liquidadas en renglón aparte (2017-2018 sobretasa Ley 1819; 2019-2021 sobretasa financiera)
  + CREE y sobretasa CREE (2013-2016), que era un impuesto a la renta paralelo.
Desde 2022 los puntos adicionales (financiero, extractivas, hidro) ya están dentro del impuesto neto.

Pesos constantes de 2025: se deflacta con la UVT del año siguiente (la UVT se reajusta con el IPC
octubre-octubre), es decir valor_real = valor_t * UVT_2026 / UVT_{t+1}.
"""
import os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D, OUT = f"{ROOT}/datos", f"{ROOT}/resultados"
os.makedirs(OUT, exist_ok=True)

UVT = {2012: 26049, 2013: 26841, 2014: 27485, 2015: 28279, 2016: 29753, 2017: 31859, 2018: 33156,
       2019: 34270, 2020: 35607, 2021: 36308, 2022: 38004, 2023: 42412, 2024: 47065, 2025: 49799, 2026: 52374}
DEFL = {y: UVT[2026] / UVT[y + 1] for y in range(2012, 2026)}  # a pesos de 2025

SECTOR = {  # nombres cortos para gráficos (códigos de sector DIAN)
    1: "Agro", 2: "Minería e hidrocarburos", 3: "Manufactura", 4: "Electricidad, gas y agua",
    5: "Construcción", 6: "Comercio, transporte y alojamiento", 7: "Información y comunicaciones",
    8: "Financiero e inmobiliario", 9: "Servicios profesionales y de apoyo",
    10: "Admón. pública, educación y salud", 11: "Otros servicios", 0: "No clasificado"}


def cargar():
    a = pd.read_csv(f"{D}/act_eco.csv", dtype={"cod_act": str})
    c = pd.read_csv(f"{D}/cree.csv", dtype={"cod_act": str})
    for df in (a, c):
        df["cod_sector"] = pd.to_numeric(df["cod_sector"], errors="coerce").fillna(0).astype(int)
        df["cod_subsector"] = pd.to_numeric(df["cod_subsector"], errors="coerce").fillna(0).astype(int)
    a["sobretasa"] = a["sobretasa"].fillna(0)
    a["imp_adicionado"] = a["imp_adicionado"].fillna(0)
    a["puntos_adic"] = a["puntos_adic"].fillna(0)
    c["cree_total"] = c["cree_imp"].fillna(0) + c["cree_sobretasa"].fillna(0)
    return a, c


if __name__ == "__main__":
    a, c = cargar()
    a["imp_renta"] = a["imp_neto"] + a["sobretasa"]
    vars_ = ["n_decl", "ing_brutos", "rlg", "imp_renta"]
    sec = a.groupby(["anio", "cod_sector"])[vars_].sum().reset_index()
    cs = c.groupby(["anio", "cod_sector"])["cree_total"].sum().reset_index()
    sec = sec.merge(cs, on=["anio", "cod_sector"], how="left").fillna({"cree_total": 0})
    sec["imp_total"] = sec["imp_renta"] + sec["cree_total"]
    sec["sector"] = sec["cod_sector"].map(SECTOR)
    sec.loc[sec.n_decl == 0, "n_decl"] = pd.NA  # 2012-2015 sin conteo por actividad
    for v in ["ing_brutos", "rlg", "imp_renta", "cree_total", "imp_total"]:
        sec[v + "_real"] = sec[v] * sec["anio"].map(DEFL)
    sec["tasa_efectiva_rlg"] = sec["imp_total"] / sec["rlg"]
    sec["imp_sobre_ingresos"] = sec["imp_total"] / sec["ing_brutos"]
    sec["participacion_imp"] = sec["imp_total"] / sec.groupby("anio")["imp_total"].transform("sum")
    sec.to_csv(f"{OUT}/evolucion_sector.csv", index=False, encoding="utf-8")

    tot = sec.groupby("anio")[["ing_brutos", "rlg", "imp_renta", "cree_total", "imp_total",
                               "ing_brutos_real", "rlg_real", "imp_total_real"]].sum()
    tot["n_decl"] = a.groupby("anio")["n_decl"].sum().replace(0, pd.NA)
    tot["tasa_efectiva_rlg"] = tot["imp_total"] / tot["rlg"]
    tot.to_csv(f"{OUT}/evolucion_total.csv", encoding="utf-8")

    pd.set_option("display.width", 250)
    print("TOTAL (billones; *_real en billones de 2025)")
    print((tot[["n_decl"]].join(tot.drop(columns=["n_decl", "tasa_efectiva_rlg"]) / 1e6).join(tot["tasa_efectiva_rlg"])).round(2).to_string())
    piv = sec.pivot(index="sector", columns="anio", values="imp_total_real") / 1e6
    print("\nImpuesto total por sector, billones de 2025")
    print(piv.round(1).sort_values(2025, ascending=False).to_string())
    print("\nParticipación en el impuesto (%)")
    print((sec.pivot(index="sector", columns="anio", values="participacion_imp") * 100).round(1)
          .sort_values(2025, ascending=False).to_string())
    print("\nTasa efectiva (impuesto / renta líquida gravable, %)")
    print((sec.pivot(index="sector", columns="anio", values="tasa_efectiva_rlg") * 100).round(1).to_string())

    # --- concentración por tamaño (cuantiles de ingresos brutos)
    q = pd.read_csv(f"{D}/cuantiles.csv")
    q["sobretasa"] = q["sobretasa"].fillna(0)
    q["imp"] = q["imp_neto"] + q["sobretasa"]
    rows = []
    for y, g in q.groupby("anio"):
        g = g.sort_values("cuantil", ascending=False)
        T = g["imp"].sum()
        top = lambda k: g[g.cuantil > 1000 - k]
        r = {"anio": y, "declarantes": g.n_decl.sum(), "imp_total": T}
        for k, lab in [(1, "top0.1"), (10, "top1"), (100, "top10"), (500, "top50")]:
            t = top(k)
            r[f"{lab}_n"] = t.n_decl.sum()
            r[f"{lab}_sh_imp"] = t.imp.sum() / T
            r[f"{lab}_sh_ing"] = t.ing_brutos.sum() / g.ing_brutos.sum()
            r[f"{lab}_tasa_ef"] = t.imp.sum() / t.rlg.sum()
        bottom = g[g.cuantil <= 500]
        r["bottom50_sh_imp"] = bottom.imp.sum() / T
        r["resto_tasa_ef"] = g[g.cuantil <= 900].imp.sum() / g[g.cuantil <= 900].rlg.sum()
        rows.append(r)
    conc = pd.DataFrame(rows)
    conc.to_csv(f"{OUT}/concentracion_cuantiles.csv", index=False, encoding="utf-8")
    print("\nConcentración por cuantiles de ingresos brutos")
    show = conc[["anio", "declarantes", "top0.1_n", "top0.1_sh_imp", "top1_n", "top1_sh_imp", "top10_sh_imp",
                 "bottom50_sh_imp", "top0.1_tasa_ef", "top1_tasa_ef", "resto_tasa_ef"]]
    print(show.round(3).to_string(index=False))
