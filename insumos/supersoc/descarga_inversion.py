"""Descarga de la inversión en activos fijos por empresa (Supersociedades, datos.gov.co), para el RUGE.

Uso:  python -I descarga_inversion.py 2024
Salida: raw/flujo_<anio>.csv (flujo de efectivo, 'Periodo Actual') y raw/esf_ppe_<anio>.csv (balance, ambos periodos)

Fuentes:
  ctcp-462n  Estados Financieros NIIF - Estado de Flujo de Efectivo (miles de pesos)
  pfdp-zks5  Estados Financieros NIIF - Estado de Situación Financiera (miles de pesos)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from descarga_supersoc import fetch_csv, write, RAW  # noqa: E402

FLUJO_LIKE = [
    "(-) Compras de propiedades, planta y equipo",
    "(-) Compras de activos intangibles",
    "(+) Importes procedentes de la venta de propiedades, planta y equipo",
    "( + ) Ajustes por gastos de depreciaci%n y amortizaci%n",
]
ESF_LIKE = ["Propiedades, planta y equipo", "Total de activos"]


def main(anio):
    fc = f"fecha_corte='{anio}-12-31T00:00:00.000'"
    likes = " OR ".join(f"concepto LIKE '{c}'" for c in FLUJO_LIKE)
    fl = fetch_csv("ctcp-462n", "codigo_instancia,nit,punto_entrada,concepto,valor",
                   f"{fc} AND periodo='Periodo Actual' AND ({likes})", "codigo_instancia,concepto")
    write(fl, RAW / f"flujo_{anio}.csv")
    likes = " OR ".join(f"concepto='{c}'" for c in ESF_LIKE)
    es = fetch_csv("pfdp-zks5", "codigo_instancia,nit,punto_entrada,concepto,periodo,valor",
                   f"{fc} AND ({likes})", "codigo_instancia,concepto,periodo")
    write(es, RAW / f"esf_ppe_{anio}.csv")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2024")
