"""Contratación pública (SECOP II) vía datos.gov.co.

Verificado el 2026-10-29 contra los metadatos vivos (api/views/<id>.json):
  * jbjy-vk9h «SECOP II - Contratos Electrónicos»: existen nombre_entidad, nit_entidad (NUMÉRICO),
    departamento, fecha_de_firma, documento_proveedor, proveedor_adjudicado, valor_del_contrato.
  * p6dx-8zbt «SECOP II - Procesos de Contratación»: nit_entidad es TEXTO.
Probado en vivo el 2026-11-30 desde el equipo del usuario: búsqueda por texto, rango de fechas de firma y
orden descendente por fecha. Sin probar en vivo: filtros por documento del proveedor, NIT de la entidad y
departamento. Hallazgos de esa prueba: `fecha_de_firma` viene vacía en contratos aún no firmados (con orden
descendente, Socrata pone primero los valores vacíos); y el conjunto incluye números de documento de
personas naturales, que esta herramienta omite (ver `_anonimizar`).
Los nombres se centralizan en COLS; `secop_describir_dataset` permite revalidarlos.
"""

from __future__ import annotations

import re

from .. import config, socrata
from ..envelope import envelope, error

ID_RE = re.compile(r"^[a-z0-9]{4}-[a-z0-9]{4}$")

COLS = {
    "nit_entidad": "nit_entidad",
    "entidad": "nombre_entidad",
    "proveedor_doc": "documento_proveedor",
    "proveedor": "proveedor_adjudicado",
    "departamento": "departamento",
    "fecha_firma": "fecha_de_firma",
    "valor": "valor_del_contrato",
}

NOTA_VALIDACION = (
    "Columnas verificadas contra el esquema vivo el 2026-10-29. Probado en vivo el 2026-11-30: texto, rango de "
    "fechas de firma y orden por fecha. Sin probar en vivo: documento_proveedor, nit_entidad y departamento. "
    "Si una consulta falla, ejecute secop_describir_dataset y ajuste COLS en sources/secop.py."
)
NOTA_PERSONALES = (
    "Se omiten los números de documento de personas naturales (proveedor, representante legal, ordenadores, "
    "supervisor) y de cuenta bancaria (Ley 1581 de 2012; verificar texto y vigencia en SUIN-Juriscol). "
    "Los nombres se conservan porque el SECOP los publica; minimice su uso."
)
NOTA_SIN_FIRMA = (
    "Por defecto solo se listan contratos con fecha de firma. Use incluir_sin_firma=true para ver también los "
    "que aún no la tienen (por ejemplo, «En aprobación»)."
)
OMITIDO = "[omitido: dato personal]"

# Proyección por defecto: el conjunto tiene unas 90 columnas, casi todas vacías o «No definido».
# Los nombres provienen de una respuesta real del conjunto (2026-11-30).
CAMPOS_RESUMEN = (
    "id_contrato, referencia_del_contrato, estado_contrato, nombre_entidad, nit_entidad, departamento, ciudad, "
    "tipo_de_contrato, modalidad_de_contratacion, fecha_de_firma, fecha_de_inicio_del_contrato, "
    "fecha_de_fin_del_contrato, valor_del_contrato, tipodocproveedor, documento_proveedor, proveedor_adjudicado, "
    "objeto_del_contrato, urlproceso"
)
# Campos con identificadores de personas o cuentas, que se omiten aunque se pidan los campos completos.
CAMPOS_IDENTIFICADORES = (
    "identificaci_n_representante_legal",
    "n_mero_de_documento_ordenador_del_gasto",
    "n_mero_de_documento_supervisor",
    "n_mero_de_documento_ordenador_de_pago",
    "n_mero_de_cuenta",
)
SIN_DATO = {"", "no definido", "sin descripcion", "no aplica"}


def _anonimizar(fila: dict) -> dict:
    """Omite documentos de personas naturales y cuentas; deja intactos NIT de personas jurídicas."""
    fila = dict(fila)
    tipo = str(fila.get("tipodocproveedor", "")).strip().upper()
    doc = fila.get("documento_proveedor")
    if doc is not None and tipo != "NIT" and str(doc).strip().lower() not in SIN_DATO:
        fila["documento_proveedor"] = OMITIDO
    for campo in CAMPOS_IDENTIFICADORES:
        valor = fila.get(campo)
        if valor is not None and str(valor).strip().lower() not in SIN_DATO:
            fila[campo] = OMITIDO
    return fila


def _clean_doc(value: str) -> str:
    return "".join(ch for ch in value if ch.isalnum())


async def buscar_contratos(
    texto: str = "",
    documento_proveedor: str = "",
    nit_entidad: str = "",
    departamento: str = "",
    desde: str = "",
    hasta: str = "",
    limite: int = 20,
    pagina: int = 1,
    campos_completos: bool = False,
    incluir_sin_firma: bool = False,
) -> dict:
    ds = config.DATASETS["secop2_contratos"]
    clauses: list[str] = []
    if documento_proveedor:
        clauses.append(f"{COLS['proveedor_doc']} = {socrata.sql_quote(_clean_doc(documento_proveedor))}")
    if nit_entidad:
        nit = "".join(ch for ch in nit_entidad if ch.isdigit())
        if nit:  # en este dataset nit_entidad es numérico (verificado 2026-10-29)
            clauses.append(f"{COLS['nit_entidad']} = {int(nit)}")
    if departamento:
        clauses.append(f"upper({COLS['departamento']}) = {socrata.sql_quote(departamento.upper())}")
    if desde:
        clauses.append(f"{COLS['fecha_firma']} >= {socrata.sql_quote(desde + 'T00:00:00')}")
    if hasta:
        clauses.append(f"{COLS['fecha_firma']} <= {socrata.sql_quote(hasta + 'T23:59:59')}")
    sin_firma_excluidos = not incluir_sin_firma and not (desde or hasta)
    if sin_firma_excluidos:
        clauses.append(f"{COLS['fecha_firma']} IS NOT NULL")
    rows = await socrata.query(
        ds,
        where=socrata.build_where(clauses),
        q=texto or None,
        select=None if campos_completos else CAMPOS_RESUMEN,
        order=f"{COLS['fecha_firma']} DESC",
        limit=limite,
        offset=(max(pagina, 1) - 1) * limite,
    )
    notas = [NOTA_VALIDACION, NOTA_PERSONALES]
    if sin_firma_excluidos:
        notas.append(NOTA_SIN_FIRMA)
    if not campos_completos:
        notas.append("Respuesta resumida; use campos_completos=true para todas las columnas del conjunto.")
    return envelope(
        source="SECOP II (datos.gov.co)",
        dataset=ds,
        url=socrata.resource_url(ds),
        results=[_anonimizar(r) for r in rows],
        verified=True,
        notes=notas,
    )


async def buscar_procesos(texto: str = "", nit_entidad: str = "", limite: int = 20, pagina: int = 1) -> dict:
    ds = config.DATASETS["secop2_procesos"]
    clauses = []
    if nit_entidad:
        clauses.append(f"nit_entidad = {socrata.sql_quote(_clean_doc(nit_entidad))}")
    rows = await socrata.query(
        ds,
        where=socrata.build_where(clauses),
        q=texto or None,
        limit=limite,
        offset=(max(pagina, 1) - 1) * limite,
    )
    return envelope(
        source="SECOP II procesos (datos.gov.co)",
        dataset=ds,
        url=socrata.resource_url(ds),
        results=rows,
        verified=False,
        notes=[NOTA_VALIDACION],
    )


async def describir(dataset_key: str = "secop2_contratos") -> dict:
    ds = (config.DATASETS.get(dataset_key) or dataset_key).strip()
    if not ID_RE.match(ds):
        return error("datos.gov.co (metadatos)", "ID de conjunto inválido; debe tener el formato xxxx-xxxx.")
    meta = await socrata.describe(ds)
    return envelope(
        source="datos.gov.co (metadatos)", dataset=ds, url=meta["url"], results=meta, as_of=str(meta.get("rowsUpdatedAt"))
    )
