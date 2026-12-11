"""Arma la base por empresa (un registro por NIT) y el agregado sectorial a partir de
raw/eri_<anio>.csv y raw/ciiu_<anio>.csv (descargados con descarga_supersoc.py).

Uso:  python -I procesa_supersoc.py 2024
Salidas (en insumos/supersoc/):
  supersoc_empresas_<anio>.csv   base por empresa (miles de pesos)
  supersoc_sector.csv            (para 2024) / supersoc_sector_<anio>.csv (otros años)
Reglas:
  - Solo estados individuales o separados (se excluyen consolidados y combinados para no
    contar dos veces). Si un NIT tiene individual y separado, se usa el individual.
  - Si hay varias radicaciones del mismo NIT y punto de entrada, se toma la de mayor
    codigo_instancia (la mas reciente).
  - 'Ingreso (gasto) por impuestos' viene con signo positivo = gasto (se verifica con
    antes_imp - impuesto = ganancia).
"""
import csv
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"

UVT = {2024: 47065, 2025: 49799, 2026: 52374}
SECCIONES = {  # CIIU Rev. 4 A.C. secciones
    "A": "Agricultura, ganaderia, silvicultura y pesca", "B": "Explotacion de minas y canteras",
    "C": "Industrias manufactureras", "D": "Electricidad, gas, vapor y aire",
    "E": "Agua, alcantarillado, desechos", "F": "Construccion",
    "G": "Comercio y reparacion de vehiculos", "H": "Transporte y almacenamiento",
    "I": "Alojamiento y comida", "J": "Informacion y comunicaciones",
    "K": "Actividades financieras y de seguros", "L": "Actividades inmobiliarias",
    "M": "Actividades profesionales, cientificas y tecnicas", "N": "Servicios administrativos y de apoyo",
    "O": "Administracion publica y defensa", "P": "Educacion", "Q": "Salud humana y asistencia social",
    "R": "Artes, entretenimiento y recreacion", "S": "Otras actividades de servicios",
    "T": "Hogares como empleadores", "U": "Organizaciones extraterritoriales",
}
# bandas de ingresos en miles de millones de pesos (el ERI viene en miles de pesos)
BANDAS = [(0, 5), (5, 20), (20, 100), (100, 500), (500, 2000), (2000, float("inf"))]


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("�", "").split())


def clave(concepto):
    c = norm(concepto)
    if c.startswith("ingresos de actividades ordinarias"):
        return "ingresos"
    if "antes de impuestos" in c:
        return "gan_antes_imp"
    if c.startswith("ingreso (gasto) por impuestos"):
        return "impuesto_renta"
    if "por actividades de operaci" in c:
        return "gan_operacional"
    if c.startswith("ganancia (p") and c.endswith("rdida)"):
        return "ganancia_neta"
    if c.startswith("gastos de administraci"):
        return "gastos_admin"
    if c.startswith("gastos de ventas") or c.startswith("costos de distribuci"):
        return "gastos_ventas"
    if c.startswith("otros gastos"):
        return "otros_gastos"
    if c.startswith("costos financieros"):
        return "costos_financieros"
    if c.startswith("costo de ventas"):
        return "costo_ventas"
    return None


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def tipo(pe):
    p = norm(pe)
    if "consolid" in p or "combinad" in p:
        return None
    if "individual" in p:
        return ("Individual", 0)
    if "separad" in p:
        return ("Separado", 1)
    return None


def banda(ing_miles):
    mm = (ing_miles or 0) / 1e6  # miles de pesos -> miles de millones
    for lo, hi in BANDAS:
        if lo <= mm < hi:
            return f"{lo}-{hi if hi != float('inf') else 'mas'} mm"
    return "negativo"


def main(anio):
    anio = int(anio)
    # --- ERI por instancia
    inst = defaultdict(dict)
    meta = {}
    with open(RAW / f"eri_{anio}.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            k = clave(r["concepto"])
            if not k:
                continue
            t = tipo(r["punto_entrada"])
            if not t:
                continue
            ci = int(r["codigo_instancia"])
            v = num(r["valor"])
            # en algunas filas el mismo concepto aparece dos veces (gastos ventas + distribucion): se suma
            inst[ci][k] = (inst[ci].get(k) or 0) + (v or 0) if k == "gastos_ventas" else v
            meta[ci] = (r["nit"], t)
    # --- CIIU por instancia / NIT
    ciiu_inst, ciiu_nit = {}, {}
    with open(RAW / f"ciiu_{anio}.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ciiu_inst[int(r["codigo_instancia"])] = r["valor"]
            ciiu_nit.setdefault(r["nit"], r["valor"])
    # --- partidas de impuestos del ESF (opcional): diferido aprox = delta(PID - AID)
    esf = defaultdict(dict)
    pesf = RAW / f"esf_imp_{anio}.csv"
    if pesf.exists():
        with open(pesf, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                c = norm(r["concepto"])
                per = "act" if "actual" in norm(r["periodo"]) else "ant"
                if c.startswith("pasivo por impuestos diferidos"):
                    k = "pid"
                elif c.startswith("activos por impuestos diferidos"):
                    k = "aid"
                elif c.startswith("pasivos por impuestos corrientes, corriente"):
                    k = "pic"
                else:
                    continue
                esf[int(r["codigo_instancia"])][f"{k}_{per}"] = num(r["valor"]) or 0
    # --- un registro por NIT
    elegido = {}
    for ci, (nit, t) in meta.items():
        cand = (t[1], -ci)  # prioriza individual, luego instancia mas reciente
        if nit not in elegido or cand < elegido[nit][0]:
            elegido[nit] = (cand, ci, t[0])
    umbral = 38000 * UVT[anio] / 1000  # en miles de pesos
    campos = ["nit", "tipo_estado", "codigo_instancia", "ciiu", "seccion", "division",
              "ingresos", "costo_ventas", "gastos_admin", "gastos_ventas", "otros_gastos",
              "costos_financieros", "gan_operacional", "gan_antes_imp", "impuesto_renta",
              "ganancia_neta", "imp_diferido_aprox", "imp_corriente_aprox", "pasivo_imp_corriente",
              "check_cuadre", "banda_ingresos", "gai_supera_38000uvt"]
    empresas = []
    for nit, (_, ci, tp) in elegido.items():
        d = inst[ci]
        cv = ciiu_inst.get(ci) or ciiu_nit.get(nit) or ""
        cod = cv.split(" - ")[0].strip()
        sec = cod[:1] if cod[:1].isalpha() else ""
        div = cod[1:3] if len(cod) >= 3 else ""
        gai, imp, gn = d.get("gan_antes_imp"), d.get("impuesto_renta"), d.get("ganancia_neta")
        chk = ""
        if gai is not None and gn is not None:
            chk = round(gai - (imp or 0) - gn)
        e2 = esf.get(ci, {})
        dif = None
        if any(k in e2 for k in ("pid_act", "pid_ant", "aid_act", "aid_ant")):
            dif = (e2.get("pid_act", 0) - e2.get("pid_ant", 0)) - (e2.get("aid_act", 0) - e2.get("aid_ant", 0))
        corr = (imp or 0) - (dif or 0) if imp is not None else None
        empresas.append({
            "nit": nit, "tipo_estado": tp, "codigo_instancia": ci, "ciiu": cv, "seccion": sec,
            "division": div, **{k: d.get(k) for k in campos[6:16]},
            "imp_diferido_aprox": dif, "imp_corriente_aprox": corr,
            "pasivo_imp_corriente": e2.get("pic_act"),
            "check_cuadre": chk, "banda_ingresos": banda(d.get("ingresos")),
            "gai_supera_38000uvt": int((gai or 0) >= umbral),
        })
    with open(ROOT / f"supersoc_empresas_{anio}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(empresas)
    print("empresas", len(empresas))
    n_chk = sum(1 for e in empresas if e["check_cuadre"] != "")
    n_ok = sum(1 for e in empresas if e["check_cuadre"] != "" and abs(e["check_cuadre"]) <= 1)
    n_inv = sum(1 for e in empresas if e["check_cuadre"] != "" and e["impuesto_renta"]
                and abs((e["gan_antes_imp"] + e["impuesto_renta"]) - e["ganancia_neta"]) <= 1
                and abs(e["check_cuadre"]) > 1)
    print(f"cuadre GAI - imp = GN: {n_ok}/{n_chk}; con signo invertido: {n_inv}")

    # --- agregados
    def agrega(grupo_fn, etiqueta):
        acc = defaultdict(lambda: defaultdict(float))
        for e in empresas:
            g = grupo_fn(e)
            a = acc[g]
            a["n_empresas"] += 1
            for k in ["ingresos", "gan_antes_imp", "impuesto_renta", "ganancia_neta",
                      "imp_diferido_aprox", "imp_corriente_aprox",
                      "gastos_admin", "gastos_ventas", "otros_gastos", "costos_financieros"]:
                a[k] += e[k] or 0
            gai = e["gan_antes_imp"] or 0
            if gai > 0:
                a["n_gai_pos"] += 1
                a["gai_pos"] += gai
                a["imp_en_gai_pos"] += e["impuesto_renta"] or 0
                a["impcorr_en_gai_pos"] += e["imp_corriente_aprox"] or 0
            a["n_supera_38000uvt"] += e["gai_supera_38000uvt"]
            if e["gai_supera_38000uvt"]:
                a["gai_supera"] += gai
                a["imp_supera"] += e["impuesto_renta"] or 0
        filas = []
        for g, a in sorted(acc.items()):
            fila = {"agrupacion": etiqueta, "grupo": g[0], "descripcion": g[1]}
            fila.update({k: round(v) for k, v in a.items()})
            fila["tasa_efectiva_gai_pos"] = round(a["imp_en_gai_pos"] / a["gai_pos"], 4) if a["gai_pos"] else ""
            fila["tasa_corriente_aprox_gai_pos"] = round(a["impcorr_en_gai_pos"] / a["gai_pos"], 4) if a["gai_pos"] else ""
            fila["tasa_efectiva_supera"] = round(a["imp_supera"] / a["gai_supera"], 4) if a["gai_supera"] else ""
            fila["gastos_admin_sobre_ingresos"] = round(a["gastos_admin"] / a["ingresos"], 4) if a["ingresos"] else ""
            fila["costos_fin_sobre_ingresos"] = round(a["costos_financieros"] / a["ingresos"], 4) if a["ingresos"] else ""
            filas.append(fila)
        return filas

    out = []
    out += agrega(lambda e: (e["seccion"] or "?", SECCIONES.get(e["seccion"], "sin CIIU")), "seccion_ciiu")
    out += agrega(lambda e: (f"{e['seccion']}{e['division']}" or "?", SECCIONES.get(e["seccion"], "sin CIIU")), "division_ciiu")
    out += agrega(lambda e: (e["banda_ingresos"], "ingresos en miles de millones COP"), "banda_ingresos")
    out += agrega(lambda e: ("TOTAL", "todas las empresas"), "total")
    cols = ["agrupacion", "grupo", "descripcion", "n_empresas", "ingresos", "gan_antes_imp",
            "impuesto_renta", "imp_diferido_aprox", "imp_corriente_aprox", "ganancia_neta", "n_gai_pos", "gai_pos", "imp_en_gai_pos",
            "tasa_efectiva_gai_pos", "impcorr_en_gai_pos", "tasa_corriente_aprox_gai_pos", "n_supera_38000uvt", "gai_supera", "imp_supera",
            "tasa_efectiva_supera", "gastos_admin", "gastos_ventas", "otros_gastos",
            "costos_financieros", "gastos_admin_sobre_ingresos", "costos_fin_sobre_ingresos"]
    nombre = "supersoc_sector.csv" if anio == 2024 else f"supersoc_sector_{anio}.csv"
    with open(ROOT / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in out:
            w.writerow({c: r.get(c, 0) for c in cols})
    print("escrito", nombre, len(out), "filas")
    for r in out:
        if r["agrupacion"] in ("seccion_ciiu", "banda_ingresos", "total"):
            print(r["agrupacion"], r["grupo"], r["n_empresas"], round(r["ingresos"] / 1e9, 1), "bill",
                  "GAI", round(r["gan_antes_imp"] / 1e9, 2), "imp", round(r["impuesto_renta"] / 1e9, 2),
                  "te", r["tasa_efectiva_gai_pos"], "n>38k", r["n_supera_38000uvt"], "te>38k", r["tasa_efectiva_supera"], "tcorr", r["tasa_corriente_aprox_gai_pos"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2024")
