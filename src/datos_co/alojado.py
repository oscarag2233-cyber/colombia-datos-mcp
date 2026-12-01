"""Modo alojado: ajustes para servir el MCP por HTTPS a terceros (conector por URL).

Principios de diseño (ver docs/ALOJADO.md):
  * No se registran los argumentos de las consultas ni se guardan direcciones IP en disco. El límite de uso
    guarda contadores solo en memoria y los descarta al vencer la ventana.
  * Se excluyen las herramientas que dependen de datos locales de cada titular (índice de jurisprudencia).
  * Acceso abierto, protegido solo por un límite de peticiones por IP y por un tamaño máximo de cuerpo.

Supuesto SIN VERIFICAR hasta desplegar: detrás del proxy de la plataforma, la IP del cliente es el último
elemento de `X-Forwarded-For` (el que añade el proxy de confianza). Los elementos anteriores los puede
falsificar el cliente. La cabecera se configura con DATOS_CO_CABECERA_IP.
"""

from __future__ import annotations

import json
import os
import time
from collections import deque

# Herramientas que no tienen sentido en un servidor compartido (dependen del índice local de cada titular).
HERRAMIENTAS_LOCALES = {"jurisprudencia_buscar_local", "indice_local_estado"}

PEDIDOS_POR_MINUTO = int(os.getenv("DATOS_CO_PEDIDOS_POR_MINUTO", "60"))
MAX_CUERPO = int(os.getenv("DATOS_CO_MAX_CUERPO", str(64 * 1024)))
CABECERA_IP = os.getenv("DATOS_CO_CABECERA_IP", "x-forwarded-for").lower()
MAX_IPS = 10_000  # tope de direcciones rastreadas en memoria


def es_modo_alojado() -> bool:
    return os.getenv("DATOS_CO_MODO", "").strip().lower() == "alojado"


async def _responder(send, estado: int, cuerpo: dict, extra: list[tuple[bytes, bytes]] | None = None) -> None:
    datos = json.dumps(cuerpo, ensure_ascii=False).encode()
    cabeceras = [(b"content-type", b"application/json; charset=utf-8"), (b"content-length", str(len(datos)).encode())]
    await send({"type": "http.response.start", "status": estado, "headers": cabeceras + (extra or [])})
    await send({"type": "http.response.body", "body": datos})


class LimitePorIP:
    """Middleware ASGI: ventana deslizante de un minuto por IP y tamaño máximo de cuerpo."""

    def __init__(self, app, pedidos_por_minuto: int = PEDIDOS_POR_MINUTO, max_cuerpo: int = MAX_CUERPO,
                 cabecera_ip: str = CABECERA_IP, reloj=time.monotonic) -> None:
        self.app = app
        self.limite = pedidos_por_minuto
        self.max_cuerpo = max_cuerpo
        self.cabecera_ip = cabecera_ip.lower().encode()
        self.reloj = reloj
        self.ventanas: dict[str, deque[float]] = {}

    def _ip(self, scope) -> str:
        for nombre, valor in scope.get("headers", []):
            if nombre == self.cabecera_ip:
                ultimo = valor.decode("latin-1").split(",")[-1].strip()
                if ultimo:
                    return ultimo
        cliente = scope.get("client")
        return cliente[0] if cliente else "desconocida"

    def _permitido(self, ip: str) -> tuple[bool, int]:
        ahora = self.reloj()
        if len(self.ventanas) >= MAX_IPS and ip not in self.ventanas:
            for k in [k for k, v in self.ventanas.items() if not v or ahora - v[-1] > 60]:
                del self.ventanas[k]
            if len(self.ventanas) >= MAX_IPS:  # sigue lleno: se rechaza antes que crecer sin límite
                return False, 60
        ventana = self.ventanas.setdefault(ip, deque())
        while ventana and ahora - ventana[0] > 60:
            ventana.popleft()
        if len(ventana) >= self.limite:
            return False, max(1, int(60 - (ahora - ventana[0])) + 1)
        ventana.append(ahora)
        return True, 0

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("path") == "/health":
            await self.app(scope, receive, send)
            return
        for nombre, valor in scope.get("headers", []):
            if nombre == b"content-length" and valor.isdigit() and int(valor) > self.max_cuerpo:
                await _responder(send, 413, {"error": "Cuerpo demasiado grande."})
                return
        permitido, espera = self._permitido(self._ip(scope))
        if not permitido:
            await _responder(
                send, 429, {"error": "Demasiadas peticiones. Intente de nuevo en unos segundos."},
                [(b"retry-after", str(espera).encode())],
            )
            return
        await self.app(scope, receive, send)
