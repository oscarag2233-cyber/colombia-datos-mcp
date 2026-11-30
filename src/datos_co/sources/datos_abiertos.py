"""Datos abiertos de datos.gov.co: descubrimiento de conjuntos (catálogo Socrata) y consulta genérica por ID.

Sirve para cualquier entidad que publique en el portal, en particular las Superintendencias de Industria
y Comercio (SIC), Financiera (SFC) y Nacional de Salud (Supersalud), cuyos conjuntos no se conocían al
construir la primera versión.

Estado de verificación (2026-11-30). La estructura de la respuesta del catálogo
(`https://api.us.socrata.com/api/catalog/v1`) se implementó según la documentación pública de Socrata y
NO se ha probado en vivo desde el entorno de desarrollo (el sandbox bloquea datos.gov.co). Las
herramientas marcan `verified_endpoint = false` hasta correr `python scripts/capturar_superintendencias.py`
o `prueba_en_vivo.py` en un equipo con acceso. El lector se limita a campos presentes; no completa ausentes.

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

NOTA_CATALOGO = (
    "Catálogo de Socrata no probado en vivo desde el entorno de desarrollo; el nombre de la entidad se usa "
    "como texto de búsqueda, no como filtro exacto. Revise `atribucion` y `propietario` de cada resultado."
)
NOTA_CONSULTA = (
    "Consulta genérica a un conjunto abierto; las columnas no se validan de antemano (use secop_describir_dataset "
    "con el ID para ver las reales). Puede incluir datos personales (Ley 1581 de 2012): minimice su uso."
)


def _sin_tildes(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")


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


async def catalogo_buscar(entidad: str = "", texto: str = "", limite: int = 10, pagina: int = 1) -> dict:
    """Busca conjuntos de datos en el catálogo de datos.gov.co por entidad y/o texto libre."""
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
    return envelope(
        source="datos.gov.co (catálogo Socrata)",
        dataset="catalog/v1",
        url=config.SOCRATA_CATALOG_URL,
        results=registros,
        total=data.get("resultSetSize", len(registros)),
        verified=False,
        notes=[NOTA_CATALOGO] + ([] if registros else ["Sin conjuntos para esa búsqueda."]),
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
        verified=False,
        notes=[NOTA_CONSULTA],
    )
