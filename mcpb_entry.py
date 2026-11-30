"""Punto de entrada del paquete de instalación en un clic (.mcpb).

El anfitrión (por ejemplo, Claude Desktop) instala las dependencias de pyproject.toml con uv y
ejecuta este archivo. No lo use para desarrollo: en ese caso, ver README (instalación para desarrolladores).
"""

import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Los datos locales (índice SQLite, caché OFAC) se guardan fuera de la carpeta de la extensión,
# para que sobrevivan a las actualizaciones. Una variable de entorno definida por el usuario prevalece.
os.environ.setdefault("DATOS_CO_DATA_DIR", str(Path.home() / ".colombia-datos-mcp"))

sys.path.insert(0, str(RAIZ / "src"))

from datos_co.server import main  # noqa: E402

if __name__ == "__main__":
    main()
