"""Pruebas del modo alojado: límites por IP, tamaño de cuerpo, salud y herramientas excluidas.

Sin red: el middleware se prueba con una aplicación ASGI mínima y un reloj simulado.
"""

from __future__ import annotations

import httpx
import pytest
from fastmcp import Client

from datos_co import alojado
from datos_co.alojado import LimitePorIP


async def _app_ok(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"ok"})


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def cliente(app) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://servidor")


async def test_limite_por_ip_responde_429_con_retry_after_y_se_libera_con_el_tiempo():
    reloj = Reloj()
    app = LimitePorIP(_app_ok, pedidos_por_minuto=3, reloj=reloj)
    async with cliente(app) as c:
        cab = {"x-forwarded-for": "1.1.1.1"}
        assert [(await c.post("/mcp", headers=cab, content=b"{}")).status_code for _ in range(3)] == [200] * 3
        r = await c.post("/mcp", headers=cab, content=b"{}")
        assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
        assert "Demasiadas peticiones" in r.json()["error"]
        reloj.t += 61
        assert (await c.post("/mcp", headers=cab, content=b"{}")).status_code == 200


async def test_el_limite_es_independiente_por_ip_y_usa_el_ultimo_elemento_de_x_forwarded_for():
    app = LimitePorIP(_app_ok, pedidos_por_minuto=1, reloj=Reloj())
    async with cliente(app) as c:
        # El cliente puede falsificar el primer elemento; cuenta el último, añadido por el proxy.
        assert (await c.post("/mcp", headers={"x-forwarded-for": "9.9.9.9, 2.2.2.2"}, content=b"{}")).status_code == 200
        assert (await c.post("/mcp", headers={"x-forwarded-for": "8.8.8.8, 2.2.2.2"}, content=b"{}")).status_code == 429
        assert (await c.post("/mcp", headers={"x-forwarded-for": "8.8.8.8, 3.3.3.3"}, content=b"{}")).status_code == 200


async def test_sin_cabecera_usa_la_direccion_del_cliente():
    app = LimitePorIP(_app_ok, pedidos_por_minuto=1, reloj=Reloj())
    async with cliente(app) as c:
        assert (await c.post("/mcp", content=b"{}")).status_code == 200
        assert (await c.post("/mcp", content=b"{}")).status_code == 429


async def test_rechaza_cuerpos_grandes_con_413():
    app = LimitePorIP(_app_ok, max_cuerpo=10, reloj=Reloj())
    async with cliente(app) as c:
        assert (await c.post("/mcp", content=b"x" * 11)).status_code == 413
        assert (await c.post("/mcp", content=b"x" * 10)).status_code == 200


async def test_health_no_consume_cuota():
    app = LimitePorIP(_app_ok, pedidos_por_minuto=1, reloj=Reloj())
    async with cliente(app) as c:
        for _ in range(5):
            assert (await c.get("/health")).status_code == 200
        assert (await c.post("/mcp", content=b"{}")).status_code == 200


async def test_el_rastreo_de_ips_tiene_tope_de_memoria(monkeypatch):
    monkeypatch.setattr(alojado, "MAX_IPS", 2)
    app = LimitePorIP(_app_ok, pedidos_por_minuto=5, reloj=Reloj())
    async with cliente(app) as c:
        for ip in ("1.1.1.1", "2.2.2.2"):
            assert (await c.post("/mcp", headers={"x-forwarded-for": ip}, content=b"{}")).status_code == 200
        # Tabla llena y sin entradas vencidas: una IP nueva se rechaza antes que crecer sin límite.
        assert (await c.post("/mcp", headers={"x-forwarded-for": "3.3.3.3"}, content=b"{}")).status_code == 429
        assert len(app.ventanas) == 2


def test_modo_alojado_se_activa_solo_por_variable(monkeypatch):
    monkeypatch.delenv("DATOS_CO_MODO", raising=False)
    assert alojado.es_modo_alojado() is False
    monkeypatch.setenv("DATOS_CO_MODO", "Alojado")
    assert alojado.es_modo_alojado() is True


async def test_configurar_alojado_excluye_las_herramientas_locales_y_expone_health():
    from datos_co import server
    from fastmcp import FastMCP

    copia = FastMCP("copia")  # no se altera el servidor global de las demás pruebas
    original = server.mcp
    server.mcp = copia
    try:
        for nombre in ("secop_buscar_contratos", "jurisprudencia_buscar_local", "indice_local_estado"):
            copia.tool(lambda: None, name=nombre)
        server.configurar_alojado()
        async with Client(copia) as c:
            nombres = {t.name for t in await c.list_tools()}
        assert nombres == {"secop_buscar_contratos"}
        app = copia.http_app()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://s") as c:
            r = await c.get("/health")
        assert r.status_code == 200 and r.json() == {"estado": "ok", "modo": "alojado"}
    finally:
        server.mcp = original
