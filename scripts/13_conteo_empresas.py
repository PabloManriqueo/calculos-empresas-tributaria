"""Cuántas empresas pagan más, cuántas pagan menos y cuántas no cambian con la sobretasa y el descuento del ICA y el 4x1000
(AG 2024, mil cuantiles de ingresos de la DIAN).

Dentro de cada cuantil todas las empresas tienen ingresos parecidos, así que el ICA y el 4x1000 de cada una son casi iguales
(el del cuantil dividido entre sus empresas). Lo que cambia entre ellas es la renta. Con el modelo de la sobretasa
(scripts/04_sobretasa.py: el 80% de las empresas tiene renta, lognormal con sigma 1,2):
  - no cambia: la que no tiene renta (no paga impuesto, así que no puede usar el descuento);
  - paga más: la que tiene renta de 38.000 UVT o más y la sobretasa (5% de su renta) supera su descuento;
  - paga menos: las demás con renta, que solo reciben el descuento (o reciben más descuento que sobretasa).
El descuento de cada empresa sigue las reglas de la página: 50% del ICA y del 4x1000 menos la deducción que se pierde,
y se reduce donde el impuesto del cuantil es menos del 1% de sus ingresos ordinarios.
No incluye el RUGE (ver scripts/10_supersoc_empresas.py para cuántas empresas cambian de lado con él).
Salida: resultados/conteo_empresas_2024.csv y resumen en pantalla.
"""
import math, os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UVT24 = 47065
T = 38000 * UVT24 / 1e6  # millones de 2024
P, S = 0.80, 1.2
DICA, DGMF = 18.1e6 * 0.85, 14.833e6 * 0.758  # millones
TAM = [("El 50% más pequeño", 1, 500), ("Del 50% al 80%", 501, 800), ("Del 80% al 90%", 801, 900), ("Del 90% al 95%", 901, 950),
       ("Del 95% al 99%", 951, 990), ("Del 99% al 99,9%", 991, 999), ("El 0,1% más grande", 1000, 1000)]
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))


def sobre(n, m, x):
    """Empresas con renta mayor que x, si n*P empresas tienen renta lognormal de media m."""
    if m <= 0 or x <= 0:
        return n * P
    return n * P * Phi((math.log(m / x) - S * S / 2) / S)


def main():
    c = pd.read_csv(f"{ROOT}/datos/cuantiles.csv")
    c = c[c.anio == 2024].copy()
    c["cuantil"] = c.cuantil.astype(float).astype(int)
    iot, cgt = c.ing_ordinarios.sum(), c.costos_gastos.sum()
    filas = []
    for _, r in c.iterrows():
        n = r.n_decl
        if n <= 0:
            continue
        m = max(r.rlg, 0) / (P * n)
        cob = min(1, (r.imp_neto / r.ing_ordinarios) / 0.01) if r.ing_ordinarios > 0 else 0
        ica, gmf = DICA * r.ing_ordinarios / iot / n, DGMF * r.costos_gastos / cgt / n
        d40 = cob * (ica * (0.5 - 0.40) + gmf * (0.5 - 0.20))  # descuento neto de una empresa con sobretasa
        con_renta = n * P if r.rlg > 0 else 0
        sob = sobre(n, m, T) if r.rlg > 0 else 0
        mas = sobre(n, m, max(T, d40 / 0.05)) if r.rlg > 0 else 0
        filas.append(dict(cuantil=r.cuantil, n=n, ing_medio=r.ing_brutos / n, con_renta=con_renta, pagan_sobretasa=sob,
                          pagan_mas=mas, pagan_menos=con_renta - mas, no_cambian=n - con_renta,
                          desc_empresa=d40, renta_media=m))
    f = pd.DataFrame(filas)
    f.to_csv(f"{ROOT}/resultados/conteo_empresas_2024.csv", index=False)
    print(f"Umbral: ${T:,.0f} millones de renta. Declarantes: {f.n.sum():,.0f}")
    print(f"{'Tamaño':22s} {'empresas':>9s} {'sin renta':>9s} {'con renta':>9s} {'sobretasa':>9s} {'pagan más':>9s} {'pagan menos':>11s}")
    for nm, lo, hi in TAM + [("Total", 1, 1000)]:
        z = f[(f.cuantil >= lo) & (f.cuantil <= hi)]
        print(f"{nm:22s} {z.n.sum():9,.0f} {z.no_cambian.sum():9,.0f} {z.con_renta.sum():9,.0f} {z.pagan_sobretasa.sum():9,.0f} "
              f"{z.pagan_mas.sum():9,.0f} {z.pagan_menos.sum():11,.0f}   ingresos {z.ing_medio.min():,.0f}-{z.ing_medio.max():,.0f} M")
    # empresas sobre el umbral que igual pagan menos (descuento > sobretasa)
    print(f"Sobre el umbral pero pagan menos: {(f.pagan_sobretasa - f.pagan_mas).sum():,.0f}")


if __name__ == "__main__":
    main()
