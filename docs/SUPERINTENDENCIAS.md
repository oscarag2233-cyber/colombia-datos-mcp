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
| Las tres | Datos abiertos en datos.gov.co | El sandbox de desarrollo no alcanza el portal; conjuntos no listados. | `datos_gov_catalogo` y `datos_gov_consultar`, por probar en vivo |

## 3. Qué se implementó

- `datos_gov_catalogo(entidad, texto, limite, pagina)`. Busca conjuntos en el catálogo de datos.gov.co. Acepta los alias `sic`, `superfinanciera` y `supersalud`. El nombre de la entidad funciona como texto de búsqueda y no como filtro exacto; cada resultado trae `atribucion` y `propietario` para juzgar su procedencia.
- `datos_gov_consultar(dataset, where, q, select, orden, limite, pagina)`. Consulta un conjunto por su ID Socrata (`xxxx-xxxx`) con filtros SoQL opcionales, hasta 100 filas por página.
- Ambas devuelven `verified_endpoint = false` hasta validarse en vivo, y la segunda advierte que los conjuntos pueden contener datos personales (Ley 1581 de 2012; verificar texto y vigencia en SUIN-Juriscol).

## 4. Siguientes pasos

1. En un equipo con acceso, ejecutar `python scripts/capturar_superintendencias.py` y compartir la carpeta `data/capturas/<fecha-hora>/`. El script solo hace peticiones GET a páginas y archivos estáticos públicos.
2. Con esa captura, escribir los lectores de estados de la SIC y de Relatoría Inteligente hacia el índice local (`store.insertar` exige `url_oficial` y `fecha_consulta`).
3. Confirmar manualmente en el portal de Supersalud si existe consulta pública de procesos jurisdiccionales.
4. Cuando se valide el catálogo, quitar la marca de no verificado y registrar en el README los conjuntos útiles de cada entidad.

## Referencias

Superintendencia de Industria y Comercio. (s. f.). *Notificaciones, Asuntos Jurisdiccionales*. https://sedeelectronica.sic.gov.co/temas/asuntos-jurisdiccionales/notificaciones

Superintendencia de Industria y Comercio. (s. f.). *Servicios*. https://sedeelectronica.sic.gov.co/servicios

Superintendencia Financiera de Colombia. (s. f.). *Consulta tu proceso judicial*. https://www.superfinanciera.gov.co/publicaciones/10105184/consumidor-financierofunciones-jurisdiccionales-consulta-de-expediente-10105184/

Superintendencia Financiera de Colombia. (s. f.). *Fallos segunda instancia, Relatoría Inteligente*. https://www.superfinanciera.gov.co/publicaciones/10115943/fallos-segunda-instancia/

Superintendencia Financiera de Colombia. (s. f.). *Información estadística mensual de quejas*. https://www.superfinanciera.gov.co/publicaciones/11130

Superintendencia Nacional de Salud. (s. f.). *Compilación Jurídica SuperSalud (normograma)*. https://normograma.supersalud.gov.co/compilacion/docs/concepto_supersalud_0231271_2024.htm
