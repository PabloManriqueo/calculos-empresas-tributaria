"""Quién pone la plata: por grupo de tamaño, lo que pagan hoy y con la ponencia (renta + SENA, ICBF y salud),
y de cada $100 de cobros y de alivios cuánto le toca a cada grupo.

Usa el mismo modelo de la página (datos/q_modelo.json, el arreglo Q de la página: mil cuantiles de ingresos, AG 2024, millones)
para la sobretasa, el descuento del ICA y el 4x1000 y el RUGE en cada escenario, y resultados/parafiscales_cuantiles_2024.csv
(scripts/14_parafiscales.py) para el cambio de parafiscales del art. 26.
Salida: resultados/quien_pone_2024.csv y resultados/quien_pone_2024.json (para la página).
"""
import re, json, os
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DICA, DGMF, DAP = 18.1e6 * 0.85, 14.833e6 * 0.758, 0.75
PSB = [[0, 0.018, 0.058, 0.117], [130100, 0.016, 0.049, 0.139], [191600, 0.051, 0.127, 0.230], [500000, 0.133, 0.300, 0.446],
       [1e6, 0.091, 0.460, 0.612], [3e6, 0.172, 0.471, 0.638]]
ESC = {"bajo": "neta", "medio": "bruta", "alto": "doble", "techo": "techo"}
G = [("El 50% más pequeño", 1, 500), ("Del 50% al 80%", 501, 800), ("Del 80% al 90%", 801, 900), ("Del 90% al 95%", 901, 950),
     ("Del 95% al 99%", 951, 990), ("Del 99% al 99,9%", 991, 999), ("El 0,1% más grande", 1000, 1000)]


def fr(im, r):
    if r == "techo":
        return 1
    b = PSB[0]
    for x in PSB:
        if im >= x[0]:
            b = x
    return b[{"neta": 1, "bruta": 2, "doble": 3}[r]]


def modelo():
    Q = json.load(open(f"{ROOT}/datos/q_modelo.json"))  # arreglo Q de la página detallada (mil cuantiles, AG 2024)
    K = ["q", "n", "im", "rlg", "imp", "tir", "sob", "elt", "elp", "io", "cg"]
    Q = [dict(zip(K, r)) for r in Q]
    IOT, CGT = sum(x["io"] for x in Q), sum(x["cg"] for x in Q)
    filas = []
    for x in Q:
        d, a, b = x["rlg"], x["imp"], x["imp"] + x["sob"]
        t1 = min(0.40, 0.35 + x["sob"] / max(d, 1e-9))
        cob = min(1, (x["imp"] / x["io"]) / 0.01) if x["io"] > 0 else 0
        sI, sG = x["io"] / IOT, x["cg"] / CGT
        dk = lambda k: DAP * cob * (DICA * sI * (0.5 - k) + DGMF * sG * (0.5 - 0.5 * k))
        g = b - min(b, dk(t1))
        f = dict(q=x["q"], n=x["n"], rlg=d, imp_hoy=a, sobretasa=b - a, descuento=b - g)
        for nm, r in ESC.items():
            e = x["elt"] * fr(x["im"], r)
            c = max(0, b - e * (x["tir"] + x["sob"] - 0.2 * d))
            h = c - min(c, (1 - e) * dk(t1) + e * dk(0.2))
            f[f"ruge_{nm}"] = g - h
        filas.append(f)
    return pd.DataFrame(filas)


def main():
    m = modelo()
    p = pd.read_csv(f"{ROOT}/resultados/parafiscales_cuantiles_2024.csv")[["q", "para_hoy", "para_bruto", "para_neto", "neto_art27"]]
    m = m.merge(p, on="q", how="left").fillna(0)
    m["grupo"] = ""
    for nm, lo, hi in G:
        m.loc[m.q.between(lo, hi), "grupo"] = nm
    cols = ["n", "rlg", "imp_hoy", "para_hoy", "sobretasa", "para_neto", "neto_art27", "descuento"] + [f"ruge_{k}" for k in ESC]
    g = m.groupby("grupo", sort=False)[cols].sum().reindex([x[0] for x in G])
    tot = g.sum()
    out = {"grupos": [], "total": {}}
    print("Billones de pesos (AG 2024)")
    print(f"{'grupo':20s} {'empresas':>8s} {'renta hoy':>9s} {'parafis hoy':>11s} {'sobretasa':>9s} {'parafis +':>9s} {'descuento':>9s} {'RUGE med':>8s}")
    for nm, r in list(g.iterrows()) + [("Total", tot)]:
        print(f"{nm:20s} {r.n:8,.0f} {r.imp_hoy/1e6:9.2f} {r.para_hoy/1e6:11.2f} {r.sobretasa/1e6:9.2f} {r.para_neto/1e6:9.2f} "
              f"{r.descuento/1e6:9.2f} {r.ruge_medio/1e6:8.2f}")
    cobro = g.sobretasa + g.para_neto
    alivio_med = g.descuento + g.ruge_medio
    print("\nDe cada $100 ...")
    print(f"{'grupo':20s} {'cobros':>7s} {'sobret.':>7s} {'parafis':>7s} {'alivios':>7s} {'renta hoy':>9s} {'empresas':>8s}")
    for nm in g.index:
        print(f"{nm:20s} {100*cobro[nm]/cobro.sum():7.1f} {100*g.sobretasa[nm]/g.sobretasa.sum():7.1f} "
              f"{100*g.para_neto[nm]/g.para_neto.sum():7.1f} {100*alivio_med[nm]/alivio_med.sum():7.1f} "
              f"{100*g.imp_hoy[nm]/g.imp_hoy.sum():9.1f} {100*g.n[nm]/g.n.sum():8.1f}")
    print("\nTasa total (renta + SENA, ICBF y salud) / renta líquida gravable, %")
    for nm, r in list(g.iterrows()) + [("Total", tot)]:
        hoy = r.imp_hoy + r.para_hoy
        base = hoy + r.sobretasa + r.para_neto - r.descuento
        tx = {k: base - r[f"ruge_{k}"] for k in ESC}
        print(f"{nm:20s} hoy {100*hoy/r.rlg:5.1f} sinRUGE {100*base/r.rlg:5.1f} " + " ".join(f"{k} {100*v/r.rlg:5.1f}" for k, v in tx.items()))
    print("\nSaldo para el total de empresas (billones): cobros", round((tot.sobretasa + tot.para_neto) / 1e6, 2),
          "| alivios sin RUGE", round(tot.descuento / 1e6, 2), "| " +
          " ".join(f"{k}: {(tot.sobretasa + tot.para_neto - tot.descuento - tot[f'ruge_{k}'])/1e6:+.2f}" for k in ESC))
    g.reset_index().to_csv(f"{ROOT}/resultados/quien_pone_2024.csv", index=False)
    r2 = lambda v: round(float(v) / 1e6, 3)
    js = [dict(g=nm, n=int(r.n), rlg=r2(r.rlg), imp=r2(r.imp_hoy), ph=r2(r.para_hoy), s=r2(r.sobretasa), p=r2(r.para_neto),
               p27=r2(r.neto_art27), d=r2(r.descuento), **{k[0]: r2(r[f"ruge_{k}"]) for k in ESC}) for nm, r in g.iterrows()]
    json.dump(js, open(f"{ROOT}/resultados/quien_pone_2024.json", "w", encoding="utf-8"), ensure_ascii=False)


if __name__ == "__main__":
    main()
