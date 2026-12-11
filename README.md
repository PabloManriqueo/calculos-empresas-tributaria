# Renta de las sociedades con la ponencia de la Ley de Rescate

Este repositorio calcula cuánto cambia el impuesto de renta de las sociedades en Colombia con tres medidas del informe de ponencia del 2 de diciembre de 2026. Lo hace para todo el país, por tamaño, por sector y empresa por empresa.

Las tres medidas son:

1. **Sobretasa de 5 puntos** (art. 75, parágrafo 8 del art. 240 del Estatuto Tributario). La pagan las sociedades con renta líquida gravable de 38.000 UVT o más, en los años gravables 2027 a 2030. Se cobra sobre toda la renta, no solo sobre lo que pasa del umbral. No la pagan las de carbón y petróleo ni las financieras que ya tienen su propia sobretasa.
2. **Descuento del 50% del ICA y del 4x1000** (art. 74, art. 115 del E.T.). Quien toma el descuento pierde la deducción de esos impuestos.
3. **RUGE** (arts. 917 a 922). La renta de un proyecto de inversión nueva paga 20%.

Hecho por La Silla Vacía para la nota sobre la tributaria. Todo sale de datos públicos de la DIAN, Supersociedades, la Secretaría de Hacienda de Bogotá y el DANE.

## Cómo correrlo

Necesita Python 3.12 o más nuevo. Se probó con Python 3.14.7 en Windows.

```bash
git clone <url de este repositorio>
cd <carpeta del repositorio>
pip install -r requirements.txt
python correr_todo.py
```

Tarda menos de 2 minutos. No hay que descargar nada más: los datos crudos vienen en el repositorio.

`correr_todo.py` corre los 21 pasos en orden y deja la salida de cada uno en `logs/`. Al final llama a `verificar.py`, que compara 16 cifras clave con las del cálculo original y termina en **TODO CUADRA**.

Como prueba más estricta, después de correr todo `git status` no debe mostrar ningún archivo cambiado. Los scripts reescriben `datos/`, `resultados/` e `insumos/`, y si salen iguales byte por byte, git no ve diferencias. Así se probó este repositorio: se clonó en una carpeta limpia, se borraron todos los archivos generados y se volvieron a generar.

## El Excel

`python correr_todo.py` deja el archivo **`resultados/calculos_renta_empresas.xlsx`**, con estas hojas:

| Hoja | Qué tiene |
|---|---|
| Léame | Qué mide el cálculo, supuestos y límites. |
| Resumen | Los totales del país, los grupos de tamaño, cuántas empresas pagan más o menos y los escenarios de la sobretasa. |
| Supuestos | Tarifas, umbral, escenario del RUGE y tasas de ICA y 4x1000 por sector. **Las celdas amarillas se pueden cambiar.** |
| Empresas | Las 29.348 sociedades de Supersociedades (estados financieros de 2024), una por fila, **con fórmulas** que leen la hoja Supuestos. Si se cambia un supuesto, se recalculan todas. |
| Por tamaño (DIAN) | Las 643.330 sociedades que declaran renta, en mil grupos por ingresos (AG 2024). |
| Por sector | Los mismos cálculos, por sector económico. |
| Fuentes | De dónde sale cada dato, con enlaces. |

Las fórmulas de la hoja Empresas se probaron contra el cálculo en Python y la diferencia máxima fue de 0,000000001 millones de pesos.

Para generar solo el Excel, si ya corrió todo lo demás:

```bash
python correr_todo.py --desde 21
```

## Las cifras principales

Todas están en pesos de 2024, con las declaraciones de AG 2024.

- **Todo el país.** Las 643.330 sociedades pagan hoy una tasa efectiva de 32,2% sobre su renta líquida gravable. Con la reforma pagarían 32,5%.
- **Los tres efectos.** La sobretasa suma $7,3 billones ($8,65 billones en pesos de 2027). El descuento del ICA y el 4x1000 resta $3,9 billones. El RUGE, en el escenario bajo, resta $2,8 billones.
- **Por tamaño.** A las pequeñas les baja el impuesto (−0,7 puntos), a las medianas y grandes les sube (+1,9) y a las 644 que más venden les baja (−1,1).
- **Empresa por empresa, en Supersociedades.**
  - De las sociedades con utilidad, sin holdings y con ventas de al menos $10 millones, a 15.013 les baja el impuesto y a 5.908 les sube.
  - A Repsol le baja 44% y a Olímpica, 28%.

## Qué hace cada paso

Los scripts están en `scripts/` y cada uno empieza con un comentario que explica qué calcula, con qué supuestos y qué archivos escribe.

| Paso | Script | Qué hace |
|---|---|---|
| 1 | `02_consolidar.py` | Junta las declaraciones de renta de la DIAN (por actividad económica, AG 2012-2025, y por mil cuantiles de ingresos, AG 2014-2024) en tablas homogéneas: `datos/act_eco.csv`, `datos/cuantiles.csv` y `datos/cree.csv`. |
| 2 | `02b_nomina_cuantiles.py` | Saca la nómina y los parafiscales por cuantil (DIAN, AG 2024). |
| 3 | `03_evolucion.py` | Calcula la evolución del impuesto entre 2012 y 2025. |
| 4 | `04_sobretasa.py` | Modela la sobretasa. La DIAN no publica datos por empresa, así que dentro de cada cuantil la renta se reparte con una lognormal y se estima cuánta queda por encima del umbral. Trae escenarios. |
| 5 | `05_datos_artefacto.py` | Calcula las tasas por subsector (AG 2025) y calibra la dispersión que usan los pasos 6 y 8. |
| 6 | `06_ruge.py` | Calcula, por cuantil, la parte de la renta en empresas con el tamaño para entrar al RUGE. |
| 7 | `06b_q_modelo.py` | Arma la base del modelo por cuantiles (`datos/q_modelo.json`). |
| 8 | `07_ganadores.py` | Calcula ganadores y perdedores por sector. |
| 9 | `08_gmf.py` | Estima cuánto 4x1000 pagan las sociedades (la DIAN no lo separa) y lo reparte por sector según costos y gastos. |
| 10 | `09_ica.py` | Reparte el ICA nacional por sector con la estructura del ICA de Bogotá. |
| 11 | `insumos/supersoc/procesa_supersoc.py` | Arma una fila por empresa con los estados financieros de Supersociedades. |
| 12 | `11_ruge_inversion.py` | Calcula la parte de la utilidad de cada empresa que pasaría al RUGE, según su inversión en activos fijos entre 2023 y 2025. |
| 13 | `10_supersoc_empresas.py` | Calcula el cambio del impuesto empresa por empresa y lo resume por sector y tamaño. |
| 14 | `12_ejemplos_empresas.py` | Contiene las fórmulas por empresa y los ejemplos con empresas conocidas. |
| 15 | `13_conteo_empresas.py` | Cuenta cuántas empresas pagan más y cuántas menos, según el modelo por cuantiles. |
| 16 | `14_parafiscales.py` | Calcula el cambio de parafiscales del art. 26 con la GEIH 2025. |
| 17 | `15_quien_pone.py` | Contiene el modelo por cuantiles con las tres medidas y calcula quién pone la plata, por grupo de tamaño. |
| 18 | `15b_grupos_tamano.py` | Calcula el cambio del impuesto por grupo de tamaño: siete grupos y los tres de la nota. |
| 19 | `17_cacaos.py` | Calcula los resultados de los grupos empresariales y de las empresas más grandes. |
| 20 | `18_sectores.py` | Hace el resumen por sector. |
| 21 | `21_excel.py` | Genera el Excel. |

`00_survey.py` y `01_dump.py` no hacen parte de la cadena: sirven para explorar la estructura de los archivos de la DIAN. Faltan los números 16, 19 y 20 porque esos scripts arman la página, las gráficas y la calculadora de la nota, que no están en este repositorio.

### La fórmula empresa por empresa

Es la misma en `12_ejemplos_empresas.py` y en la hoja Empresas del Excel. Con U = utilidad antes de impuestos:

- **Impuesto de hoy:** 35% × U.
- **Tarifa con sobretasa (t):** 40% si U ≥ 38.000 UVT (unos $1.788 millones de 2024) y la empresa no es de carbón ni petróleo; si no, 35%.
- **Descuento neto, con una tarifa k:** ICA × (50% − k) + 4x1000 × (50% − 50% × k). La parte que se resta es la que se pierde de deducción.
- **Impuesto con sobretasa y descuento:** t × U menos el descuento neto con t. No puede quedar por debajo de cero.
- **Con RUGE:** si una parte v de la utilidad pasa al RUGE, esa parte paga 20% (con el descuento calculado a 20%) y el resto paga t (con el descuento calculado a t).
- **ICA y 4x1000 de cada empresa:** se imputan con la tasa de su sector, porque los estados financieros no los separan. El ICA es una tasa sobre las ventas y el 4x1000, una tasa sobre ventas menos utilidad.

## Datos

Todo lo que necesitan los cálculos está en el repositorio, así que nadie tiene que descargar nada a mano. Ningún archivo pasa de 30 MB y el repositorio pesa unos 60 MB comprimido.

| Carpeta | Qué tiene | Fuente |
|---|---|---|
| `datos_dian/raw`, `datos_dian/unz` | Declaraciones de renta de personas jurídicas (F-110) por actividad y por mil cuantiles de ingresos, y CREE de 2013 a 2016. Los archivos de cuantiles están en carpetas de nombre corto (`cuantiles_<año>`), porque las rutas originales de los zip de la DIAN pasan del límite de Windows. | [DIAN, estadísticas tributarias](https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx) |
| `insumos/gmf/raw` | Agregados del 4x1000 (F-410), AG 2015 a 2025. | La misma página de la DIAN |
| `insumos/supersoc/raw` | Estados financieros NIIF de 2024 (resultados, carátula, balance y flujo de efectivo) y razón social. | Supersociedades en datos.gov.co: [prwj-nzxa](https://www.datos.gov.co/resource/prwj-nzxa), [6hqw-m3dm](https://www.datos.gov.co/resource/6hqw-m3dm), [pfdp-zks5](https://www.datos.gov.co/resource/pfdp-zks5), [ctcp-462n](https://www.datos.gov.co/resource/ctcp-462n) y [6cat-2gcs](https://www.datos.gov.co/resource/6cat-2gcs) |
| `insumos/ica/raw` | ICA de Bogotá por actividad (CIIU), 2007 a 2023, y valor agregado por departamento. | [Datos abiertos de Bogotá](https://datosabiertos.bogota.gov.co/dataset/recaudo-ica-sector-ciiuu) y [DANE](https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales) |
| `insumos/geih` | Extracto de la GEIH 2025 con los 12 meses: solo asalariados privados que cotizan a pensión y solo las columnas que se usan. Pesa 1 MB; la encuesta completa pesa 5,8 GB. | [DANE, microdatos](https://microdatos.dane.gov.co/index.php/catalog/MICRODATOS) |

**Para volver a descargar de la fuente original** y comparar:

- **Supersociedades.** Los datos se bajan solos con `python insumos/supersoc/descarga_supersoc.py 2024`, `python insumos/supersoc/descarga_supersoc.py 2024 esf` y `python insumos/supersoc/descarga_inversion.py 2023` (y lo mismo con 2024 y 2025). Ojo: Supersociedades actualiza esas bases cuando llegan estados financieros tardíos, así que una descarga nueva puede dar cifras un poco distintas. Las copias del repositorio son las que se usaron.
- **DIAN.** Bloquea las descargas automáticas, así que sus archivos hay que bajarlos a mano desde la página de estadísticas.
- **GEIH.** El extracto se rehace solo si se borra `insumos/geih/` y la variable `GEIH_DIR` apunta a una carpeta con los archivos mensuales del DANE (`<Mes>_2025/Ocupados.CSV`).

## Supuestos y límites

- **Es una simulación estática.** Aplica las reglas a las declaraciones de 2024 y no supone que las empresas cambien su comportamiento.
- **La utilidad hace las veces de renta.** En el cálculo por empresa, la utilidad antes de impuestos reemplaza a la renta líquida gravable, y el impuesto de hoy es el 35% de esa utilidad, no lo que la empresa pagó de verdad.
- **Faltan bancos y emisores.** Supersociedades no tiene a los emisores de valores ni a las vigiladas por la Superfinanciera (bancos y aseguradoras).
- **El modelo por cuantiles es una estimación.** Reparte la renta con una lognormal dentro de cada grupo; no son datos por empresa. Los escenarios están en `resultados/sobretasa_escenarios.csv`.
- **El RUGE depende de la inversión.** Se calcula con lo que cada empresa invirtió en activos fijos. El escenario bajo usa la inversión neta de depreciación, el medio la inversión bruta y el alto el doble de la bruta.
- **La sobretasa se cobra sobre toda la renta.** Esa es la lectura del texto de la ponencia y de lo que publicó la prensa. Crea un escalón: al pasar el umbral, el impuesto sube unos $100 millones de golpe. Si se cobrara solo sobre el exceso, la sobretasa recaudaría un 12% menos.

## Cambiar un supuesto

- **En el Excel:** cambie las celdas amarillas de la hoja Supuestos.
- **En los scripts:** los parámetros están al comienzo de cada uno. Por ejemplo, `UMBRAL_UVT` y `UVT` en `04_sobretasa.py`, los umbrales del RUGE en `06_ruge.py` y los totales de ICA y 4x1000 (`DICA` y `DGMF`) en `15_quien_pone.py`. Después de cambiar uno, vuelva a correr `python correr_todo.py`. `verificar.py` avisará qué cifras cambiaron frente a las publicadas.
