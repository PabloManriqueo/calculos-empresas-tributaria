"""Cuánto les cuesta a las empresas el cambio de parafiscales del art. 26 de la ponencia (nuevo art. 114-1 ET).

Hoy: las sociedades declarantes no pagan SENA (2%), ICBF (3%) ni salud (8,5%) por los trabajadores que ganan menos de
10 salarios mínimos; por los que ganan 10 o más pagan el 13,5% de todo el salario.
Con la ponencia (desde 2027): no pagan por los que ganan hasta 3 salarios mínimos; por los que ganan más pagan sobre el
exceso de 3 salarios mínimos: salud 15%, ICBF 6% y SENA 4% (25% en total; la salud con el tope de 25 salarios mínimos).

1. GEIH 2025 (12 meses): asalariados privados que cotizan a pensión. Para cada tamaño de empresa (P3069) se calcula el
   costo de hoy y el de la ponencia como porcentaje de la nómina.
2. DIAN, AG 2024, mil cuantiles de ingresos: nómina de cada cuantil. El tamaño de la empresa típica del cuantil se
   aproxima con su nómina por empresa dividida entre el costo anual de un trabajador formal.
3. El costo adicional del cuantil = nómina × (tasa de la ponencia − tasa de hoy) de su tamaño. El neto descuenta lo que
   la empresa se ahorra en renta al deducir el pago (35% si el cuantil tiene renta, sobre el 80% de sus empresas).
Salida: resultados/parafiscales_cuantiles_2024.csv
"""
import glob, os
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# carpeta con los archivos mensuales de la GEIH del DANE (<Mes>_2025/Ocupados.CSV); solo hace falta si no está el extracto
GEIH = os.environ.get("GEIH_DIR", "C:/migracion-entrada/py/geih/output")
EXTRACTO = f"{ROOT}/insumos/geih/geih_2025_asalariados.csv.gz"
SM25 = 1_423_500
TAMS = {1: "1", 2: "2-3", 3: "4-5", 4: "6-10", 5: "11-19", 6: "20-30", 7: "31-50", 8: "51-100", 9: "101-200", 10: "201+"}
LIM = [1, 3, 5, 10, 19, 30, 50, 100, 200]  # límite superior de trabajadores de cada categoría (la 10 no tiene)
BASE_NOM = 0.88  # parte de la nómina contable que es base de aportes (salario sin prestaciones)


def costos(m):
    """Costo mensual a cargo del empleador, en salarios mínimos, de un trabajador que gana m salarios mínimos."""
    b = np.where(m >= 13, 0.7 * m, m)  # salario integral: la base es el 70%
    hoy = np.where(m >= 10, 0.085 * np.minimum(b, 25) + 0.05 * b, 0.0)
    exc = np.maximum(b - 3, 0)
    nuevo = np.where(m > 3, 0.15 * np.maximum(np.minimum(b, 25) - 3, 0) + 0.10 * exc, 0.0)
    # variante: el parágrafo 4 del art. 27 (art. 204 Ley 100) cobra 4% de salud por quienes ganan entre 2 y 3 salarios
    # mínimos, lo que choca con el art. 26 (exonera hasta 3). Si se aplica, se suma ese 4%.
    art27 = np.where((m > 2) & (m <= 3), 0.04 * b, 0.0)
    return b, hoy, nuevo, art27


def geih_base():
    """Asalariados privados que cotizan a pensión (GEIH 2025) y número de meses. Lee el extracto del proyecto
    (insumos/geih/); si no está, lo arma desde los archivos mensuales del DANE (carpeta GEIH) y lo guarda."""
    if os.path.exists(EXTRACTO):
        d = pd.read_csv(EXTRACTO)
        return d, d.mes.nunique()
    fs = sorted(glob.glob(f"{GEIH}/*_2025/Ocupados.*"))
    if not fs:
        raise SystemExit(f"No está {EXTRACTO} ni los archivos de la GEIH 2025 en {GEIH} (variable GEIH_DIR)")
    out = []
    for f in fs:
        d = pd.read_csv(f, sep=";", usecols=["FEX_C18", "P6430", "P6500", "P6920", "P3069", "RAMA2D_R4"], encoding="latin-1", low_memory=False)
        d = d.apply(pd.to_numeric, errors="coerce")
        d = d[(d.P6430 == 1) & (d.P6920 == 1) & (d.P6500 > 0) & d.P3069.between(1, 10)].copy()
        d["mes"] = os.path.basename(os.path.dirname(f))
        out.append(d)
    d = pd.concat(out)
    os.makedirs(os.path.dirname(EXTRACTO), exist_ok=True)
    d.to_csv(EXTRACTO, index=False)
    return d, len(fs)


def geih():
    d, n = geih_base()
    d = d.copy()
    d["w"] = d.FEX_C18 / n
    d["m"] = d.P6500 / SM25
    d["b"], d["hoy"], d["nuevo"], d["art27"] = costos(d.m.values)
    return d, n


def main():
    d, nmes = geih()
    w = d.w
    t = d.assign(wm=w * d.m, wb=w * d.b, wh=w * d.hoy, wn=w * d.nuevo, wa=w * d.art27, w3=w * (d.m > 3), w10=w * (d.m >= 10)) \
        .groupby("P3069")[["w", "wm", "wb", "wh", "wn", "wa", "w3", "w10"]].sum()
    t["tam"] = t.index.map(TAMS)
    t["tasa_hoy"] = t.wh / t.wb
    t["tasa_nueva"] = t.wn / t.wb
    t["tasa_art27"] = t.wa / t.wb
    t["sal_medio"] = t.wm / t.w * SM25
    t["pct_mas3"] = t.w3 / t.w
    print(f"GEIH 2025 ({nmes} meses): {w.sum():,.0f} asalariados privados que cotizan")
    print(t[["tam", "w", "sal_medio", "pct_mas3", "tasa_hoy", "tasa_nueva", "tasa_art27"]].round(4).to_string())
    tot = (w * (d.nuevo - d.hoy)).sum() * SM25 * 12 / 1e12
    print(f"Costo adicional bruto, todos los empleadores privados, a salarios de 2025: ${tot:,.1f} billones al año")
    tasa_tot = (w * (d.nuevo - d.hoy)).sum() / (w * d.b).sum()
    print(f"Como % de la base salarial: hoy {(w*d.hoy).sum()/(w*d.b).sum():.2%}, ponencia {(w*d.nuevo).sum()/(w*d.b).sum():.2%}")

    # costo anual por trabajador (nómina contable) para ubicar a cada cuantil en un tamaño
    costo_trab = (w * d.m).sum() / w.sum() * SM25 * 12 / BASE_NOM / 1e6  # millones de 2025
    costo_trab *= 0.95  # aprox. a pesos de 2024
    q = pd.read_csv(f"{ROOT}/datos/nomina_cuantiles_2024.csv")
    c = pd.read_csv(f"{ROOT}/datos/cuantiles.csv")
    c = c[c.anio == 2024][["cuantil", "rlg", "imp_neto"]].rename(columns={"cuantil": "q"})
    c["q"] = c.q.astype(float).astype(int)
    q = q.merge(c, on="q", how="left")
    q["trab_firma"] = q.nom / q.n / costo_trab
    q["cat"] = 1 + np.searchsorted(LIM, q.trab_firma.values, side="left")
    q["cat"] = q.cat.clip(1, 10)
    q = q.merge(t[["tasa_hoy", "tasa_nueva", "tasa_art27"]], left_on="cat", right_index=True)
    q["base"] = q.nom * BASE_NOM
    q["para_hoy"] = q.base * q.tasa_hoy
    q["para_nuevo"] = q.base * q.tasa_nueva
    q["para_bruto"] = q.para_nuevo - q.para_hoy
    q["para_art27"] = q.base * q.tasa_art27
    q["ahorro_renta"] = np.where(q.rlg > 0, 0.35 * 0.80, 0.0) * q.para_bruto
    q["para_neto"] = q.para_bruto - q.ahorro_renta
    q["neto_art27"] = q.para_art27 * (1 - np.where(q.rlg > 0, 0.35 * 0.80, 0.0))
    q = q.sort_values("q")
    q.to_csv(f"{ROOT}/resultados/parafiscales_cuantiles_2024.csv", index=False)
    print(f"Costo anual por trabajador usado: ${costo_trab:,.1f} millones")
    print(f"Declarantes PJ (AG 2024): bruto ${q.para_bruto.sum()/1e6:,.2f} bn, neto de renta ${q.para_neto.sum()/1e6:,.2f} bn; variante art. 27 suma bruto ${q.para_art27.sum()/1e6:,.2f} bn, neto ${q.neto_art27.sum()/1e6:,.2f} bn")
    q["g"] = pd.cut(q.q, [0, 500, 800, 900, 950, 990, 999, 1000])
    print(q.groupby("g", observed=True).agg(trab=("trab_firma", "median"), bruto=("para_bruto", "sum"), neto=("para_neto", "sum"),
                                            nom=("nom", "sum")).assign(bruto=lambda x: x.bruto / 1e6, neto=lambda x: x.neto / 1e6,
                                                                       pct_nom=lambda x: x.bruto * 1e6 / x.nom).round(3))


if __name__ == "__main__":
    main()
