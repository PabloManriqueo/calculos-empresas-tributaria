"""Ejemplos con empresas grandes (Supersociedades, AG 2024): cuánto les sube la sobretasa, cuánto les baja el descuento
del ICA y el 4x1000, cuánto les baja el RUGE en cada escenario, y el neto.

Supuestos (los mismos de scripts/10_supersoc_empresas.py y 11_ruge_inversion.py):
  - la utilidad antes de impuestos hace las veces de renta líquida gravable; impuesto de hoy = 35% de esa utilidad;
  - sobretasa de 5 puntos sobre toda la utilidad si es de 38.000 UVT o más (carbón y petróleo no la pagan);
  - ICA y 4x1000 imputados con la tasa de su sector (los estados financieros no los separan); el descuento es el 50%
    de cada uno menos la deducción que se pierde, sin dejar el impuesto por debajo de cero;
  - RUGE: la parte de la utilidad que es del proyecto paga 20%, según la inversión en activos fijos de la empresa
    (neta, bruta o el doble de la bruta); en el techo, toda su utilidad si tiene el tamaño para entrar.
Salida: resultados/ejemplos_empresas.json (miles de millones de pesos de 2024).
"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
s10 = import_module("10_supersoc_empresas")
ROOT = s10.ROOT

# nit -> (nombre corto, grupo o dueño, por qué está)
EJ = {
    860005224: ("Bavaria", "AB InBev; los Santo Domingo son accionistas", ""),
    800153993: ("Claro (Comcel)", "América Móvil", ""),
    800021308: ("Drummond", "Drummond", ""),
    811036030: ("Compañía Nacional de Chocolates", "Nutresa (Gilinski)", ""),
    890903532: ("Colcafé", "Nutresa (Gilinski)", ""),
    811014994: ("Galletas Noel", "Nutresa (Gilinski)", ""),
    890903939: ("Postobón", "Organización Ardila Lülle", ""),
    860001697: ("Gaseosas Lux", "Organización Ardila Lülle", ""),
    891300237: ("Ingenio del Cauca", "Organización Ardila Lülle", ""),
    890903858: ("Industria Nacional de Gaseosas", "Coca-Cola FEMSA", ""),
    860025900: ("Alpina", "Alpina", ""),
    890300466: ("Tecnoquímicas", "Tecnoquímicas", ""),
    890107487: ("Olímpica", "Organización Olímpica", ""),
    # Gilinski: las filiales grandes de Nutresa y Semana (Grupo Nutresa es emisor y el Banco GNB no reporta a Supersociedades)
    890304130: ("Alimentos Cárnicos (Zenú, Rica, Pietrán)", "Nutresa (Gilinski)", ""),
    811035741: ("Industria de Alimentos Zenú", "Nutresa (Gilinski)", ""),
    900341086: ("Comercial Nutresa", "Nutresa (Gilinski)", ""),
    811025289: ("Novaventa", "Nutresa (Gilinski)", ""),
    860008448: ("Meals de Colombia (Crem Helado)", "Nutresa (Gilinski)", ""),
    860017055: ("Productos Alimenticios Doria", "Nutresa (Gilinski)", ""),
    860509265: ("Publicaciones Semana", "Gilinski", ""),
    # grandes que pagarían más en el escenario medio (python scripts/12_ejemplos_empresas.py pagan_mas)
    800251163: ("Oleoducto Central (Ocensa)", "Ecopetrol tiene la mayoría", ""),
    900780510: ("Automotores Toyota Colombia", "Toyota", ""),
    890900943: ("Colombiana de Comercio (Alkosto, Ktronix)", "Corbeta", ""),
    890916911: ("Incolmotos Yamaha", "Yamaha", ""),
    860002518: ("Unilever Andina Colombia", "Unilever", ""),
    800000946: ("Procter & Gamble Colombia", "Procter & Gamble", ""),
    890900281: ("Industrias Haceb", "Haceb", ""),
}


def calcula(e):
    """Sobretasa, descuento y RUGE (cuatro escenarios) para las empresas de e. Devuelve una fila por empresa."""
    e = e.reset_index(drop=True).copy()
    mp = s10.mapa_division()
    e["sector"] = e.division.map(mp).fillna("Otros servicios")
    e["cod4"] = e.ciiu.str.extract(r"^[A-Z](\d{4})")[0]
    ica = pd.read_csv(f"{ROOT}/insumos/ica/ica_sector.csv").replace({"sector": {"Administración pública": "Administración pública y EPS"}}).set_index("sector")
    gmf = pd.read_csv(f"{ROOT}/insumos/gmf/gmf_sector_2024.csv").set_index("sector")
    rI = ica.prop_B_ajustada_billones * 1e6 / gmf.ing_ordinarios
    rG = gmf.gmf_alt_cg / gmf.base_cg
    G = e.gan_antes_imp.fillna(0).clip(lower=0)
    e["ica"] = e.sector.map(rI).fillna(0) * e.ingresos
    e["gmf"] = e.sector.map(rG).fillna(0) * (e.ingresos - e.gan_antes_imp.fillna(0)).clip(lower=0)
    iv = pd.read_csv(f"{ROOT}/resultados/ruge_inversion_empresas.csv").drop_duplicates("nit").set_index("nit")
    ext = e.cod4.isin(["0510", "0520", "0610"])
    sob = np.where((G >= s10.T_SOB) & ~ext, 0.05 * G, 0)
    t = 0.35 + np.where(sob > 0, 0.05, 0)
    dk = lambda k: e.ica * (0.5 - k) + e.gmf * (0.5 - 0.5 * k)
    hoy = 0.35 * G
    con_sob = t * G
    con_desc = con_sob - np.minimum(con_sob, dk(t))
    sh = {"neta": e.nit.map(iv.parte_renta_neta), "bruta": e.nit.map(iv.parte_renta_bruta), "doble": e.nit.map(iv.parte_renta_doble),
          "techo": e.nit.map(iv.techo_ingresos).astype(float)}
    filas = []
    mm = 1e6  # miles de pesos -> miles de millones
    for i, (_, r) in enumerate(e.iterrows()):
        n, grupo, _x = EJ.get(r.nit, (r.get("nombre", str(r.nit)), "", ""))
        ruge = {}
        for k, s in sh.items():
            v = float(s.iloc[i]) if pd.notna(s.iloc[i]) else 0.0
            if G.iloc[i] <= 0:
                ruge[k] = 0.0
                continue
            cr = max(0.0, v * (0.20 * G.iloc[i] - dk(0.20).iloc[i]) + (1 - v) * (con_sob[i] - dk(t[i]).iloc[i])) if v > 0 else con_desc.iloc[i]
            ruge[k] = round((cr - con_desc.iloc[i]) / mm, 1)
        inv = iv.inv_bruta.get(r.nit, np.nan) * s10.UVT / 1e9
        filas.append(dict(n=n, grupo=grupo, sector=r.sector, ing=round(r.ingresos / mm, 0), gai=round(r.gan_antes_imp / mm, 0),
                          inv=None if pd.isna(inv) else round(inv, 0), hoy=round(hoy.iloc[i] / mm, 1),
                          sob=round(sob[i] / mm, 1), desc=round((con_desc.iloc[i] - con_sob[i]) / mm, 1),
                          ica=round(r.ica / mm, 1), gmf=round(r.gmf / mm, 1), ruge=ruge,
                          parte={k: round(float(sh[k].iloc[i]) if pd.notna(sh[k].iloc[i]) else 0, 2) for k in sh}))
    return filas


def carga():
    e = pd.read_csv(f"{ROOT}/insumos/supersoc/supersoc_empresas_2024.csv", encoding="utf-8", encoding_errors="replace")
    n = pd.read_csv(f"{ROOT}/insumos/supersoc/raw/nombres_10000.csv")
    n = n.sort_values("a_o_de_corte").drop_duplicates("nit", keep="last")
    e["nombre"] = e.nit.map(n.set_index(n.nit.astype("int64")).raz_n_social)
    return e


def main():
    e = carga()
    filas = calcula(e[e.nit.isin(EJ.keys())])
    filas.sort(key=lambda f: -f["ing"])
    json.dump(filas, open(f"{ROOT}/resultados/ejemplos_empresas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for f in filas:
        print(f"{f['n'][:30]:30s} ing {f['ing']:7.0f} gai {f['gai']:6.0f} inv {f['inv']} sob {f['sob']:6.1f} desc {f['desc']:6.1f} ruge {f['ruge']} parte {f['parte']}")


def pagan_mas(min_ing=1e9, k=40):
    """Empresas grandes (ingresos en miles de pesos) que pagan más en el escenario medio del RUGE."""
    e = carga()
    e = e[(e.ingresos >= min_ing) & (e.gan_antes_imp > 0)]
    f = pd.DataFrame(calcula(e))
    f["neto"] = f.sob + f.desc + f.ruge.map(lambda r: r["bruta"])
    f = f[f.neto > 0.5].sort_values("neto", ascending=False)
    for _, r in f.head(k).iterrows():
        print(f"{str(r.n)[:45]:45s} {r.sector[:22]:22s} ing {r.ing:7.0f} gai {r.gai:6.0f} sob {r.sob:6.1f} desc {r.desc:6.1f} ruge {r.ruge['bruta']:6.1f} neto {r.neto:6.1f}")
    print(len(f), "de", len(e), "empresas con ingresos de", min_ing / 1e9, "billones o más pagan más")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "pagan_mas":
        pagan_mas()
    else:
        main()
