"""Cambio del impuesto de renta por grupo de tamaño (DIAN, AG 2024): siete grupos contados desde la sociedad que más vende
y los tres grupos de la nota (pequeñas, medianas y grandes, las 644 que más venden).

Usa el modelo por cuantiles de scripts/15_quien_pone.py: sobretasa, descuento del ICA y el 4x1000 y RUGE (escenario bajo).
Los grupos se arman con los mil cuantiles de ingresos brutos de la DIAN (unas 643 sociedades cada uno; el cuantil 1 junta a
las que no tienen ingresos).

Salidas (miles de millones de pesos de 2024 y puntos de la renta líquida gravable):
  resultados/grupos_tamano_2024.csv   siete grupos
  resultados/tres_grupos_2024.csv     tres grupos: tasa efectiva hoy y con la reforma, y cambio como % del impuesto
"""
import os, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
m15 = import_module("15_quien_pone")
ROOT = m15.ROOT

# (desde, hasta) en cuantiles; del grupo más grande al más pequeño
GR = [(1000, 1000), (996, 999), (991, 995), (951, 990), (901, 950), (801, 900), (1, 800)]
# rango de ventas de cada grupo (texto de las gráficas de la nota)
VENTAS = ["venden en promedio $3,7 billones", "venden de $138 a $457 mil millones", "venden de $59 a $110 mil millones",
          "venden de $8 a $52 mil millones", "venden de $3 a $8 mil millones", "venden de $1 a $3 mil millones",
          "venden menos de $1 mil millones"]
# los tres grupos de la nota, como índices de GR
TRES = [("Pequeñas (venden menos de $8 mil millones al año)", [4, 5, 6]),
        ("Medianas y grandes (venden de $8 mil millones a $457 mil millones)", [1, 2, 3]),
        ("Las 644 que más venden", [0])]


def es(v, d=0):
    return f"{v:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def cifra(n):
    """Redondeo para nombrar grupos: 644, 3.200, 6.400, 32.000..."""
    if n < 1000:
        return es(n)
    k = 10 ** (len(str(int(n))) - (3 if n >= 1e5 else 2))
    return es(round(n / k) * k)


def grupos():
    d = m15.modelo().sort_values("q", ascending=False)
    d["cum"] = d.n.cumsum()  # sociedades contadas desde la que más vende
    out = []
    for (lo, hi), ventas in zip(GR, VENTAS):
        z = d[(d.q >= lo) & (d.q <= hi)]
        desde, hasta = int(z.cum.min() - z.n.iloc[0] + 1), int(z.cum.max())
        nom = f"Las {cifra(hasta)} más grandes" if desde == 1 else (
            f"Las otras {cifra(z.n.sum())}" if lo == 1 else f"De la {cifra(desde)} a la {cifra(hasta)}")
        mm = lambda c: round(float(z[c].sum()) / 1e6, 4) * 1e3  # millones -> billones con 4 decimales -> miles de millones
        out.append(dict(grupo=nom, ventas=ventas, sociedades=int(z.n.sum()), rlg=mm("rlg"), imp=mm("imp_hoy"),
                        sob=mm("sobretasa"), desc=mm("descuento"), ruge=mm("ruge_bajo")))
    return out


def main():
    G = grupos()
    filas = []
    for g in G:
        net = g["sob"] - g["desc"] - g["ruge"]
        pts = lambda v: round(100 * v / g["rlg"], 1)
        filas.append({"Grupo": g["grupo"], "Ventas al año": g["ventas"], "Sociedades": g["sociedades"],
                      "Sobretasa": round(g["sob"]), "Descuento ICA y 4x1000": -round(g["desc"]), "RUGE": -round(g["ruge"]),
                      "Saldo": round(net), "Puntos sobretasa": pts(g["sob"]), "Puntos descuento": -pts(g["desc"]),
                      "Puntos RUGE": -pts(g["ruge"])})
    pd.DataFrame(filas[::-1]).to_csv(f"{ROOT}/resultados/grupos_tamano_2024.csv", index=False)  # de la más pequeña a la más grande

    filas = []
    for nom, ix in TRES:
        S = {k: sum(G[i][k] for i in ix) for k in ["rlg", "imp", "sob", "desc", "ruge", "sociedades"]}
        net = S["sob"] - S["desc"] - S["ruge"]
        a0, a1 = 100 * S["imp"] / S["rlg"], 100 * (S["imp"] + net) / S["rlg"]
        filas.append({"Grupo": nom, "Tasa hoy (%)": round(a0, 1), "Tasa con la reforma (%)": round(a1, 1), "Sociedades": S["sociedades"],
                      "Cambio (puntos)": round(a1 - a0, 1), "Cambio como % del impuesto": round(100 * net / S["imp"], 1)})
    t = pd.DataFrame(filas)
    t.to_csv(f"{ROOT}/resultados/tres_grupos_2024.csv", index=False)
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
