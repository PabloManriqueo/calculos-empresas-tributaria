"""Simulación estática de la sobretasa de 5 puntos para sociedades con renta líquida gravable (RLG) >= 38.000 UVT.

Problema: la DIAN publica agregados (por 1.000 cuantiles de ingresos brutos y por actividad), no datos por
empresa. Para saber cuánta RLG está en empresas por encima del umbral se supone que, dentro de cada
cuantil de ingresos, una fracción p de las empresas tiene RLG positiva y que entre ellas la RLG se
distribuye lognormal con dispersión sigma (en logaritmos) y media igual a la observada. Con eso:
  masa de RLG sobre el umbral  = R_q * Phi((ln(m/T) + s^2/2)/s)
  empresas sobre el umbral     = n_q * p * Phi((ln(m/T) - s^2/2)/s)       con m = R_q / (p n_q)
Se reportan escenarios para p y sigma.

Exclusiones (según la ponencia: no pagan la nueva sobretasa quienes están sujetos a las de los
parágrafos 2 y 3 del art. 240 E.T.):
  - financieras con sobretasa (par. 2, RLG >= 120.000 UVT): base = puntos adicionales del subsector
    financiero / 0,05
  - extracción de carbón y petróleo (par. 3): toda su RLG (actividades 0510, 0520, 0610)

Diseño: la tarifa adicional aplica sobre toda la RLG una vez se supera el umbral (lectura de la prensa,
"efecto escalón"). Se calcula también la variante marginal (solo el exceso sobre el umbral).

Reparto sectorial: se aplica el mismo modelo a las ~500 actividades económicas, calibrando sigma para
que el total coincida con el estimado por cuantiles.
"""
import os
import numpy as np
import pandas as pd
from math import erf, sqrt

_ncdf = np.vectorize(lambda x: 0.5 * (1 + erf(x / sqrt(2))))


class norm:  # sustituto mínimo de scipy.stats.norm
    cdf = staticmethod(_ncdf)


def brentq(f, lo, hi, tol=1e-6):  # bisección
    flo = f(lo)
    for _ in range(200):
        mid = (lo + hi) / 2
        fm = f(mid)
        if (fm > 0) == (flo > 0):
            lo, flo = mid, fm
        else:
            hi = mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
D, OUT = f"{ROOT}/datos", f"{ROOT}/resultados"
UVT = {2022: 38004, 2023: 42412, 2024: 47065, 2025: 49799, 2026: 52374}
UVT_2027_EST = 55683  # implícita en cifras de la ponencia (720 UVT = $40.092.000); estimación
UMBRAL_UVT = 38000
TASA = 0.05
EXTRACTIVAS = {"510", "0510", "520", "0520", "610", "0610"}

P_GRID = [0.65, 0.80, 0.95]
S_GRID = [0.8, 1.2, 1.6]
P0, S0 = 0.80, 1.2  # escenario central


def sobre_umbral(R, n, T, p, s):
    """Devuelve (masa RLG sobre T, n empresas sobre T, exceso sobre T) para grupos con suma R y n empresas."""
    R = np.asarray(R, float); n = np.asarray(n, float)
    ok = (R > 0) & (n > 0)
    m = np.where(ok, R / np.maximum(p * n, 1e-9), 1.0)
    z = np.log(m / T)
    masa = np.where(ok, R * norm.cdf((z + s * s / 2) / s), 0.0)
    cnt = np.where(ok, n * p * norm.cdf((z - s * s / 2) / s), 0.0)
    return masa, cnt, masa - T * cnt


def excluidos(a, y):
    g = a[a.anio == y]
    # sobretasa financiera: 3 puntos en 2022 (Ley 2010), 5 puntos desde 2023 (Ley 2277)
    fin = g[g.cod_subsector == 11]["puntos_adic"].sum() / (TASA if y >= 2023 else 0.03)
    ext = g[g.cod_act.isin(EXTRACTIVAS)]["rlg"].sum()
    return fin, ext


def main():
    a = pd.read_csv(f"{D}/act_eco.csv", dtype={"cod_act": str})
    a["cod_act"] = a["cod_act"].str.strip()
    a["cod_subsector"] = pd.to_numeric(a["cod_subsector"], errors="coerce").fillna(0).astype(int)
    a["cod_sector"] = pd.to_numeric(a["cod_sector"], errors="coerce").fillna(0).astype(int)
    a["puntos_adic"] = a["puntos_adic"].fillna(0)
    q = pd.read_csv(f"{D}/cuantiles.csv")

    filas = []
    for y in (2022, 2023, 2024):
        g = q[q.anio == y]
        T = UMBRAL_UVT * UVT[y] / 1e6  # millones de pesos
        fin, ext = excluidos(a, y)
        imp = a[a.anio == y]["imp_neto"].sum()
        for p in P_GRID:
            for s in S_GRID:
                masa, cnt, exc = sobre_umbral(g.rlg, g.n_decl, T, p, s)
                base = masa.sum() - fin - ext
                # empresas excluidas: aprox. financieras (n con puntos) y extractivas grandes; se descuentan 0 en el conteo
                filas.append(dict(anio=y, umbral_millones=T, p=p, sigma=s, rlg_total=g.rlg.sum(),
                                  rlg_sobre_umbral=masa.sum(), excl_financiero=fin, excl_extractivas=ext,
                                  base_gravada=base, recaudo=base * TASA,
                                  recaudo_marginal=(exc.sum() - fin - ext) * TASA,
                                  empresas=cnt.sum(), imp_neto_total=imp))
    r = pd.DataFrame(filas)
    r["recaudo_pct_imp"] = r.recaudo / r.imp_neto_total
    r["sh_rlg_sobre_umbral"] = r.rlg_sobre_umbral / r.rlg_total
    r.to_csv(f"{OUT}/sobretasa_escenarios.csv", index=False, encoding="utf-8")

    pd.set_option("display.width", 250)
    v = r.copy()
    for c in ["rlg_total", "rlg_sobre_umbral", "excl_financiero", "excl_extractivas", "base_gravada", "recaudo",
              "recaudo_marginal", "imp_neto_total"]:
        v[c] = v[c] / 1e6
    print(v.round(3).to_string(index=False))

    # --- resumen: central y rango por año
    res = r.groupby("anio").agg(recaudo_min=("recaudo", "min"), recaudo_max=("recaudo", "max"),
                                emp_min=("empresas", "min"), emp_max=("empresas", "max"))
    cen = r[(r.p == P0) & (r.sigma == S0)].set_index("anio")
    res["recaudo_central"] = cen.recaudo
    res["empresas_central"] = cen.empresas
    res["base_central"] = cen.base_gravada
    res["sh_rlg_central"] = cen.sh_rlg_sobre_umbral
    res["recaudo_marginal_central"] = cen.recaudo_marginal
    res["pct_imp_central"] = cen.recaudo_pct_imp
    fac27 = UVT_2027_EST / UVT[2024]
    res.loc[2024, "recaudo_central_2027"] = res.loc[2024, "recaudo_central"] * fac27
    res.loc[2024, "recaudo_min_2027"] = res.loc[2024, "recaudo_min"] * fac27
    res.loc[2024, "recaudo_max_2027"] = res.loc[2024, "recaudo_max"] * fac27
    res.to_csv(f"{OUT}/sobretasa_resumen.csv", encoding="utf-8")
    print("\nRESUMEN (billones)")
    out = res.copy()
    for c in out.columns:
        if c.startswith(("recaudo", "base")):
            out[c] = out[c] / 1e6
    print(out.round(2).T.to_string())

    # --- reparto sectorial 2024 calibrando sigma por actividad
    y = 2024
    T = UMBRAL_UVT * UVT[y] / 1e6
    g = a[a.anio == y].copy()
    objetivo = cen.loc[y, "rlg_sobre_umbral"]

    def total(s):
        return sobre_umbral(g.rlg, g.n_decl, T, P0, s)[0].sum() - objetivo
    s_act = brentq(total, 0.3, 6)
    masa, cnt, _ = sobre_umbral(g.rlg, g.n_decl, T, P0, s_act)
    g["rlg_sobre"] = masa
    g["empresas_sobre"] = cnt
    # exclusiones
    g.loc[g.cod_act.isin(EXTRACTIVAS), "rlg_sobre"] = 0
    g.loc[g.cod_act.isin(EXTRACTIVAS), "empresas_sobre"] = 0
    fin_base = g.puntos_adic.where(g.cod_subsector == 11, 0) / TASA
    g["rlg_sobre"] = (g["rlg_sobre"] - fin_base).clip(lower=0)
    g["recaudo"] = g["rlg_sobre"] * TASA
    from importlib import import_module
    import sys
    sys.path.insert(0, os.path.dirname(__file__))
    SECTOR = import_module("03_evolucion").SECTOR
    s = g.groupby("cod_sector").agg(declarantes=("n_decl", "sum"), rlg=("rlg", "sum"), imp_neto=("imp_neto", "sum"),
                                    empresas_sobre=("empresas_sobre", "sum"), recaudo=("recaudo", "sum"))
    s.index = s.index.map(SECTOR)
    s["aumento_pct_imp"] = s.recaudo / s.imp_neto
    s["part_recaudo"] = s.recaudo / s.recaudo.sum()
    s = s.sort_values("recaudo", ascending=False)
    s.to_csv(f"{OUT}/sobretasa_por_sector_2024.csv", encoding="utf-8")
    print(f"\nREPARTO SECTORIAL 2024 (sigma actividad calibrada = {s_act:.2f}); recaudo en miles de millones")
    sv = s.copy(); sv[["rlg", "imp_neto", "recaudo"]] /= 1e3
    print(sv.round(3).to_string())
    sub = g.groupby("nom_subsector")[["recaudo", "imp_neto"]].sum()
    sub["aumento_pct"] = sub.recaudo / sub.imp_neto
    print((sub.sort_values("recaudo", ascending=False).assign(recaudo=lambda d: d.recaudo / 1e3, imp_neto=lambda d: d.imp_neto / 1e3)).round(3).head(12).to_string())


if __name__ == "__main__":
    main()
