"""GMF (4x1000): qué publica la DIAN, cuánto pagan las empresas y cómo repartirlo por sector y tamaño.

Fuentes (descargadas en insumos/gmf/raw/, se leen solo como datos; correr con `python -I`):
- DIAN, Agregados tributarios del GMF, AG 2015-2025 (declaraciones F-410 de los agentes retenedores),
  https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx. Traen solo dos cortes: por dirección
  seccional del AGENTE RETENEDOR y total nacional, por casilla (hecho generador). No hay corte por titular
  (persona jurídica/natural), por actividad económica ni por tamaño.
- datos/act_eco.csv y datos/cuantiles.csv (F-110, ya consolidados por 02_consolidar.py).

Como la DIAN no publica el GMF por tipo de titular, la parte que pagan las sociedades se estima por casilla
del F-410 con supuestos explícitos (bajo / central / alto). El reparto por sector y tamaño es un proxy:
- "actual": lo que hace hoy la simulación (65% del total, proporcional a ingresos ordinarios).
- "alt_ing": total de empresas estimado aquí; el GMF de la cuenta de depósito en el Banco de la República
  (lo pagan las entidades financieras sobre sus propios recursos) va entero al sector financiero y el resto
  se reparte por ingresos ordinarios.
- "alt_cg" (recomendado): igual, pero el resto se reparte por costos y gastos, que se parecen más a los
  débitos (retiros, pagos a proveedores, nómina) que es lo que grava el 4x1000. Excepción: en el sector
  financiero los costos y gastos incluyen los intereses que pagan a sus clientes (un abono, no un débito
  gravado, salvo el abono de intereses a cuentas de ahorro, que ya está en la casilla de débitos contables),
  así que ahí la base es el ingreso ordinario.

Salidas en insumos/gmf/: gmf_series_casillas.csv, gmf_pj_estimacion.csv, gmf_sector_2024.csv,
gmf_sector_2025.csv, gmf_tamano_2024.csv. El texto va en gmf_resumen.md (escrito a mano con estas cifras).
"""
import os
import re

import numpy as np
import openpyxl
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "insumos", "gmf", "raw")
OUT = os.path.join(ROOT, "insumos", "gmf")
D = os.path.join(ROOT, "datos")
ANIOS = range(2015, 2026)

# Copia de 05_datos_artefacto.NOMBRES con el ajuste de 07_ganadores (15 = "Administración pública y EPS").
NOMBRES = {1: "Agro", 2: "Minas y petróleo", 3: "Manufactura", 4: "Electricidad y gas", 5: "Agua y saneamiento",
           6: "Construcción", 7: "Comercio", 8: "Transporte", 9: "Hoteles y restaurantes",
           10: "Información y comunicaciones", 11: "Financiero y seguros", 12: "Inmobiliario",
           13: "Servicios profesionales", 14: "Servicios administrativos", 15: "Administración pública y EPS",
           16: "Educación", 17: "Salud", 18: "Arte y entretenimiento", 19: "Otros servicios",
           20: "Otros servicios", 21: "Otros servicios"}

# Casillas del F-410 (hecho generador) -> clave corta
CASILLAS = {
    "retiros o traslados de cuentas corrientes": "corriente",
    "retiros o traslados de cuentas de ahorro": "ahorro",
    "traslados o cesion a titulo de recursos o derechos de carteras colectivas": "carteras",
    "disposicion de recursos a traves de contratos o convenios de recaudo o similares": "recaudo",
    "debitos a cuentas contables diferentes a las corrientes, ahorros o de deposito": "debitos_contables",
    "abonos a cuentas por cancelacion de depositos a termino": "cdt",
    "cheques de gerencia": "cheques_gerencia",
    "transacciones cuenta deposito banco de la republica": "banrep",
    "debitos efectuados sobre saldos positivos de tarjetas de credito": "tarjetas",
    "disposicion de recursos y debitos contables por operaciones cambiarias": "cambiarias",
    "pagos a terceros y/o a proveedores a traves de comisionistas de bolsa, administradores de valores, fiduciarias y otras": "pagos_terceros",
    "otras transacciones financieras": "otras",
}
LIQ = {"total impuesto a cargo": "imp_cargo", "total impuesto descontable": "imp_descontable",
       "por reintegro de valores retenidos en exceso": "reintegros",
       "por devolucion de operaciones exentas anos 2006 y siguientes": "devol_exentas",
       "saldo a pagar por impuesto": "saldo_pagar", "numero de declarantes": "n_decl"}

# Parte de cada casilla que pagan sociedades declarantes de renta (bajo, central, alto). Supuestos, no datos:
# - banrep: cuenta de depósito en el Emisor; titulares = entidades financieras (sujeto pasivo la entidad).
# - corriente: las cuentas corrientes son sobre todo de empresas; incluye entidades públicas y algunas personas.
# - ahorro: las personas tienen exentos 350 UVT al mes (solo personas naturales, Concepto DIAN); las empresas
#   usan mucho cuentas de ahorro para tesorería y pagan desde el primer peso.
# - debitos_contables: incluye el abono de intereses a cuentas de ahorro y pagos desde cuentas contables de las
#   entidades financieras (sujeto pasivo la entidad) y pagos a terceros por cuenta de clientes.
# - cdt: tenencia de CDT ~65% personas jurídicas y oficiales (SFC, ene-2024).
SUP = {
    "banrep": (1.00, 1.00, 1.00), "corriente": (0.80, 0.88, 0.95), "ahorro": (0.50, 0.62, 0.75),
    "debitos_contables": (0.50, 0.70, 0.85), "cdt": (0.45, 0.55, 0.65), "carteras": (0.40, 0.55, 0.70),
    "cheques_gerencia": (0.50, 0.70, 0.85), "pagos_terceros": (0.60, 0.80, 0.90), "recaudo": (0.50, 0.75, 0.90),
    "tarjetas": (0.05, 0.10, 0.20), "cambiarias": (0.30, 0.50, 0.70), "otras": (0.50, 0.70, 0.85),
}
PJ_ACTUAL = 0.65  # supuesto de la simulación actual


def norm(s):
    s = str(s).lower().strip()
    for a, b in zip("áéíóúñ", "aeioun"):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s)


def leer_gmf(anio):
    wb = openpyxl.load_workbook(os.path.join(RAW, f"Agregados_GMF_AG_{anio}.xlsx"), read_only=True, data_only=True)
    ws = next(w for w in wb.worksheets if norm(w.title) == "ag total")
    filas = {}
    for row in ws.iter_rows(values_only=True):
        cells = list(row)
        for i, c in enumerate(cells):
            if isinstance(c, str):
                k = norm(c)
                if k in CASILLAS or k in LIQ:
                    nums = [v for v in cells[i + 1:] if isinstance(v, (int, float))]
                    filas[k] = nums
    # seccional: parte del impuesto en la Dirección de Grandes Contribuyentes (del agente retenedor)
    ws2 = next(w for w in wb.worksheets if norm(w.title).startswith("ag direccion"))
    gc = None
    for row in ws2.iter_rows(values_only=True):
        cells = list(row)
        for i, c in enumerate(cells):
            if isinstance(c, str) and norm(c) == "total impuesto a cargo":
                nums = [v for v in cells[i + 1:] if isinstance(v, (int, float))]
                gc = nums[0] / sum(nums)
    wb.close()
    r = {"anio": anio}
    for k, key in CASILLAS.items():
        v = filas.get(k, [np.nan] * 3)
        v = (v + [np.nan] * 3)[:3]
        r[f"{key}_gravado"], r[f"{key}_exento"], r[f"{key}_imp"] = v
    for k, key in LIQ.items():
        r[key] = filas.get(k, [np.nan])[0]
    r["sh_grandes_contrib_seccional"] = gc
    return r


def estimar_pj(s):
    """GMF pagado por sociedades, por casilla y escenario (millones de pesos)."""
    rows = []
    for _, r in s.iterrows():
        tot = r.imp_cargo
        for j, esc in enumerate(["bajo", "central", "alto"]):
            pj = sum(r[f"{k}_imp"] * SUP[k][j] for k in SUP)
            # El impuesto descontable (reintegros y devoluciones) se reparte en proporción.
            pj_neto = pj * r.saldo_pagar / tot
            rows.append(dict(anio=int(r.anio), escenario=esc, gmf_total=tot, gmf_neto=r.saldo_pagar,
                             gmf_pj=pj, gmf_pj_neto=pj_neto, sh_pj=pj / tot,
                             gmf_pj_banrep=r.banrep_imp, gmf_pj_resto=pj - r.banrep_imp))
        if r.anio == 2025:
            # Sensibilidad: el salto del GMF de cuentas de ahorro en 2025 (+20% contra +4% en corrientes) coincide con
            # la exención de 350 UVT sobre todas las cuentas (art. 881-1, desde dic-2024) y sus fallas de aplicación;
            # se atribuye a personas naturales el crecimiento de ahorro por encima del de corrientes.
            p = s[s.anio == 2024].iloc[0]
            exceso = r.ahorro_imp - p.ahorro_imp * r.corriente_imp / p.corriente_imp
            pj = sum(r[f"{k}_imp"] * SUP[k][1] for k in SUP) - SUP["ahorro"][1] * exceso
            rows.append(dict(anio=2025, escenario="central_aj_ahorro", gmf_total=tot, gmf_neto=r.saldo_pagar,
                             gmf_pj=pj, gmf_pj_neto=pj * r.saldo_pagar / tot, sh_pj=pj / tot,
                             gmf_pj_banrep=r.banrep_imp, gmf_pj_resto=pj - r.banrep_imp))
    return pd.DataFrame(rows)


def sectores(anio, est):
    a = pd.read_csv(os.path.join(D, "act_eco.csv"))
    g = a[a.anio == anio].copy()
    g["cod_subsector"] = pd.to_numeric(g.cod_subsector, errors="coerce").fillna(0).astype(int)
    g["sector"] = g.cod_subsector.map(NOMBRES).fillna("Otros servicios")
    for c in ["ing_ordinarios", "costos_gastos", "ing_brutos", "imp_neto", "rlg"]:
        g[c] = g[c].fillna(0)
    s = g.groupby("sector").agg(n_decl=("n_decl", "sum"), ing_ordinarios=("ing_ordinarios", "sum"),
                                ing_brutos=("ing_brutos", "sum"), costos_gastos=("costos_gastos", "sum"),
                                imp_neto=("imp_neto", "sum"), rlg=("rlg", "sum")).reset_index()
    e = est[(est.anio == anio) & (est.escenario == "central")].iloc[0]
    tot = e.gmf_total
    sh_ing = s.ing_ordinarios / s.ing_ordinarios.sum()
    fin = (s.sector == "Financiero y seguros").astype(float)
    s["base_cg"] = np.where(fin == 1, s.ing_ordinarios, s.costos_gastos)
    sh_cg = s.base_cg / s.base_cg.sum()
    s["gmf_actual"] = PJ_ACTUAL * tot * sh_ing
    s["gmf_alt_ing"] = e.gmf_pj_resto * sh_ing + e.gmf_pj_banrep * fin
    s["gmf_alt_cg"] = e.gmf_pj_resto * sh_cg + e.gmf_pj_banrep * fin
    for lo_hi in ["bajo", "alto"]:
        ee = est[(est.anio == anio) & (est.escenario == lo_hi)].iloc[0]
        s[f"gmf_alt_cg_{lo_hi}"] = ee.gmf_pj_resto * sh_cg + ee.gmf_pj_banrep * fin
    s["gmf_ing_actual_pct"] = s.gmf_actual / s.ing_ordinarios * 100
    s["gmf_ing_alt_cg_pct"] = s.gmf_alt_cg / s.ing_ordinarios * 100
    s["sh_actual"] = s.gmf_actual / s.gmf_actual.sum()
    s["sh_alt_cg"] = s.gmf_alt_cg / s.gmf_alt_cg.sum()
    s["actual_vs_alt_cg_pct"] = (s.gmf_actual / s.gmf_alt_cg - 1) * 100
    s["sh_actual_vs_alt_cg_pp"] = (s.sh_actual - s.sh_alt_cg) * 100
    s["gmf_alt_cg_sobre_imp_pct"] = s.gmf_alt_cg / s.imp_neto * 100
    s = s.sort_values("gmf_alt_cg", ascending=False)
    s.insert(0, "anio", anio)
    return s


def tamano(est, anio=2024):
    q = pd.read_csv(os.path.join(D, "cuantiles.csv"))
    q = q[q.anio == anio].sort_values("cuantil").copy()
    # cuantil 1..1000 (el cuantil 1 agrupa a todos los de ingreso cero, por eso hay menos filas)
    cortes = [(1, 500, "50% más pequeño"), (501, 900, "50-90%"), (901, 990, "90-99%"), (991, 999, "99-99,9%"),
              (1000, 1000, "0,1% más grande")]
    q["grupo"] = None
    for lo, hi, n in cortes:
        q.loc[q.cuantil.between(lo, hi), "grupo"] = n
    e = est[(est.anio == anio) & (est.escenario == "central")].iloc[0]
    tot = e.gmf_total
    for c in ["ing_ordinarios", "costos_gastos", "imp_neto"]:
        q[c] = q[c].fillna(0)
    t = q.groupby("grupo", sort=False).agg(n_decl=("n_decl", "sum"), ing_ordinarios=("ing_ordinarios", "sum"),
                                           costos_gastos=("costos_gastos", "sum"), imp_neto=("imp_neto", "sum"))
    t = t.reindex([c[2] for c in cortes]).reset_index()
    t["gmf_actual"] = PJ_ACTUAL * tot * t.ing_ordinarios / t.ing_ordinarios.sum()
    # Por tamaño no hay sector: el GMF de la cuenta en el Banrep se reparte también por costos y gastos.
    # Ojo: el 0,1% y el 1% más grandes incluyen a los bancos, cuyos costos y gastos llevan los intereses pagados.
    t["gmf_alt_cg"] = e.gmf_pj * t.costos_gastos / t.costos_gastos.sum()
    t["sh_ing"] = t.ing_ordinarios / t.ing_ordinarios.sum()
    t["sh_cg"] = t.costos_gastos / t.costos_gastos.sum()
    t["cg_sobre_ing"] = t.costos_gastos / t.ing_ordinarios
    t.insert(0, "anio", anio)
    return t


def main():
    s = pd.DataFrame([leer_gmf(y) for y in ANIOS])
    s.to_csv(os.path.join(OUT, "gmf_series_casillas.csv"), index=False)
    est = estimar_pj(s)
    est.to_csv(os.path.join(OUT, "gmf_pj_estimacion.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    imp = [f"{k}_imp" for k in SUP]
    print("GMF por casilla (billones):")
    print((s.set_index("anio")[imp + ["imp_cargo", "saldo_pagar"]] / 1e6).round(2).to_string())
    print((s.set_index("anio")[imp].div(s.set_index("anio").imp_cargo, axis=0) * 100).round(1).to_string())
    print(s[["anio", "n_decl", "sh_grandes_contrib_seccional"]].to_string(index=False))
    print(est[est.anio >= 2023].round(3).to_string(index=False))
    for y in (2024, 2025):
        t = sectores(y, est)
        t.to_csv(os.path.join(OUT, f"gmf_sector_{y}.csv"), index=False)
        cols = ["sector", "ing_ordinarios", "costos_gastos", "gmf_actual", "gmf_alt_ing", "gmf_alt_cg",
                "gmf_ing_actual_pct", "gmf_ing_alt_cg_pct", "actual_vs_alt_cg_pct", "sh_actual_vs_alt_cg_pp",
                "gmf_alt_cg_sobre_imp_pct"]
        v = t[cols].copy()
        for c in ["ing_ordinarios", "costos_gastos", "gmf_actual", "gmf_alt_ing", "gmf_alt_cg"]:
            v[c] = v[c] / 1e3  # miles de millones
        print(f"\n== {y} (miles de millones) ==")
        print(v.round(2).to_string(index=False))
        print("totales:", (t[["gmf_actual", "gmf_alt_ing", "gmf_alt_cg", "gmf_alt_cg_bajo", "gmf_alt_cg_alto"]].sum() / 1e6).round(2).to_dict())
    tm = tamano(est)
    tm.to_csv(os.path.join(OUT, "gmf_tamano_2024.csv"), index=False)
    print(tm.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
