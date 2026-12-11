"""Consolida los agregados DIAN de renta personas jurídicas en tablas largas homogéneas.

Salidas (carpeta datos/):
  act_eco.csv    año x actividad económica (sector/subsector) con variables armonizadas (millones COP corrientes)
  cree.csv       año x actividad: impuesto CREE + sobretasa CREE 2013-2016 (millones COP)
  cuantiles.csv  año x cuantil de ingresos brutos (1..1000) con variables armonizadas (millones COP)
"""
import glob, os, re, unicodedata
import openpyxl
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW, UNZ, OUT = f"{ROOT}/datos_dian/raw", f"{ROOT}/datos_dian/unz", f"{ROOT}/datos"
os.makedirs(OUT, exist_ok=True)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if ord(c) < 128).lower()
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(\s+c\d+)?(\s+\d/)?\s*$", "", s)  # quita ' C58 5/' (casilla y nota)
    return s.strip(" *")


# variable armonizada -> lista de regex sobre encabezado normalizado (primera coincidencia gana)
VARS = {
    "n_decl": [r"^n.?mero de (declarantes|casos)$"],
    "ing_brutos": [r"^total ingresos brutos$", r"^iv$"],
    "ing_netos": [r"^total ingresos netos$", r"^ig$"],
    "ing_ordinarios": [r"^ingresos brutos de actividades ordinarias$", r"^ingresos ordinarios$",
                       r"^ingresos brutos operac"],
    "ing_financieros": [r"^ingresos financieros$", r"^ic$"],
    "costos_gastos": [r"^total costos y gastos( deducibles)?$"],
    "patr_bruto": [r"^total patrimonio bruto$", r"^pg$"],
    "patr_liq": [r"^total patrimonio l.?quido$", r"^pi$"],
    "renta_liq": [r"^renta l.?quida$", r"^renta l.?quida sin casilla 47 y 48$"],
    "renta_presuntiva": [r"^renta presuntiva$", r"^rc$"],
    "renta_exenta": [r"^renta exenta$", r"^total rentas exentas$", r"^ed$"],
    "rlg": [r"^renta l.?quida gravable$", r"^re$"],
    "imp_rlg": [r"^impuesto rlg$", r"^sobre la renta l.?quida gravable$", r"^la$",
                r"^impuesto sobre (la )?renta (l.?quida )?gravable$"],
    "puntos_adic": [r"^puntos adicionales"],
    "total_imp_rlg": [r"^total impuesto (rlg|sobre las rentas l.?quidas gravables)$"],
    "descuentos": [r"^descuentos tributarios$", r"^lb$"],
    "imp_neto": [r"^impuesto neto de renta \(con impuesto adicionado\)$", r"^impuesto neto de renta$", r"^lc$"],
    "imp_adicionado": [r"^impuesto a adicionar"],
    "imp_go": [r"^impuesto (de )?ganancias ocasionales$", r"^ld$"],
    "imp_cargo": [r"^total impuesto a cargo$", r"^fu$", r"^total imp a cargo"],
    "sobretasa": [r"^sobretasa$", r"^sobretasa instituciones financieras$"],
}
ID = {
    "cod_act": [r"^c.?digo actividad econ.?mica"],
    "nom_act": [r"^nombre actividad econ.?mica"],
    "cod_sector": [r"^c.?digo sector econ.?mico$"],
    "nom_sector": [r"^nombre sector econ.?mico$"],
    "cod_subsector": [r"^c.?digo subsector econ.?mico$"],
    "nom_subsector": [r"^nombre subsector econ.?mico$"],
    "cuantil": [r"^cuantil$"],
}


def map_header(hdr, spec):
    cols = {}
    for j, h in enumerate(hdr):
        if h is None:
            continue
        n = norm(h)
        for var, pats in spec.items():
            if var in cols:
                continue
            for k, p in enumerate(pats):
                if re.search(p, n):
                    # prioridad por orden de patrón: se queda con el de menor k
                    prev = cols.get(var)
                    if prev is None or k < prev[1]:
                        cols[var] = (j, k)
                    break
    return {v: j for v, (j, k) in cols.items()}


def find_sheet(wb, kind):
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True, max_row=30))
        for i, r in enumerate(rows):
            ns = [norm(c) for c in r if c is not None]
            if kind == "act" and any(re.search(ID["cod_act"][0], n) for n in ns) and len(ns) > 10:
                return ws, i
            if kind == "cuant" and "cuantil" in ns and len(ns) > 10:
                return ws, i
    raise ValueError("no encontré hoja")


def num(x):
    if x is None or x == "":
        return 0.0
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


# 2017-2018: la RLG viene partida en varias columnas (general + dividendos); se suman
RLG_PARTS = r"^(rlg|rentas l.?quidas gravables) (distintas|sin dividendos|dividendos)"


def read(path, kind, spec):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws, hi = find_sheet(wb, kind)
    rows = list(ws.iter_rows(values_only=True))
    hdr = rows[hi]
    idmap = map_header(hdr, ID)
    vmap = map_header(hdr, spec)
    key = idmap["cod_act"] if kind == "act" else idmap["cuantil"]
    keypat = r"^\d" if kind == "act" else r"^\d+(\.0)?$"
    parts = [j for j, h in enumerate(hdr) if h is not None and re.search(RLG_PARTS, norm(h))]
    if "rlg" in spec and "rlg" not in vmap and parts:
        vmap["rlg"] = -1  # marcador: suma de partes
    recs = []
    for r in rows[hi + 1:]:
        if key >= len(r) or r[key] is None:
            continue
        k = str(r[key]).strip()
        if not re.match(keypat, k):  # notas al pie, totales
            continue
        rec = {v: r[j] for v, j in idmap.items() if j < len(r)}
        rec.update({v: num(r[j]) if j < len(r) else float("nan") for v, j in vmap.items() if j >= 0})
        if vmap.get("rlg") == -1:
            rec["rlg"] = sum(num(r[j]) for j in parts)
        recs.append(rec)
    return pd.DataFrame(recs), vmap


def act_files():
    for y in range(2012, 2026):
        c = glob.glob(f"{RAW}/Salida_agregados_renta_juridicos_AG_{y}.xlsx") or \
            glob.glob(f"{UNZ}/Salida_agregados_renta_juridicos_AG_{y}/*.xlsx")
        yield y, c[0]


def cuant_files():
    # archivos de mil cuantiles de la DIAN, copiados de sus zip a carpetas de nombre corto (en Windows, las rutas
    # originales pasan de 260 caracteres y git no puede crearlas)
    base = glob.glob(f"{UNZ}/cuantiles_2014_2021/*.xlsx")
    for f in sorted(base):
        yield int(re.search(r"(\d{4})", os.path.basename(f)).group(1)), f
    for y in (2022, 2023, 2024):
        yield y, glob.glob(f"{UNZ}/cuantiles_{y}/*.xlsx")[0]


CREE = {
    "cree_imp": [r"^total impuesto a cargo$", r"^impuesto sobre renta l.?quida gravable cree"],
    "cree_sobretasa": [r"^sobretasa$"],
    "cree_base": [r"^base gravable cree$"],
}

if __name__ == "__main__":
    # --- actividad económica
    parts, log = [], []
    for y, f in act_files():
        df, vmap = read(f, "act", VARS)
        df.insert(0, "anio", y)
        parts.append(df)
        log.append((y, len(df), sorted(set(VARS) - set(vmap))))
    act = pd.concat(parts, ignore_index=True)
    for c in ["cod_act", "cod_sector", "cod_subsector"]:
        act[c] = act[c].astype(str).str.strip()
    act.to_csv(f"{OUT}/act_eco.csv", index=False, encoding="utf-8")
    print("act_eco:", act.shape)
    for l in log:
        print("  ", l)

    # --- CREE 2013-2016
    parts = []
    for y in range(2013, 2017):
        f = glob.glob(f"{UNZ}/CREE_{y}/*.xlsx")[0]
        df, vmap = read(f, "act", CREE)
        df.insert(0, "anio", y)
        print("  CREE", y, len(df), "vars:", sorted(vmap))
        parts.append(df)
    cree = pd.concat(parts, ignore_index=True)
    for c in ["cod_act", "cod_sector", "cod_subsector"]:
        cree[c] = cree[c].astype(str).str.strip()
    cree.to_csv(f"{OUT}/cree.csv", index=False, encoding="utf-8")

    # --- cuantiles (convertir a millones)
    parts = []
    tot_act = act.groupby("anio")["ing_brutos"].sum()
    for y, f in cuant_files():
        df, vmap = read(f, "cuant", VARS)
        df["cuantil"] = df["cuantil"].astype(float).astype(int)
        ratio = df["ing_brutos"].sum() / tot_act[y]
        escala = 1e6 if ratio > 1e3 else 1.0
        money = [c for c in VARS if c in df.columns and c != "n_decl"]
        df[money] = df[money] / escala
        df.insert(0, "anio", y)
        print(f"  cuantiles {y}: filas={len(df)} declarantes={df['n_decl'].sum():,.0f} "
              f"ratio_ing_vs_act={ratio:,.3g} escala={escala:g} faltan={sorted(set(VARS) - set(vmap))}")
        parts.append(df)
    cu = pd.concat(parts, ignore_index=True)
    cu.to_csv(f"{OUT}/cuantiles.csv", index=False, encoding="utf-8")
    print("cuantiles:", cu.shape)
