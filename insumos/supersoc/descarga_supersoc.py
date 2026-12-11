"""Descarga (datos.gov.co / Socrata) del Estado de Resultado Integral NIIF y del CIIU
(Caratula) que publica Supersociedades, para un año de corte.

Uso:  python -I descarga_supersoc.py 2024
Salida: raw/eri_<anio>.csv y raw/ciiu_<anio>.csv  (formato largo, solo 'Periodo Actual')

Fuentes:
  prwj-nzxa  Estados Financieros NIIF - Estado de Resultado Integral (miles de pesos)
  6hqw-m3dm  Estados Financieros NIIF - Caratula
"""
import csv
import io
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.datos.gov.co/resource"
UA = {"User-Agent": "generic-research-client"}
RAW = Path(__file__).resolve().parent / "raw"
PAGE = 50000

# Conceptos del ERI (el texto en datos.gov.co trae tildes dañadas, por eso LIKE con comodin)
ERI_LIKE = [
    "Ingresos de actividades ordinarias",
    "Ganancia (p%rdida), antes de impuestos",
    "Ingreso (gasto) por impuestos",
    "Ganancia (p%rdida)",
    "Gastos de administraci%n",
    "Gastos de ventas",
    "Costos de distribuci%n",
    "Otros gastos",
    "Costos financieros",
    "Costo de ventas",
    "Ganancia (p%rdida) por actividades de operaci%n",
]


def fetch_csv(dataset, select, where, order):
    rows, offset = [], 0
    while True:
        q = urllib.parse.urlencode({
            "$select": select, "$where": where, "$order": order,
            "$limit": PAGE, "$offset": offset,
        })
        url = f"{BASE}/{dataset}.csv?{q}"
        for intento in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                    txt = r.read().decode("utf-8")
                break
            except Exception as e:  # reintento simple
                print("  reintento", intento, e)
                time.sleep(5)
        else:
            raise RuntimeError("fallo descarga")
        part = list(csv.DictReader(io.StringIO(txt)))
        rows.extend(part)
        print(f"  {dataset} offset={offset} filas={len(part)}")
        if len(part) < PAGE:
            return rows
        offset += PAGE


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print("escrito", path, len(rows), "filas", path.stat().st_size // 1024, "KB")


def esf(anio):
    """Partidas de impuestos del Estado de Situacion Financiera (pfdp-zks5), ambos periodos,
    para aproximar el impuesto diferido (variacion de activos/pasivos por impuestos diferidos)."""
    fc = f"fecha_corte='{anio}-12-31T00:00:00.000'"
    rows = fetch_csv(
        "pfdp-zks5",
        "codigo_instancia,nit,punto_entrada,concepto,periodo,valor",
        f"{fc} AND (concepto LIKE '%impuestos diferidos%' OR concepto LIKE '%impuestos corrientes%')",
        "codigo_instancia,concepto,periodo",
    )
    write(rows, RAW / f"esf_imp_{anio}.csv")


def main(anio):
    fc = f"fecha_corte='{anio}-12-31T00:00:00.000'"
    likes = " OR ".join(f"concepto LIKE '{c}'" for c in ERI_LIKE)
    eri = fetch_csv(
        "prwj-nzxa",
        "codigo_instancia,nit,numero_radicado,punto_entrada,concepto,valor",
        f"{fc} AND periodo='Periodo Actual' AND ({likes})",
        "codigo_instancia,concepto",
    )
    write(eri, RAW / f"eri_{anio}.csv")
    car = fetch_csv(
        "6hqw-m3dm",
        "codigo_instancia,nit,numero_radicado,punto_entrada,concepto,valor",
        f"{fc} AND concepto LIKE '%(CIIU)%'",
        "codigo_instancia",
    )
    write(car, RAW / f"ciiu_{anio}.csv")


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "2024"
    if len(sys.argv) > 2 and sys.argv[2] == "esf":
        esf(a)
    else:
        main(a)
