"""Datos abiertos de datos.gov.co: descubrimiento de conjuntos (catálogo Socrata) y consulta genérica por ID.

Sirve para cualquier entidad que publique en el portal, en particular las Superintendencias de Industria
y Comercio (SIC), Financiera (SFC) y Nacional de Salud (Supersalud), cuyos conjuntos no se conocían al
construir la primera versión.

Estado de verificación (2026-11-30). El catálogo (`https://api.us.socrata.com/api/catalog/v1`) y la consulta
por ID se probaron en vivo ese día desde el equipo del usuario (extensión instalada en Claude Desktop): el
catálogo devolvió conjuntos de las tres Superintendencias y la consulta con `select`, `where` y `orden`
respondió filas reales. El lector se limita a campos presentes; no completa ausentes.
Limitación observada: el nombre de la entidad solo actúa como texto de búsqueda, de modo que aparecen
conjuntos de otras entidades. Por eso cada resultado trae `coincidencia_entidad` y se ordena primero lo que
publica la entidad pedida (solo dentro de la página devuelta).

Aviso de datos personales. Un conjunto abierto puede contener datos personales (Ley 1581 de 2012; verificar
texto y vigencia en SUIN-Juriscol antes de citar). La herramienta no los filtra, porque no puede
distinguirlos con certeza; el usuario debe minimizar su uso y finalidad.
"""

from __future__ import annotations

import re
import unicodedata

import httpx

from .. import config, socrata
from ..envelope import envelope, error

ID_RE = re.compile(r"^[a-z0-9]{4}-[a-z0-9]{4}$")
MAX_EXPR = 500  # longitud máxima de las expresiones SoQL que recibe la herramienta

# Alias cortos para las entidades que motivaron esta fuente.
ENTIDADES = {
    "sic": "Superintendencia de Industria y Comercio",
    "superindustria": "Superintendencia de Industria y Comercio",
    "sfc": "Superintendencia Financiera de Colombia",
    "superfinanciera": "Superintendencia Financiera de Colombia",
    "supersalud": "Superintendencia Nacional de Salud",
}

# Claves con las que cada entidad aparece como propietario o atribución en el catálogo (observado 2026-11-30).
CLAVES_ENTIDAD = {
    "Superintendencia de Industria y Comercio": ("sic", "superindustria", "superintendencia de industria y comercio"),
    "Superintendencia Financiera de Colombia": (
        "sfc", "superfinanciera", "superintendencia financiera de colombia", "superintendencia financiera",
    ),
    "Superintendencia Nacional de Salud": ("supersalud", "superintendencia nacional de salud"),
}

NOTA_CATALOGO = (
    "Catálogo de Socrata probado en vivo el 2026-11-30. El nombre de la entidad se usa como texto de búsqueda, "
    "no como filtro exacto, y `total` cuenta coincidencias de texto, no los conjuntos de la entidad. Revise "
    "`coincidencia_entidad`, `atribucion` y `propietario` de cada resultado."
)
NOTA_CONSULTA = (
    "Consulta genérica a un conjunto abierto; las columnas no se validan de antemano (use secop_describir_dataset "
    "con el ID para ver las reales). Puede incluir datos personales (Ley 1581 de 2012): minimice su uso."
)


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


def _coincide(texto: str | None, claves: tuple[str, ...]) -> bool:
    if not texto:
        return False
    t = _sin_tildes(texto.lower())
    return any(re.search(rf"(?<![a-z0-9]){re.escape(_sin_tildes(c))}(?![a-z0-9])", t) for c in claves)


def _coincidencia(registro: dict, nombre: str) -> str:
    """«propietario», «atribucion» o «ninguna», según dónde aparezca la entidad pedida."""
    claves = CLAVES_ENTIDAD.get(nombre) or (nombre.lower(),)
    if _coincide(registro.get("propietario"), claves):
        return "propietario"
    if _coincide(registro.get("atribucion"), claves):
        return "atribucion"
    return "ninguna"


def nombre_entidad(entidad: str) -> str:
    """Resuelve un alias (sic, sfc, supersalud...) al nombre completo; deja pasar cualquier otro texto."""
    clave = _sin_tildes(entidad.strip().lower())
    return ENTIDADES.get(clave, entidad.strip())


def _registro_catalogo(item: dict) -> dict:
    recurso = item.get("resource") or {}
    clasif = item.get("classification") or {}
    propietario = (item.get("owner") or {}).get("display_name")
    ident = recurso.get("id")
    descripcion = (recurso.get("description") or "").strip()
    return {
        "id": ident,
        "nombre": recurso.get("name"),
        "descripcion": descripcion[:300] + ("…" if len(descripcion) > 300 else ""),
        "atribucion": recurso.get("attribution"),
        "propietario": propietario,
        "categoria": clasif.get("domain_category"),
        "actualizado": recurso.get("data_updated_at") or recurso.get("updatedAt"),
        "columnas": (recurso.get("columns_field_name") or [])[:30],
        "url": item.get("permalink") or (f"https://{config.SOCRATA_DOMAIN}/d/{ident}" if ident else None),
    }


async def catalogo_buscar(
    entidad: str = "", texto: str = "", limite: int = 10, pagina: int = 1, solo_coincidentes: bool = False
) -> dict:
    """Busca conjuntos de datos en el catálogo de datos.gov.co por entidad y/o texto libre.

    Si se indica entidad, ordena primero (dentro de la página) los conjuntos cuyo propietario es esa entidad
    y luego aquellos cuya atribución la menciona; con `solo_coincidentes` descarta los demás.
    """
    nombre = nombre_entidad(entidad) if entidad else ""
    consulta = " ".join(p for p in (nombre, texto.strip()) if p)
    if not consulta:
        return error("datos.gov.co (catálogo)", "Indique una entidad o un texto de búsqueda.")
    limite = max(1, min(limite, 50))
    params = {
        "domains": config.SOCRATA_DOMAIN,
        "search_context": config.SOCRATA_DOMAIN,
        "q": consulta,
        "only": "dataset",
        "limit": limite,
        "offset": (max(pagina, 1) - 1) * limite,
    }
    async with httpx.AsyncClient(timeout=config.HTTP_TIMEOUT, headers=socrata.headers()) as c:
        r = await c.get(config.SOCRATA_CATALOG_URL, params=params)
        r.raise_for_status()
        data = r.json()
    registros = [_registro_catalogo(i) for i in data.get("results") or []]
    notas = [NOTA_CATALOGO]
    if nombre:
        for r in registros:
            r["coincidencia_entidad"] = _coincidencia(r, nombre)
        orden = {"propietario": 0, "atribucion": 1, "ninguna": 2}
        registros.sort(key=lambda r: orden[r["coincidencia_entidad"]])  # estable: respeta el orden de relevancia
        if solo_coincidentes:
            antes = len(registros)
            registros = [r for r in registros if r["coincidencia_entidad"] != "ninguna"]
            notas.append(f"Con solo_coincidentes se descartaron {antes - len(registros)} de {antes} resultados de la página.")
        else:
            notas.append("Resultados ordenados dentro de la página: primero los que publica la entidad pedida.")
    if not registros:
        notas.append("Sin conjuntos para esa búsqueda.")
    return envelope(
        source="datos.gov.co (catálogo Socrata)",
        dataset="catalog/v1",
        url=config.SOCRATA_CATALOG_URL,
        results=registros,
        total=data.get("resultSetSize", len(registros)),
        verified=True,
        notes=notas,
    )


def _validar_expr(nombre: str, valor: str) -> str | None:
    if len(valor) > MAX_EXPR:
        return f"`{nombre}` supera {MAX_EXPR} caracteres."
    return None


async def consultar(
    dataset: str,
    where: str = "",
    q: str = "",
    select: str = "",
    orden: str = "",
    limite: int = 20,
    pagina: int = 1,
) -> dict:
    """Consulta (solo lectura) un conjunto de datos.gov.co por su ID Socrata, p. ej. «abcd-1234»."""
    ds = config.DATASETS.get(dataset, dataset).strip()
    if not ID_RE.match(ds):
        return error(
            "datos.gov.co",
            "ID de conjunto inválido; debe tener el formato xxxx-xxxx (por ejemplo, jbjy-vk9h).",
            hint="Use datos_gov_catalogo para localizar el ID.",
        )
    for nombre, valor in (("where", where), ("select", select), ("orden", orden), ("q", q)):
        problema = _validar_expr(nombre, valor)
        if problema:
            return error("datos.gov.co", problema)
    limite = max(1, min(limite, 100))
    filas = await socrata.query(
        ds,
        where=where or None,
        q=q or None,
        select=select or None,
        order=orden or None,
        limit=limite,
        offset=(max(pagina, 1) - 1) * limite,
    )
    return envelope(
        source="datos.gov.co (consulta genérica)",
        dataset=ds,
        url=socrata.resource_url(ds),
        results=filas,
        verified=True,
        notes=[NOTA_CONSULTA],
    )
