"""Servidor MCP. Transporte stdio (Claude Desktop / Claude Code) o HTTP (conector remoto para
Claude y ChatGPT). Todas las herramientas son de solo lectura."""

from __future__ import annotations

import argparse
import os

from fastmcp import FastMCP

from . import alojado, store
from .envelope import envelope, error
from .sources import datos_abiertos, ofac, rama_judicial, rues, secop

mcp = FastMCP(
    "colombia-datos",
    instructions=(
        "Datos públicos de Colombia con trazabilidad. Cada respuesta trae fuente, URL y fecha de consulta. "
        "No completes ni reconstruyas datos ausentes. Si verified_endpoint es false, indícalo al usuario. "
        "Los resultados son borradores técnicos sujetos a verificación del abogado responsable."
    ),
)

# Pistas MCP (annotations) declaradas de forma explícita en las cuatro dimensiones.
# RO: herramientas que consultan servicios externos por HTTP GET (SECOP, OFAC, RUES, Rama Judicial).
# RO_LOCAL: herramientas que solo leen el índice local SQLite.
RO = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True}
RO_LOCAL = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}


@mcp.tool(annotations=RO)
async def secop_buscar_contratos(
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
    """Busca contratos estatales en SECOP II (datos.gov.co), los más recientes primero. Fechas en AAAA-MM-DD.
    Respuesta resumida por defecto; omite documentos de personas naturales."""
    try:
        return await secop.buscar_contratos(
            texto, documento_proveedor, nit_entidad, departamento, desde, hasta, limite, pagina,
            campos_completos=campos_completos, incluir_sin_firma=incluir_sin_firma,
        )
    except Exception as e:  # noqa: BLE001
        return error("SECOP II", str(e), hint="Ejecute secop_describir_dataset y valide los nombres de columna.")


@mcp.tool(annotations=RO)
async def secop_buscar_procesos(texto: str = "", nit_entidad: str = "", limite: int = 20, pagina: int = 1) -> dict:
    """Busca procesos de contratación (licitaciones, convocatorias) en SECOP II."""
    try:
        return await secop.buscar_procesos(texto, nit_entidad, limite, pagina)
    except Exception as e:  # noqa: BLE001
        return error("SECOP II procesos", str(e))


@mcp.tool(annotations=RO)
async def secop_describir_dataset(dataset: str = "secop2_contratos") -> dict:
    """Devuelve columnas y metadatos reales de un dataset de datos.gov.co (clave configurada o ID Socrata)."""
    try:
        return await secop.describir(dataset)
    except Exception as e:  # noqa: BLE001
        return error("datos.gov.co", str(e))


@mcp.tool(annotations=RO)
async def datos_gov_catalogo(
    entidad: str = "", texto: str = "", limite: int = 10, pagina: int = 1, solo_coincidentes: bool = False
) -> dict:
    """Busca conjuntos de datos abiertos en datos.gov.co por entidad (alias: sic, superfinanciera, supersalud) o texto.
    Prioriza los conjuntos cuyo propietario es la entidad; solo_coincidentes=true descarta los demás."""
    try:
        return await datos_abiertos.catalogo_buscar(entidad, texto, limite, pagina, solo_coincidentes)
    except Exception as e:  # noqa: BLE001
        return error("datos.gov.co (catálogo)", str(e), hint="El catálogo puede estar fuera de línea o haber cambiado.")


@mcp.tool(annotations=RO)
async def datos_gov_consultar(
    dataset: str, where: str = "", q: str = "", select: str = "", orden: str = "", limite: int = 20, pagina: int = 1
) -> dict:
    """Consulta un conjunto de datos.gov.co por su ID (formato xxxx-xxxx) con filtros SoQL opcionales."""
    try:
        return await datos_abiertos.consultar(dataset, where, q, select, orden, limite, pagina)
    except Exception as e:  # noqa: BLE001
        return error(
            "datos.gov.co", str(e), hint="Valide el ID con datos_gov_catalogo y las columnas con secop_describir_dataset."
        )


@mcp.tool(annotations=RO)
async def sanciones_ofac_cribar(nombre: str, umbral: int = 85, limite: int = 10) -> dict:
    """Criba un nombre contra la lista SDN de OFAC (con alias). Es un indicio, no una determinación."""
    try:
        return await ofac.screen(nombre, umbral, limite)
    except Exception as e:  # noqa: BLE001
        return error("OFAC", str(e))


@mcp.tool(annotations=RO)
async def empresas_buscar(nit: str = "", nombre: str = "", limite: int = 10) -> dict:
    """Busca datos básicos de una empresa en el extracto abierto del RUES (requiere DS_RUES_ABIERTO)."""
    try:
        return await rues.buscar_empresa(nit, nombre, limite)
    except Exception as e:  # noqa: BLE001
        return error("RUES abierto", str(e))


@mcp.tool(annotations=RO)
async def procesos_consultar_radicado(radicado: str, solo_activos: bool = False) -> dict:
    """Consulta un proceso judicial por radicado de 23 dígitos (consulta pública; API interna del portal)."""
    try:
        return await rama_judicial.consultar_radicado(radicado, solo_activos)
    except Exception as e:  # noqa: BLE001
        return error("Rama Judicial", str(e))


@mcp.tool(annotations=RO)
async def procesos_actuaciones(radicado: str, pagina: int = 1) -> dict:
    """Lista las actuaciones de un proceso judicial por radicado de 23 dígitos (consulta pública)."""
    try:
        return await rama_judicial.consultar_actuaciones(radicado, pagina)
    except Exception as e:  # noqa: BLE001
        return error("Rama Judicial", str(e))


@mcp.tool(annotations=RO_LOCAL)
def jurisprudencia_buscar_local(texto: str, tipo: str = "", limite: int = 10) -> dict:
    """Busca en el índice local de jurisprudencia y normas cargadas por el titular desde fuentes oficiales.

    Si no hay resultados responda literalmente: «No se encontró jurisprudencia oficial disponible.»
    """
    res = store.buscar(texto, tipo, limite)
    notas = [] if res else ["No se encontró jurisprudencia oficial disponible."]
    return envelope(
        source="Índice local (cargado por el titular)",
        dataset="indice_local.sqlite",
        url="local",
        results=res,
        notes=notas,
    )


@mcp.tool(annotations=RO_LOCAL)
def indice_local_estado() -> dict:
    """Cantidad de documentos del índice local por tipo."""
    return store.estadisticas()


def configurar_alojado() -> None:
    """Ajustes del modo alojado: sin herramientas de índice local y con comprobación de salud."""
    from starlette.responses import JSONResponse

    mcp.disable(names=set(alojado.HERRAMIENTAS_LOCALES))

    @mcp.custom_route("/health", methods=["GET"])
    async def salud(_request):  # noqa: ANN001
        return JSONResponse({"estado": "ok", "modo": "alojado"})


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--http", action="store_true", help="Sirve por HTTP (conector remoto) en lugar de stdio")
    p.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    p.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    a = p.parse_args()
    if alojado.es_modo_alojado() and not a.http:
        p.error("DATOS_CO_MODO=alojado solo aplica con --http.")
    if a.http and alojado.es_modo_alojado():
        from starlette.middleware import Middleware

        configurar_alojado()
        hosts = [h.strip() for h in os.getenv("DATOS_CO_HOSTS_PERMITIDOS", "").split(",") if h.strip()]
        mcp.run(
            transport="http", host=a.host, port=a.port, show_banner=False, log_level="warning",
            stateless_http=True, middleware=[Middleware(alojado.LimitePorIP)],
            allowed_hosts=hosts or None,
            uvicorn_config={"access_log": False},  # no se registran las peticiones
        )
    elif a.http:
        mcp.run(transport="http", host=a.host, port=a.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
