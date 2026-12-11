"""Por sector: cuánto cambia lo que pagan las sociedades con la ponencia (sobretasa, descuento del ICA y el 4x1000, RUGE en
el escenario bajo) y, aparte, los parafiscales del art. 26. Mismo cálculo que tenía la página detallada (función mide):

- Datos DIAN por actividad económica, AG 2024 (resultados/ganadores_sector_2024.json, de scripts/07_ganadores.py).
- Descuento: ICA ($18,1 billones, 85% de sociedades) y 4x1000 de 2024 ($14,8 billones, 76% de empresas) repartidos por
  sector con insumos/ica e insumos/gmf (pesos de la página detallada); el 75% alcanza a usarlo, y solo hasta el impuesto.
- RUGE (escenario bajo): de la renta del techo de cada sector pasa al 20% la misma proporción que en Supersociedades con
  la inversión neta de depreciación (resultados/ruge_inversion_resumen.csv).
- Parafiscales: los totales de la DIAN (scripts/14) se reparten por sector según el costo de la GEIH 2025 por rama de
  actividad (asalariados privados que cotizan). Es una imputación: la GEIH no distingue si el empleador declara renta.
Salida: resultados/sectores_2024.json (billones de pesos de 2024).
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
s10 = import_module("10_supersoc_empresas")
s14 = import_module("14_parafiscales")
ROOT = s10.ROOT
DICA, DGMF, DAP = 18.1e6 * 0.85, 14.833e6 * 0.758, 0.75  # millones de 2024
# pesos de cada sector en el ICA y en el 4x1000 de las sociedades (los de la página detallada, AG 2024)
WIG24 = {"Administración pública y EPS": [0.0, 0.0425], "Agro": [0.0004, 0.0272], "Agua y saneamiento": [0.0171, 0.0071],
         "Arte y entretenimiento": [0.0015, 0.0049], "Comercio": [0.3515, 0.2488], "Construcción": [0.0241, 0.046],
         "Educación": [0.0309, 0.0155], "Electricidad y gas": [0.0404, 0.039], "Financiero y seguros": [0.175, 0.1699],
         "Hoteles y restaurantes": [0.0264, 0.0102], "Información y comunicaciones": [0.0571, 0.0301], "Inmobiliario": [0.0088, 0.0081],
         "Manufactura": [0.1458, 0.1696], "Minas y petróleo": [0.0028, 0.0604], "Otros servicios": [0.0033, 0.0085],
         "Salud": [0.0264, 0.0354], "Servicios administrativos": [0.0264, 0.0239], "Servicios profesionales": [0.0272, 0.0185],
         "Transporte": [0.035, 0.0344]}


def renta():
    S = json.load(open(f"{ROOT}/resultados/ganadores_sector_2024.json", encoding="utf-8"))["sectores"]
    rs = pd.read_csv(f"{ROOT}/resultados/ruge_inversion_resumen.csv", index_col=0)
    fr = (rs.renta_ruge_neta_mm / rs.renta_techo_mm).replace([np.inf], 0).fillna(0)
    ftot = rs.renta_ruge_neta_mm.sum() / rs.renta_techo_mm.sum()
    out = []
    for n, decl, rlg, imp, tir, sob, io, elt, *_ in S:
        rlg, imp, tir, sob, io = (v * 1e3 for v in (rlg, imp, tir, sob, io))  # millones
        e = elt * float(fr.get(n, ftot))
        b = imp + sob
        c = max(0.0, b - e * (tir + sob - 0.20 * rlg))
        cob = min(1.0, (imp / io) / 0.01) if io > 0 else 0.0
        t1 = min(0.40, 0.35 + sob / max(rlg, 1e-9))
        wI, wG = WIG24[n]
        dk = lambda k: DAP * cob * (DICA * wI * (0.5 - k) + DGMF * wG * (0.5 - 0.5 * k))
        D1 = min(b, dk(t1))
        D2 = min(c, (1 - e) * dk(t1) + e * dk(0.20))
        out.append(dict(g=n, n=int(decl), rlg=rlg / 1e6, imp=imp / 1e6, s=sob / 1e6, d=D1 / 1e6, r=((b - D1) - (c - D2)) / 1e6, e=e))
    return out


def nomina_sector(mp):
    """Nómina declarada (casilla 33, millones de 2024) por sector, de la hoja por actividad económica de la DIAN."""
    x = pd.read_excel(f"{ROOT}/datos_dian/raw/Salida_agregados_renta_juridicos_AG_2024.xlsx", "Ag Act Eco", header=None, skiprows=15)
    x = x[[1, 8]].dropna()
    x = x[x[1].astype(str).str.strip().str.match(r"^\d")]
    x["div"] = x[1].astype(str).str.strip().str.split("/").str[0].str.strip().str.zfill(4).str[:2].astype(int)
    x["sec"] = x["div"].map(mp).fillna("Otros servicios")
    return pd.to_numeric(x[8], errors="coerce").groupby(x["sec"]).sum()


def parafiscales(nombres):
    """Tasa de la GEIH por rama (costo sobre la base salarial) aplicada a la nómina que declara cada sector; luego se
    ajusta para que el total sea el mismo de los cuantiles (scripts/14)."""
    mp = s10.mapa_division()
    nom = nomina_sector(mp)
    d, n = s14.geih_base()
    d = d.copy()
    d["w"] = d.FEX_C18 / n
    b, hoy, nuevo, _ = s14.costos((d.P6500 / s14.SM25).values)
    d["sec"] = d.RAMA2D_R4.map(mp).fillna("Otros servicios")
    d["b"], d["hoy"], d["add"] = d.w * b, d.w * hoy, d.w * (nuevo - hoy)
    g = d.groupby("sec")[["b", "hoy", "add"]].sum()
    tot = g.sum()
    th_r, ta_r = g.hoy / g.b, g["add"] / g.b  # tasas por sector
    base = nom.reindex(nombres).fillna(0) * s14.BASE_NOM
    ph = base * th_r.reindex(nombres).fillna(tot.hoy / tot.b)
    pa = base * ta_r.reindex(nombres).fillna(tot["add"] / tot.b) * (1 - 0.35 * 0.80)
    q = pd.read_csv(f"{ROOT}/resultados/parafiscales_cuantiles_2024.csv")
    th, tn = q.para_hoy.sum(), q.para_neto.sum()  # millones
    print(f"nómina por sector: {nom.sum() / 1e6:.1f} bn; ajuste al total de los cuantiles: hoy x{th / ph.sum():.2f}, neto x{tn / pa.sum():.2f}")
    ph, pa = ph * th / ph.sum() / 1e6, pa * tn / pa.sum() / 1e6
    return {n: (float(ph[n]), float(pa[n])) for n in nombres}


def main():
    S = renta()
    P = parafiscales([s["g"] for s in S])
    for s in S:
        s["ph"], s["p"] = P[s["g"]]
    json.dump(S, open(f"{ROOT}/resultados/sectores_2024.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    T = {k: sum(s[k] for s in S) for k in ["rlg", "imp", "s", "d", "r", "ph", "p"]}
    print({k: round(v, 2) for k, v in T.items()})
    for s in sorted(S, key=lambda s: -(s["s"] - s["d"] - s["r"]) / s["rlg"]):
        nr = s["s"] - s["d"] - s["r"]
        print(f"{s['g']:30s} renta {100 * nr / s['rlg']:+5.1f} pp ({nr:+.2f})  +paraf {100 * (nr + s['p']) / s['rlg']:+5.1f} pp ({nr + s['p']:+.2f})  e={s['e']:.2f}")


if __name__ == "__main__":
    main()
