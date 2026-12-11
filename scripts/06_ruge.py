"""RUGE (Régimen Único para Generar Estabilidad Empresarial, arts. 917-922 del informe de ponencia del
2 de diciembre de 2026): tasa efectiva de renta por cuantil de ingresos, hoy, con la sobretasa y con el
RUGE si entra toda empresa que tiene el tamaño para hacerlo.

Reglas del articulado que se usan:
  - Umbral de inversión nueva por sector (UVT): 1. infraestructura, energía y recursos naturales 8.140.000;
    2. industria y economía digital 5.530.000; 3. agroindustria, turismo, servicios y demás 2.580.000.
    Para certificados de 2027 el umbral es la mitad (4.070.000 / 2.765.000 / 1.290.000).
  - No entran comercio (G), financiero (K), inmobiliario (L), administración pública (O), T y U.
  - Tarifa de renta 20% (inicio 2027-2028) o 26% (desde 2029), sin sobretasa ni puntos adicionales,
    fija por 16 años.
  - En una sociedad ya constituida la tarifa solo se aplica a la renta del proyecto nuevo (art. 919).

Supuesto pedido ("toda empresa que tiene los ingresos para entrar, entra"): una empresa puede entrar si
sus ingresos brutos anuales igualan o superan el umbral de inversión de su sector. Como los cuantiles no
traen sector, se usa la composición sectorial de la renta de las empresas grandes (las que superan el umbral
de la sobretasa, con datos por actividad de AG 2024) y se supone que es la misma en todos los cuantiles altos.

Dentro de cada cuantil los ingresos se reparten log-uniformes entre los límites con los cuantiles vecinos
(medias geométricas de los ingresos promedio), y la renta es proporcional a los ingresos.

Salida: resultados/ruge_cuantiles_2024.json (grupos de cuantiles para el artefacto) y un resumen en pantalla.
"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m = import_module("04_sobretasa")

Y = 2024
UVT = m.UVT[Y]
T_SOB = m.UMBRAL_UVT * UVT / 1e6
UMBRAL_RUGE = {"s1": 8_140_000, "s2": 5_530_000, "s3": 2_580_000}  # UVT, régimen pleno

S1 = set(range(5, 10)) | {19, 35, 36, 37, 38, 39, 42, 49, 50, 51, 52}
S2 = set(range(12, 19)) | set(range(20, 34)) | {61}
EXCL = {45, 46, 47, 64, 65, 66, 68, 84, 97, 98, 99}


def sector_ruge(cod):
    c = str(cod).strip()
    if not c.isdigit() or len(c) > 4:
        return None
    c = c.zfill(4)
    d = int(c[:2])
    if c == "6311":
        return "s2"
    if d in S1:
        return "s1"
    if d in S2:
        return "s2"
    if d in EXCL:
        return "excl"
    return "s3"


def pesos_sector():
    """Composición de la RLG de las empresas sobre el umbral de la sobretasa, por sector RUGE (AG 2024)."""
    a = pd.read_csv(f"{m.D}/act_eco.csv", dtype={"cod_act": str})
    g = a[a.anio == Y].copy()
    s_act = import_module("05_datos_artefacto").sigma_calibrado()[0]
    g["sec"] = g.cod_act.map(sector_ruge)
    g = g[g.sec.notna()]
    masa = m.sobre_umbral(g.rlg, g.n_decl, T_SOB, m.P0, s_act)[0]
    w = pd.Series(masa, index=g.index).groupby(g.sec).sum()
    return (w / w.sum()).to_dict()


def fraccion_sobre(ing_medio, T):
    """Para cada cuantil (ordenado), fracción de empresas y de ingresos con ingresos >= T."""
    mu = np.asarray(ing_medio, float)
    lim = np.sqrt(mu[:-1] * mu[1:])  # límite entre q y q+1
    lo = np.r_[mu[0] / 2, lim]
    hi = np.r_[lim, np.inf]
    fn = np.zeros_like(mu); fr = np.zeros_like(mu)
    for i in range(len(mu)):
        if lo[i] >= T:
            fn[i] = fr[i] = 1.0
        elif np.isfinite(hi[i]) and hi[i] > T:
            fn[i] = np.log(hi[i] / T) / np.log(hi[i] / lo[i])
            fr[i] = (hi[i] - T) / (hi[i] - lo[i])
    return fn, fr


GRUPOS = [("0–50%", 1, 500), ("50–80%", 501, 800), ("80–90%", 801, 900), ("90–95%", 901, 950),
          ("95–99%", 951, 990)] + [(f"99,{i}–{'100' if i == 9 else f'99,{i + 1}'}%", 991 + i, 991 + i)
                                   for i in range(10)]


def main():
    w = pesos_sector()
    q = pd.read_csv(f"{m.D}/cuantiles.csv")
    q = q[q.anio == Y].sort_values("cuantil").reset_index(drop=True)
    q["ing_medio"] = q.ing_brutos / q.n_decl
    # impuesto sin la tasa mínima ("impuesto a adicionar", par. 6 art. 240): se liquida sobre la utilidad depurada,
    # no sobre la RLG, e infla la tasa de los cuantiles con poca renta; la ponencia la deja solo para multinacionales
    q["imp_neto"] = q.imp_neto - q.imp_adicionado.fillna(0)

    # sobretasa por cuantil (escenario central), con las exclusiones repartidas en proporción
    masa, cnt, _ = m.sobre_umbral(q.rlg, q.n_decl, T_SOB, m.P0, m.S0)
    a = pd.read_csv(f"{m.D}/act_eco.csv", dtype={"cod_act": str})
    a["cod_subsector"] = pd.to_numeric(a.cod_subsector, errors="coerce")
    a["cod_act"] = a.cod_act.str.strip()
    a["puntos_adic"] = a.puntos_adic.fillna(0)
    fin, ext = m.excluidos(a, Y)
    k = (masa.sum() - fin - ext) / masa.sum()
    q["sob"] = masa * k * m.TASA
    q["emp_sob"] = cnt * k

    out = {}
    for reg, f in (("t", 0.5), ("p", 1.0)):
        e_r = np.zeros(len(q)); e_n = np.zeros(len(q))
        for s, U in UMBRAL_RUGE.items():
            T = U * f * UVT / 1e6
            fn, fr = fraccion_sobre(q.ing_medio, T)
            e_r += w.get(s, 0) * fr
            e_n += w.get(s, 0) * fn
        q[f"rlg_el_{reg}"] = q.rlg * e_r
        q[f"emp_el_{reg}"] = q.n_decl * e_n
        out[reg] = {s: round(U * f * UVT / 1e6) for s, U in UMBRAL_RUGE.items()}

    rows = []
    for nom, lo, hi in GRUPOS:
        g = q[(q.cuantil >= lo) & (q.cuantil <= hi)]
        r = dict(g=nom, n=int(g.n_decl.sum()), rlg=g.rlg.sum(), imp=g.imp_neto.sum(), tir=g.total_imp_rlg.sum(),
                 sob=g.sob.sum(), es=g.emp_sob.sum(), ing=g.ing_brutos.sum(),
                 elt=(g.rlg_el_t.sum() / g.rlg.sum()) if g.rlg.sum() > 0 else 0,
                 elp=(g.rlg_el_p.sum() / g.rlg.sum()) if g.rlg.sum() > 0 else 0,
                 nt=g.emp_el_t.sum(), np_=g.emp_el_p.sum())
        rows.append(r)
    df = pd.DataFrame(rows)
    # miles de millones; tasas
    for c in ["rlg", "imp", "tir", "sob", "ing"]:
        df[c] = (df[c] / 1e3).round(1)
    df["elt"] = df.elt.round(3); df["elp"] = df.elp.round(3)
    df["es"] = df.es.round(); df["nt"] = df.nt.round(); df["np_"] = df.np_.round()
    pd.set_option("display.width", 220)
    print("pesos sector RUGE (RLG empresas grandes):", {k_: round(v, 3) for k_, v in w.items()})
    print("umbrales (millones de 2024):", out, " factor exclusiones sobretasa k =", round(k, 3))
    df["tasa_hoy"] = (df.imp / df.rlg).round(3)
    df["tasa_sob"] = ((df.imp + df.sob) / df.rlg).round(3)
    for reg, col in (("t", "elt"), ("p", "elp")):
        ruge = df.imp + df.sob - df[col] * (df.tir + df.sob - 0.20 * df.rlg)
        df[f"tasa_ruge_{reg}"] = (ruge / df.rlg).round(3)
    print(df.to_string(index=False))
    tot = df[["rlg", "imp", "tir", "sob"]].sum()
    for reg, col, nc in (("t", "elt", "nt"), ("p", "elp", "np_")):
        rl = (df[col] * df.rlg).sum()
        cost = (df[col] * (df.tir + df.sob - 0.20 * df.rlg)).sum()
        print(f"[{reg}] empresas elegibles {df[nc].sum():.0f}  RLG elegible {rl:,.0f} ({rl / tot.rlg:.1%})  "
              f"costo frente a reforma (20%) {cost:,.0f} mm  sobretasa total {tot.sob:,.0f}")
    js = dict(meta=dict(anio=Y, uvt=UVT, umbral_sob=round(T_SOB), umbrales=out,
                        pesos={k_: round(v, 3) for k_, v in w.items()}, k_excl=round(k, 3),
                        nota="miles de millones de pesos de 2024; elt/elp = parte de la RLG del grupo en empresas que "
                             "alcanzan el umbral del RUGE (t = umbral 2027, p = pleno)"),
              grupos=df[["g", "n", "rlg", "imp", "tir", "sob", "es", "elt", "elp", "nt", "np_"]]
              .rename(columns={"np_": "np"}).to_dict("records"))
    # serie cuantil por cuantil para la gráfica de línea (el cuantil 1 agrupa a todos los de ingreso cero)
    js["cuantiles"] = [[int(r.cuantil), int(r.n_decl), round(r.ing_medio, 1), round(r.rlg, 1), round(r.imp_neto, 1),
                        round(r.total_imp_rlg, 1), round(r.sob, 1),
                        round(r.rlg_el_t / r.rlg, 3) if r.rlg > 0 else 0, round(r.rlg_el_p / r.rlg, 3) if r.rlg > 0 else 0, round(r.ing_ordinarios, 1)]
                       for r in q.itertuples()]
    with open(f"{m.ROOT}/resultados/ruge_cuantiles_{Y}.json", "w", encoding="utf-8") as fh:
        json.dump(js, fh, ensure_ascii=False)


if __name__ == "__main__":
    main()
