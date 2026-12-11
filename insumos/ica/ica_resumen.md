# ICA de Bogotá como guía para repartir el ICA nacional por sector

Script: `scripts/09_ica.py` (correr con `python -I`). Salidas en esta carpeta: `ica_sector.csv`, `ica_bogota_anual.csv`, `ica_tamano.csv`. Descargas originales en `raw/`.

## 1. Qué hay en datos abiertos de Bogotá

El recurso que se pidió revisar (`868445d1…`, "Estadísticas Recaudo mensualizado ICA") **no sirve para repartir por sector**. Es el recaudo total por mes de pago y vigencia, de 1994 a 2019, sin actividad ni tipo de contribuyente. El paquete solo trae ese CSV y su metadata.

La base útil está en otro paquete de la Secretaría Distrital de Hacienda (SDH): **"Recaudo ICA Sector CIIU"** (`62be0dca…`, recurso `b59cbca5…`, actualizado el 1 de noviembre de 2024).

| Campo | Contenido |
|---|---|
| Años | Años gravables 2007–2023 (no hay 2024 ni 2025). Los códigos son CIIU Rev. 4 (Res. SDH 0079/2013) desde 2013; antes, Rev. 3. |
| Periodo | Bimestre 1–6, o 7 (anual). Desde 2017 hay declarantes anuales. |
| Sector de tarifa | Industrial, comercial, servicios, financiera, no reporta. |
| Tipo de contribuyente | Gran contribuyente o no (según la clasificación vigente de la SDH, aplicada a todos los años). |
| Régimen | Común o simplificado. |
| Actividad | Código CIIU SHD de 3 a 5 dígitos, con descripción (unas 480 actividades por año). |
| Montos | "Valor pagado" en las declaraciones, en pesos, y número de declarantes. |

Otros recursos de la SDH que se descargaron:

- ReteICA 2004–2019, por bimestre y gran contribuyente o no, **sin sector**.
- Contribuyentes ICA 1978–2019, por vigencia.
- Recaudo mensualizado 1994–2019.

No hay series de datos abiertos de la SDH posteriores a 2023.

**¿Separa personas jurídicas? No.** No hay campo de naturaleza jurídica. Lo más cercano:

- El régimen simplificado (personas naturales pequeñas) pesa solo el 0,4% del ICA declarado.
- Los grandes contribuyentes son casi todos sociedades y pagan el 72%.

El supuesto de que el 85% del ICA lo pagan sociedades no se puede verificar con estos datos. Es compatible con ellos: al menos un 72% viene de grandes contribuyentes, y el resto incluye sociedades medianas y pequeñas.

**La base por CIIU no incluye el ReteICA.** El "valor pagado" es el de las declaraciones, neto de las retenciones que les practicaron. Se cuadró con las series totales para 2007–2018: declaraciones más ReteICA da el recaudo de caja por vigencia, con diferencias menores al 0,3%.

En 2019 el ReteICA fue el 28% del ICA total de Bogotá (1,12 de 4,01 billones). En 2023 se estima en un 26%, al comparar las declaraciones (4,87) con el recaudo de caja (cerca de 6,6). El ReteICA no tiene sector, así que las partes sectoriales de abajo suponen que se reparte igual que lo declarado.

## 2. Totales de Bogotá y su peso en el ICA nacional

| | 2019 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|
| ICA declarado (base por CIIU, año gravable, billones) | 2,89 | 4,13 | 4,87 | n.d. | n.d. |
| ICA total de caja (SDH, billones) | 4,03 | n.d. | ≈6,6 (corte 18-dic) | **6,93** | 7,35* |
| ICA municipal nacional (DNP-CIFFIT, billones de 2024) | n.d. | 16,6 | 18,2 | **18,1** | n.d. |

\* Incluye la sobretasa bomberil. Con ella, 2024 da 6,94 (Observatorio Fiscal SDH, boletín de diciembre de 2025).

- **Se verificó la cifra del DNP.** La presentación del IDF Municipios 2024 (DNP-CIFFIT, operaciones efectivas de caja) dice que el ICA municipal "pasó de $10,4 a $18,1 billones constantes" entre 2013 y 2024. Es el 42,4% de los ingresos tributarios municipales, que fueron $42,7 billones.
- **Bogotá recauda el 38% del ICA del país** (6,93 / 18,1 en 2024; cerca de 38% también en 2023). Es más que su peso en el PIB (24,9%) o en el valor agregado (24,3%, DANE 2023), porque sus tarifas son altas y allí declaran muchas sedes.
- El ICA declarado subió 58% entre 2021 y 2023 (de 3,09 a 4,87 billones). El financiero se multiplicó por 2,4 (de 0,59 a 1,43), porque la base del ICA financiero incluye los intereses y las tasas subieron.

## 3. Reparto por los 19 sectores (`ica_sector.csv`)

**Mapeo.** El código CIIU SHD se lleva a la división (2 dígitos) y de ahí al subsector DIAN (secciones CIIU, las mismas de `datos/act_eco.csv`) y a los nombres de `NOMBRES` de `05_datos_artefacto.py`. Los códigos de 3 dígitos perdieron el cero inicial (610 = 0610); los de 5 son la clase más un sufijo SHD. Todo el ICA queda asignado salvo "no reporta" (0,16% en 2023), que se reparte a prorrata.

**Advertencia.** La razón "ICA de Bogotá / ingresos ordinarios nacionales" mezcla un recaudo de una ciudad con ingresos de todo el país. **Solo sirve como índice relativo, no como nivel**. Por eso se usan partes y no montos.

Columnas principales:

- `parte_bog_2023`: parte del sector en el ICA declarado de Bogotá.
- `parte_io_2024`: parte en los ingresos ordinarios nacionales (DIAN), que es el reparto que usa hoy la simulación.
- `indice_bog_vs_io`: cociente entre las dos partes.
- `parte_bog_va_nal_2023`: peso de Bogotá en el valor agregado nacional del sector (DANE, 12 agrupaciones).
- `tasa_implicita_por_mil`: ICA de Bogotá por cada mil pesos de ingreso del sector generado en Bogotá.

**Tres repartos de los $15,38 billones de ICA de sociedades de 2024** (18,1 × 85%):

- **Actual:** proporcional a los ingresos ordinarios de 2024.
- **A:** las partes de Bogotá de 2023, tal cual.
- **B (recomendado):** ingresos ordinarios nacionales de 2024 × tasa implícita del sector, normalizado al total. La tasa implícita es el ICA de Bogotá dividido por los ingresos del sector y por el peso de Bogotá en el valor agregado del sector. Así se corrige que Bogotá concentre la actividad financiera (50% del valor agregado nacional), de información y comunicaciones (42%) y de servicios profesionales (34%), frente a solo el 17% de la industria. En agro y minería Bogotá casi no produce (menos de 1%), así que en esos dos sectores se usa su peso promedio (24%) para no dividir por casi cero.

En billones de 2024:

| Sector | Parte Bogotá 2023 | Parte ingresos 2024 | Actual | A | **B** | B con partes de 2019 | B / actual |
|---|---|---|---|---|---|---|---|
| Comercio | 32,7% | 27,6% | 4,24 | 5,03 | **5,41** | 5,80 | 1,28 |
| Manufactura | 8,9% | 18,1% | 2,79 | 1,37 | **2,24** | 2,43 | 0,81 |
| Financiero y seguros | 29,8% | 11,8% | 1,82 | 4,59 | **2,69** | 1,79 | 1,48 |
| Minas y petróleo | 0,3% | 6,2% | 0,95 | 0,04 | **0,04** | 0,03 | **0,05** |
| Construcción | 1,6% | 4,7% | 0,72 | 0,24 | **0,37** | 0,37 | **0,51** |
| Electricidad y gas | 1,8% | 4,0% | 0,62 | 0,27 | **0,62** | 0,87 | 1,01 |
| Transporte | 3,7% | 3,9% | 0,59 | 0,56 | **0,54** | 0,48 | 0,91 |
| Salud | 2,0% | 3,6% | 0,56 | 0,31 | **0,41** | 0,29 | 0,73 |
| Información y comunicaciones | 6,3% | 3,4% | 0,53 | 0,97 | **0,88** | 1,01 | **1,67** |
| Administración pública | 0,0% | 3,4% | 0,52 | 0,00 | **0,00** | 0,00 | **0** |
| Agro | 0,04% | 3,2% | 0,48 | 0,01 | **0,01** | 0,01 | **0,01** |
| Servicios administrativos | 2,7% | 2,4% | 0,37 | 0,42 | **0,41** | 0,42 | 1,10 |
| Servicios profesionales | 2,9% | 2,1% | 0,33 | 0,45 | **0,42** | 0,35 | 1,29 |
| Educación | 2,2% | 1,5% | 0,24 | 0,34 | **0,48** | 0,60 | **2,01** |
| Hoteles y restaurantes | 2,6% | 1,0% | 0,16 | 0,40 | **0,41** | 0,42 | **2,50** |
| Inmobiliario | 1,0% | 1,0% | 0,15 | 0,15 | **0,14** | 0,17 | 0,92 |
| Otros servicios | 0,5% | 0,9% | 0,14 | 0,08 | **0,05** | 0,07 | **0,38** |
| Agua y saneamiento | 0,7% | 0,8% | 0,12 | 0,11 | **0,26** | 0,28 | **2,23** |
| Arte y entretenimiento | 0,3% | 0,5% | 0,08 | 0,05 | **0,02** | 0,03 | **0,30** |

En negrita en la última columna: los sectores donde B cambia más de 1,5 veces o menos de 0,67 veces frente al actual.

### Qué cambia y por qué

- **Pierden casi todo:** minas y petróleo (−0,91), administración pública (−0,52) y agro (−0,48). Suman $1,9 billones (13% del total) que hoy se reparten a sectores que pagan muy poco ICA.
  - Eso es coherente con la ley. La Ley 14 de 1983 (art. 39) excluye la producción primaria agropecuaria, las exportaciones y la explotación minera cuando las regalías superan lo que se pagaría de ICA.
  - Tampoco son base del ICA los recursos del sistema de salud. La propia descripción del CIIU 86991 de la SDH los excluye. En Bogotá no hay ICA declarado en la división 84.
  - Petróleo y minería sí pagan algo fuera de Bogotá (refinación, transporte, comercialización), así que "casi cero" es un piso. Un techo prudente sería la mitad de lo actual.
- **Ganan:**
  - Comercio (+1,17), por las tarifas comerciales altas y su gran peso.
  - Financiero (+0,87). Su ICA de 2023 está inflado por las tasas de interés: con las partes de 2019 vuelve a 1,79, igual al reparto actual. Para 2024–2025 lo razonable es un punto medio, cerca de 2,2.
  - Información y comunicaciones (+0,35), hoteles y restaurantes (+0,24), educación (+0,24) y agua (+0,14). Son servicios con tarifas de 9,66 a 13,8 por mil.
- **Manufactura baja** de 2,79 a 2,24 por sus tarifas industriales bajas y porque sus exportaciones no pagan ICA.
- **Construcción baja a la mitad.** Ojo: es el sector más expuesto al ReteICA (contratos de obra), que no está en la base por sector. Es probable que el recorte esté exagerado.
- **Electricidad queda igual**, pero por compensación. La generación paga ICA por capacidad instalada (Ley 56 de 1981) donde están las plantas, no sobre ingresos, así que su tasa implícita es poco confiable.

**Recomendación.** Usar B como escenario central y la columna "B con partes de 2019" como sensibilidad, en especial para el financiero.

Para el artefacto, el efecto principal es que el descuento del 50% del ICA se va menos a minería, agro y administración pública (sectores con renta alta en algunos años) y más a comercio, finanzas y servicios. Con B, comercio y finanzas reciben el 53% del ICA de sociedades, frente al 39% con el reparto actual.

**Chequeo de nivel.** La tasa implícita promedio de B es 5,0 por mil sobre las declaraciones y cerca de 6,8 por mil sumando el ReteICA. El ICA de sociedades sobre los ingresos ordinarios nacionales es 4,7 por mil. La diferencia cuadra con que Bogotá tiene tarifas más altas que el promedio del país. Por eso se usan solo las partes.

## 4. Tamaño (`ica_tamano.csv`)

- En Bogotá, unos 2.000 grandes contribuyentes (cota superior; cerca del 1% de los 199.880 declarantes de ICA) pagan el **72%** del ICA declarado de 2023. Esa parte subió desde 63% en 2013 y estuvo entre 75% y 77% en 2019–2022.
- En la DIAN, las 1.844–2.459 sociedades más grandes tienen el 62–65% de los ingresos ordinarios de 2023, y las 6.147 más grandes, el 75%.
- Lectura: el ICA está **al menos tan concentrado** como los ingresos, así que el reparto por cuantil proporcional a los ingresos ordinarios no subestima mucho la parte del tope. Dos sesgos en sentidos opuestos:
  - El denominador de Bogotá incluye personas naturales, lo que baja la parte de los grandes.
  - El ReteICA, que retienen sobre todo los grandes a sus proveedores, hace que el ICA neto declarado de los pequeños se vea menor, lo que sube la parte de los grandes.
- La parte de los grandes contribuyentes en cada sector está en `ica_sector.csv`. Va de 22% en inmobiliario y 28% en servicios profesionales a 90% en financiero.

## Advertencias

1. Bogotá no es el país. Tiene tarifas propias, concentra sedes y tiene otra mezcla de actividades. El ajuste B corrige la concentración con el valor agregado del DANE, pero no las diferencias de tarifas entre municipios.
2. El último año con sectores es 2023. El 2024 de la simulación usa las partes de 2023, con un financiero inflado por las tasas de interés.
3. El ReteICA (26–28% del ICA de Bogotá) no tiene sector. Se supuso que se reparte como lo declarado, lo que probablemente subestima construcción y servicios a grandes empresas y al Estado.
4. Las dos cifras de caja de Bogotá (≈6,6 en 2023 al 18 de diciembre, y 6,93 en 2024) son de cortes de la SDH. La de 2023 es redondeada.
5. Las agrupaciones del DANE son 12, más gruesas que los 19 sectores: comercio incluye transporte y hoteles; administración pública incluye educación y salud.

## Fuentes

- SDH, datos abiertos: [Recaudo ICA Sector CIIU](https://datosabiertos.bogota.gov.co/dataset/recaudo-ica-sector-ciiuu), [Estadísticas Recaudo mensualizado ICA](https://datosabiertos.bogota.gov.co/dataset/estadisticas-recaudo-mensualizado-ica), [Recaudo RETEICA 2004–2019](https://datosabiertos.bogota.gov.co/dataset/recaudoreteica20042018bogota), [Contribuyentes ICA](https://datosabiertos.bogota.gov.co/dataset/estadisticas-recaudo-mensualizado-impuesto-ica).
- SDH, [indicadores de recaudo 2024](https://www.haciendabogota.gov.co/es/sdh/indicadores-de-recaudo-2024) (ICA $6.930.803 millones, corte 31-dic-2024) e [indicadores de recaudo 2023](https://www.haciendabogota.gov.co/es/sdh/indicadores-de-recaudo-2023) (ICA ≈ $6,6 billones, corte 18-dic-2023).
- Observatorio Fiscal SDH, [Boletín de impuestos, diciembre de 2025](https://observatoriofiscal.shd.gov.co/sites/default/files/documentos_analisis/Boletines/Impuestos/Boletin_Impuestos_diciembre_2025.pdf) (copia en `raw/web/`).
- DNP, [Presentación IDF Municipios 2024](https://colaboracion.dnp.gov.co/CDT/Desarrollo%20Territorial/CIFFIT_DocumentosPublicacion/PresentacionIDF_Municipios2024_DNP.pdf), p. 6 (copia en `raw/web/`).
- DANE, [Cuentas departamentales](https://www.dane.gov.co/index.php/estadisticas-por-tema/cuentas-nacionales/cuentas-nacionales-departamentales), anexo de valor agregado por actividad, 2005–2025pr (`raw/dane/`).
