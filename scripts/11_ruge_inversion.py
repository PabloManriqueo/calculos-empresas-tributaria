"""RUGE con la inversión real de cada empresa (Supersociedades: flujo de efectivo y balance, AG 2023-2025).

El RUGE no se mide por ingresos: exige una inversión nueva en activos fijos de al menos 8,14 / 5,53 / 2,58 millones
de UVT (la mitad para certificados de 2027), con el 40% en los dos primeros años y el resto en 8 / 6 / 5 años.
Y la tarifa del 20% solo cubre la renta del proyecto nuevo (art. 919): el resto paga la tarifa general.

Para cada sociedad (estados individuales o separados, sin holdings de las divisiones 64 y 66):
  - inversión anual = promedio 2023-2025 de "(-) Compras de propiedades, planta y equipo", en UVT de cada año;
    neta = compras menos depreciación y amortización (la reposición no cuenta como inversión nueva);
  - alcanza el RUGE "a su ritmo actual" si esa inversión anual llega al 20% del umbral de 2027 (40% en 2 años;
    con eso también completa el umbral dentro del plazo de su sector);
  - renta que pasa al RUGE = utilidad antes de impuestos x proyecto / (propiedades, planta y equipo + proyecto),
    donde proyecto = inversión anual x plazo del sector (la renta se reparte según los activos fijos);
  - costo fiscal = esa renta x (tarifa general, con sobretasa si aplica, menos 20%).
Se compara con el techo (todas las que tienen ingresos >= umbral, con toda su renta) en la misma muestra.
Salidas: resultados/ruge_inversion_empresas.csv, resultados/ruge_inversion_resumen.csv
"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m = import_module("04_sobretasa")
r6 = import_module("06_ruge")
s10 = import_module("10_supersoc_empresas")

ROOT = m.ROOT
SS = f"{ROOT}/insumos/supersoc"
UVT = m.UVT
U24 = UVT[2024]
PLAZO = {"s1": 8, "s2": 6, "s3": 5}
ANIOS = [2023, 2024, 2025]
T_SOB = s10.T_SOB  # miles de pesos de 2024


def ultima(df):
    """Un reporte por NIT: sin consolidados; si hay varios, el de mayor código de instancia."""
    df = df[~df.punto_entrada.str.contains("onsolid", na=False)].copy()
    df["nit"] = pd.to_numeric(df.nit, errors="coerce")
    keep = df.groupby("nit").codigo_instancia.max()
    return df[df.codigo_instancia == df.nit.map(keep)]


def flujo(y):
    f = ultima(pd.read_csv(f"{SS}/raw/flujo_{y}.csv", encoding="utf-8", encoding_errors="replace"))
    f["c"] = np.select([f.concepto.str.contains("Compras de propiedades"), f.concepto.str.contains("Compras de activos intang"),
                        f.concepto.str.contains("venta de propiedades"), f.concepto.str.contains("depreciaci")],
                       ["ppe", "intang", "venta", "dep"], "x")
    p = f.pivot_table(index="nit", columns="c", values="valor", aggfunc="sum").abs()
    for c in ["ppe", "intang", "venta", "dep"]:
        if c not in p:
            p[c] = np.nan
    k = 1e3 / UVT[y]  # miles de pesos -> UVT
    return pd.DataFrame({"bruta": p.ppe.fillna(0) * k, "neta": (p.ppe.fillna(0) - p.dep.fillna(0)).clip(lower=0) * k,
                         "reporta": p.ppe.notna()})


def main():
    e = pd.read_csv(f"{SS}/supersoc_empresas_2024.csv", encoding="utf-8", encoding_errors="replace")
    mp = s10.mapa_division()
    e["sector"] = e.division.map(mp).fillna("Otros servicios")
    e["cod4"] = e.ciiu.str.extract(r"^[A-Z](\d{4})")[0]
    e["grupo"] = e.cod4.fillna(e.division.astype(str).str.zfill(2) + "00").map(r6.sector_ruge)
    e = e[~e.division.isin([64, 66])].copy()
    for c in ["ingresos", "gan_antes_imp"]:
        e[c] = e[c].fillna(0)

    # propiedades, planta y equipo y activos totales al cierre de 2024 (UVT)
    b = ultima(pd.read_csv(f"{SS}/raw/esf_ppe_2024.csv", encoding="utf-8", encoding_errors="replace"))
    b = b[b.periodo == "Periodo Actual"]
    e["ppe"] = e.nit.map(b[b.concepto == "Propiedades, planta y equipo"].groupby("nit").valor.sum()).fillna(0) * 1e3 / U24
    act = b[b.concepto == "Total de activos"].groupby("nit").valor.sum() * 1e3 / U24

    # inversión anual promedio (UVT, es decir, en términos reales), solo años con flujo de efectivo reportado.
    # Se descarta un año si la compra de activos fijos supera los activos totales (error de unidades en el reporte).
    F = {y: flujo(y) for y in ANIOS}
    malo = pd.concat({y: F[y].bruta > 1.0 * act.reindex(F[y].index) for y in ANIOS}, axis=1).fillna(False).astype(bool)
    print("años descartados por superar los activos totales:", int(malo.values.sum()))
    for t in ["bruta", "neta"]:
        tab = pd.concat({y: F[y][t].where(F[y].reporta) for y in ANIOS}, axis=1)
        tab = tab.mask(malo.reindex(index=tab.index, columns=ANIOS).fillna(False).astype(bool))
        e[f"inv_{t}"] = e.nit.map(tab.mean(axis=1))
        for y in ANIOS:
            e[f"{t}_{y}"] = e.nit.map(tab[y])
    # el mismo flujo reportado por dos sociedades del mismo grupo (p. ej. AMOV y Comcel): se deja el de más ingresos
    llave = (e[["bruta_2023", "bruta_2024"]] / 1000).round(0)
    dup = (llave.min(axis=1) > 200) & e.assign(a=llave.bruta_2023, b=llave.bruta_2024).sort_values("ingresos", ascending=False).duplicated(["a", "b"]).reindex(e.index)
    print("flujos duplicados descartados:", e.loc[dup, ["nit", "ingresos"]].values.tolist())
    for c in [c for c in e.columns if c.startswith(("inv_", "bruta_", "neta_"))]:
        e.loc[dup, c] = np.nan
    e["inv_doble"] = 2 * e.inv_bruta
    e["anios_flujo"] = e.nit.map(pd.concat({y: F[y].reporta for y in ANIOS}, axis=1).fillna(False).sum(axis=1)).fillna(0)

    ok = e.grupo.isin(PLAZO.keys())
    U27 = e.grupo.map({g: u * 0.5 for g, u in r6.UMBRAL_RUGE.items()})
    e["umbral27_uvt"] = U27
    e["inv_anual_necesaria_uvt"] = 0.2 * U27
    e["plazo"] = e.grupo.map(PLAZO)
    e["techo_ingresos"] = ok & (e.ingresos * 1e3 / U24 >= U27)
    pos = e.gan_antes_imp > 0
    ext = e.cod4.isin(["0510", "0520", "0610"])
    tgen = 0.35 + np.where((e.gan_antes_imp >= T_SOB) & ~ext, 0.05, 0)
    e["costo_techo"] = np.where(e.techo_ingresos & pos, e.gan_antes_imp * (tgen - 0.20), 0)
    for t in ["bruta", "neta", "doble"]:
        cumple = ok & (e[f"inv_{t}"] >= 0.2 * U27)
        proy = np.where(cumple, e[f"inv_{t}"] * e.plazo, 0)
        sh = np.where(cumple, proy / (e.ppe + proy).where(lambda s: s > 0, 1), 0)
        e[f"cumple_{t}"] = cumple
        e[f"parte_renta_{t}"] = sh
        e[f"renta_ruge_{t}"] = np.where(pos, e.gan_antes_imp * sh, 0)
        e[f"costo_{t}"] = e[f"renta_ruge_{t}"] * (tgen - 0.20)
        e[f"costo_{t}_toda"] = np.where(cumple & pos, e.gan_antes_imp * (tgen - 0.20), 0)

    # nombres (10.000 más grandes)
    n = pd.read_csv(f"{SS}/raw/nombres_10000.csv")
    n = n[n.a_o_de_corte == 2024].drop_duplicates("nit")
    e["nombre"] = e.nit.map(n.set_index(n.nit.astype("int64")).raz_n_social)

    mm = 1e6  # miles de pesos -> miles de millones
    def res(g):
        return pd.Series(dict(
            empresas=len(g), reportan_inversion=int((g.anios_flujo > 0).sum()),
            techo_por_ingresos=int(g.techo_ingresos.sum()),
            alcanzan_inv_bruta=int(g.cumple_bruta.sum()), alcanzan_inv_neta=int(g.cumple_neta.sum()),
            gai_pos_mm=g.gan_antes_imp.clip(lower=0).sum() / mm,
            renta_techo_mm=g.gan_antes_imp.where(g.techo_ingresos & (g.gan_antes_imp > 0), 0).sum() / mm,
            renta_ruge_bruta_mm=g.renta_ruge_bruta.sum() / mm, renta_ruge_neta_mm=g.renta_ruge_neta.sum() / mm,
            renta_ruge_doble_mm=g.renta_ruge_doble.sum() / mm,
            costo_techo_mm=g.costo_techo.sum() / mm, costo_bruta_mm=g.costo_bruta.sum() / mm,
            costo_neta_mm=g.costo_neta.sum() / mm, costo_doble_mm=g.costo_doble.sum() / mm, costo_bruta_toda_mm=g.costo_bruta_toda.sum() / mm))
    S = e.groupby("sector").apply(res).sort_values("costo_techo_mm", ascending=False)
    T = res(e)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print("POR SECTOR (miles de millones de 2024; muestra Supersociedades sin holdings)\n", S.round(1).to_string())
    print("\nTOTAL\n", T.round(1).to_string())
    print("\nRAZÓN FRENTE AL TECHO (costo):",
          {k: round(T[k] / T.costo_techo_mm, 3) for k in ["costo_neta_mm", "costo_bruta_mm", "costo_doble_mm", "costo_bruta_toda_mm"]})

    cols = ["nit", "nombre", "sector", "grupo", "ingresos", "gan_antes_imp", "ppe", "inv_bruta", "inv_neta",
            "bruta_2023", "bruta_2024", "bruta_2025", "anios_flujo", "umbral27_uvt", "inv_anual_necesaria_uvt",
            "techo_ingresos", "cumple_bruta", "cumple_neta", "parte_renta_bruta", "parte_renta_neta", "parte_renta_doble",
            "renta_ruge_bruta", "costo_techo", "costo_bruta", "costo_neta"]
    out = e[cols].sort_values("ingresos", ascending=False)
    out.to_csv(f"{ROOT}/resultados/ruge_inversion_empresas.csv", index=False, encoding="utf-8")
    pd.concat([S, T.to_frame("Total").T]).to_csv(f"{ROOT}/resultados/ruge_inversion_resumen.csv", encoding="utf-8")

    # para el modelo por cuantiles: de la renta de las empresas que por tamaño podrían entrar (techo), qué parte es
    # renta de proyectos con la inversión de hoy. Por bandas de ingresos (miles de millones de 2024).
    cortes = [60.7, 130.1, 191.6, 500, 1000, 3000, np.inf]
    e["banda_m"] = pd.cut(e.ingresos / mm, cortes, right=False)
    t = e[e.techo_ingresos & pos]
    gb = t.groupby("banda_m", observed=True)
    B = pd.DataFrame({"desde": [c.left for c in gb.size().index], "empresas": gb.size().values,
                      "renta_techo": gb.gan_antes_imp.sum().values / mm,
                      **{f"r_{k}": (gb[f"renta_ruge_{k}"].sum() / gb.gan_antes_imp.sum()).values for k in ["neta", "bruta", "doble"]}})
    print("PARTE DE LA RENTA DEL TECHO QUE ES DE PROYECTOS, POR INGRESOS")
    print(B.round(3).to_string(index=False))
    B.to_csv(f"{ROOT}/resultados/ruge_inversion_bandas.csv", index=False)

    # las más grandes: ¿invierten al nivel del RUGE?
    g = e[e.techo_ingresos].sort_values("ingresos", ascending=False).head(40).copy()
    k = U24 / 1e9  # UVT -> miles de millones de 2024
    g = pd.DataFrame({"empresa": g.nombre.fillna(g.nit.astype(str)).str[:38], "sector": g.sector.str[:22], "grupo": g.grupo,
                      "ingresos": (g.ingresos / mm).round(0), "utilidad": (g.gan_antes_imp / mm).round(0),
                      "inv_anual": (g.inv_bruta * k).round(0), "inv_neta": (g.inv_neta * k).round(0),
                      "necesita/año": (g.inv_anual_necesaria_uvt * k).round(0), "cumple": g.cumple_bruta,
                      "parte_renta": (g.parte_renta_bruta * 100).round(0)})
    print("\nLAS 40 CON MÁS INGRESOS QUE PODRÍAN ENTRAR POR SECTOR (miles de millones de 2024)\n", g.to_string(index=False))


if __name__ == "__main__":
    main()
