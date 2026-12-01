# Integración de las Superintendencias (SIC, Superfinanciera y Supersalud)

Borrador técnico sujeto a verificación y revisión final por el abogado responsable.
Fecha de consulta de las fuentes: 30 de noviembre de 2026.

## 1. Alcance y criterio

Se distinguen dos clases de «procesos». Los **jurisdiccionales** (funciones que la ley atribuye a la Superintendencia como juez, por ejemplo protección al consumidor o competencia desleal) y los **administrativos** (investigaciones, sanciones, trámites). Lo localizado hasta ahora es sobre todo jurisdiccional. El fundamento normativo de cada competencia debe verificarse en SUIN-Juriscol antes de citarlo.

Se mantienen los límites de `ARQUITECTURA.md`: no se evade CAPTCHA ni se inicia sesión, no se consultan procesos reservados y no se completan campos ausentes.

## 2. Estado por fuente

| Entidad | Fuente | Hallazgo (30-nov-2026) | Estado |
|---|---|---|---|
| SIC | Estados, fijaciones y sentencias de Asuntos Jurisdiccionales | Listado paginado con filtros de fecha, clasificación y tipo, y PDF individuales. Sin búsqueda por radicado ni señal de CAPTCHA. | Lector pendiente de la estructura real |
| SIC | Consulta externa de trámites, relatoría y buscador de actos administrativos | Aplicaciones de una sola página; campos, verificaciones y API no observados. | Pendiente de captura |
| SIC | Sitio de partes (demandas de consumidor) | Para las partes, presumiblemente con credenciales. | Excluida |
| Superfinanciera | Consulta de expediente jurisdiccional | Exige identificación del demandante, radicación enviada al teléfono registrado y CAPTCHA. | Excluida |
| Superfinanciera | Relatoría Inteligente (fallos y segunda instancia) | Buscador con filtros por descriptor, producto, norma, año y número de proceso, y descarga de providencias. | Lector pendiente de la estructura real |
| Superfinanciera | Estadísticas de quejas | Archivos mensuales desde 2006 y tablero; formato y campos sin confirmar. | Pendiente |
| Supersalud | Consulta de procesos jurisdiccionales | No se localizó portal público de consulta. | Pendiente de verificación manual |
| Supersalud | Normograma | URL estables de conceptos y resoluciones. | Candidata a cargador de normas (Fase 2) |
| Las tres | Datos abiertos en datos.gov.co | Catálogo probado en vivo el 30-nov-2026 (ver 2.1). | `datos_gov_catalogo` y `datos_gov_consultar` verificados |

### 2.1. Conjuntos localizados en datos.gov.co (30-nov-2026)

Prueba hecha con la extensión instalada en Claude Desktop. Se leyeron los nombres de columnas del catálogo; **no se consultaron las filas** de estos conjuntos. Los totales del catálogo cuentan coincidencias de texto, no conjuntos de cada entidad.

| Entidad | ID | Conjunto | Observación |
|---|---|---|---|
| SIC | `3faq-g9ig` | Demandas de Protección al Consumidor admitidas y terminadas (Asuntos Jurisdiccionales) | Fechas de presentación, admisión y terminación, tipo de trámite y consecutivo. Sin partes ni radicado judicial: sirve para estadística, no para seguir un caso. |
| SIC | `73dx-n59j` | Sanciones impuestas en firme | Incluye radicado, valor y multado; revisar datos personales. |
| Superfinanciera | `y8u7-q37x`, `hjqv-fp48` | Quejas contra entidades vigiladas | Estadística de quejas por entidad, producto y motivo. |
| Superfinanciera | `sr9n-792w` | Entidades vigiladas | Incluye correo y representante legal; revisar datos personales. |
| Supersalud | `5d75-m65q`, `87hk-9786`, `gyyd-6h6d` | Esquema de publicación, activos de información e índice de información reservada | Inventarios propios; no se localizó un conjunto de procesos en los primeros 10 resultados. |

Observaciones de la prueba: el nombre de la entidad no filtra con exactitud (un conjunto de otra entidad apareció con atribución SIC); por eso cada resultado trae `coincidencia_entidad`. En SECOP, `fecha_de_firma` viene vacía en contratos no firmados y el orden descendente los ponía primero; la herramienta ahora los excluye por defecto (`incluir_sin_firma`) y omite números de documento de personas naturales.

## 3. Qué se implementó

- `datos_gov_catalogo(entidad, texto, limite, pagina)`. Busca conjuntos en el catálogo de datos.gov.co. Acepta los alias `sic`, `superfinanciera` y `supersalud`. El nombre de la entidad funciona como texto de búsqueda y no como filtro exacto; cada resultado trae `atribucion` y `propietario` para juzgar su procedencia.
- `datos_gov_consultar(dataset, where, q, select, orden, limite, pagina)`. Consulta un conjunto por su ID Socrata (`xxxx-xxxx`) con filtros SoQL opcionales, hasta 100 filas por página.
- Ambas se probaron en vivo el 30 de noviembre de 2026 y devuelven `verified_endpoint = true`; la segunda advierte que los conjuntos pueden contener datos personales (Ley 1581 de 2012; verificar texto y vigencia en SUIN-Juriscol). `datos_gov_catalogo` acepta `solo_coincidentes` para descartar conjuntos de otras entidades.

## 4. Siguientes pasos

1. En un equipo con acceso, ejecutar `python scripts/capturar_superintendencias.py` y compartir la carpeta `data/capturas/<fecha-hora>/`. El script solo hace peticiones GET a páginas y archivos estáticos públicos.
2. Con esa captura, escribir los lectores de estados de la SIC y de Relatoría Inteligente hacia el índice local (`store.insertar` exige `url_oficial` y `fecha_consulta`).
3. Confirmar manualmente en el portal de Supersalud si existe consulta pública de procesos jurisdiccionales.
4. Consultar las filas de `3faq-g9ig` y de los conjuntos de quejas para confirmar columnas y calidad, y decidir cuáles se documentan como fuentes recomendadas.

## Referencias

Superintendencia de Industria y Comercio. (s. f.). *Notificaciones, Asuntos Jurisdiccionales*. https://sedeelectronica.sic.gov.co/temas/asuntos-jurisdiccionales/notificaciones

Superintendencia de Industria y Comercio. (s. f.). *Servicios*. https://sedeelectronica.sic.gov.co/servicios

Superintendencia Financiera de Colombia. (s. f.). *Consulta tu proceso judicial*. https://www.superfinanciera.gov.co/publicaciones/10105184/consumidor-financierofunciones-jurisdiccionales-consulta-de-expediente-10105184/

Superintendencia Financiera de Colombia. (s. f.). *Fallos segunda instancia, Relatoría Inteligente*. https://www.superfinanciera.gov.co/publicaciones/10115943/fallos-segunda-instancia/

Superintendencia Financiera de Colombia. (s. f.). *Información estadística mensual de quejas*. https://www.superfinanciera.gov.co/publicaciones/11130

Superintendencia de Industria y Comercio. (2026). *Demandas de Protección al Consumidor admitidas y terminadas por la Delegatura para Asuntos Jurisdiccionales* [Conjunto de datos 3faq-g9ig]. Datos Abiertos Colombia. https://www.datos.gov.co/d/3faq-g9ig (consultado el 30 de noviembre de 2026).

Superintendencia Nacional de Salud. (s. f.). *Compilación Jurídica SuperSalud (normograma)*. https://normograma.supersalud.gov.co/compilacion/docs/concepto_supersalud_0231271_2024.htm
