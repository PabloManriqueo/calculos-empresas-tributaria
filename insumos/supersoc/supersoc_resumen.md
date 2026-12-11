# Supersociedades: datos por empresa para simular renta + ICA + GMF

Fecha de revisión: 7 de diciembre de 2026. Fuentes consultadas: SIIS (siis.ia.supersociedades.gov.co) y datos.gov.co (Socrata).

## 1. Veredicto corto

- **Renta: sí, es viable.** Supersociedades publica, empresa por empresa (NIT) y con su CIIU, el Estado de Resultado Integral NIIF. Trae ingresos, ganancia antes de impuestos y el **gasto total por impuesto de renta** (corriente más diferido en una sola línea). Para el año gravable 2024 hay **29.348 sociedades** con estados individuales o separados. Tienen ingresos por 1.305 billones, una ganancia antes de impuestos (GAI) de 102,7 billones y un gasto por impuesto de renta de 34,9 billones.
- **Corriente y diferido: no vienen separados.** El ERI de Supersociedades solo trae "Ingreso (gasto) por impuestos". El diferido se puede **aproximar** con la variación de "Activos/Pasivos por impuestos diferidos" del balance. La aproximación es ruidosa (ver sección 5).
- **ICA y GMF: no se pueden identificar.** Ningún formulario publicado los separa: ni el ERI (que va por función del gasto), ni las notas 801800a/b, ni el flujo de efectivo ni el balance. Quedan dentro de "Gastos de administración", "Gastos de ventas", "Otros gastos" o "Costos financieros". Para el descuento del 50% de ICA y GMF hay que **imputarlos**: ICA con tarifas municipales sobre los ingresos y GMF con 4x1000 sobre los egresos. Después se calibran contra el recaudo agregado (ver sección 6).
- **Cobertura: faltan las más grandes.** No están los emisores de valores ni las entidades vigiladas por la Superfinanciera: Ecopetrol, Grupo Éxito, Terpel, los bancos y las aseguradoras. Tampoco están las vigiladas por otras superintendencias (Salud, Servicios, Transporte, Vigilancia) ni las personas naturales. Supersociedades cubre el sector real societario, no el universo de declarantes de la DIAN.

## 2. Qué hay disponible

### 2.1 datos.gov.co (Socrata). Es la vía recomendada: estable, con API y sin autenticación

| Dataset | ID / endpoint | Contenido | Años | Tamaño |
|---|---|---|---|---|
| Estados Financieros NIIF - Estado de Resultado Integral | `prwj-nzxa` → `https://www.datos.gov.co/resource/prwj-nzxa.json` | Formato largo: `codigo_instancia, nit, numero_radicado, id_punto_entrada, punto_entrada, id_taxonomia, taxonomia, fecha_corte, concepto, periodo, valor` (miles de pesos) | cortes 2015 a 2025 (incluye cortes intermedios) | 8,09 millones de filas en total; un año con 31-dic ≈ 0,8 millones de filas |
| Estados Financieros NIIF - Carátula | `6hqw-m3dm` | Datos básicos: CIIU, razón social, tipo societario, ciudad. **También trae correos y teléfonos, que no se descargaron** | 2015 a 2025 | 9,6 millones de filas |
| Estados Financieros NIIF - Estado de Situación Financiera | `pfdp-zks5` | Balance (formato largo) | 2015 a 2025 | grande; solo se bajaron las partidas de impuestos |
| Estados Financieros NIIF - Estado de Flujo Efectivo | `ctcp-462n` | Flujo de efectivo indirecto | 2015 a 2025 | no se descargó |
| Estados Financieros NIIF - Otro Resultado Integral | `y3gh-x5g7` | ORI | 2015 a 2025 | no se descargó |
| 10.000 Empresas más grandes del país | `6cat-2gcs` | `nit, razón social, supervisor, región, departamento, ciudad, ciiu, macrosector, ingresos_operacionales, ganancia_p_rdida, total_activos, total_pasivos, total_patrimonio, a_o_de_corte` (en billones) | 2021 a 2025 (10.000 por año; 50.000 filas) | pequeño |

- El ranking de las **10.000 más grandes** sí incluye empresas de otros supervisores, entre ellas Superfinanciera (unas 50 por año). Pero **no tiene GAI ni impuesto**, solo ingresos y ganancia neta. Sirve para medir el tamaño de lo que falta, no para la simulación de renta.
- Puntos de entrada del corte 2024-12-31 (filas del ERI): Plenas Individual Grupo 1 (84.921), Plenas Separado (34.499), Plenas Consolidado (13.890), Plenas Combinado (4.061), Pymes Individual Grupo 2 (564.626), Pymes Separado (57.437), Pymes Consolidado (17.991) y Pymes Combinado (2.211). El corte 2025-12-31 ya tiene individuales y separados (Plenas 84.935 y 35.448; Pymes 557.412 y 58.376), pero todavía no tiene consolidados.
- Los textos de `concepto` en Socrata traen las tildes dañadas ("Ganancia (p�rdida)"). Hay que filtrar con `LIKE` y comodines (así lo hace el script).

### 2.2 SIIS (Sistema Integrado de Información Societaria)

La aplicación es React y llama a un backend con dos tipos de endpoints. Los encontré leyendo el bundle `assets/index-*.js`.

- **Descarga masiva** (`#/massivereports`):
  - Listado de entradas: `GET https://siis.ia.supersociedades.gov.co/siis_backend/api/v1/descargas-masivas/listar/{año}/entradas`. Para 2024 devuelve `plenas_individuales, plenas_separados, pymes_individuales, pymes_separados`; para 2025 agrega además `plenas_consolidados` y `pymes_consolidados`.
  - Listado de archivos: `GET .../descargas-masivas/listar/{año}?entrada={entrada}`
  - Descarga: `POST .../descargas-masivas/descargar/{año}?entrada={entrada}`, con un cuerpo JSON que es la lista de nombres de archivo. Si los nombres llevan tildes, hay que escaparlas como `é`; enviadas sin escapar, la descarga devolvió error 400. La ruta estática `.../MilEmpresas/files/masivos/eeff/{año}/{entrada}/{archivo}` respondió con una página de mantenimiento (403).
  - Hay un Excel por formulario y por entrada: `10000_Carátula`, `210030_ESF`, `310030_ERI por función del gasto`, `410030_ORI`, `520000_Flujo indirecto`, `610010_Cambios en patrimonio` y las notas `800010, 801000, 801110, 801150, 801200, 801300, (801400/801430/801460 en separados), 801500, 801600, 801700, 801800a (análisis de ingresos), 801800b (otras ganancias/pérdidas y gastos), 832610 (arrendamientos)`.
  - Cada fila es una empresa con NIT, fecha de corte, razón social, **CIIU**, tipo societario, dirección y departamento/ciudad, más las columnas del formulario. Ejemplo: la nota 801800b de Plenas Individuales 2024 pesa 0,54 MB y tiene 3.128 filas.
  - Para 2014 y años anteriores hay ZIP históricos del SIREM con plan de cuentas (PUC). Por ejemplo, el de 2014 pesa 30 MB y su ERI trae `41 ingresos operacionales`, `utilidad antes de impuestos`, `54 impuesto de renta`, CIIU y sector. **El PUC viene agregado a dos dígitos**: no hay subcuentas 5115 (impuestos) ni 530595 (GMF), así que tampoco sirve para identificar ICA y GMF.
- **Consulta por empresa** (Vista 360): proxy de Elasticsearch en `POST .../siis_backend/api/v1/qr/siis_{indice}/_search`. Los índices relevantes son:
  - `siis_empresas`: buscador.
  - `siis_financieros`: resumen con `actividadesEconomicas` (CIIU), `macroSector`, `sector`, `resultadoIntegral.ingreso`, `gananciaPerdida`, indicadores y `ranking`.
  - `siis_resultadointegral`: el ERI completo. Ver el ejemplo de Alpina en la sección 3.
  - `siis_gastos` (801800b), `siis_ingresos` (801800a), `siis_cxpotrascuentas` (801600), etc.
  - El listado de formularios por entrada está en `https://siis.ia.supersociedades.gov.co/plantillas-api/formularios/{año}/Plenas-Separados`.
  - En el SIIS ya hay cortes a 2025-12-31.

Prueba con una empresa grande: Alpina Productos Alimenticios (NIT 860025900), estados separados de 2024, en miles de pesos. Ingresos de actividades ordinarias: 2.098.376.569. Ganancia antes de impuestos: 160.473.120. Ingreso (gasto) por impuestos: 59.951.954. Ganancia neta: 100.521.166. Gastos de administración: 614.398.360. Costos de distribución: 38.941.727. Otros gastos: 33.543.837. Costos financieros: 111.196.386. Su nota 801800b solo trae la participación patrimonial; las notas de ingresos y cuentas por pagar no traen ninguna línea de ICA ni de GMF.

## 3. Nombres exactos de las variables

| Variable | Fuente / campo exacto |
|---|---|
| Ingresos | ERI: `Ingresos de actividades ordinarias` (SIIS: `ingresosActividadesOrdinarias`). Notas 801800a para el detalle |
| Ganancia antes de impuestos | ERI: `Ganancia (pérdida), antes de impuestos` (SIIS: `gananciaPerdidaAntesImpuestos`) |
| Gasto por impuesto de renta | ERI: `Ingreso (gasto) por impuestos` (SIIS: `ingresoGastoXImpuestos`). **Signo: positivo = gasto.** Se verifica GAI − impuesto = ganancia neta en 28.885 de 29.348 empresas (98,4%) |
| Corriente frente a diferido | **No existe en el ERI.** Aproximación con el ESF: Δ`Pasivo por impuestos diferidos` − Δ`Activos por impuestos diferidos` (periodo actual menos anterior). Disponible para 16.486 de 29.348 empresas. El flujo de efectivo trae `(+/-) Ajustes por gastos por impuestos a las ganancias` (el mismo total), pero no los impuestos pagados por separado |
| Saldo del impuesto corriente | ESF: `Pasivos por impuestos corrientes, corriente` y `Activos por impuestos corrientes, corriente`. Incluyen IVA, retenciones e ICA por pagar, así que no son solo renta |
| Ganancia neta | ERI: `Ganancia (pérdida)` |
| ICA | **No identificable.** Está dentro de `Gastos de administración` / `Gastos de ventas` (o `Costos de distribución`) / `Costo de ventas` |
| GMF ("impuestos distintos de renta") | **No identificable.** Por lo general está en `Costos financieros` o en `Gastos de administración`. La taxonomía de Supersociedades no tiene la línea "impuestos distintos de impuesto a las ganancias" ni ERI por naturaleza |
| CIIU | Carátula: `Clasificación Industrial Internacional Uniforme Versión 4 A.C (CIIU)`, con formato "C1040 - Elaboración de productos lácteos" (letra de la sección + 4 dígitos). SIIS: `actividadesEconomicas`, `macroSector`, `sector` |
| Tamaño | No hay una variable de tamaño en el ERI. Se puede construir con los ingresos (Decreto 957 de 2019, por sector) o con los activos |

## 4. Archivos producidos

Todo está en `insumos/supersoc/`:

- `descarga_supersoc.py`: descarga de Socrata (ERI con 11 conceptos del periodo actual, CIIU y partidas de impuestos del ESF) para un año. `python -I descarga_supersoc.py 2024` y `python -I descarga_supersoc.py 2024 esf`.
- `procesa_supersoc.py`: arma la base por NIT y los agregados.
- `supersoc_empresas_2024.csv`: 29.348 empresas, una fila por NIT, en **miles de pesos**. Columnas: nit, tipo de estado, CIIU, sección, división, ingresos, costo de ventas, gastos de administración, gastos de ventas, otros gastos, costos financieros, ganancia operacional, GAI, impuesto de renta, impuesto diferido aproximado, impuesto corriente aproximado, pasivo por impuesto corriente, chequeo de cuadre, banda de ingresos y si la GAI supera 38.000 UVT.
- `supersoc_sector.csv`: agregados para 2024, en **miles de pesos**, por sección CIIU, división CIIU, banda de ingresos y total. Columnas: número de empresas, ingresos, GAI, impuesto, diferido y corriente aproximados, ganancia neta, GAI e impuesto de las empresas con GAI > 0, tasa efectiva, tasa corriente aproximada, número de empresas con GAI ≥ 38.000 UVT con su GAI, impuesto y tasa efectiva, gastos de administración, gastos de ventas, otros gastos, costos financieros y sus razones sobre ingresos.
- `supersoc_sector_2025.csv` y `supersoc_empresas_2025.csv`: el mismo cálculo para el corte 2025 (ver sección 7).
- `raw/`: descargas sin procesar: `eri_2024.csv` (28 MB), `ciiu_2024.csv` (6,6 MB), `esf_imp_2024.csv` (18 MB), los equivalentes de 2025, la nota 801800b de 2024 (muestra), el ERI del SIREM 2014 (muestra histórica), los JSON de la empresa ejemplo y los metadatos.

Reglas de construcción:

- Solo estados **individuales o separados**. Se excluyen los consolidados y combinados para no contar dos veces.
- Si un NIT tiene ambos, se usa el individual. Entre varias radicaciones se toma la más reciente (mayor `codigo_instancia`).
- El umbral de 38.000 UVT se aproxima con la GAI usando la UVT de 2024 (47.065): 1.788 millones de pesos.

## 5. Resultados 2024 (estados individuales y separados, cifras en billones de pesos)

| | Empresas | Ingresos | GAI | Impuesto renta | TE (empresas con GAI>0) | Empresas con GAI ≥ 38.000 UVT | TE de ese grupo |
|---|---|---|---|---|---|---|---|
| **Total** | 29.348 | 1.305,3 | 102,7 | 34,9 | 27,3% | 7.170 | 26,8% |
| B Minas | 491 | 78,2 | 10,1 | 8,1 | 53,3% | 152 | 53,3% |
| C Manufactura | 4.114 | 363,8 | 25,1 | 8,3 | 28,8% | 1.398 | 28,3% |
| G Comercio | 7.301 | 517,0 | 16,9 | 7,3 | 33,0% | 1.824 | 32,6% |
| H Transporte | 469 | 21,9 | 9,9 | 2,5 | 24,6% | 117 | 24,6% |
| K Financieras (holdings 64/66) | 1.489 | 14,9 | 8,3 | 0,4 | 7,8% | 453 | 7,3% |
| L Inmobiliarias | 4.468 | 12,5 | 5,3 | 0,9 | 14,6% | 644 | 12,1% |
| M Profesionales | 2.408 | 36,4 | 10,2 | 1,6 | 12,9% | 648 | 11,5% |

Por banda de ingresos (en miles de millones de pesos), la tasa efectiva sobre las empresas con GAI > 0 es:

| Banda | Empresas | Tasa efectiva |
|---|---|---|
| 0 a 5 | 13.675 | 8,2% |
| 5 a 20 | 7.432 | 24,2% |
| 20 a 100 | 6.069 | 28,1% |
| 100 a 500 | 1.748 | 29,7% |
| 500 a 2.000 | 368 | 34,7% |
| Más de 2.000 | 56 | 31,9% |

Otros hallazgos:

- **Concentración.** Las 100 empresas con mayor impuesto pagan el 44% del gasto por renta y las 1.000 mayores, el 76%. Las 7.170 empresas con GAI ≥ 38.000 UVT concentran el 94% de la GAI positiva y el 97% del impuesto.
- **Dispersión.** Entre las empresas sobre el umbral, el 27% tiene una tasa efectiva menor al 20% y el 43% está entre 30% y 40%. Deciles: 0,7%, 11%, 23%, 33%, 35%, 36%, 38%, 40% y 46%.
- **Utilidad sin impuesto.** 2.594 empresas tienen GAI > 0 y un impuesto ≤ 0.
- **Advertencias.**
  - La GAI no es la renta líquida gravable. Incluye el método de participación y dividendos de subsidiarias (eso explica la baja tasa de las holdings de K64/K66 y de L/M), ingresos no gravados y gastos no deducibles.
  - El impuesto contable incluye el diferido.
  - La aproximación del corriente (Δ diferidos del balance) es ruidosa: mezcla el diferido reconocido en el ORI y combinaciones de negocios. Con ella, la tasa corriente aproximada agregada es 25,3% frente a 27,3% de la tasa total. Para las empresas de más de 2 billones de ingresos es 24,3% frente a 31,9%.
  - Los separados de las holdings suman utilidades que ya están en sus subsidiarias. Para medir carga real conviene **excluir las divisiones K64 y K66** o restar la participación patrimonial.

## 6. Recomendación metodológica (la forma más rigurosa de usarlo)

1. **Universo.**
   - Estados individuales o separados, uno por NIT, del corte 2024. El corte 2025 sirve como verificación.
   - Excluir los consolidados.
   - Tratar aparte las holdings (K64, K66) o neutralizar la participación patrimonial. La GAI de los separados que viene de subsidiarias se puede quitar con la línea `Participación en las ganancias (pérdidas) de subsidiarias...` del ERI.
2. **Tasa efectiva de renta** = `Ingreso (gasto) por impuestos` / `Ganancia antes de impuestos`, solo para empresas con GAI > 0.
   - Reportarla como cociente de sumas por sección o división CIIU y por banda de tamaño, y además en percentiles por empresa.
   - Presentar la versión "corriente aproximada" como rango de sensibilidad, no como dato.
3. **Sobretasa de 5 puntos (RLG ≥ 38.000 UVT).**
   - Usar la GAI como proxy de la renta líquida gravable (RLG), sabiendo que sobreestima la base en holdings y en empresas con ingresos no gravados.
   - Hacer una calibración: aplicar a la RLG un factor RLG/GAI por sector, obtenido de las estadísticas agregadas de la DIAN sobre declaraciones de personas jurídicas (formulario 110 por actividad y rango). Así el conteo de 7.170 empresas y la base gravable cuadran con la DIAN.
4. **ICA (descuento del 50%).** Supersociedades no lo identifica, así que se imputa:
   - ICA ≈ ingresos × tarifa municipal según la actividad (CIIU) y el municipio del domicilio (la Carátula trae la ciudad).
   - Las tarifas típicas van del 2 al 14 por mil. Bogotá, por ejemplo, tiene tarifas de 4,14 a 13,8 por mil según la actividad.
   - Ojo: el ICA se causa donde se realiza la actividad, no solo en el domicilio.
   - Calibrar el total contra el recaudo municipal de ICA de personas jurídicas: FUT/CHIP de la Contaduría, o la Secretaría de Hacienda de Bogotá para la capital.
   - Como cota superior, verificar que el ICA imputado no exceda los gastos de administración más los de ventas.
5. **GMF (descuento del 50%).** También se imputa:
   - GMF ≈ 0,004 × egresos movilizados por el sistema financiero, aproximados con costo de ventas + gastos de administración + gastos de ventas + costos financieros, más el servicio de deuda si se puede.
   - Calibrar contra el recaudo de GMF de la DIAN, quitando la parte de personas naturales y de entidades financieras.
   - Hoy solo el 50% del GMF es deducible en renta (art. 115 E.T.); el descuento tributario cambia esa deducción por un crédito.
6. **Ganadores y perdedores.**
   - Para cada empresa: impuesto con reforma = renta × (tasa + 5 pp si RLG ≥ umbral) − 0,5 × (ICA + GMF imputados). Revisar si el descuento quita la deducción actual del ICA, como pasó con el descuento del 50% del ICA de la Ley 2010.
   - Comparar con la situación sin reforma y tabular las diferencias por sector y por tamaño.
   - Las empresas de márgenes bajos y mucho ingreso (comercio, combustibles) ganan con el descuento de ICA/GMF. Las de márgenes altos con GAI sobre el umbral (minería, transporte por tubería, bebidas) pierden con la sobretasa.
7. **Régimen especial del 20% para grandes inversiones nuevas.** Supersociedades no permite identificar a los potenciales beneficiarios. Lo más cercano son la CAPEX del flujo de efectivo (`(-) Compras de propiedades, planta y equipo`, dataset `ctcp-462n`) y la nota 801200. Pueden servir para ilustrar qué empresas invierten mucho, pero no para simular el régimen.
8. **Brecha de cobertura.**
   - Completar con los emisores y las entidades financieras desde la Superfinanciera: estados financieros de emisores (SIMEV) y reportes de bancos y aseguradoras.
   - Usar el ranking `6cat-2gcs` (columna `supervisor`) para dimensionar cuánto ingreso falta.
   - Ecopetrol sola tiene un peso enorme en la sobretasa y en el recaudo de renta.

## 7. Corte 2025

Ver `supersoc_sector_2025.csv`. El corte 2025-12-31 en datos.gov.co ya tiene individuales y separados (cargados hasta julio de 2026), pero todavía no tiene consolidados.

Cifras de 2025:

- **Totales.** 29.167 empresas, ingresos por 1.400,1 billones, GAI de 113,6 billones e impuesto de renta de 29,6 billones.
- **Tasas efectivas.** Sobre las empresas con GAI > 0, la tasa efectiva es 23,8%. Las empresas con GAI ≥ 38.000 UVT son 7.482 (con la UVT de 2025, 49.799) y su tasa efectiva es 23,1%.
- **Cuadre.** GAI − impuesto = ganancia neta en 28.675 empresas (98,3%).
- **Minería (B).** La GAI cae a 1,3 billones y el gasto por impuesto es negativo (−1,9 billones): caída del carbón, deterioros e ingreso por impuesto diferido. Esto ilustra por qué conviene **promediar 2024 y 2025** o usar 2024 como base, y por qué el gasto contable total no equivale al impuesto declarado.
- **Uso recomendado.** Por estabilidad, la base principal es 2024 (`supersoc_sector.csv`) y 2025 queda como sensibilidad.
