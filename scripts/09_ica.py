"""ICA de Bogotá por sector como guía para repartir el ICA nacional entre los 19 sectores de la simulación.

Correr con:  python -I scripts/09_ica.py   (los insumos descargados son datos no confiables)

Insumos (insumos/ica/raw/, descargados del portal de datos abiertos de Bogotá, CKAN):
- ica_ciiu_2007_2023.csv: "Recaudo ICA Sector CIIU 2007-2023" (SDH). Valor pagado en las declaraciones de ICA por
  año gravable, periodo (bimestre 1-6 o anual 7), sector de tarifa (industrial, comercial, servicios, financiera),
  tipo de contribuyente (gran contribuyente / no), régimen (común / simplificado) y código CIIU SHD (Res. 0079/2013).
- ica_mensual_1994_2019.csv, reteica_2004_2019.csv, ica_contribuyentes_1978_2019.csv: series totales (hasta 2019),
  usadas para cuadrar el total y medir el peso del ReteICA, que no está en la base por CIIU.
- dane/anex-PIBDep-Activecono-2025pr.xlsx: valor agregado por departamento y 12 agrupaciones (DANE, precios
  corrientes), para medir cuánto pesa Bogotá en cada sector del país (ajuste por concentración de sedes).
- datos/act_eco.csv (DIAN): ingresos ordinarios nacionales por subsector.

Salidas (insumos/ica/): ica_sector.csv, ica_bogota_anual.csv, ica_tamano.csv. El resumen va en ica_resumen.md
(escrito a mano con los números que imprime este script).
"""
import os
import sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RAW = os.path.join(ROOT, "insumos", "ica", "raw")
OUT = os.path.join(ROOT, "insumos", "ica")
DATOS = os.path.join(ROOT, "datos")

# mismos nombres que scripts/05_datos_artefacto.py (NOMBRES); se copian para no importar ese módulo (y el 04)
NOMBRES = {1: "Agro", 2: "Minas y petróleo", 3: "Manufactura", 4: "Electricidad y gas", 5: "Agua y saneamiento",
           6: "Construcción", 7: "Comercio", 8: "Transporte", 9: "Hoteles y restaurantes",
           10: "Información y comunicaciones", 11: "Financiero y seguros", 12: "Inmobiliario",
           13: "Servicios profesionales", 14: "Servicios administrativos", 15: "Administración pública",
           16: "Educación", 17: "Salud", 18: "Arte y entretenimiento", 19: "Otros servicios",
           20: "Otros servicios", 21: "Otros servicios"}

# división CIIU (2 dígitos) -> subsector DIAN (secciones CIIU Rev. 4 A.C., igual que act_eco.csv)
SECCIONES = {1: range(1, 4), 2: range(5, 10), 3: range(10, 34), 4: [35], 5: range(36, 40), 6: range(41, 44),
             7: range(45, 48), 8: range(49, 54), 9: range(55, 57), 10: range(58, 64), 11: range(64, 67), 12: [68],
             13: range(69, 76), 14: range(77, 83), 15: [84], 16: [85], 17: range(86, 89), 18: range(90, 94),
             19: range(94, 97), 20: range(97, 99), 21: [99]}
DIV2SUB = {d: s for s, ds in SECCIONES.items() for d in ds}

# subsector DIAN -> agrupación del PIB departamental del DANE (12 agrupaciones; prefijo del título del bloque)
DANE_GRUPO = {1: "Agricultura", 2: "Explotación de minas", 3: "Industrias manufactureras", 4: "Suministro de electricidad",
              5: "Suministro de electricidad", 6: "Construcción", 7: "Comercio", 8: "Comercio", 9: "Comercio",
              10: "Información y comunicaciones", 11: "Actividades financieras", 12: "Actividades inmobiliarias",
              13: "Actividades profesionales", 14: "Actividades profesionales", 15: "Administración pública",
              16: "Administración pública", 17: "Administración pública", 18: "Actividades artísticas",
              19: "Actividades artísticas", 20: "Actividades artísticas", 21: "Actividades artísticas"}

ICA_NAL_2024 = 18.1e12   # DNP-CIFFIT, operaciones efectivas de caja, ICA municipal 2024 (pesos de 2024)
PARTE_SOC = 0.85         # supuesto del artefacto: parte del ICA pagada por sociedades
ICA_BOG_2024 = 6.930803e12  # SDH, indicadores de recaudo 2024, corte 31-dic (ICA)
ICA_BOG_2024_CON_BOMB = 6.941880e12  # Observatorio Fiscal SDH, boletín dic. 2025 (ICA + sobretasa bomberil)
ICA_BOG_2025_CON_BOMB = 7.348525e12
ICA_BOG_2023_DIC18 = 6.6e12  # SDH, indicadores de recaudo 2023, corte 18-dic (cifra redondeada)
ANIO_BOG = 2023          # último año gravable de la base por CIIU
ANIOS_PROM = [2021, 2022, 2023]
UMBRAL_VA = 0.05         # sectores donde Bogotá pesa menos que esto en el VA nacional: sin ajuste geográfico


def num(s):
    """Montos: enteros, a veces con '$' y puntos de miles, o notación científica con coma decimal ('8,07E+11')."""
    s = s.astype(str).str.strip()
    sci = s.str.contains("E", case=False, na=False)
    out = pd.to_numeric(s.where(~sci).str.replace(r"[\$\. ,]", "", regex=True), errors="coerce")
    out[sci] = pd.to_numeric(s[sci].str.replace(",", "."), errors="coerce")
    return out


def division(c):
    c = str(c).strip()
    if not c.isdigit() or int(c) == 0:
        return None
    if len(c) == 3:  # el cero inicial se perdió: 610 = 0610
        c = "0" + c
    return int(c[:2]) if len(c) in (4, 5) else None


def cargar_ciiu():
    d = pd.read_csv(os.path.join(RAW, "ica_ciiu_2007_2023.csv"), sep=";", encoding="latin1", dtype=str)
    d.columns = ["id", "anio", "per", "sector_tar", "tipo", "regimen", "ciiu", "desc", "rec", "decl_bim", "decl_anio"]
    d["anio"] = num(d.anio).astype(int)
    d["rec"] = num(d.rec)
    d["decl_bim"] = num(d.decl_bim)
    d["decl_anio"] = num(d.decl_anio)
    for c in ["sector_tar", "tipo", "regimen"]:
        d[c] = d[c].str.strip().str.lower()
    d["div"] = d.ciiu.map(division)
    d["sub"] = d["div"].map(DIV2SUB)
    d["nombre"] = d["sub"].map(NOMBRES).fillna("Sin actividad")
    return d


def va_bogota(anio):
    """Participación de Bogotá en el valor agregado nacional por agrupación (DANE, precios corrientes)."""
    x = pd.read_excel(os.path.join(RAW, "dane", "anex-PIBDep-Activecono-2025pr.xlsx"), sheet_name="Cuadro 1", header=None)
    fila_anios = x[x[1].astype(str).str.strip() == "DEPARTAMENTOS"].index[0]
    col = [c for c in x.columns[2:] if str(x.loc[fila_anios, c]).startswith(str(anio))][0]
    res = {}
    for h in x[x[0].astype(str).str.contains("Miles de millones", na=False)].index:
        titulo = str(x.loc[h, 0]).split("\n")[0].strip()
        b = x.loc[h:h + 50]
        co = b[b[1].astype(str).str.strip() == "COLOMBIA"][col].iloc[0]
        bo = b[b[1].astype(str).str.contains("Bogot", na=False)][col].iloc[0]
        res[titulo] = (co, bo)
    return res


def main():
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    d = cargar_ciiu()

    # ---- 1. totales por año y cuadre con las series de recaudo total (que incluyen ReteICA) ----
    anual = d.groupby("anio").agg(ica_decl=("rec", "sum"), declarantes=("decl_anio", "first")).reset_index()
    tip = d.pivot_table(index="anio", columns="tipo", values="rec", aggfunc="sum")
    reg = d.pivot_table(index="anio", columns="regimen", values="rec", aggfunc="sum")
    tar = d.pivot_table(index="anio", columns="sector_tar", values="rec", aggfunc="sum")
    anual["gran_contrib"] = anual.anio.map(tip["gran contribuyente"])
    anual["simplificado"] = anual.anio.map(reg["simplificado"])
    for c in tar.columns:
        anual[f"tarifa_{c.replace(' ', '_')}"] = anual.anio.map(tar[c])

    rt = pd.read_csv(os.path.join(RAW, "reteica_2004_2019.csv"), encoding="latin1", dtype=str)
    rt.columns = ["id", "anio", "per", "tipo", "rec", "nb", "na"]
    rt["anio"] = num(rt.anio).astype(int); rt["rec"] = num(rt.rec)
    anual["reteica"] = anual.anio.map(rt.groupby("anio").rec.sum())
    me = pd.read_csv(os.path.join(RAW, "ica_mensual_1994_2019.csv"), sep=";", encoding="latin1", dtype=str)
    me.columns = ["id", "imp", "ap", "mp", "vig", "rec"]
    me["rec"] = num(me.rec); me["vig"] = num(me.vig)
    anual["recaudo_caja_por_vigencia"] = anual.anio.map(me.groupby("vig").rec.sum())
    anual.loc[anual.anio == 2019, "recaudo_caja_por_vigencia"] = np.nan  # vigencia 2019 incompleta (corte 2019)
    anual["decl_mas_reteica"] = anual.ica_decl + anual.reteica
    anual["parte_reteica"] = anual.reteica / anual.decl_mas_reteica
    cols_bill = [c for c in anual.columns if c not in ("anio", "declarantes", "parte_reteica")]
    v = anual.copy()
    for c in cols_bill:
        v[c] = (v[c] / 1e9).round(0)
    print("== Bogotá: ICA por año gravable (miles de millones)\n", v.round(3).to_string(index=False))
    v.to_csv(os.path.join(OUT, "ica_bogota_anual.csv"), index=False, encoding="utf-8")

    # ---- 2. ICA por sector de la simulación ----
    a = pd.read_csv(os.path.join(DATOS, "act_eco.csv"), dtype={"cod_act": str})
    a["cod_subsector"] = pd.to_numeric(a.cod_subsector, errors="coerce")
    a = a[a.cod_subsector.notna()]
    a["nombre"] = a.cod_subsector.astype(int).map(NOMBRES)
    io = a.pivot_table(index="nombre", columns="anio", values="ing_ordinarios", aggfunc="sum") * 1e6  # pesos

    b = d[d.anio >= 2013]  # CIIU Rev. 4 (Res. 0079 de 2013); antes los códigos son Rev. 3
    sec = b.pivot_table(index="nombre", columns="anio", values="rec", aggfunc="sum").fillna(0)
    sin = sec.loc["Sin actividad"] if "Sin actividad" in sec.index else 0
    sec = sec.drop(index="Sin actividad", errors="ignore")
    print("\nICA sin actividad (no reporta), % del total por año:\n", (sin / (sec.sum() + sin) * 100).round(2).loc[2019:].to_dict())
    sh = sec / sec.sum()  # shares sin el 'no reporta' (se reparte a prorrata)
    nombres = list(dict.fromkeys(NOMBRES.values()))
    t = pd.DataFrame(index=nombres)
    t.index.name = "sector"
    t["ica_bog_2023_mm"] = sec[ANIO_BOG] / 1e9
    t["parte_bog_2023"] = sh[ANIO_BOG]
    t["parte_bog_2019"] = sh[2019]
    t["parte_bog_prom_2021_2023"] = sh[ANIOS_PROM].mean(axis=1)
    t = t.fillna(0)

    # composición por sector de tarifa de Bogotá (qué tarifa pagan las actividades de cada sector)
    tar_s = b[b.anio == ANIO_BOG].pivot_table(index="nombre", columns="sector_tar", values="rec", aggfunc="sum").fillna(0)
    tar_s = tar_s.div(tar_s.sum(axis=1), axis=0)
    t["tarifa_bog_dominante"] = tar_s.idxmax(axis=1).reindex(t.index) + " (" + \
        (tar_s.max(axis=1) * 100).round(0).astype("Int64").astype(str).reindex(t.index) + "%)"
    gc = b[b.anio == ANIO_BOG].pivot_table(index="nombre", columns="tipo", values="rec", aggfunc="sum").fillna(0)
    t["parte_gran_contrib_bog_2023"] = (gc["gran contribuyente"] / gc.sum(axis=1)).reindex(t.index)

    # ingresos ordinarios nacionales (DIAN) y razón ICA de Bogotá / ingresos nacionales (mezcla niveles: solo índice)
    t["io_nal_2023_billones"] = io[2023].reindex(t.index) / 1e12
    t["parte_io_2023"] = io[2023].reindex(t.index) / io[2023].sum()
    t["parte_io_2024"] = io[2024].reindex(t.index) / io[2024].sum()
    t["ica_bog_por_mil_io_nal"] = t.ica_bog_2023_mm * 1e9 / (t.io_nal_2023_billones * 1e12) * 1000
    t["indice_bog_vs_io"] = t.parte_bog_2023 / t.parte_io_2023

    # ajuste por concentración geográfica: peso de Bogotá en el VA nacional del sector (DANE, 2023)
    va = va_bogota(ANIO_BOG)
    sub_de = {}
    for s, n in NOMBRES.items():
        sub_de.setdefault(n, s)
    def va_sh(n):
        pref = DANE_GRUPO[sub_de[n]]
        k = [k for k in va if k.startswith(pref)][0]
        return va[k][1] / va[k][0]
    t["parte_bog_va_nal_2023"] = [va_sh(n) for n in t.index]
    tot = [k for k in va if k.startswith("Valor agregado")][0]
    sh_bog_total = va[tot][1] / va[tot][0]
    print(f"\nBogotá en el VA nacional 2023: {sh_bog_total:.3f}")

    # tasa efectiva implícita por peso de ingreso generado en Bogotá:
    #   r_s = ICA_bog_s / (IO_nal_s * parte de Bogotá en el VA del sector)
    # (en agro y minas Bogotá casi no produce: lo que declara allí es comercialización de sedes; sin ajuste, se usa
    #  la parte promedio de Bogotá en el VA total)
    peso_geo = t.parte_bog_va_nal_2023.where(t.parte_bog_va_nal_2023 >= UMBRAL_VA, sh_bog_total)
    t["tasa_implicita_por_mil"] = t.ica_bog_2023_mm * 1e9 / (t.io_nal_2023_billones * 1e12 * peso_geo) * 1000

    # ---- 3. reparto nacional: ICA de sociedades 2024 = 18,1 billones x 85% ----
    tot_soc = ICA_NAL_2024 * PARTE_SOC / 1e12
    t["actual_proporcional_io_billones"] = tot_soc * t.parte_io_2024
    t["prop_A_partes_bog_billones"] = tot_soc * t.parte_bog_2023
    base_b = io[2024].reindex(t.index) * t.tasa_implicita_por_mil
    t["prop_B_ajustada_billones"] = tot_soc * base_b / base_b.sum()
    t["prop_B_parte"] = base_b / base_b.sum()
    t["B_vs_actual"] = t.prop_B_ajustada_billones / t.actual_proporcional_io_billones
    t["A_vs_actual"] = t.prop_A_partes_bog_billones / t.actual_proporcional_io_billones
    # banda: B con las partes de Bogotá de 2019 (antes del salto de tasas de interés) en lugar de 2023
    r19 = sh[2019].reindex(t.index).fillna(0) * sec[ANIO_BOG].sum() / 1e9  # mismas unidades que 2023
    base_b19 = io[2024].reindex(t.index) * r19 * 1e9 / (t.io_nal_2023_billones * 1e12 * peso_geo)
    t["prop_B_con_partes_2019_billones"] = tot_soc * base_b19 / base_b19.sum()
    t["bandera"] = np.where((t.B_vs_actual > 1.5) | (t.B_vs_actual < 0.67), "cambia mucho", "")

    t = t.sort_values("actual_proporcional_io_billones", ascending=False)
    out = t.copy()
    for c in out.columns:
        if out[c].dtype.kind == "f":
            out[c] = out[c].round(4)
    out.to_csv(os.path.join(OUT, "ica_sector.csv"), encoding="utf-8")
    show = ["ica_bog_2023_mm", "parte_bog_2023", "parte_bog_2019", "parte_io_2024", "indice_bog_vs_io", "ica_bog_por_mil_io_nal",
            "parte_bog_va_nal_2023", "tasa_implicita_por_mil", "actual_proporcional_io_billones",
            "prop_A_partes_bog_billones", "prop_B_ajustada_billones", "prop_B_con_partes_2019_billones", "B_vs_actual", "bandera"]
    print(f"\n== Reparto del ICA de sociedades 2024 ({tot_soc:.2f} billones)\n", t[show].round(3).to_string())
    io24 = io[2024].reindex(t.index).sum()
    print(f"\nchequeo de nivel: tasa implícita B promedio (solo declaraciones, tarifas de Bogotá) = "
          f"{base_b.sum() / io24:.2f} por mil; ICA de sociedades / IO nacional 2024 = {tot_soc * 1e12 / io24 * 1000:.2f} por mil; "
          f"subiendo el ReteICA (~26%): {base_b.sum() / io24 / 0.74:.2f} por mil")
    print("cambios B - actual (billones):", (t.prop_B_ajustada_billones - t.actual_proporcional_io_billones).round(2).to_dict())
    print("\ntarifa dominante:\n", t[["tarifa_bog_dominante", "parte_gran_contrib_bog_2023"]].to_string())

    # ---- 4. tamaño: gran contribuyente vs resto, y comparación con la concentración de ingresos (DIAN) ----
    y = d[d.anio == ANIO_BOG]
    # número de grandes contribuyentes: máximo por bimestre de la suma de declarantes (cuenta doble si declaran
    # varias actividades) -> cota superior
    n_gc = y[(y.tipo == "gran contribuyente") & y.per.isin(list("123456"))].groupby("per").decl_bim.sum().max()
    n_tot = y.decl_anio.iloc[0]
    sh_gc = y[y.tipo == "gran contribuyente"].rec.sum() / y.rec.sum()
    q = pd.read_csv(os.path.join(DATOS, "cuantiles.csv"))
    q = q[q.anio == 2023].sort_values("cuantil", ascending=False)
    q["cum_n"] = q.n_decl.cumsum(); q["cum_io"] = q.ing_ordinarios.cumsum() / q.ing_ordinarios.sum()
    filas = []
    for n in [500, 1000, 2000, int(n_gc), 3000, 5000, 6500]:
        k = (q.cum_n <= n).sum()
        filas.append(dict(empresas_top_dian=int(q.cum_n.iloc[max(k - 1, 0)]), parte_io_nal=round(q.cum_io.iloc[max(k - 1, 0)], 3)))
    tam = pd.DataFrame(filas).drop_duplicates()
    rows = [dict(concepto="Bogotá AG 2023: grandes contribuyentes (cota sup. de número)", valor=int(n_gc)),
            dict(concepto="Bogotá AG 2023: declarantes de ICA", valor=int(n_tot)),
            dict(concepto="Bogotá AG 2023: parte del ICA declarado que pagan los grandes contribuyentes", valor=round(sh_gc, 3)),
            dict(concepto="Bogotá AG 2023: parte del régimen simplificado", valor=round(y[y.regimen == "simplificado"].rec.sum() / y.rec.sum(), 4))]
    for r in tam.itertuples():
        rows.append(dict(concepto=f"DIAN AG 2023: parte de los ingresos ordinarios de las {r.empresas_top_dian} sociedades más grandes", valor=r.parte_io_nal))
    gct = d[d.anio >= 2013].pivot_table(index="anio", columns="tipo", values="rec", aggfunc="sum")
    for yy in [2013, 2016, 2019, 2021, 2022, 2023]:
        rows.append(dict(concepto=f"Bogotá AG {yy}: parte del ICA declarado de grandes contribuyentes",
                         valor=round(gct.loc[yy, "gran contribuyente"] / gct.loc[yy].sum(), 3)))
    tam = pd.DataFrame(rows)
    tam.to_csv(os.path.join(OUT, "ica_tamano.csv"), index=False, encoding="utf-8")
    print("\n== Tamaño\n", tam.to_string(index=False))

    # ---- 5. Bogotá frente al total nacional ----
    print(f"\nBogotá / nacional 2024: {ICA_BOG_2024 / ICA_NAL_2024:.3f} (ICA SDH {ICA_BOG_2024/1e12:.2f} / DNP {ICA_NAL_2024/1e12:.1f})")
    r23 = anual.set_index("anio").loc[ANIO_BOG]
    print(f"AG 2023: declaraciones {r23.ica_decl/1e12:.2f} billones; caja 2023 (corte 18-dic) ~{ICA_BOG_2023_DIC18/1e12:.1f}; "
          f"ReteICA implícito ~{1 - r23.ica_decl / ICA_BOG_2023_DIC18:.2f} del total")


if __name__ == "__main__":
    main()
