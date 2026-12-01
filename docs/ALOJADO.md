# Servidor alojado por URL (modo `alojado`)

Borrador técnico sujeto a verificación y revisión final por el abogado responsable.
Fecha de elaboración: 30 de noviembre de 2026.

## 1. Alcance decidido

Decisión del titular del proyecto (30-nov-2026): ofrecer por URL **todas las herramientas menos las del índice local**, con acceso **abierto y límite de uso por IP**, alojado en Railway a cargo del titular.

| Herramienta | En el servidor alojado | Observación |
|---|---|---|
| `secop_buscar_contratos`, `secop_buscar_procesos`, `secop_describir_dataset` | Sí | Datos abiertos de datos.gov.co. |
| `datos_gov_catalogo`, `datos_gov_consultar` | Sí | Idem. |
| `empresas_buscar` | Sí | Extracto abierto del RUES. |
| `sanciones_ofac_cribar` | Sí | El nombre cribado es sensible (ver 3). |
| `procesos_consultar_radicado`, `procesos_actuaciones` | Sí | Riesgo de bloqueo de IP y exposición de radicados (ver 3). |
| `jurisprudencia_buscar_local`, `indice_local_estado` | No | Dependen del índice de cada titular; se deshabilitan. |

Nueve herramientas en total. La instalación local (extensión `.mcpb`) sigue ofreciendo las once.

## 2. Qué hace el modo alojado

Se activa con `DATOS_CO_MODO=alojado` y `--http`; sin esa variable el comportamiento no cambia.

- Límite por IP (ventana deslizante de un minuto; 60 pedidos por defecto, `DATOS_CO_PEDIDOS_POR_MINUTO`). Responde 429 con `Retry-After`. Los contadores viven solo en memoria.
- Tamaño máximo de cuerpo de 64 KB (`DATOS_CO_MAX_CUERPO`), con respuesta 413. Solo se comprueba cuando el cliente declara `Content-Length`.
- Servidor sin estado de sesión (`stateless_http`), lo que permite reinicios y varias réplicas.
- Sin registro de peticiones (`access_log` desactivado y nivel de registro `warning`). Probado localmente el 30-nov-2026: tras 20 peticiones, incluida una consulta con un nombre de 300 caracteres, el registro del proceso no contenía argumentos.
- `GET /health` para la comprobación de salud; no consume cuota.
- Se endurecieron entradas: el ID de `secop_describir_dataset` debe tener formato `xxxx-xxxx` y el nombre de OFAC no puede superar 200 caracteres.
- `DATOS_CO_HOSTS_PERMITIDOS` (lista separada por comas) restringe los encabezados `Host` aceptados; opcional.

## 3. Riesgos asumidos con este alcance

1. **Confidencialidad de los usuarios.** El servidor recibe, en memoria y durante la petición, los radicados, NIT y nombres que se consultan. El proyecto no los guarda, pero la **plataforma de alojamiento** puede conservar metadatos de las peticiones (por ejemplo, IP y rutas). Qué conserva Railway y por cuánto tiempo está **pendiente de verificación** en su documentación oficial antes de redactar el aviso definitivo.
2. **Cribado OFAC.** Revela qué contrapartes está evaluando un abogado o una empresa; es información reservada para quien la consulta.
3. **Rama Judicial.** Todas las consultas saldrían de una sola IP del servidor; el portal podría limitarla o bloquearla sin aviso, y dejaría de funcionar para todos los usuarios a la vez. Además la consulta por radicado identifica casos concretos.
4. **Protección de datos personales.** Si el servicio trata datos personales de terceros (por ejemplo, el nombre de una persona cribada), el titular debe analizar su posición como responsable o encargado y las obligaciones que correspondan (Ley 1581 de 2012; verificar texto y vigencia en SUIN-Juriscol). Este documento no resuelve esa cuestión.
5. **Costo.** El acceso abierto expone el gasto mensual a un uso abusivo; el límite por IP lo mitiga, no lo elimina. Un cliente puede cambiar de IP.
6. **Supuesto sin verificar.** La IP del cliente se toma como el último elemento de `X-Forwarded-For`. Hay que confirmarlo tras el primer despliegue con una petición real; si es incorrecto, el límite podría aplicarse a todos los usuarios como si fueran uno solo.

## 4. Despliegue en Railway (pasos)

El `Dockerfile` está en la raíz. No se pudo construir en el entorno de desarrollo (sin Docker); la primera construcción en Railway es la prueba.

1. Crear un proyecto en Railway y conectar el repositorio de GitHub.
2. Verificar que use el `Dockerfile` y definir la ruta de salud `/health`.
3. Variables opcionales: `DATOS_CO_PEDIDOS_POR_MINUTO`, `DATOS_CO_HOSTS_PERMITIDOS`.
4. Generar el dominio público y probar `GET /health`.
5. En Claude: Customize > Connectors > Add custom connector, URL `https://<dominio>/mcp`, autenticación **No sign-in**.
6. Probar una consulta de cada herramienta y verificar el comportamiento del límite desde dos IP distintas.

## 5. Aviso de privacidad (borrador, con marcadores)

> **Aviso de privacidad del servidor alojado de colombia-datos-mcp.** [RESPONSABLE] opera este servidor para consultar fuentes públicas colombianas. Las consultas que usted envía (por ejemplo, NIT, nombres o números de radicado) se reenvían a la fuente pública correspondiente para obtener la respuesta. [RESPONSABLE] no almacena el contenido de las consultas ni su resultado. El servicio mantiene en memoria contadores temporales de uso por dirección IP, que se descartan en un minuto. El proveedor de alojamiento ([PROVEEDOR]) puede conservar registros técnicos de las conexiones según sus propias condiciones. No use este servicio para información que deba mantenerse reservada; para ello instale la extensión local, que ejecuta todo en su equipo. Contacto: [CORREO]. Fecha de vigencia: [FECHA].

Pendiente de revisión jurídica antes de publicarse: la finalidad, la base de legitimación y la identificación del responsable.

## 6. Alternativa de menor riesgo

Si la revisión de 3 y 4 aconseja reducir exposición, bastaría deshabilitar en el servidor alojado `sanciones_ofac_cribar`, `procesos_consultar_radicado` y `procesos_actuaciones` (por ejemplo, añadiéndolas a `HERRAMIENTAS_LOCALES` en `alojado.py`) y dejar solo datos abiertos masivos.

## Referencias

Anthropic. (s. f.). *Add a connector that isn't in the directory*. Claude. https://claude.com/docs/connectors/custom/add-unlisted.md (consultado el 30 de noviembre de 2026).

OpenAI. (s. f.). *ChatGPT Developer mode*. OpenAI Developers. https://developers.openai.com/api/docs/guides/developer-mode.md (consultado el 30 de noviembre de 2026).

Railway. (s. f.). *Pricing plans*. Railway Docs. https://docs.railway.com/pricing/plans.md (consultado el 30 de noviembre de 2026).

Ley 1581 de 2012. Por la cual se dictan disposiciones generales para la protección de datos personales. Colombia. (Texto y vigencia pendientes de verificación en SUIN-Juriscol).
