"""Contraste empresa por empresa con los estados financieros de Supersociedades (AG 2024, 29.348 sociedades del
sector real; faltan emisores de valores y vigiladas por la Superfinanciera). Ver insumos/supersoc/supersoc_resumen.md.

Para cada empresa con ganancia antes de impuestos (GAI) positiva, que se usa como aproximación de la renta líquida
gravable, se calcula el cambio en su impuesto de renta:
  - sobretasa: 5% de toda la GAI si GAI >= 38.000 UVT (salvo carbón y petróleo, CIIU 0510, 0520, 0610);
  - descuento: 50% del ICA y del 4x1000 menos la deducción que se pierde, con el tope del impuesto (art. 259).
    El ICA y el 4x1000 de cada empresa no están en sus estados financieros: se imputan con la tasa de su sector
    (ICA sobre ingresos y 4x1000 sobre costos y gastos, de insumos/ica e insumos/gmf);
  - RUGE (techo): si sus ingresos alcanzan el monto mínimo de inversión de su sector (umbral de 2027) y el sector
    puede entrar, toda su GAI paga 20%.
Salida: resultados/supersoc_ganadores_2024.csv (por sector y por banda de tamaño) y validaciones en pantalla.
"""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m = import_module("04_sobretasa")
r6 = import_module("06_ruge")
d5 = import_module("05_datos_artefacto")

ROOT = m.ROOT
UVT = m.UVT[2024]
T_SOB = 38000 * UVT / 1e3  # miles de pesos
T_RUGE = {s: U * 0.5 * UVT / 1e3 for s, U in r6.UMBRAL_RUGE.items()}  # umbral de 2027, miles de pesos
NOMBRES = dict(d5.NOMBRES); NOMBRES[15] = "Administración pública y EPS"


def mapa_division():
    a = pd.read_csv(f"{m.D}/act_eco.csv", dtype={"cod_act": str})
    a = a[(a.anio == 2024) & a.cod_act.str.strip().str.match(r"^\d")].copy()
    a["div"] = a.cod_act.str.strip().str.split("/").str[0].str.strip().str.zfill(4).str[:2].astype(int)
    a["cod_subsector"] = pd.to_numeric(a.cod_subsector, errors="coerce")
    g = a.groupby(["div", "cod_subsector"]).ing_brutos.sum().reset_index().sort_values("ing_brutos")
    return g.groupby("div").last().cod_subsector.map(NOMBRES).to_dict()


def main():
    e = pd.read_csv(f"{ROOT}/insumos/supersoc/supersoc_empresas_2024.csv", encoding="utf-8", encoding_errors="replace")
    mp = mapa_division()
    e["sector"] = e.division.map(mp).fillna("Otros servicios")
    e["cod4"] = e.ciiu.str.extract(r"^[A-Z](\d{4})")[0]
    e["grupo"] = e.cod4.fillna(e.division.astype(str).str.zfill(2) + "00").map(r6.sector_ruge)
    for c in ["ingresos", "gan_antes_imp", "impuesto_renta"]:
        e[c] = e[c].fillna(0)
    e["cg"] = (e.ingresos - e.gan_antes_imp).clip(lower=0)  # costos y gastos aproximados

    # tasas sectoriales de ICA (sobre ingresos ordinarios) y 4x1000 (sobre costos y gastos), nacionales, 2024
    ica = pd.read_csv(f"{ROOT}/insumos/ica/ica_sector.csv").replace({"sector": {"Administración pública": "Administración pública y EPS"}}).set_index("sector")
    gmf = pd.read_csv(f"{ROOT}/insumos/gmf/gmf_sector_2024.csv").set_index("sector")
    rI = (ica.prop_B_ajustada_billones * 1e6 / gmf.ing_ordinarios)  # mismo denominador: ingresos ordinarios DIAN 2024
    rG = gmf.gmf_alt_cg / gmf.base_cg
    e["ica"] = e.sector.map(rI).fillna(0) * e.ingresos
    e["gmf"] = e.sector.map(rG).fillna(0) * e.cg

    # holdings y actividades auxiliares financieras (divisiones 64 y 66): su ganancia contable incluye utilidades de
    # subsidiarias y dividendos, que no son renta gravable; se dejan fuera del contraste
    hold = e.division.isin([64, 66])
    print(f"se excluyen {int((hold & (e.gan_antes_imp > 0)).sum())} holdings y auxiliares financieras con ganancia positiva")
    p = e[(e.gan_antes_imp > 0) & ~hold].copy()
    ext = p.cod4.isin(["0510", "0520", "0610"])
    p["sob"] = np.where((p.gan_antes_imp >= T_SOB) & ~ext, 0.05 * p.gan_antes_imp, 0)
    t = 0.35 + np.where(p.sob > 0, 0.05, 0)
    base = t * p.gan_antes_imp  # impuesto antes de descuentos, con la tarifa nominal
    desc_k = lambda k: p.ica * (0.5 - k) + p.gmf * (0.5 - 0.5 * k)
    p["desc"] = -np.minimum(base, desc_k(t))
    el = p.grupo.isin(T_RUGE.keys()) & (p.ingresos >= p.grupo.map(T_RUGE).fillna(np.inf))
    p["ruge_el"] = el
    tr = 0.20 * p.gan_antes_imp
    con_ruge = np.where(el, tr - np.minimum(tr, desc_k(0.20)), base - np.minimum(base, desc_k(t)))
    p["ruge"] = con_ruge - (base + p.desc)
    p["neto_sin"] = p.sob + p.desc
    p["neto_techo"] = p.sob + p.desc + p.ruge
    # RUGE según la inversión de hoy (scripts/11_ruge_inversion.py): solo la renta del proyecto paga 20%
    iv = pd.read_csv(f"{ROOT}/resultados/ruge_inversion_empresas.csv").drop_duplicates("nit").set_index("nit")
    sh = p.nit.map(iv.parte_renta_bruta).fillna(0).clip(0, 1)
    con_inv = np.maximum(0, sh * (0.20 * p.gan_antes_imp - desc_k(0.20)) + (1 - sh) * (base - desc_k(t)))
    con_inv = np.where(sh > 0, con_inv, base - np.minimum(base, desc_k(t)))
    p["neto_inv"] = p.sob + p.desc + (con_inv - (base + p.desc))
    p["imp0"] = 0.35 * p.gan_antes_imp
    bandas = [0, 5e6, 20e6, 60e6, 130e6, 1e9, np.inf]
    nomb = ["menos de $5 mil M", "$5 a 20 mil M", "$20 a 60 mil M", "$60 a 130 mil M", "$130 mil M a $1 billón", "más de $1 billón"]
    p["banda"] = pd.cut(p.ingresos, bandas, labels=nomb, right=False)

    def resumen(g):
        return pd.Series(dict(empresas=len(g), gai_bn=g.gan_antes_imp.sum() / 1e9,
                              pct_sobretasa=(g.sob > 0).mean(), pct_ruge=g.ruge_el.mean(),
                              pct_mas_sin=(g.neto_sin > 0).mean(), pct_menos_sin=(g.neto_sin < 0).mean(),
                              pp_sin=g.neto_sin.sum() / g.gan_antes_imp.sum() * 100,
                              pct_mas_techo=(g.neto_techo > 0).mean(), pct_mas_inv=(g.neto_inv > 0).mean(), pp_techo=g.neto_techo.sum() / g.gan_antes_imp.sum() * 100,
                              ica_gmf_sobre_gai=(g.ica + g.gmf).sum() / g.gan_antes_imp.sum()))
    pd.set_option("display.width", 250)
    S = p.groupby("sector").apply(resumen).sort_values("pp_sin", ascending=False)
    B = p.groupby("banda", observed=True).apply(resumen)
    print("POR SECTOR (empresas con GAI > 0)\n", S.round(3).to_string())
    print("\nPOR TAMAÑO\n", B.round(3).to_string())
    print("\nTOTAL\n", resumen(p).round(3).to_string())
    print(f"\nempresas con GAI >= 38.000 UVT: {(p.gan_antes_imp >= T_SOB).sum()}; con tamaño para el RUGE (2027): {el.sum()}")
    # validación del supuesto de composición sectorial constante entre las grandes (modelo por cuantiles)
    g = p[p.gan_antes_imp >= T_SOB]
    print("composición de la GAI de empresas sobre el umbral, por grupo RUGE:",
          (g.groupby("grupo").gan_antes_imp.sum() / g.gan_antes_imp.sum()).round(3).to_dict())
    for nom, lo in (("ingresos >= $130 mil M", 130e6), ("ingresos >= $1 billón", 1e9)):
        h = p[p.ingresos >= lo]
        print(f"  {nom}:", (h.groupby("grupo").gan_antes_imp.sum() / h.gan_antes_imp.sum()).round(3).to_dict())
    out = pd.concat([S.assign(tipo="sector"), B.assign(tipo="tamaño")])
    out.to_csv(f"{ROOT}/resultados/supersoc_ganadores_2024.csv", encoding="utf-8")


if __name__ == "__main__":
    main()
