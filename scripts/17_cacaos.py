"""Las empresas de los empresarios que se reunieron con el presidente (diciembre de 2026) y las más grandes del país:
cuánto les cambia el impuesto de renta con la ponencia (sobretasa, descuento del ICA y el 4x1000, RUGE en el escenario
medio) y, aparte, los parafiscales del art. 26.

Fuente: estados financieros 2024 de Supersociedades, con las mismas reglas de scripts/12_ejemplos_empresas.py.
Los parafiscales de cada empresa no se pueden medir (no se sabe cuánto gana cada trabajador): se imputan con la
proporción de los ingresos que pagarían las empresas de su tamaño en la DIAN (resultados/parafiscales_cuantiles_2024.csv).

Bancos, aseguradoras, fintech y emisores de valores no reportan a Supersociedades: Grupo Aval y sus bancos, Bancolombia,
Davivienda y Seguros Bolívar, Banco GNB Sudameris, Nu Colombia, Grupo Nutresa (matriz), Colombina S.A., Caracol TV,
RCN TV, Promigas y las concesiones viales de Corficolombiana no están.

"Las más grandes": sociedades de Supersociedades con ingresos de $600 mil millones o más, que es más o menos donde
empieza el grupo de las 644 empresas con más ingresos de la DIAN (el resto de ese grupo son bancos, aseguradoras y emisores).
Salida: resultados/cacaos_2024.json (miles de millones de pesos de 2024).
"""
import json, math, os, sys
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from importlib import import_module
s12 = import_module("12_ejemplos_empresas")
ROOT = s12.ROOT
MEGA = 600e6  # miles de pesos

# nit -> (empresa, empresario o grupo). Empresas que reportan a Supersociedades.
CACAOS = {
    # Jaime y Gabriel Gilinski (Grupo Gilinski): filiales de Nutresa y Semana
    890304130: ("Alimentos Cárnicos (Zenú, Rica, Pietrán)", "Gilinski"), 811036030: ("Compañía Nacional de Chocolates", "Gilinski"),
    890903532: ("Colcafé", "Gilinski"), 900341086: ("Comercial Nutresa", "Gilinski"), 811025289: ("Novaventa", "Gilinski"),
    811014994: ("Galletas Noel", "Gilinski"), 860008448: ("Meals de Colombia (Crem Helado)", "Gilinski"),
    860017055: ("Productos Alimenticios Doria", "Gilinski"), 811035741: ("Industria de Alimentos Zenú", "Gilinski"),
    860509265: ("Publicaciones Semana", "Gilinski"),
    # Alejandro Santo Domingo (Valorem)
    900276962: ("D1 (tiendas)", "Santo Domingo (Valorem)"), 890900076: ("Cine Colombia", "Santo Domingo (Valorem)"),
    860007590: ("Comunican (El Espectador)", "Santo Domingo (Valorem)"),
    # Luis Carlos Sarmiento (Grupo Aval y Corficolombiana)
    860001022: ("Casa Editorial El Tiempo", "Sarmiento (Grupo Aval)"), 890304099: ("Hoteles Estelar", "Sarmiento (Grupo Aval)"),
    890704021: ("Organización Pajonales", "Sarmiento (Grupo Aval)"), 900192242: ("Estudios y Proyectos del Sol (Episol)", "Sarmiento (Grupo Aval)"),
    # Miguel Cortés Kotal (Grupo Bolívar)
    860037900: ("Constructora Bolívar Cali", "Grupo Bolívar"), 860513493: ("Constructora Bolívar Bogotá", "Grupo Bolívar"),
    # Juan Carlos Mora (Bancolombia)
    811011779: ("Renting Colombia", "Bancolombia"),
    # Fuad Char (Olímpica)
    890107487: ("Supertiendas y Droguerías Olímpica", "Char (Olímpica)"), 890103197: ("Organización Radial Olímpica", "Char (Olímpica)"),
    # César Caicedo (Colombina)
    890301163: ("Distribuidora Colombina", "Caicedo (Colombina)"), 817000705: ("Colombina del Cauca", "Caicedo (Colombina)"),
    # Christian Daes (Tecnoglass)
    890112475: ("C.I. Energía Solar (ES Windows)", "Daes (Tecnoglass)"), 800229035: ("Tecnoglass S.A.S.", "Daes (Tecnoglass)"),
    # Organización Ardila Lülle
    860001697: ("Gaseosas Lux", "Ardila Lülle"), 890903939: ("Postobón", "Ardila Lülle"), 891300238: ("Ingenio Providencia", "Ardila Lülle"),
    891300237: ("Ingenio del Cauca", "Ardila Lülle"), 900785905: ("Central Cervecera de Colombia (con CCU)", "Ardila Lülle"),
    860052634: ("Distribuidora Los Coches", "Ardila Lülle"), 891300959: ("Sucroal", "Ardila Lülle"),
    860005265: ("Gaseosas Colombianas", "Ardila Lülle"), 900541359: ("Win Sports", "Ardila Lülle"),
    890903910: ("RCN Radio (Radio Cadena Nacional)", "Ardila Lülle"),
}
SIN_DATOS = {
    "Gilinski": "Banco GNB Sudameris y Grupo Nutresa (matriz)",
    "Santo Domingo (Valorem)": "Caracol Televisión",
    "Sarmiento (Grupo Aval)": "Grupo Aval, sus bancos, Corficolombiana, Promigas y las concesiones viales",
    "Grupo Bolívar": "Davivienda y Seguros Bolívar",
    "Bancolombia": "Bancolombia y Nequi",
    "Caicedo (Colombina)": "Colombina S.A. (matriz, emisora)",
    "Vélez (Nubank)": "Nu Colombia",
    "Ardila Lülle": "RCN Televisión",
}


def parafiscales():
    """Proporción de los ingresos que pagarían en parafiscales (hoy y nuevos netos), por cuantil de la DIAN."""
    Q = json.load(open(f"{ROOT}/datos/q_modelo.json"))
    q = pd.DataFrame([[r[0], r[1], r[2]] for r in Q], columns=["q", "n", "im"])
    p = pd.read_csv(f"{ROOT}/resultados/parafiscales_cuantiles_2024.csv")[["q", "para_hoy", "para_neto", "para_bruto"]]
    q = q.merge(p, on="q")
    q = q[q.im > 0]
    for c in ["para_hoy", "para_neto", "para_bruto"]:
        q[c] = q[c] / (q.im * q.n)
    return q


def main():
    e = s12.carga()
    e = e[e.nit.isin(CACAOS.keys()) | (e.ingresos >= MEGA)].copy()
    s12.EJ.update({k: (v[0], v[1], "") for k, v in CACAOS.items()})
    F = s12.calcula(e)
    pq = parafiscales()
    nits = list(e.reset_index(drop=True).nit)
    out = []
    for nit, f in zip(nits, F):
        ing = f["ing"] * 1000  # millones
        j = (pq.im.apply(math.log) - math.log(max(ing, 1))).abs().idxmin()
        ph = float(pq.loc[j, "para_hoy"]) * ing / 1000
        pn = float(pq.loc[j, "para_neto" if f["gai"] > 0 else "para_bruto"]) * ing / 1000
        out.append(dict(nit=int(nit), n=str(f["n"]).title() if nit not in CACAOS else f["n"], who=CACAOS.get(nit, ("", ""))[1],
                        sec=f["sector"], ing=f["ing"], gai=f["gai"], hoy=f["hoy"], ph=round(ph, 1), s=f["sob"], d=-f["desc"],
                        r=-(f["ruge"].get("neta", 0) or 0), p=round(pn, 1), mega=bool(f["ing"] * 1e6 >= MEGA)))
    json.dump(dict(firmas=out, sin_datos=SIN_DATOS), open(f"{ROOT}/resultados/cacaos_2024.json", "w", encoding="utf-8"), ensure_ascii=False)

    df = pd.DataFrame(out)
    df["net_r"] = df.s - df.d - df.r
    df["net_p"] = df.net_r + df.p
    c = df[df.who != ""]
    print("EMPRESAS DE LOS EMPRESARIOS (miles de millones al año)")
    print(c.sort_values("net_r")[["n", "who", "ing", "gai", "s", "d", "r", "p", "net_r", "net_p"]].to_string(index=False))
    for k in ["net_r", "net_p"]:
        print(k, "pagan más:", int((c[k] > 0.5).sum()), "pagan menos:", int((c[k] < -0.5).sum()), "igual:", int((c[k].abs() <= 0.5).sum()))
    m = df[df.mega]
    print(f"\nMEGA ({len(m)} sociedades con ingresos >= $600 mil millones)")
    for k in ["net_r", "net_p"]:
        alivio = -m[m[k] < 0][k].sum()
        dc = -m[(m[k] < 0) & (m.who != "")][k].sum()
        top20 = m.sort_values(k).head(20)
        print(k, f"pagan menos {int((m[k] < -0.5).sum())}, más {int((m[k] > 0.5).sum())}; alivio total {alivio:.0f} mil M, de los empresarios {dc:.0f} ({100 * dc / alivio:.1f}%)",
              "| en las 20 más beneficiadas:", int((top20.who != "").sum()), list(top20[top20.who != ""].n))
        print("  20 más beneficiadas:", [(r.n[:28], round(r[k])) for _, r in top20.iterrows()])


if __name__ == "__main__":
    main()
