# Imagen para el modo alojado (conector por URL). Ver docs/ALOJADO.md.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    DATOS_CO_MODO=alojado \
    HOST=0.0.0.0 \
    DATOS_CO_DATA_DIR=/tmp/datos

WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 app && mkdir -p /tmp/datos && chown app /tmp/datos
USER app

# La plataforma define PORT; el servidor lo lee.
CMD ["colombia-datos-mcp", "--http"]
