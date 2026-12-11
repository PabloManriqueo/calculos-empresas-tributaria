# 4x1000 (GMF): qué publica la DIAN y cuánto pagan las empresas

Script: `scripts/08_gmf.py` (correr con `python -I`). Insumos en `insumos/gmf/raw/`. Cifras en pesos corrientes.

## 1. Qué publica la DIAN

En https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx, sección "Gravamen a los Movimientos Financieros", solo hay un tipo de archivo: **Agregados_GMF_AG_aaaa.xlsx, de 2015 a 2025**. Los once quedaron en `insumos/gmf/raw/`. Los de 2024 y 2025 son idénticos (mismo MD5) a los de `datos_dian/raw/`.

- **Qué son.** Sumas de las declaraciones del GMF (formulario 410), que presentan los **agentes retenedores**: bancos, fiduciarias, comisionistas, cooperativas y el Banco de la República. Son unos 1.300 declarantes (1.300 en 2024 y 1.312 en 2025). No son los titulares de las cuentas.
- **"AG"** es año gravable. El GMF se declara cada semana y el archivo suma las declaraciones del año calendario. Corte de 2024: 6 de febrero de 2025. Corte de 2025: 4 de febrero de 2026. Son cifras provisionales.
- **Unidades:** millones de pesos corrientes.
- **Hojas:** Índice, Definiciones, Casillas, Formulario, "Ag Dirección Seccional" (Grandes Contribuyentes, Medellín, Cali, Bogotá, Bucaramanga y Otros) y "Ag Total". Cada una da el valor gravado, el exento y el impuesto de cada una de las 12 casillas (el hecho generador), más la liquidación: impuesto a cargo, impuesto descontable, saldo a pagar y número de declarantes.
- **Qué no traen:** nada por titular (persona jurídica, natural, entidad pública o ESAL), nada por actividad económica (CIIU) y nada por tamaño.
  - La seccional es la **del agente retenedor**. Desde 2022 el 99% del impuesto cae en "Grandes Contribuyentes" porque allí están los bancos. No dice nada de quién paga.
- **Otros archivos de la página** (retención en la fuente F-350 e IVA F-300 por actividad) no incluyen el GMF. El formulario de renta F-110 no tiene un renglón de GMF, así que los agregados de renta tampoco sirven.
- **Lo único de la DIAN con algo por sector** es el Cuaderno de Trabajo 020, "Generalidades del GMF en Colombia" (Oficina de Estudios Económicos, octubre de 2007). Está en `raw/cuaderno_trabajo_GMF_DIAN.pdf`.
  - Su cuadro 6 estima cuántos puntos le suma a la tarifa efectiva de renta el que el GMF no sea deducible, por subsector, con datos de 2005–2006.
  - Total: 1,5 puntos. Va de 0,5 en minería a 3,0 en comercio al por mayor y vehículos; hoteles y restaurantes, 2,5; financiero, 1,1.
  - Supone que los ingresos brutos pasan por el sistema financiero, así que reparte por flujos. **No es una medición independiente** y tiene 20 años.
- **Otras fuentes consultadas que no traen el reparto:**
  - La Comisión de Expertos en Beneficios Tributarios (2021) solo da el GMF de una muestra de 2.597 grandes empresas en 2019: **3,3 puntos de la utilidad antes de impuestos**.
  - Las exposiciones de motivos de los proyectos de ley 132/2026C, 006/2026C y el de 2024 para desmontar el GMF no dan el reparto.
  - El proyecto sobre traslados entre cuentas propias (agosto de 2026) dice expresamente que "la DIAN y la Superintendencia Financiera no publican de manera desagregada" el recaudo del GMF.

## 2. Totales

| | AG 2024 | AG 2025 |
|---|---|---|
| Impuesto a cargo (casilla 66) | **$14,83 billones** | **$16,55 billones** |
| Impuesto descontable (anulaciones, reintegros, devoluciones) | 0,23 | 0,21 |
| Saldo a pagar (casilla 73) | 14,61 | 16,34 |
| Cuentas corrientes | 7,05 (47,5%) | 7,35 (44,4%) |
| Cuentas de ahorro | 6,39 (43,1%) | 7,66 (46,3%) |
| Cuenta de depósito en el Banco de la República | 0,48 (3,2%) | 0,50 (3,0%) |
| Débitos contables | 0,48 (3,2%) | 0,49 (3,0%) |
| Cancelación de CDT | 0,16 | 0,16 |
| Resto (carteras colectivas, cheques de gerencia, cambiarias, recaudo, otras) | 0,28 | 0,40 |

Serie del impuesto a cargo, en billones (`gmf_series_casillas.csv`): 2015: 6,98 · 2018: 7,91 · 2020: 8,31 · 2021: 10,09 · 2022: 13,10 · 2023: 14,25 · 2024: 14,83 · 2025: 16,55.

Desde 2015 el peso de las cuentas de ahorro sube de 29% a 46% y el de las corrientes baja de 61% a 44%. En 2025 el GMF de ahorro creció 20%, frente a 4% en corrientes. Coincide con la exención de 350 UVT sobre todas las cuentas de la persona (art. 881-1, desde diciembre de 2024) y con las fallas que hubo al aplicarla: una acción de grupo calcula un cobro cuestionado de $9,2 billones. Ese salto probablemente lo pagaron personas naturales.

Las cifras de la simulación ($14.833 y $16.552 miles de millones) son el impuesto a cargo. El GMF neto de reintegros es 1,5% menor.

## 3. Cuánto pagan las empresas (estimación; la DIAN no lo publica)

**Método** (`gmf_pj_estimacion.csv`): a cada casilla se le asigna una parte que pagan las sociedades, con tres escenarios (bajo, central y alto).

| Casilla | Parte de las sociedades: central (rango) | Por qué |
|---|---|---|
| Cuenta en el Banco de la República | 100% | La pagan las entidades financieras sobre sus propios recursos |
| Corrientes | 88% (80–95%) | Son sobre todo de empresas; incluyen entidades públicas y algunas personas |
| Ahorro | 62% (50–75%) | Las personas tienen exentos 350 UVT al mes (según la DIAN, las jurídicas no); las empresas usan mucho cuentas de ahorro para tesorería |
| Débitos contables | 70% (50–85%) | Incluye el abono de intereses a cuentas de ahorro, cuyo sujeto pasivo es la entidad financiera |
| CDT | 55% (45–65%) | La Superfinanciera reporta ~65% de los CDT en manos de personas jurídicas y oficiales (enero de 2024) |

**Resultado:**

| | Bajo | **Central** | Alto | Supuesto actual (65%) |
|---|---|---|---|---|
| 2024: GMF de sociedades | 9,75 (66%) | **11,24 (76%)** | 12,69 (86%) | 9,64 |
| 2025: GMF de sociedades | 10,71 (65%) | **12,40 (75%)**; 11,78 (71%) si el salto de ahorro de 2025 se atribuye a personas | 14,06 (85%) | 10,76 |

- El resto, unos $3,6 billones en 2024, lo pagan personas naturales, entidades públicas (con varias exenciones), ESAL y otros no declarantes de renta.
- **Lectura.** El 65% actual queda en el borde bajo del rango. El central es 75–76%. Si se adopta, el descuento del 50% sube unos $0,8 billones en 2024 y $0,8 billones en 2025, antes del tope por el impuesto a cargo.
- **Coherencia.** $11,2 billones de GMF equivalen a ~$2.800 billones de débitos gravados. Es del orden de los costos y gastos de las sociedades, unos $2.900 billones si al sector financiero se le cuentan los ingresos ordinarios en lugar de los gastos. Las sociedades también pagan con débitos inversión, deuda, dividendos y traslados entre bancos; a la vez, la depreciación, que entra en los costos y gastos, no mueve caja. La muestra de grandes contribuyentes de la DIAN (GMF de 3,3 puntos de la utilidad antes de impuestos, 2019) es del mismo orden que el central: 4,8% de la renta líquida gravable de todas las sociedades en 2019 y 5,3% en 2024.
- **Confianza: media-baja en el nivel.** El total nacional es dato (confianza alta). La parte de las sociedades depende de supuestos por casilla; lo más sensible es la parte de las cuentas de ahorro, que pesa 43–46%. Para cerrarlo con datos haría falta pedirle a la DIAN, por derecho de petición, el GMF certificado por titular: la información exógena de las entidades financieras trae el GMF por cuenta y titular, y el art. 881-1 obliga a reportarlo. También serviría el renglón de GMF del formato 2516 de conciliación fiscal, por CIIU y tamaño.

## 4. Por sector (`gmf_sector_2024.csv`, `gmf_sector_2025.csv`)

**No hay GMF por actividad en la DIAN.** Los archivos comparan tres repartos del mismo dato nacional, en millones de pesos:

- `gmf_actual`: el de la simulación, 65% del total por ingresos ordinarios.
- `gmf_alt_ing`: el total central (76%), con la cuenta del Banco de la República entera al sector financiero y el resto por ingresos ordinarios.
- **`gmf_alt_cg` (recomendado):** igual, pero el resto se reparte por costos y gastos (F-110), que se parecen más a los débitos que grava el 4x1000.
  - En el sector financiero se usa el ingreso ordinario, porque sus costos y gastos incluyen los intereses que paga, que son abonos y no débitos gravados.
  - Trae columnas con los escenarios bajo y alto.

Cada archivo trae además los ingresos ordinarios, los costos y gastos, GMF / ingresos ordinarios y la comparación con el supuesto actual.

**2024: qué cambia frente al supuesto actual** (con `gmf_alt_cg`):

| Sector | Hoy (miles de millones) | Alternativa | GMF / ingresos ordinarios (hoy 0,30% en todos) | Lectura |
|---|---|---|---|---|
| Financiero y seguros | 1.142 | **1.910** | 0,50% | **Subasignado** (−5,1 pp de participación): la cuenta del Banco de la República y los débitos propios no salen de los ingresos ordinarios |
| Administración pública y EPS | 324 | 477 | 0,44% | Subasignado: las EPS pagan mucho más de lo que facturan como ingreso ordinario |
| Comercio | 2.657 | 2.797 | 0,31% | **Sobreasignado en participación** (+2,7 pp); en nivel queda parecido |
| Manufactura | 1.746 | 1.906 | 0,32% | Sobreasignado en participación (+1,2 pp) |
| Transporte, información y comunicaciones, agro, servicios profesionales, inmobiliario | | | 0,29–0,31% | Algo sobreasignados en participación (+0,15 a +0,43 pp c/u) |
| Minería, construcción, electricidad, salud, educación, hoteles | | | 0,32–0,35% | Casi igual en participación; 13–17% más en nivel |

- En nivel, casi todos los sectores suben 5–15%, porque el total pasa del 65% al 76%. En participación, el gran cambio es que el **financiero pasa de 11,8% a 17,0%** y el resto pierde un poco, sobre todo comercio y manufactura.
- En 2025 el patrón es el mismo: financiero 1.940 frente a 1.187 hoy. Servicios profesionales es la excepción: sus ingresos ordinarios de 2025 saltan mucho más que sus costos (101,6 contra 60,5 billones), y el supuesto actual les da 38% más que la alternativa.
- Los sectores donde el GMF pesa más frente al impuesto de renta tienen poco impuesto. En 2024: administración pública y EPS, 6 veces su impuesto; educación, 78%; otros servicios, 71%. Ahí el descuento del 50% choca con el tope del impuesto a cargo (deslizador "Empresas que alcanzan a usar el descuento" en el artefacto).
- **Confianza baja en el reparto sectorial.** Es un proxy mejor razonado que el de hoy, no una medición. La DIAN de 2007 encontró el mismo orden que da un reparto por flujos: comercio, hoteles y textiles arriba; minería abajo.

## 5. Tamaño (`gmf_tamano_2024.csv`)

- Nada de la DIAN permite partir el GMF por tamaño. El archivo reparte el central por cuantiles de ingresos (AG 2024) con dos bases:

| Grupo | Ingresos ordinarios (parte) | Costos y gastos (parte) |
|---|---|---|
| 50% más pequeño | 0,1% | 0,2% |
| 50–90% | 5,7% | 4,7% |
| 90–99% | 19,1% | 15,5% |
| 99–99,9% | 26,5% | 21,5% |
| 0,1% más grande | 48,5% | 58,1% |

- El salto del 0,1% más grande con costos y gastos se debe a que allí están los bancos, cuyos gastos incluyen los intereses pagados. Por cuantil no se puede hacer la corrección del sector financiero, así que para tamaño conviene **mantener el reparto por ingresos ordinarios**.
- **Cualitativamente** el sesgo va al revés: las grandes tienen tesorería para usar operaciones exentas (traslados entre cuentas propias en la misma entidad, operaciones de liquidez y compensación en bolsa). Las pequeñas pagan desde el primer peso, sin umbral. Por peso de ingreso, las pequeñas probablemente pagan algo más de lo que les da un reparto proporcional. No hay dato para cuantificarlo.

## 6. GMF propio frente a GMF retenido a terceros

- Todo el F-410 es **GMF retenido por los agentes**, más el que pagan las propias entidades financieras como sujetos pasivos: la cuenta en el Banco de la República, los débitos contables propios (como el abono de intereses a cuentas de ahorro) y los cheques de gerencia con recursos propios.
- El total mezcla a todos los titulares: sociedades, personas, Estado y ESAL. El descuento del art. 74 solo cubre el GMF que **soporta la empresa como titular** de la cuenta (el que certifica el agente retenedor).
- **Lo que hay que evitar:**
  1. Atribuir a bancos y fiduciarias el GMF que retienen a sus clientes, porque eso los sobreasignaría. Aquí al sector financiero solo se le asigna entera la cuenta del Banco de la República, y el resto por su ingreso ordinario.
  2. Contar dos veces los pagos a terceros por cuenta de clientes de fiduciarias y comisionistas: ese GMF lo soporta el fideicomitente o cliente, que puede ser una empresa de cualquier sector.
  3. Las casillas de recaudo (convenios de recaudo) y de pagos a terceros son pequeñas: 0,1–0,6% del total.
- Los patrimonios autónomos y consorcios reciben el certificado a su nombre; en la práctica el descuento lo tomaría el fideicomitente o el consorciado.

## Fuentes

- DIAN, Agregados tributarios del GMF AG 2015–2025: https://www.dian.gov.co/dian/cifras/Paginas/TributosDIAN.aspx
- DIAN, Cuaderno de Trabajo 020 (2007): https://www.dian.gov.co/dian/cifras/cuadernos%20de%20trabajo/generalidades%20del%20gravamen%20a%20los%20movimientos%20financieros%20(gmf)%20en%20colombia..pdf
- Informe de la Comisión de Expertos en Beneficios Tributarios (2021), fig. 4.7: https://www.dian.gov.co/dian/Documents/Informe-Comite-Expertos-DIAN-OCDE2021.pdf
- Proyectos de ley sobre el GMF: P.L. 132/2026C (https://www.camara.gov.co/wp-content/uploads/2026/08/proyectos-ley/documentos/proyecto-36219/P.L.132-2026SC-ELIMINACION-GMF.pdf); P.L. 006/2026C (https://www.asocapitales.co/sites/default/files/files/proyectos-de-ley/editorial-20260923/pl-006-2026-c-se-desmonta-progresivamente-el-gravamen-a-los-movimientos-financieros-4-x-1000-se.pdf); proyecto sobre traslados entre cuentas propias, agosto de 2026 (https://www.enlegislacion.com/images/normatividad/09/pl_gmf_4x1000.pdf)
- Superintendencia Financiera, "Actualidad del Sistema Financiero Colombiano", enero de 2024 (CDT: 65,6% en personas jurídicas y entidades oficiales; copia alojada en fundpro.com): https://fundpro.com/wdpr/wp-content/uploads/2024/03/comsectorfinanciero012024.pdf
