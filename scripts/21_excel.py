"""Excel con todos los cálculos: resumen general, por tamaño (mil cuantiles de la DIAN), por sector y empresa por empresa
(Supersociedades), con las mismas reglas de scripts/12_ejemplos_empresas.py.

La hoja "Empresas" lleva fórmulas: cada columna se calcula en Excel a partir de la hoja "Supuestos" (tarifas, umbral, tasas
de ICA y 4x1000 por sector, escenario del RUGE). Si alguien cambia un supuesto, toda la hoja se recalcula.
Las demás hojas llevan valores (el modelo por cuantiles es lognormal y no cabe en fórmulas de Excel).

Uso:  python scripts/21_excel.py            -> resultados/calculos_renta_empresas.xlsx
      python scripts/21_excel.py prueba     -> además, una copia chica para verificar las fórmulas
"""
import json, os, sys
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
s12 = import_module("12_ejemplos_empresas")
s10 = s12.s10
m15 = import_module("15_quien_pone")
ROOT = s12.ROOT
OUT = f"{ROOT}/resultados/calculos_renta_empresas.xlsx"

NEGRITA = Font(bold=True)
TIT = Font(bold=True, size=14)
CAB = PatternFill("solid", fgColor="E8E0E8")
EDITABLE = PatternFill("solid", fgColor="FFF2CC")
MILL = "#,##0.0"
PCT = "0.0%"


def tasas_sector():
    ica = pd.read_csv(f"{ROOT}/insumos/ica/ica_sector.csv").replace({"sector": {"Administración pública": "Administración pública y EPS"}}).set_index("sector")
    gmf = pd.read_csv(f"{ROOT}/insumos/gmf/gmf_sector_2024.csv").set_index("sector")
    rI = (ica.prop_B_ajustada_billones * 1e6 / gmf.ing_ordinarios).fillna(0)
    rG = (gmf.gmf_alt_cg / gmf.base_cg).fillna(0)
    return rI, rG


def empresas():
    """Una fila por sociedad de Supersociedades (AG 2024), en millones de pesos de 2024."""
    e = s12.carga()
    e["sector"] = e.division.map(s10.mapa_division()).fillna("Otros servicios")
    e["cod4"] = e.ciiu.str.extract(r"^[A-Z](\d{4})")[0]
    iv = pd.read_csv(f"{ROOT}/resultados/ruge_inversion_empresas.csv").drop_duplicates("nit").set_index("nit")
    d = pd.DataFrame({
        "nit": e.nit,
        "nombre": e.nombre.fillna(""),
        "ciiu": e.ciiu.fillna(""),
        "sector": e.sector,
        "holding": e.division.isin([64, 66]).astype(int),
        "ext": e.cod4.isin(["0510", "0520", "0610"]).astype(int),
        "ventas": e.ingresos.fillna(0) / 1e3,
        "gai": e.gan_antes_imp.fillna(0) / 1e3,
        "imp_contable": e.impuesto_renta / 1e3,
        "v_neta": e.nit.map(iv.parte_renta_neta).fillna(0),
        "v_bruta": e.nit.map(iv.parte_renta_bruta).fillna(0),
        "v_doble": e.nit.map(iv.parte_renta_doble).fillna(0),
    })
    return d.sort_values("ventas", ascending=False).reset_index(drop=True)


def calcula_python(d, rI, rG):
    """Las mismas fórmulas de la hoja Empresas, en Python, para verificar (escenario bajo del RUGE)."""
    G = d.gai.clip(lower=0)
    ica = d.sector.map(rI).fillna(0) * d.ventas
    gmf = d.sector.map(rG).fillna(0) * (d.ventas - d.gai).clip(lower=0)
    sob = (G >= 38000 * 47065 / 1e6) & (d.ext == 0)
    t = 0.35 + 0.05 * sob
    dk = lambda k: ica * (0.5 - k) + gmf * (0.5 - 0.5 * k)
    con_desc = t * G - np.minimum(t * G, dk(t))
    v = d.v_neta
    con = np.where(v > 0, np.maximum(0, v * (0.2 * G - dk(0.2)) + (1 - v) * (t * G - dk(t))), con_desc)
    return pd.DataFrame({"hoy": 0.35 * G, "con": con, "cambio": con - 0.35 * G})


def cabecera(ws, fila, cols, anchos=None):
    for j, c in enumerate(cols, 1):
        x = ws.cell(fila, j, c)
        x.font, x.fill = NEGRITA, CAB
        x.alignment = Alignment(wrap_text=True, vertical="top")
    if anchos:
        for j, a in enumerate(anchos, 1):
            ws.column_dimensions[get_column_letter(j)].width = a


def tabla(ws, fila, df, formatos=None, anchos=None):
    cabecera(ws, fila, list(df.columns), anchos)
    for i, r in enumerate(df.itertuples(index=False), fila + 1):
        for j, v in enumerate(r, 1):
            v = None if (isinstance(v, float) and np.isnan(v)) else (v.item() if hasattr(v, "item") else v)
            c = ws.cell(i, j, v)
            if formatos and j - 1 < len(formatos) and formatos[j - 1]:
                c.number_format = formatos[j - 1]
    return fila + len(df) + 2


def nombre(wb, n, ref):
    wb.defined_names[n] = DefinedName(n, attr_text=ref)


def hoja_supuestos(wb, rI, rG):
    ws = wb.create_sheet("Supuestos")
    ws["A1"] = "SUPUESTOS DEL CÁLCULO POR EMPRESA"; ws["A1"].font = TIT
    ws["A2"] = "Las celdas amarillas se pueden cambiar: la hoja Empresas se recalcula sola."
    P = [  # (nombre, etiqueta, valor, formato)
        ("UVT", "UVT de 2024 (pesos)", 47065, "#,##0"),
        ("Umbral_UVT", "Umbral de la sobretasa (UVT de renta líquida gravable)", 38000, "#,##0"),
        ("Umbral", "Umbral de la sobretasa (millones de pesos de 2024)", "=UVT*Umbral_UVT/1000000", "#,##0.0"),
        ("Tarifa", "Tarifa general de renta", 0.35, PCT),
        ("Puntos_sob", "Puntos de la sobretasa (sobre TODA la renta si pasa el umbral)", 0.05, PCT),
        ("Tarifa_RUGE", "Tarifa del RUGE para la renta del proyecto nuevo", 0.20, PCT),
        ("Desc_ICA", "Parte del ICA que se descuenta del impuesto", 0.5, PCT),
        ("Desc_GMF", "Parte del 4x1000 que se descuenta del impuesto", 0.5, PCT),
        ("Ded_GMF", "Parte del 4x1000 que hoy se deduce (se pierde si se toma el descuento)", 0.5, PCT),
        ("Esc_RUGE", "Escenario del RUGE: 0 sin RUGE, 1 bajo (inversión neta, el de la nota), 2 medio (bruta), 3 alto (doble de la bruta)", 1, "0"),
    ]
    cabecera(ws, 4, ["Supuesto", "Valor"], [80, 16])
    for i, (n, et, v, f) in enumerate(P, 5):
        ws.cell(i, 1, et)
        c = ws.cell(i, 2, v); c.number_format = f
        if not str(v).startswith("="):
            c.fill = EDITABLE
        nombre(wb, n, f"Supuestos!$B${i}")
    f0 = 5 + len(P) + 2
    ws.cell(f0, 1, "Tasas por sector con las que se imputan el ICA y el 4x1000 de cada empresa (sus estados financieros no los separan)").font = NEGRITA
    cabecera(ws, f0 + 1, ["Sector", "ICA / ventas", "4x1000 / (ventas − utilidad)"], [80, 16, 26])
    sect = sorted(set(rI.index) | set(rG.index) | {"Otros servicios"})
    for i, s in enumerate(sect, f0 + 2):
        ws.cell(i, 1, s)
        for j, val in ((2, rI.get(s, 0)), (3, rG.get(s, 0))):
            c = ws.cell(i, j, float(val)); c.number_format = "0.000%"; c.fill = EDITABLE
    a, b = f0 + 2, f0 + 1 + len(sect)
    nombre(wb, "Sectores", f"Supuestos!$A${a}:$C${b}")
    ws.cell(b + 2, 1, "ICA: recaudo nacional repartido por sector con la estructura del ICA de Bogotá (scripts/09_ica.py). "
                      "4x1000: lo que pagan las sociedades según la DIAN, repartido por costos y gastos (scripts/08_gmf.py).")
    ws.freeze_panes = "A5"


COLS = [  # (encabezado, ancho, formato, fórmula con {r} = fila) ; None = dato
    ("NIT", 12, "0", None),
    ("Razón social", 44, None, None),
    ("CIIU", 40, None, None),
    ("Sector", 24, None, None),
    ("Holding (CIIU 64 o 66): 1 sí", 9, "0", None),
    ("Extracción de carbón, petróleo o gas (no paga sobretasa): 1 sí", 11, "0", None),
    ("Ventas (ingresos de actividades ordinarias)", 14, MILL, None),
    ("Utilidad antes de impuestos", 14, MILL, None),
    ("Impuesto de renta en sus estados financieros (referencia)", 14, MILL, None),
    ("Parte de la utilidad en el RUGE, escenario bajo", 10, "0.00", None),
    ("Parte de la utilidad en el RUGE, escenario medio", 10, "0.00", None),
    ("Parte de la utilidad en el RUGE, escenario alto", 10, "0.00", None),
    ("Renta (utilidad positiva)", 14, MILL, "=MAX(0,H{r})"),
    ("ICA imputado", 12, MILL, "=IFERROR(VLOOKUP(D{r},Sectores,2,FALSE),0)*G{r}"),
    ("4x1000 imputado", 12, MILL, "=IFERROR(VLOOKUP(D{r},Sectores,3,FALSE),0)*MAX(0,G{r}-H{r})"),
    ("Paga sobretasa: 1 sí", 9, "0", "=IF(AND(M{r}>=Umbral,F{r}=0),1,0)"),
    ("Tarifa con sobretasa", 9, PCT, "=Tarifa+Puntos_sob*P{r}"),
    ("Impuesto hoy", 14, MILL, "=Tarifa*M{r}"),
    ("Sobretasa", 12, MILL, "=Puntos_sob*P{r}*M{r}"),
    ("Descuento ICA y 4x1000 (neto de la deducción que se pierde)", 14, MILL,
     "=-MIN(Q{r}*M{r},N{r}*(Desc_ICA-Q{r})+O{r}*(Desc_GMF-Ded_GMF*Q{r}))"),
    ("Parte en el RUGE (escenario elegido)", 10, "0.00", "=CHOOSE(Esc_RUGE+1,0,J{r},K{r},L{r})"),
    ("Impuesto con la reforma", 14, MILL,
     "=IF(U{r}>0,MAX(0,U{r}*(Tarifa_RUGE*M{r}-N{r}*(Desc_ICA-Tarifa_RUGE)-O{r}*(Desc_GMF-Ded_GMF*Tarifa_RUGE))"
     "+(1-U{r})*(Q{r}*M{r}-N{r}*(Desc_ICA-Q{r})-O{r}*(Desc_GMF-Ded_GMF*Q{r}))),Q{r}*M{r}+T{r})"),
    ("RUGE", 12, MILL, "=V{r}-(Q{r}*M{r}+T{r})"),
    ("Cambio del impuesto", 14, MILL, "=V{r}-R{r}"),
    ("Cambio como % de lo que paga hoy", 10, "0%", '=IF(R{r}>0,X{r}/R{r},"")'),
    ("Tasa efectiva hoy", 9, PCT, '=IF(M{r}>0,R{r}/M{r},"")'),
    ("Tasa efectiva con la reforma", 9, PCT, '=IF(M{r}>0,V{r}/M{r},"")'),
    ("Cambio en la tasa (puntos porcentuales)", 10, "0.0", '=IF(M{r}>0,100*(AA{r}-Z{r}),"")'),
]


def hoja_empresas(wb, d):
    ws = wb.create_sheet("Empresas")
    cabecera(ws, 1, [c[0] for c in COLS], [c[1] for c in COLS])
    ws.row_dimensions[1].height = 90
    datos = ["nit", "nombre", "ciiu", "sector", "holding", "ext", "ventas", "gai", "imp_contable", "v_neta", "v_bruta", "v_doble"]
    for i, r in enumerate(d[datos].itertuples(index=False), 2):
        for j, (col, v) in enumerate(zip(COLS, r), 1):
            v = None if (isinstance(v, float) and np.isnan(v)) else (v.item() if hasattr(v, "item") else v)
            c = ws.cell(i, j, v)
            if col[2]:
                c.number_format = col[2]
        for j in range(len(datos) + 1, len(COLS) + 1):
            c = ws.cell(i, j, COLS[j - 1][3].format(r=i))
            c.number_format = COLS[j - 1][2]
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(COLS))}{len(d) + 1}"
    return ws


def hoja_resumen(wb, q, emp_py, d):
    ws = wb["Resumen"]
    ws["A1"] = "IMPUESTO DE RENTA DE LAS SOCIEDADES CON LA PONENCIA DE LA LEY DE RESCATE"; ws["A1"].font = TIT
    ws["A2"] = "Sobretasa de 5 puntos, descuento del 50% del ICA y el 4x1000, y RUGE (escenario bajo). Declaraciones de AG 2024 (DIAN) y estados financieros de 2024 (Supersociedades)."
    T = q[["n", "rlg", "imp_hoy", "sobretasa", "descuento", "ruge_bajo"]].sum()
    con = T.imp_hoy + T.sobretasa - T.descuento - T.ruge_bajo
    filas = [
        ("Sociedades que declaran renta (DIAN, AG 2024)", T.n, "#,##0"),
        ("Renta líquida gravable (billones de 2024)", T.rlg / 1e6, "#,##0.0"),
        ("Impuesto de renta hoy (billones)", T.imp_hoy / 1e6, "#,##0.00"),
        ("Sobretasa (billones)", T.sobretasa / 1e6, "#,##0.00"),
        ("Descuento del ICA y el 4x1000 (billones)", -T.descuento / 1e6, "#,##0.00"),
        ("RUGE, escenario bajo (billones)", -T.ruge_bajo / 1e6, "#,##0.00"),
        ("Impuesto con la reforma (billones)", con / 1e6, "#,##0.00"),
        ("Tasa efectiva hoy (impuesto / renta líquida gravable)", T.imp_hoy / T.rlg, PCT),
        ("Tasa efectiva con la reforma", con / T.rlg, PCT),
    ]
    ws["A4"] = "Todo el país (modelo por mil cuantiles de ingresos de la DIAN)"; ws["A4"].font = NEGRITA
    for i, (et, v, f) in enumerate(filas, 5):
        ws.cell(i, 1, et); c = ws.cell(i, 2, float(v)); c.number_format = f
    ws.column_dimensions["A"].width = 62
    for col in "BCDEFGH":
        ws.column_dimensions[col].width = 16
    f = 5 + len(filas) + 1
    ws.cell(f, 1, "Por grupo de tamaño (miles de millones de pesos de 2024; puntos de la renta líquida gravable)").font = NEGRITA
    f = tabla(ws, f + 1, pd.read_csv(f"{ROOT}/resultados/grupos_tamano_2024.csv"))  # scripts/15b_grupos_tamano.py
    ws.cell(f, 1, "Tres grupos: tasa efectiva hoy y con la reforma").font = NEGRITA
    f = tabla(ws, f + 1, pd.read_csv(f"{ROOT}/resultados/tres_grupos_2024.csv"))
    ws.cell(f, 1, "Supersociedades, empresa por empresa (hoja Empresas, escenario bajo del RUGE)").font = NEGRITA
    ok = (d.gai > 0) & (d.holding == 0)
    c = emp_py.cambio[ok]
    filas = [("Sociedades en la base (sin holdings)", int((d.holding == 0).sum())), ("Con utilidad (pagan renta)", int(ok.sum())),
             ("Les baja el impuesto", int((c < -1e-9).sum())), ("Les sube", int((c > 1e-9).sum())), ("No cambia", int((c.abs() <= 1e-9).sum()))]
    for i, (et, v) in enumerate(filas, f + 1):
        ws.cell(i, 1, et); ws.cell(i, 2, v).number_format = "#,##0"
    f = f + len(filas) + 2
    ws.cell(f, 1, "Sobretasa sola: escenarios del modelo (miles de millones de pesos)").font = NEGRITA
    s = pd.read_csv(f"{ROOT}/resultados/sobretasa_resumen.csv")
    s = pd.DataFrame({"Año gravable": s.anio, "Recaudo central": s.recaudo_central / 1e3, "Mínimo": s.recaudo_min / 1e3, "Máximo": s.recaudo_max / 1e3,
                      "Empresas que la pagan": s.empresas_central, "Si fuera solo sobre el exceso": s.recaudo_marginal_central / 1e3})
    tabla(ws, f + 1, s, ["0", "#,##0", "#,##0", "#,##0", "#,##0", "#,##0"])


def hoja_cuantiles(wb, q):
    ws = wb.create_sheet("Por tamaño (DIAN)")
    ws["A1"] = "UNA FILA POR CADA MILÉSIMA DE SOCIEDADES ORDENADAS POR INGRESOS (DIAN, AG 2024). Millones de pesos de 2024."; ws["A1"].font = NEGRITA
    ws["A2"] = "La milésima 1 agrupa a las sociedades sin ingresos. Sobretasa, descuento y RUGE salen del modelo de scripts/15_quien_pone.py."
    Q = json.load(open(f"{ROOT}/datos/q_modelo.json"))
    im = {r[0]: r[2] for r in Q}
    p = pd.read_csv(f"{ROOT}/resultados/parafiscales_cuantiles_2024.csv")[["q", "para_hoy", "para_neto"]]
    x = q.merge(p, on="q", how="left")
    con = x.imp_hoy + x.sobretasa - x.descuento - x.ruge_bajo
    df = pd.DataFrame({
        "Milésima": x.q, "Sociedades": x.n, "Ingreso promedio por sociedad": x.q.map(im), "Renta líquida gravable": x.rlg,
        "Impuesto de renta hoy": x.imp_hoy, "Sobretasa": x.sobretasa, "Descuento ICA y 4x1000": -x.descuento,
        "RUGE bajo": -x.ruge_bajo, "RUGE medio": -x.ruge_medio, "RUGE alto": -x.ruge_alto, "Impuesto con la reforma (RUGE bajo)": con,
        "Tasa hoy": np.where(x.rlg > 0, x.imp_hoy / x.rlg, np.nan), "Tasa con la reforma": np.where(x.rlg > 0, con / x.rlg, np.nan),
        "Parafiscales hoy (art. 26)": x.para_hoy, "Cambio neto de parafiscales": x.para_neto})
    f = ["0", "#,##0"] + [MILL] * 9 + [PCT, PCT, MILL, MILL]
    tabla(ws, 4, df, f, [10, 11] + [14] * 13)
    ws.row_dimensions[4].height = 45
    ws.freeze_panes = "B5"


def hoja_sectores(wb):
    ws = wb.create_sheet("Por sector")
    ws["A1"] = "POR SECTOR (DIAN, AG 2024). Billones de pesos de 2024."; ws["A1"].font = NEGRITA
    S = json.load(open(f"{ROOT}/resultados/sectores_2024.json", encoding="utf-8"))
    df = pd.DataFrame([{"Sector": s["g"], "Sociedades": s["n"], "Renta líquida gravable": s["rlg"], "Impuesto hoy": s["imp"],
                        "Sobretasa": s["s"], "Descuento ICA y 4x1000": -s["d"], "RUGE bajo": -s["r"],
                        "Cambio de la renta": s["s"] - s["d"] - s["r"], "Parafiscales hoy": s["ph"], "Cambio de parafiscales": s["p"]} for s in S])
    df["Cambio como % del impuesto"] = df["Cambio de la renta"] / df["Impuesto hoy"]
    tabla(ws, 3, df, [None, "#,##0"] + ["#,##0.00"] * 8 + ["0.0%"], [34, 11] + [14] * 9)
    ws.row_dimensions[3].height = 45


def hoja_leame(wb):
    ws = wb.active; ws.title = "Léame"
    L = [
        ("CÁLCULOS: RENTA DE LAS SOCIEDADES CON LA PONENCIA DE LA LEY DE RESCATE", TIT),
        ("La Silla Vacía, diciembre de 2026. Generado con scripts/21_excel.py.", None),
        ("", None),
        ("Qué mide", NEGRITA),
        ("Cuánto cambia el impuesto de renta de las sociedades con tres medidas del informe de ponencia del 2 de diciembre de 2026:", None),
        ("  1. Sobretasa de 5 puntos (art. 75, par. 8 del art. 240 E.T.) para renta líquida gravable de 38.000 UVT o más, sobre toda la renta, años 2027-2030. No la pagan carbón y petróleo ni las financieras con su propia sobretasa.", None),
        ("  2. Descuento del 50% del ICA y del 4x1000 (art. 74, art. 115 E.T.): quien lo toma pierde la deducción de esos impuestos.", None),
        ("  3. RUGE (arts. 917-922): tarifa del 20% para la renta de un proyecto de inversión nueva. Escenario bajo: inversión neta de depreciación.", None),
        ("", None),
        ("Hojas", NEGRITA),
        ("  Resumen: totales del país, por grupos de tamaño y conteos.", None),
        ("  Supuestos: tarifas, umbral, escenario del RUGE y tasas de ICA y 4x1000 por sector. Las celdas amarillas se pueden cambiar.", None),
        ("  Empresas: cada sociedad de Supersociedades (estados financieros de 2024), con fórmulas que leen la hoja Supuestos.", None),
        ("  Por tamaño (DIAN): las 643.330 sociedades declarantes en mil grupos por ingresos (AG 2024), con el modelo por cuantiles.", None),
        ("  Por sector: los mismos cálculos por sector económico.", None),
        ("  Fuentes: de dónde sale cada dato.", None),
        ("", None),
        ("Supuestos y límites que hay que tener en cuenta", NEGRITA),
        ("  - Simulación estática: no supone cambios de comportamiento. Pesos de 2024 salvo que se diga otra cosa.", None),
        ("  - En Empresas la utilidad antes de impuestos hace las veces de renta líquida gravable, y el impuesto de hoy es el 35% de esa utilidad (no el que la empresa pagó).", None),
        ("  - El ICA y el 4x1000 de cada empresa no están en sus estados financieros: se imputan con la tasa de su sector.", None),
        ("  - La parte de la utilidad que pasa al RUGE sale de la inversión en activos fijos de cada empresa entre 2023 y 2025 (scripts/11_ruge_inversion.py).", None),
        ("  - Faltan en Supersociedades los emisores de valores y las vigiladas por la Superfinanciera (bancos, aseguradoras).", None),
        ("  - El modelo por cuantiles reparte la renta dentro de cada milésima con una lognormal (scripts/04_sobretasa.py): es una estimación, no un dato por empresa.", None),
        ("  - Unidades: millones de pesos en Empresas y Por tamaño; billones en Por sector; miles de millones en las tablas del Resumen.", None),
    ]
    for i, (t, f) in enumerate(L, 1):
        c = ws.cell(i, 1, t)
        if f:
            c.font = f
    ws.column_dimensions["A"].width = 150


def hoja_fuentes(wb):
    ws = wb.create_sheet("Fuentes")
    F = [
        ("Dato", "Fuente", "Enlace"),
        ("Declaraciones de renta de personas jurídicas (F-110) por actividad económica, AG 2012-2025, y por mil cuantiles de ingresos brutos, AG 2014-2024",
         "DIAN, Estadísticas tributarias", "https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx"),
        ("Gravamen a los movimientos financieros (F-410), AG 2015-2025", "DIAN, Estadísticas tributarias", "https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx"),
        ("Estado de resultado integral por empresa (ventas, utilidad antes de impuestos, impuesto)", "Supersociedades en datos.gov.co (prwj-nzxa)", "https://www.datos.gov.co/resource/prwj-nzxa"),
        ("Actividad económica (CIIU) por empresa", "Supersociedades en datos.gov.co (6hqw-m3dm)", "https://www.datos.gov.co/resource/6hqw-m3dm"),
        ("Balance (propiedades, planta y equipo; impuestos)", "Supersociedades en datos.gov.co (pfdp-zks5)", "https://www.datos.gov.co/resource/pfdp-zks5"),
        ("Flujo de efectivo (compras de activos fijos, depreciación)", "Supersociedades en datos.gov.co (ctcp-462n)", "https://www.datos.gov.co/resource/ctcp-462n"),
        ("Razón social", "Supersociedades, 10.000 empresas más grandes (6cat-2gcs)", "https://www.datos.gov.co/resource/6cat-2gcs"),
        ("ICA de Bogotá por CIIU, 2007-2023, y series de recaudo", "Secretaría de Hacienda de Bogotá, datos abiertos", "https://datosabiertos.bogota.gov.co/dataset/recaudo-ica-sector-ciiuu"),
        ("Valor agregado por departamento y actividad", "DANE, cuentas departamentales", "https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales"),
        ("Asalariados, salarios y tamaño de empresa (parafiscales)", "DANE, Gran Encuesta Integrada de Hogares 2025", "https://microdatos.dane.gov.co/index.php/catalog/MICRODATOS"),
        ("Articulado", "Informe de ponencia para primer debate, 2 de diciembre de 2026", ""),
    ]
    for i, r in enumerate(F, 1):
        for j, v in enumerate(r, 1):
            c = ws.cell(i, j, v)
            if i == 1:
                c.font, c.fill = NEGRITA, CAB
    for col, w in zip("ABC", (90, 52, 90)):
        ws.column_dimensions[col].width = w


def construye(d, q, rI, rG, ruta):
    wb = Workbook()
    hoja_leame(wb)
    wb.create_sheet("Resumen")
    hoja_supuestos(wb, rI, rG)
    hoja_empresas(wb, d)
    hoja_cuantiles(wb, q)
    hoja_sectores(wb)
    hoja_fuentes(wb)
    hoja_resumen(wb, q, calcula_python(d, rI, rG), d)
    wb.calculation.fullCalcOnLoad = True
    wb.save(ruta)


def main():
    rI, rG = tasas_sector()
    d = empresas()
    q = m15.modelo()
    construye(d, q, rI, rG, OUT)
    print("escrito", OUT, round(os.path.getsize(OUT) / 1e6, 1), "MB;", len(d), "empresas")
    if len(sys.argv) > 1 and sys.argv[1] == "prueba":
        # copia chica (las 40 más grandes y algunas conocidas) para evaluar las fórmulas con la librería `formulas`
        nits = [860005224, 860025900, 890107487, 830083619]
        sub = pd.concat([d.head(40), d[d.nit.isin(nits)], d[d.gai <= 0].head(3)]).drop_duplicates("nit").reset_index(drop=True)
        construye(sub, q, rI, rG, OUT.replace(".xlsx", "_prueba.xlsx"))
        calcula_python(sub, rI, rG).assign(nit=sub.nit, nombre=sub.nombre).to_csv(OUT.replace(".xlsx", "_prueba_python.csv"), index=False)


if __name__ == "__main__":
    main()
