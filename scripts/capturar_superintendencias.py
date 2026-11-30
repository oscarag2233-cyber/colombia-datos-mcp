"""Captura pasiva de insumos para integrar la SIC, la Superfinanciera y la Supersalud.

Ejecutar en un equipo con acceso a internet (el entorno de desarrollo en la nube no alcanza
datos.gov.co ni los portales). Uso, con el entorno virtual activado y dentro de la carpeta del proyecto:

    python scripts/capturar_superintendencias.py

Qué hace (solo peticiones GET a páginas públicas, con pausa entre ellas):
  1. Consulta el catálogo de datos.gov.co para las tres entidades y guarda el resumen en JSON.
  2. Descarga el HTML de las páginas públicas de estados/relatorías de la SIC y la Superfinanciera.
  3. Para las aplicaciones de una sola página de la SIC (consulta de trámites, relatoría, actos
     administrativos), descarga el HTML base y los paquetes JavaScript estáticos y lista las rutas de API
     que aparecen escritas en ellos. Es lectura de archivos públicos; no se envían formularios.

Qué NO hace: no resuelve ni evade CAPTCHA, no inicia sesión, no consulta expedientes ni datos de
personas, no descarga PDF. Si un portal responde con verificación humana, solo lo registra.

Salida: data/capturas/<fecha-hora>/ (ignorada por git). Comparta el contenido de esa carpeta, o el resumen
impreso, para escribir los lectores sobre la estructura real y no sobre suposiciones.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import httpx

from datos_co import config
from datos_co.sources import datos_abiertos

PAUSA = 1.5  # segundos entre peticiones, por cortesía con los portales
MAX_JS = 6  # paquetes JavaScript por aplicación
MAX_BYTES = 5_000_000

PAGINAS = {
    "sic_notificaciones": "https://sedeelectronica.sic.gov.co/temas/asuntos-jurisdiccionales/notificaciones",
    "sic_notificaciones_pag1": "https://sedeelectronica.sic.gov.co/temas/asuntos-jurisdiccionales/notificaciones?page=1",
    "sic_datos_abiertos": "https://sedeelectronica.sic.gov.co/transparencia/datos-abiertos/seccion-datos-abiertos",
    "sfc_relatoria_inteligente": "https://www.superfinanciera.gov.co/10115940",
    "sfc_fallos_reportes": "https://www.superfinanciera.gov.co/fallos/reportes/?segundaI=seg",
    "sfc_estadistica_quejas": "https://www.superfinanciera.gov.co/publicaciones/11130",
}
APPS_SIC = {
    "sic_consulta_tramites": "https://consultatramites.sic.gov.co/consulta-externa",
    "sic_relatoria": "https://relatoria.sic.gov.co/",
    "sic_actos_administrativos": "https://buscadoractos.sic.gov.co/",
}
SENALES_VERIFICACION = re.compile(r"captcha|recaptcha|no soy un robot|hcaptcha", re.I)
RUTAS_API = re.compile(r"""["'`]((?:https?:)?//[^"'`\s]{6,}|/api/[^"'`\s]{2,}|/v\d/[^"'`\s]{2,})["'`]""")


def cliente() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=40, follow_redirects=True, headers={"User-Agent": config.USER_AGENT, "Accept": "text/html,*/*"}
    )


async def obtener(c: httpx.AsyncClient, url: str) -> tuple[int, str, str]:
    try:
        r = await c.get(url)
        return r.status_code, r.headers.get("content-type", ""), r.text[:MAX_BYTES]
    except httpx.HTTPError as e:
        return 0, "", f"{type(e).__name__}: {e}"
    finally:
        await asyncio.sleep(PAUSA)


async def catalogos(destino: Path) -> None:
    print("\n=== Catálogo de datos.gov.co ===")
    resumen: dict[str, object] = {}
    for alias in ("sic", "superfinanciera", "supersalud"):
        try:
            r = await datos_abiertos.catalogo_buscar(entidad=alias, limite=50)
        except Exception as e:  # noqa: BLE001
            print(f"[{alias}] FALLO: {type(e).__name__} {str(e)[:200]}")
            resumen[alias] = {"error": str(e)}
            continue
        resumen[alias] = r
        print(f"[{alias}] {r.get('total')} conjuntos (mostrando {len(r['results'])})")
        for x in r["results"]:
            print(f"   {x['id']} | {x['nombre']} | atribución: {x['atribucion']} | actualizado: {x['actualizado']}")
        await asyncio.sleep(PAUSA)
    (destino / "catalogo.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")


async def paginas(c: httpx.AsyncClient, destino: Path) -> None:
    print("\n=== Páginas públicas (HTML) ===")
    for nombre, url in PAGINAS.items():
        estado, tipo, cuerpo = await obtener(c, url)
        (destino / f"{nombre}.html").write_text(cuerpo, encoding="utf-8")
        pdfs = len(re.findall(r"\.pdf", cuerpo, re.I))
        verif = bool(SENALES_VERIFICACION.search(cuerpo))
        print(f"{nombre}: HTTP {estado} | {tipo} | {len(cuerpo)} caracteres | enlaces a PDF: {pdfs} | señal de verificación humana: {verif}")


async def aplicaciones(c: httpx.AsyncClient, destino: Path) -> None:
    print("\n=== Aplicaciones de una sola página de la SIC ===")
    for nombre, url in APPS_SIC.items():
        estado, tipo, html = await obtener(c, url)
        (destino / f"{nombre}.html").write_text(html, encoding="utf-8")
        scripts = [urljoin(url, s) for s in re.findall(r'<script[^>]+src="([^"]+\.js[^"]*)"', html)][:MAX_JS]
        print(f"{nombre}: HTTP {estado} | {len(scripts)} paquetes JS")
        rutas: set[str] = set()
        for s in scripts:
            e2, _, js = await obtener(c, s)
            if e2 == 200:
                rutas.update(m for m in RUTAS_API.findall(js) if not m.endswith((".js", ".css", ".png", ".svg", ".woff2")))
        lista = sorted(rutas)
        (destino / f"{nombre}_rutas_candidatas.txt").write_text("\n".join(lista), encoding="utf-8")
        print(f"   rutas candidatas en el JavaScript: {len(lista)} (guardadas en {nombre}_rutas_candidatas.txt)")
        for ruta in lista[:15]:
            print(f"   - {ruta}")


async def main() -> None:
    destino = config.DATA_DIR / "capturas" / datetime.now().strftime("%Y%m%d-%H%M%S")
    destino.mkdir(parents=True, exist_ok=True)
    print(f"Destino: {destino}")
    await catalogos(destino)
    async with cliente() as c:
        await paginas(c, destino)
        await aplicaciones(c, destino)
    print("\nListo. Comparta la carpeta de destino o este resumen para escribir los lectores.")


if __name__ == "__main__":
    asyncio.run(main())
