"""Corre todos los cálculos en orden, desde los datos crudos hasta el Excel, y al final verifica las cifras clave.

Uso:   python correr_todo.py            (todo, unos 5 minutos)
       python correr_todo.py --desde 14  (desde el paso que empieza con ese número, si ya corrió lo anterior)

Cada paso lee lo que dejaron los anteriores. La salida de cada script se guarda en logs/<script>.txt.
"""
import os, subprocess, sys, time

ROOT = os.path.dirname(os.path.abspath(__file__))

# (script, argumentos, qué hace). El orden importa: cada paso usa lo que escribieron los anteriores.
PASOS = [
    ("scripts/02_consolidar.py", [], "DIAN: consolida las declaraciones de renta por actividad y por cuantil (datos/)"),
    ("scripts/02b_nomina_cuantiles.py", [], "DIAN: nómina y parafiscales por cuantil"),
    ("scripts/03_evolucion.py", [], "evolución del impuesto 2012-2025"),
    ("scripts/04_sobretasa.py", [], "sobretasa de 5 puntos: modelo lognormal por cuantil y por actividad"),
    ("scripts/05_datos_artefacto.py", [], "tasas por subsector (AG 2025)"),
    ("scripts/06_ruge.py", [], "RUGE por cuantil de ingresos"),
    ("scripts/06b_q_modelo.py", [], "base del modelo por cuantiles (datos/q_modelo.json)"),
    ("scripts/07_ganadores.py", [], "ganadores y perdedores por sector"),
    ("scripts/08_gmf.py", [], "4x1000: lo que pagan las sociedades, por sector y tamaño (insumos/gmf/)"),
    ("scripts/09_ica.py", [], "ICA: reparto por sector con la estructura de Bogotá (insumos/ica/)"),
    ("insumos/supersoc/procesa_supersoc.py", ["2024"], "Supersociedades: una fila por empresa (insumos/supersoc/)"),
    ("scripts/11_ruge_inversion.py", [], "RUGE con la inversión en activos fijos de cada empresa"),
    ("scripts/10_supersoc_empresas.py", [], "cambio del impuesto empresa por empresa, por sector y tamaño"),
    ("scripts/12_ejemplos_empresas.py", [], "ejemplos con empresas conocidas"),
    ("scripts/13_conteo_empresas.py", [], "cuántas empresas pagan más y cuántas menos"),
    ("scripts/14_parafiscales.py", [], "parafiscales (art. 26) con la GEIH 2025"),
    ("scripts/15_quien_pone.py", [], "quién pone la plata, por grupo de tamaño"),
    ("scripts/15b_grupos_tamano.py", [], "cambio del impuesto por grupo de tamaño"),
    ("scripts/17_cacaos.py", [], "grupos empresariales y las empresas más grandes"),
    ("scripts/18_sectores.py", [], "resumen por sector"),
    ("scripts/21_excel.py", [], "Excel con todos los cálculos (resultados/calculos_renta_empresas.xlsx)"),
]


def main():
    desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else None
    pasos = PASOS
    if desde:
        i = next(i for i, p in enumerate(PASOS) if os.path.basename(p[0]).startswith(desde))
        pasos = PASOS[i:]
    os.makedirs(f"{ROOT}/logs", exist_ok=True)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    t0 = time.time()
    for script, args, que in pasos:
        t = time.time()
        print(f"-> {script}: {que}", flush=True)
        r = subprocess.run([sys.executable, script, *args], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        log = f"{ROOT}/logs/{os.path.basename(script)}.txt"
        open(log, "w", encoding="utf-8").write(r.stdout + r.stderr)
        if r.returncode != 0:
            print(r.stdout[-2000:], r.stderr[-4000:])
            sys.exit(f"Falló {script} (ver {log})")
        print(f"   listo en {time.time() - t:.0f} s", flush=True)
    print(f"Todo listo en {(time.time() - t0) / 60:.1f} minutos. Ahora se verifican las cifras clave:\n", flush=True)
    sys.exit(subprocess.run([sys.executable, "verificar.py"], cwd=ROOT, env=env).returncode)


if __name__ == "__main__":
    main()
